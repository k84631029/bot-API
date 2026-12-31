"""Order lifecycle.

  confirm ─► debit wallet + create order (one transaction, idempotent on uuid)
          ─► send newOrder with the same uuid
               accept  ─► done
               wait    ─► poller checks by uuid until accept/reject
               reject / API error ─► automatic refund
               network error / timeout ─► status "unknown": NO refund.

  Recovering an "unknown" order (poller, every minute):
    1. ask the provider about the uuid (check?uuid=1)
         found      ─► take its status (accept / reject / wait)
    2. not found    ─► re-send newOrder with the SAME uuid (it cannot duplicate)
    3. any error on the check or the re-send ─► stay "unknown", NEVER refund.
       The original request may have gone through even if the retry is refused
       (maintenance, low provider balance, product now unavailable...).
       The owner is alerted and decides with the manual refund button.

Only the FIRST submission may refund automatically on an API error, because
then the provider answered that very request and did not create the order.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Awaitable, Callable

from .catalog import Catalog, RuntimeSettings, api_params
from .delivery import DeliveryTimes
from .g4s import OWNER_ALERT_CODES, G4SClient, G4SError, G4SUnavailable, OrderResult
from .own import LOW_STOCK, is_own_id
from .ratings import Ratings
from .receipts import Receipts
from .repo import ORDERS, Order, Repo, utcnow

log = logging.getLogger(__name__)

# A "processing" order older than this was interrupted (crash/restart) between
# the debit and the API reply, and is treated like "unknown".
STALE_PROCESSING = timedelta(minutes=3)
# Alert the owner after this many failed recovery attempts (one per minute),
# then again every REALERT_EVERY attempts while the order stays unresolved.
ALERT_AFTER_ATTEMPTS = 5
REALERT_EVERY = 60


class OrderRejectedBeforeDebit(Exception):
    """Validation failed; nothing was charged."""


PLAYER_BLOCKED_TEXT = "🚫 هذا الآيدي محظور أو نصاب، وتم إلغاء طلبك."


class PlayerBlocked(OrderRejectedBeforeDebit):
    """The player ID is on the owner's block list; nothing was charged."""

    def __init__(self, value: str):
        super().__init__(PLAYER_BLOCKED_TEXT)
        self.value = value


@dataclass
class PriceChanged(Exception):
    new_total: Decimal


@dataclass
class PlaceResult:
    order: Order
    duplicate: bool = False  # same uuid already processed (double tap)
    error_code: int | None = None


Notify = Callable[[Order], Awaitable[None]]
Alert = Callable[[str], Awaitable[None]]


async def _noop_notify(order: Order) -> None:
    return None


async def _noop_alert(text: str) -> None:
    return None


class OrderService:
    # A new order the provider answers "wait" for is checked every FOLLOW_EVERY
    # seconds for the first FOLLOW_FOR seconds, then every FOLLOW_SLOW_EVERY
    # seconds until FOLLOW_SLOW_UNTIL, so the customer hears within seconds of the
    # provider finishing even when it takes minutes; after that the periodic
    # check (every minute) takes over.
    FOLLOW_EVERY = 3.0
    FOLLOW_FOR = 120.0
    FOLLOW_SLOW_EVERY = 10.0
    FOLLOW_SLOW_UNTIL = 600.0

    def __init__(self, repo: Repo, api: G4SClient, catalog: Catalog, runtime: RuntimeSettings,
                 notify_user: Notify = _noop_notify, alert_owner: Alert = _noop_alert):
        self.repo = repo
        self.api = api
        self.catalog = catalog
        self.runtime = runtime
        self.notify_user = notify_user
        self.alert_owner = alert_owner
        self._reconcile_lock = asyncio.Lock()
        self._following: set[asyncio.Task] = set()
        self.own = None  # own.OwnCatalog
        self.notify_manual: Notify = _noop_notify  # a manual order for the owner to deliver
        self.receipts = Receipts(repo, runtime)  # receipt numbers and checking receipts (receipts.py)
        # ⭐ customers rate completed orders (ratings.py); the owner hears about low ones
        self.ratings = Ratings(repo, alert=lambda text: self.alert_owner(text))
        self.times = DeliveryTimes(repo)  # how long each pack really takes (delivery.py)

    async def place(self, telegram_id: int, order_uuid: str, product_id: int, qty: int,
                    values: list[str], expected_total: Decimal,
                    player_name: str = "", receipt_no: str = "") -> PlaceResult:
        """receipt_no: the number of the website cart this order is part of; an order
        on its own (the bot) gets a number of its own."""
        existing = await self.repo.get_order(order_uuid)
        if existing:
            if existing.user_hash != self.repo.user_hash(telegram_id):
                raise OrderRejectedBeforeDebit("رقم الطلب غير صالح")
            return PlaceResult(existing, duplicate=True)

        if not await self.runtime.is_visible(product_id):
            raise OrderRejectedBeforeDebit("المنتج غير متوفر حالياً")
        if (blocked := await self.repo.first_blocked(values)) is not None:
            raise PlayerBlocked(blocked)
        try:
            product = await self.catalog.fresh_product(product_id)
        except (G4SError, G4SUnavailable) as exc:
            log.warning("Product refresh failed: %s", exc)
            raise OrderRejectedBeforeDebit("الخدمة غير متاحة الحين، جرّب بعد شوي") from exc
        if product is None or not product.available:
            raise OrderRejectedBeforeDebit("المنتج غير متوفر حالياً")
        if await self.runtime.losing(product):  # fixed price now below the provider's cost
            await self.note_losing(product)
            raise OrderRejectedBeforeDebit("المنتج غير متوفر حالياً")
        if (err := product.qty.validate(qty)):
            raise OrderRejectedBeforeDebit(err)
        if len(values) != len(product.params):
            raise OrderRejectedBeforeDebit("البيانات المطلوبة ناقصة")

        total = await self.runtime.price(product, qty)
        if total != expected_total:
            raise PriceChanged(total)

        # Raises InsufficientFunds / UserBanned with nothing charged.
        order, created = await self.repo.create_order_with_debit(
            telegram_id, order_uuid, product.id, await self.runtime.product_name(product), qty, total,
            product.price * qty, api_params(product, values), labels=list(product.params),
            player_name=player_name)
        if not created:
            return PlaceResult(order, duplicate=True)
        try:
            number = receipt_no or await self.receipts.number_for("order", order_uuid, order.user_hash)
            await self.repo.store.merge(ORDERS, order_uuid, {"receipt_no": number})
            order.receipt_no = number
        except Exception as exc:  # never in the way of an order already paid for
            log.warning("No receipt number for an order (%s)", type(exc).__name__)
        await self.repo.log_user(telegram_id, "order_created", f"{order_uuid} {product.name} x{qty}")
        if is_own_id(product.id):
            return await self._own_fulfil(order)
        result = await self._submit(order)
        if result.order is not None and result.order.status == "wait":
            self.follow(result.order.uuid)
        return result

    # -- the owner's own products (never sent to the provider) ----------------------
    async def _own_fulfil(self, order: Order) -> PlaceResult:
        """Instant: hand over a code now. Manual: wait for the owner. Safe to repeat."""
        item = await self.own.get(order.product_id, fresh=True) if self.own else None
        if item is not None and item.kind == "manual":
            await self.repo.mark_open(order.uuid, "manual")
            current = await self.repo.get_order(order.uuid)
            if current is not None and current.status == "manual":
                await self.notify_manual(current)
            return PlaceResult(current or order)
        current = await self.repo.get_order(order.uuid)
        if current is not None and current.is_final:  # a retry after it ended: take nothing more
            return PlaceResult(current)
        count = max(1, int(order.qty or 1))  # one code per unit, all in this order
        codes = await self.own.claim_many(order.product_id, order.uuid, count) if item is not None else None
        if codes is None:
            final = await self.repo.finalize(order.uuid, "reject", error="out_of_stock")
            short = (f"⚠️ ما كفت أكواد «{order.product_name}» لطلب فيه {count}، وانرفض ورجع المبلغ للعميل."
                     if count > 1 else f"⚠️ نفدت أكواد «{order.product_name}»، وانرفض طلب ورجع المبلغ للعميل.")
            await self.alert_owner(short + "\nأضف أكواد من لوحة المالك ← منتجاتي.")
            return PlaceResult(final or await self.repo.get_order(order.uuid))
        final = await self.repo.finalize(order.uuid, "accept", replay=codes)
        left = await self.own.stock(order.product_id)
        if left == 0 or left <= LOW_STOCK < left + count:  # just ran out, or just got low
            await self.alert_owner(f"📦 باقي {left} كود من «{order.product_name}»."
                                   + (" المنتج صار غير متوفر لين تضيف أكواد." if left == 0 else ""))
        return PlaceResult(final or await self.repo.get_order(order.uuid))

    async def own_deliver(self, order_uuid: str, text: str = "") -> Order | None:
        """The owner delivered a manual order (with an optional text for the customer)."""
        return await self.repo.finalize(order_uuid, "accept", replay=[text] if text else None)

    # -- following a new order closely ------------------------------------------------
    def follow(self, order_uuid: str) -> None:
        """Check a waiting order every few seconds in the background (see FOLLOW_EVERY)."""
        task = asyncio.get_running_loop().create_task(self._follow(order_uuid))
        self._following.add(task)
        task.add_done_callback(self._following.discard)

    async def _follow(self, order_uuid: str) -> None:
        loop = asyncio.get_running_loop()
        started = loop.time()
        while loop.time() - started < self.FOLLOW_SLOW_UNTIL:
            fast = loop.time() - started < self.FOLLOW_FOR
            await asyncio.sleep(self.FOLLOW_EVERY if fast else self.FOLLOW_SLOW_EVERY)
            try:
                current = await self.repo.get_order(order_uuid)
                if current is None or current.status != "wait":
                    return  # finished (or the periodic check took it over)
                res = (await self.api.check_by_uuid([order_uuid])).get(order_uuid)
                if res is None or res.status == "wait":
                    continue
                updated, changed = await self._apply(order_uuid, res)
            except (G4SError, G4SUnavailable) as exc:
                log.info("Following %s: %s", order_uuid, exc)
                continue
            except Exception:
                log.exception("Following %s failed", order_uuid)
                return
            if changed and updated and updated.is_final:
                await self.notify_user(updated)  # only the call that finished it tells
            return

    async def aclose(self) -> None:
        for task in list(self._following):
            task.cancel()
        if self._following:
            await asyncio.gather(*self._following, return_exceptions=True)

    # -- fixed prices below the provider's cost ------------------------------------
    async def note_losing(self, product) -> None:
        """Tell the owner once (and again only if the cost moves) that a product
        stopped selling because its fixed price is below the provider's cost."""
        reported = self.runtime.losing_reported
        if reported.get(product.id) == product.price:
            return
        reported[product.id] = product.price
        fixed = await self.runtime.fixed_price(product)
        await self.alert_owner(
            f"⛔ منتج توقف عن البيع: {await self.runtime.product_name(product)}\n"
            f"تكلفة المزود صارت {product.price} وسعرك الثابت {fixed}، يعني البيع بخسارة.\n"
            "ما يظهر للعملاء لين تعدّل السعر من «🎯 أسعار المنتجات» في لوحة المالك.")

    async def check_prices(self) -> int:
        """Every few minutes: products whose fixed price fell below the provider's
        cost stop selling (the owner hears once); when it is fine again, he hears that too."""
        prices = await self.runtime.fixed_prices()
        reported = self.runtime.losing_reported
        if not prices and not reported:
            return 0  # nothing fixed: no need to ask the provider
        products = await self.catalog.all_products()
        losing = await self.runtime.losing_ids(products)
        by_id = {p.id: p for p in products}
        for pid in losing:
            await self.note_losing(by_id[pid])
        for pid in [i for i in reported if i not in losing]:
            reported.pop(pid, None)
            product = by_id.get(pid)
            fixed = await self.runtime.fixed_price(product) if product else None
            if product is not None and fixed is not None:
                await self.alert_owner(
                    f"✅ منتج رجع للبيع: {await self.runtime.product_name(product)}\n"
                    f"تكلفة المزود {product.price} وسعرك الثابت {fixed}.")
        return len(losing)

    async def _submit(self, order: Order) -> PlaceResult:
        try:
            res = await self.api.new_order(order.product_id, order.qty, order.uuid, order.params)
        except G4SError as exc:
            # The API refused: no order exists on their side -> refund.
            final = await self.repo.finalize(order.uuid, "reject", error=f"api_{exc.code}")
            if exc.code in OWNER_ALERT_CODES:
                await self.alert_owner(f"⚠️ game4station error {exc.code}: {exc.msg}")
            return PlaceResult(final or await self.repo.get_order(order.uuid), error_code=exc.code)
        except G4SUnavailable as exc:
            log.warning("Order %s outcome unknown: %s", order.uuid, exc)
            return PlaceResult(await self._still_unknown(order, "network"))
        updated, _ = await self._apply(order.uuid, res)
        return PlaceResult(updated)

    async def _recover(self, order: Order) -> tuple[Order | None, bool]:
        """Resolve an order whose outcome is unknown. Never refunds on its own;
        only a provider status of "reject" (from check or re-send) refunds."""
        try:
            found = await self.api.check_by_uuid([order.uuid])
        except G4SError as exc:
            return await self._still_unknown(order, f"check_{exc.code}"), False
        except G4SUnavailable:
            return await self._still_unknown(order, "check_network"), False
        res = found.get(order.uuid)
        if res is None:
            # The provider has no record of it: re-send the same uuid.
            try:
                res = await self.api.new_order(order.product_id, order.qty, order.uuid,
                                               order.params)
            except G4SError as exc:
                return await self._still_unknown(order, f"api_{exc.code}"), False
            except G4SUnavailable:
                return await self._still_unknown(order, "network"), False
        return await self._apply(order.uuid, res)

    async def _still_unknown(self, order: Order, error: str) -> Order | None:
        await self.repo.mark_open(order.uuid, "unknown", error=error, count_attempt=True)
        current = await self.repo.get_order(order.uuid)
        if current and (current.attempts == ALERT_AFTER_ATTEMPTS or (
                current.attempts > ALERT_AFTER_ATTEMPTS
                and (current.attempts - ALERT_AFTER_ATTEMPTS) % REALERT_EVERY == 0)):
            await self.alert_owner(
                "⚠️ طلب حالته غير معروفة\n"
                f"المنتج: {current.product_name} × {current.qty}\n"
                f"رقم الطلب: {current.uuid}\n"
                f"المحاولات: {current.attempts} | آخر خطأ: {error}\n\n"
                "البوت ما رجّع المبلغ للعميل. شيك في لوحة game4station:\n"
                "• إذا الطلب ما وصل: لوحة المالك ← 📋 الطلبات المعلّقة ← الطلب ← ↩️ استرجاع\n"
                "• إذا وصل: اتركه، والبوت يكمّل المحاولة")
        return current

    async def _apply(self, order_uuid: str, res: OrderResult) -> tuple[Order | None, bool]:
        """Record the provider's status. Returns (order, changed): `changed` is
        True only if this call moved the order to a final status."""
        if res.status == "wait":
            await self.repo.mark_open(order_uuid, "wait", provider_order_id=res.provider_order_id)
            return await self.repo.get_order(order_uuid), False
        final = await self.repo.finalize(order_uuid, res.status, provider_order_id=res.provider_order_id,
                                         provider_price=res.price, replay=res.replay)
        if final and res.price is not None and res.price > final.cost:
            log.warning("Order %s provider price %s above expected cost %s",
                        order_uuid, res.price, final.cost)
        if final is None:  # already final (e.g. the owner refunded it meanwhile)
            return await self.repo.get_order(order_uuid), False
        return final, True

    async def reconcile(self) -> int:
        """Resolve open orders. Called periodically. Returns how many finished."""
        async with self._reconcile_lock:  # job and /recheck must not overlap
            return await self._reconcile()

    async def _reconcile(self) -> int:
        finished = 0
        now = utcnow()
        for order in await self.repo.open_orders():
            if is_own_id(order.product_id):  # never asked of the provider
                if (order.status == "processing" and order.updated_at
                        and now - order.updated_at > STALE_PROCESSING and self.own is not None):
                    result = await self._own_fulfil(order)  # cut off mid-way: finish it
                    if result.order is not None and result.order.is_final:
                        finished += 1
                        await self.notify_user(result.order)
                continue
            try:
                if order.status == "wait":
                    found = await self.api.check_by_uuid([order.uuid])
                    res = found.get(order.uuid)
                    if res is None or res.status == "wait":
                        continue
                    updated, changed = await self._apply(order.uuid, res)
                elif order.status == "unknown" or (
                        order.status == "processing" and order.updated_at
                        and now - order.updated_at > STALE_PROCESSING):
                    updated, changed = await self._recover(order)
                else:
                    continue
            except (G4SError, G4SUnavailable) as exc:
                log.warning("Reconcile %s failed: %s", order.uuid, exc)
                continue
            if changed and updated and updated.is_final:
                finished += 1
                await self.notify_user(updated)
        return finished

    async def owner_refund(self, order_uuid: str) -> Order | None:
        """Manual refund of an open order after the owner confirmed with the
        provider that it was not delivered."""
        return await self.repo.finalize(order_uuid, "reject", error="manual_refund")
