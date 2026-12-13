"""Online wallet top-up: the bot opens an invoice with an unguessable link, the
customer fills in the page and pays through EdfaPay, and the wallet is credited
when EdfaPay's signed notice arrives.

The customer coming back to the "done" page proves nothing; only a notice whose
signature checks out, for the invoiced amount, adds money, and each payment is
applied at most once (see Repo.apply_payment).
"""
from __future__ import annotations

import asyncio
import logging
import re
import secrets
import time
from datetime import datetime, timedelta
from decimal import Decimal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application

from . import pages
from .catalog import RuntimeSettings
from .config import Settings
from .edfapay import EdfaPay, EdfaPayError, parse_notice
from .money import fmt
from .repo import TOPUP_ID_RE, Repo, Topup, utcnow

log = logging.getLogger(__name__)
CONFIRM_EVERY = 8      # seconds between two questions to EdfaPay about one invoice
CONFIRM_TIMEOUT = 6.0  # a page waits at most this long for the answer
NOTICE_PATH = "/webhook/edfapay"


class PaymentService:
    def __init__(self, settings: Settings, repo: Repo, runtime: RuntimeSettings,
                 gateway: EdfaPay | None, app: Application):
        self.settings = settings
        self.repo = repo
        self.runtime = runtime
        self.gateway = gateway
        self.app = app
        # Set by the web store (bot.shop): place a website cart once its top-up is
        # paid, and send the customer back to the website after paying.
        self.after_paid = None
        self.web_return = None
        self.invoice_lines = None  # (topup id) -> what a website order pays for, or None
        self.is_cart = None        # (topup id) -> True when the card paid for a website cart
        self._asked: dict[str, float] = {}  # topup id -> when EdfaPay was last asked (confirm)

    @property
    def ready(self) -> bool:
        """Configured in the environment (key, webhook secret, public URL)."""
        return self.gateway is not None and bool(self.settings.webhook_base_url)

    async def enabled(self) -> bool:
        """Configured and switched on by the owner."""
        return self.ready and await self.runtime.payments_enabled()

    async def limits(self) -> tuple[Decimal, Decimal]:
        return await self.runtime.topup_limits(self.settings.topup_min, self.settings.topup_max)

    def _me(self, attr: str) -> str:
        try:  # the bot's own name is known once it has been initialized
            return getattr(self.app.bot, attr) or ""
        except RuntimeError:
            return ""

    @property
    def store_name(self) -> str:
        return self._me("first_name")

    @property
    def bot_username(self) -> str:
        return self._me("username")

    def link(self, topup: Topup) -> str:
        return f"{self.settings.webhook_base_url}/p/{topup.id}"

    # -- invoices -------------------------------------------------------------
    @staticmethod
    def invoice_text(amount: Decimal, minutes: int) -> str:
        return (f"💳 <b>فاتورة شحن رصيد</b>\n\n"
                f"{pages.item_name(amount)}\n"
                f"المبلغ: <b>{fmt(amount, 'ر.س')}</b>\n"
                f"⏱ صالحة {minutes} دقيقة\n\n"
                "اضغط «💳 ادفع الآن»، وادفع بمدى أو Apple Pay أو البطاقة.\n"
                "بعد الدفع ينشحن رصيدك تلقائياً ويوصلك إشعار هنا ✅")

    async def remember_message(self, topup_id: str, chat_id: int, message_id: int) -> None:
        await self.repo.set_topup_message(topup_id, chat_id, message_id)

    async def close_message(self, topup: Topup, state: str) -> bool:
        """Turn the invoice message into "✅ مدفوعة" / "⌛ انتهت" and drop its
        pay button. Each state is written once; "paid" is final."""
        if topup.message is None or topup.message_state in (state, "paid"):
            return False
        head = (f"💳 <b>فاتورة شحن رصيد</b>\n\n{pages.item_name(topup.amount)}\n"
                f"المبلغ: <b>{fmt(topup.amount, 'ر.س')}</b>\n\n")
        b = InlineKeyboardButton
        if state == "paid":
            text = head + "✅ <b>مدفوعة</b>، وانشحن رصيدك."
            markup = InlineKeyboardMarkup([[b("🛒 المنتجات", callback_data="m:shop"),
                                            b("🏠 القائمة", callback_data="m:home")]])
        else:
            text = head + "⌛ <b>انتهت صلاحية الفاتورة</b>\nما انخصم منك شي. تقدر تسوي فاتورة جديدة."
            markup = InlineKeyboardMarkup([[b("➕ شحن الرصيد", callback_data="m:top"),
                                            b("🏠 القائمة", callback_data="m:home")]])
        chat_id, message_id = topup.message
        try:
            await self.app.bot.edit_message_text(text, chat_id=chat_id, message_id=message_id,
                                                 parse_mode="HTML", reply_markup=markup)
        except Exception as exc:  # deleted by the customer, chat blocked, ...
            log.info("Could not update the invoice message of %s: %s", topup.id, exc)
        await self.repo.set_topup_message_state(topup.id, state)
        return True

    async def close_expired(self, now: datetime | None = None) -> int:
        """Mark the messages of invoices that ran out in the last two hours."""
        now = now or utcnow()
        done = 0
        for topup in await self.repo.topups_expiring(now - timedelta(hours=2), now):
            if topup.status != "paid" and topup.message_state is None and topup.message:
                done += await self.close_message(topup, "expired")
        return done

    async def create_invoice(self, telegram_id: int, amount: Decimal) -> Topup:
        topup = await self.repo.create_topup(secrets.token_hex(16), telegram_id, amount,
                                             self.settings.topup_minutes)
        await self.repo.log_user(telegram_id, "topup_invoice", f"{topup.id} {amount}")
        return topup

    async def lines_for(self, topup_id: str) -> list[dict] | None:
        if self.invoice_lines is None:
            return None
        try:
            return await self.invoice_lines(topup_id)
        except Exception:  # the payment works without the list
            log.exception("Could not list the order of %s", topup_id)
            return None

    async def checkout(self, topup_id: str, name_raw: str, phone_raw: str, agreed: bool,
                       country: str = "SA", email_raw: str = "") -> tuple[str, str]:
        """The invoice form was sent. Returns ("redirect", EdfaPay URL) or
        ("error", message) or (state, "") for paid / expired / missing invoices."""
        topup = await self.repo.get_topup(topup_id)
        if topup is None or self.gateway is None:
            return "missing", ""
        if topup.status == "paid":
            return "paid", ""
        if topup.expired(utcnow()):
            return "expired", ""
        name, error = pages.clean_name(name_raw)
        phone, phone_error = pages.clean_mobile(country, phone_raw)
        email, email_error = pages.clean_email(email_raw)
        error = error or phone_error or email_error
        if not error and not agreed:
            error = "للمتابعة وافق على الشروط والأحكام وسياسة الاسترداد."
        if error:
            return "error", error
        order_id, reason = await self.repo.start_attempt(topup.id, name, phone, pages.POLICY_VERSION,
                                                         email=email)
        if order_id is None:
            if reason == "too_many":
                return "error", "محاولات كثيرة على هذه الفاتورة. ارجع للبوت وسوّ فاتورة جديدة."
            return reason, ""
        await self.repo.set_payer_by_hash(topup.user_hash, name, phone, email)
        base = self.settings.webhook_base_url
        try:
            url = await self.gateway.initiate(
                order_id, topup.amount, name, email, phone,
                success_url=f"{base}/p/{topup.id}/done?r=ok",
                failure_url=f"{base}/p/{topup.id}/done?r=fail",
                back_url=f"{base}/p/{topup.id}/done?r=fail",
                item=pages.item_name(topup.amount), store=self.store_name,
                lines=await self.lines_for(topup.id))
        except EdfaPayError as exc:
            log.error("EdfaPay initiate failed for %s: %s", order_id, exc)
            return "error", "تعذّر فتح صفحة الدفع الآن. انتظر لحظات وحاول مرة ثانية."
        return "redirect", url

    # -- notices from EdfaPay ---------------------------------------------------------
    async def handle_notice(self, raw: bytes, signature: str | None) -> tuple[int, dict]:
        """One POST from EdfaPay. Returns (HTTP status, JSON body)."""
        if self.gateway is None:
            return 404, {"ok": False}
        if not raw.strip():
            # The dashboard's "test" button posts an empty body: nothing to apply.
            log.info("EdfaPay ping (empty body)")
            return 200, {"ok": True, "result": "ping"}
        if not self.gateway.verify(raw, signature):
            sig = (signature or "").strip()
            shape = ("none" if not sig else "hex" if re.fullmatch(r"(sha256=)?[0-9a-fA-F]+", sig)
                     else "other")
            # Never the signature or the body themselves, only their shape.
            log.warning("EdfaPay notice rejected: bad or missing signature "
                        "(signature %s, %d chars; body %d bytes)", shape, len(sig), len(raw))
            return 401, {"ok": False}
        event = parse_notice(raw)
        if event is None:
            return 400, {"ok": False}
        outcome = await self._apply(event)
        return 200, {"ok": True, "result": outcome.result}

    async def _apply(self, event: dict):
        """A payment event (a notice, or EdfaPay's answer when asked): applied once,
        then the messages, then a website cart is placed."""
        outcome = await self.repo.apply_payment(event)
        log.info("EdfaPay %s %s for %s: %s", event["type"], event["status"],
                 event["order_id"], outcome.result)
        try:
            await self._announce(event, outcome)
        except Exception:  # the payment stands even if a message fails
            log.exception("Could not send payment messages")
        if outcome.result == "paid" and outcome.topup is not None and self.after_paid is not None:
            try:
                await self.after_paid(outcome.topup)
            except Exception:  # the wallet keeps the money; the customer can order again
                log.exception("Could not place the website cart of %s", outcome.topup.id)
        return outcome

    # -- asking EdfaPay (a notice can be late, or lost) ---------------------------------
    async def confirm(self, topup_id: str, force: bool = False) -> bool:
        """True if the invoice is paid (EdfaPay asked if needed, see check)."""
        return await self.check(topup_id, force) == "paid"

    async def check(self, topup_id: str, force: bool = False) -> str:
        """Where an invoice stands: "paid" | "failed" (the last try was declined or
        the invoice ran out) | "pending". Asks EdfaPay whether it was paid and if
        so applies it exactly as a notice would (once, only for the invoiced
        amount); at most once every CONFIRM_EVERY seconds per invoice unless forced."""
        if not TOPUP_ID_RE.match(topup_id or ""):
            return "pending"
        topup = await self.repo.get_topup(topup_id)
        if topup is None:
            return "pending"
        if topup.status == "paid":
            return "paid"
        declined = False
        now = time.monotonic()
        ask = (self.gateway is not None and topup.attempts > 0
               and (force or now - self._asked.get(topup_id, float("-inf")) >= CONFIRM_EVERY))
        if ask:
            self._asked[topup_id] = now
            if len(self._asked) > 2000:  # forget the old ones
                self._asked = {k: v for k, v in self._asked.items() if now - v < 3600}
            for attempt in range(topup.attempts, max(0, topup.attempts - 3), -1):  # the latest tries
                order_id = f"{topup.id}-{attempt}"
                try:
                    info = await asyncio.wait_for(self.gateway.status(order_id), CONFIRM_TIMEOUT)
                except EdfaPayError as exc:
                    if exc.status in (400, 404):  # a try whose payment page never opened: the one before
                        continue
                    log.info("EdfaPay status of %s unavailable: %s", order_id, exc)
                    break
                except asyncio.TimeoutError:
                    log.info("EdfaPay status of %s: no answer in time", order_id)
                    break
                if info and info["status"] in ("PAID", "FAILED"):
                    log.info("EdfaPay status of %s: %s %s %s", order_id, info["status"], info["amount"],
                             info["reason"][:80])
                if info and info["status"] == "FAILED" and attempt == topup.attempts:
                    declined = True  # the latest try; an older one may still have been paid
                    if not topup.last_error:
                        await self.repo.mark_declined(topup.id, attempt, info["reason"])
                if not info or info["status"] != "PAID" or info["amount"] is None:
                    continue
                outcome = await self._apply({"order_id": order_id, "txn": info["txn"], "status": "Approved",
                                             "type": "Status", "amount": info["amount"], "reason": ""})
                if outcome.result in ("paid", "already_paid", "duplicate"):
                    return "paid"
        if declined or topup.last_error or topup.expired(utcnow()):
            return "failed"
        return "pending"

    async def confirm_open(self, now: datetime | None = None, back: timedelta = timedelta(minutes=15)) -> int:
        """Every open invoice whose payment page was opened (and those that ran out
        in the last 15 minutes: the customer may have paid at the last moment).
        A try already known to be declined is not asked about again; a new try
        (a new payment page) clears that, and EdfaPay's notice still counts.
        `back` reaches further after a restart: a notice EdfaPay sent while the
        service was down never arrived, and its invoice ran out long ago."""
        now = now or utcnow()
        ahead = timedelta(minutes=self.settings.topup_minutes + 1)
        paid = 0
        for topup in await self.repo.topups_expiring(now - back, now + ahead):
            if topup.status != "paid" and topup.attempts > 0 and not topup.last_error:
                paid += await self.confirm(topup.id)
        return paid

    def _money(self, amount: Decimal) -> str:
        return fmt(amount, self.settings.currency_symbol)

    async def _send(self, chat_id: int, text: str, markup=None) -> None:
        try:
            await self.app.bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=markup)
        except Exception as exc:
            log.info("Could not message %s about a payment: %s", chat_id, exc)

    async def _owners(self, text: str) -> None:
        for owner_id in self.settings.owner_ids:
            await self._send(owner_id, text)

    async def _announce(self, event: dict, outcome) -> None:
        topup = outcome.topup
        if topup is None or outcome.result in ("duplicate", "already_paid", "recorded"):
            return
        user = await self.repo.get_user_by_hash(topup.user_hash)
        who = (f"{pages.esc(user.first_name or user.telegram_id)} (<code>{user.telegram_id}</code>)"
               if user else "?")
        txn = pages.esc(event["txn"] or "-")
        b = InlineKeyboardButton
        cart = self.is_cart is not None and await self.is_cart(topup.id)
        if cart:  # a card payment for a website order, not a wallet top-up
            if outcome.result == "paid":  # the customer hears from the store (the order's result)
                await self._owners("💳 <b>دفع بالبطاقة لطلب من الموقع</b>\n\n"
                                   f"العميل: {who}\n"
                                   f"المبلغ: {self._money(topup.amount)}\n"
                                   f"رقم العملية: <code>{txn}</code>")
                return
            if outcome.result == "declined":
                if user:
                    await self._send(user.telegram_id,
                                     "❌ ما تمت عملية الدفع، وما انخصم شي من بطاقتك.\n"
                                     "تقدر تحاول مرة ثانية من نفس صفحة الدفع أو من السلة في الموقع.")
                return
        if outcome.result == "paid":
            try:  # the invoice first, then the news below it
                await self.close_message(topup, "paid")
            except Exception:
                log.exception("Could not update the invoice message of %s", topup.id)
            if user:
                await self._send(user.telegram_id,
                                 "✅ <b>تم شحن محفظتك</b>\n\n"
                                 f"المبلغ: {self._money(topup.amount)}\n"
                                 f"رصيدك الحالي: <b>{self._money(outcome.new_balance)}</b>",
                                 InlineKeyboardMarkup([[b("🛒 المنتجات", callback_data="m:shop"),
                                                        b("🏠 القائمة", callback_data="m:home")]]))
            await self._owners("💳 <b>شحن إلكتروني ناجح</b>\n\n"
                               f"العميل: {who}\n"
                               f"المبلغ: {self._money(topup.amount)}\n"
                               f"رصيده الآن: {self._money(outcome.new_balance)}\n"
                               f"رقم العملية: <code>{txn}</code>")
        elif outcome.result == "declined":
            if user:
                await self._send(user.telegram_id,
                                 "❌ ما تمت عملية الدفع، وما انخصم شي من بطاقتك.\n"
                                 "تقدر تحاول مرة ثانية من نفس رابط الفاتورة أو تسوي فاتورة جديدة.",
                                 InlineKeyboardMarkup([[b("➕ شحن الرصيد", callback_data="m:top"),
                                                        b("🏠 القائمة", callback_data="m:home")]]))
        elif outcome.result == "amount_mismatch":
            await self._owners("⚠️ <b>دفعة EdfaPay بمبلغ مختلف عن الفاتورة</b>\n\n"
                               f"العميل: {who}\n"
                               f"الفاتورة: {topup.amount} ر.س · المدفوع: {event['amount']} ر.س\n"
                               f"رقم العملية: <code>{txn}</code>\n\n"
                               "ما انشحنت المحفظة. راجعها في لوحة EdfaPay واشحنه يدوياً إذا لزم.")
        elif outcome.result == "refund":
            await self._owners(f"↩️ <b>EdfaPay: {pages.esc(event['type'] or 'عملية')} على شحن إلكتروني</b>\n\n"
                               f"العميل: {who}\nالمبلغ: {event['amount']} ر.س\n"
                               f"رقم العملية: <code>{txn}</code>\n\n"
                               "رصيد العميل ما تغيّر. إذا تبي تخصمه استخدم «➖ خصم من عميل».")
