"""Quick charge: the owner types /pu <player ID> <UC> in any chat of their own
Telegram account, and the UC goes to that player at once, paid from the owner's
wallet in the bot. No confirmation, by the owner's choice.

In the chat (what the other side sees):
    the owner's /pu message becomes "⏳ جاري الشحن…";
    when the provider says done, a new message "✅ تم الشحن بنجاح …";
    while it waits, nothing; if it fails, the "⏳" message is deleted.
Everything else (price, wallet, order number, why it failed) goes to the owner
in the bot. The chat side is driven through `Chat`, so the logic doesn't depend
on how the account is reached (see userbot.py).
"""
from __future__ import annotations

import html
import logging
import re
import uuid as uuidlib
from datetime import timedelta
from typing import Protocol

from .orders import OrderRejectedBeforeDebit, PriceChanged
from .repo import InsufficientFunds, Order, utcnow
from .store import Tx

log = logging.getLogger(__name__)

COMMAND_RE = re.compile(r"^/pu(?:@\w+)?(?:\s+(.*))?$", re.S | re.I)
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
QUICK = "quick_charges"
KEEP = timedelta(days=7)
WORKING = "⏳ جاري الشحن…"


class Chat(Protocol):
    async def edit(self, chat_id: int, message_id: int, text: str) -> None: ...
    async def send(self, chat_id: int, text: str) -> None: ...
    async def delete(self, chat_id: int, message_id: int) -> None: ...


def parse(text: str) -> tuple[str, int] | None:
    """("5123456789", 60) from "/pu 5123456789 60"; None if it isn't that."""
    match = COMMAND_RE.match((text or "").strip())
    if not match:
        return None
    parts = (match.group(1) or "").translate(_AR_DIGITS).split()
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        return None
    player, amount = parts
    if not 4 <= len(player) <= 20 or not 0 < int(amount) < 10 ** 7:
        return None
    return player, int(amount)


def _numbers(text: str) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", text.replace(",", ""))]


def done_text(amount: int, player: str) -> str:
    return f"✅ تم الشحن بنجاح\n🎮 PUBG Mobile — {amount} UC\n🆔 {player}"


class QuickCharge:
    def __init__(self, svc, bot, chat: Chat, owner_id: int):
        self.svc = svc  # handlers.common.Services
        self.bot = bot  # telegram.Bot, for the owner's details
        self.chat = chat
        self.owner_id = owner_id

    # -- the package ------------------------------------------------------------------
    async def find_package(self, amount: int):
        """The visible PUBG package of exactly `amount` UC. (product, "") or (None, why)."""
        s = self.svc
        cats = await s.catalog.categories(await s.runtime.visible_products())
        found = []
        for cat in cats:
            if "pubg" not in cat.name.lower():
                continue
            for p in cat.products:
                if p.product_type == "package" and _numbers(p.name)[:1] == [amount]:
                    found.append((cat, p))
        if len(found) > 1:  # e.g. Global and another region: Global wins
            global_ = [cp for cp in found if "global" in cp[0].name.lower()]
            found = global_ if len(global_) == 1 else found
        if not found:
            return None, f"ما لقيت باقة {amount} شدة ظاهرة في منتجات PUBG."
        if len(found) > 1:
            names = "، ".join(f"{c.name}: {p.name}" for c, p in found[:5])
            return None, f"لقيت أكثر من باقة {amount} شدة ({names})."
        return found[0][1], ""

    # -- the command ------------------------------------------------------------------
    async def handle(self, chat_id: int, message_id: int, text: str, chat_name: str = "") -> None:
        parsed = parse(text)
        if parsed is None:
            await self._gone(chat_id, message_id)
            await self._tell("⚡ شحن سريع: الأمر غير صحيح.\nالصيغة: <code>/pu آيدي_اللاعب عدد_الشدات</code>\n"
                             "مثال: <code>/pu 5123456789 60</code>")
            return
        player, amount = parsed
        try:
            await self.chat.edit(chat_id, message_id, WORKING)
        except Exception as exc:
            log.info("Quick charge: could not edit the command: %s", exc)
        where = f"\n💬 المحادثة: {_esc(chat_name)}" if chat_name else ""
        head = f"⚡ <b>شحن سريع</b>\n🎮 PUBG Mobile — {amount} UC\n🆔 <code>{player}</code>{where}"

        s = self.svc
        if await s.runtime.maintenance():
            return await self._failed(chat_id, message_id, head, "البوت تحت الصيانة.")
        product, why = await self.find_package(amount)
        if product is None:
            return await self._failed(chat_id, message_id, head, why)
        total = await s.runtime.price(product, 1)
        order_uuid = str(uuidlib.uuid4())
        await self._remember(order_uuid, chat_id, message_id, player, amount)
        try:
            result = await s.orders.place(self.owner_id, order_uuid, product.id, 1, [player], total)
        except InsufficientFunds:
            await self._forget(order_uuid)
            balance = await self._balance()
            return await self._failed(chat_id, message_id, head,
                                      f"رصيدك ما يكفي: السعر {s.money(total)} ورصيدك {s.money(balance)}.")
        except PriceChanged as exc:
            await self._forget(order_uuid)
            return await self._failed(chat_id, message_id, head,
                                      f"السعر تغيّر للحين ({s.money(exc.new_total)})، أرسل الأمر مرة ثانية.")
        except OrderRejectedBeforeDebit as exc:
            await self._forget(order_uuid)
            return await self._failed(chat_id, message_id, head, str(exc))
        except Exception:
            log.exception("Quick charge %s failed", order_uuid)
            await self._tell(head + "\n\n⚠️ صار خطأ غير متوقع. شيك طلباتك المعلّقة في لوحة المالك.")
            return
        order = result.order
        balance = await self._balance()
        lines = [head, f"💰 السعر: {s.money(order.amount)} · 👛 رصيدك الحين: {s.money(balance)}",
                 f"🧾 رقم الطلب: <code>{order.uuid}</code>"]
        if order.status == "accept":
            lines.append("✅ تم الشحن، وانرسل التأكيد في المحادثة.")
        elif order.status == "reject":
            lines.append("❌ المزود رفض الطلب، ورجع المبلغ لمحفظتك. وانحذفت رسالة «جاري الشحن».")
        else:
            lines.append("⏳ بانتظار المزود. لما يكتمل يوصلك إشعار، وينرسل التأكيد في المحادثة.")
        await self._tell("\n".join(lines))
        if order.is_final:
            await self.finished(order)

    # -- when the provider answers (now, or later through the order checks) ----------
    async def finished(self, order: Order) -> None:
        key = order.uuid

        async def claim(tx: Tx):
            doc = await tx.get(QUICK, key)
            if not doc or doc.get("done"):
                return None
            tx.merge(QUICK, key, {"done": True})
            return doc

        doc = await self.svc.repo.store.run_transaction(claim)
        if doc is None:
            return  # not a quick charge, or already told
        repo = self.svc.repo
        chat_id = int(repo._dec(QUICK, key, "chat", doc.get("chat_enc"), "0"))
        message_id = int(doc.get("message_id") or 0)
        player = repo._dec(QUICK, key, "player", doc.get("player_enc"))
        try:
            if order.status == "accept":
                await self.chat.send(chat_id, done_text(int(doc.get("amount") or 0), player))
            else:
                await self.chat.delete(chat_id, message_id)
        except Exception as exc:
            log.warning("Quick charge %s: could not update the chat: %s", key, exc)
            await self._tell(f"⚠️ الطلب <code>{key}</code> {'تم' if order.status == 'accept' else 'انرفض'}، "
                             "بس ما قدرت أحدّث المحادثة. بلّغ العميل بنفسك.")

    # -- helpers ----------------------------------------------------------------------
    async def _remember(self, order_uuid: str, chat_id: int, message_id: int, player: str, amount: int):
        repo, now = self.svc.repo, utcnow()
        await repo.store.set(QUICK, order_uuid, {
            "chat_enc": repo._enc(QUICK, order_uuid, "chat", str(chat_id)),
            "player_enc": repo._enc(QUICK, order_uuid, "player", player),
            "message_id": message_id, "amount": amount, "done": False,
            "created_at": now, "expire_at": now + KEEP})

    async def _forget(self, order_uuid: str) -> None:
        await self.svc.repo.store.delete(QUICK, order_uuid)

    async def _balance(self):
        user = await self.svc.repo.get_user(self.owner_id)
        return user.balance if user else 0

    async def _failed(self, chat_id: int, message_id: int, head: str, why: str) -> None:
        await self._gone(chat_id, message_id)
        await self._tell(f"{head}\n\n❌ ما تم الشحن: {_esc(why)}\nما انخصم شي، وانحذفت رسالة «جاري الشحن».")

    async def _gone(self, chat_id: int, message_id: int) -> None:
        try:
            await self.chat.delete(chat_id, message_id)
        except Exception as exc:
            log.info("Quick charge: could not delete the message: %s", exc)

    async def _tell(self, text: str) -> None:
        try:
            await self.bot.send_message(self.owner_id, text, parse_mode="HTML")
        except Exception as exc:
            log.warning("Quick charge: could not tell the owner: %s", exc)


def _esc(text: str) -> str:
    return html.escape(str(text), quote=False)

