"""Shared state, keyboards and text helpers for handlers."""
from __future__ import annotations

import html
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta

from telegram import (InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, LoginUrl,
                      ReplyKeyboardMarkup, ReplyKeyboardRemove, Update)
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from ..catalog import Catalog, RuntimeSettings
from ..config import Settings
from ..g4s import G4SClient
from ..money import fmt
from ..orders import OrderService
from ..payments import PaymentService
from ..ratelimit import RateLimiter
from ..repo import Order, Repo
from ..own import is_balance_id, is_own_id

BTN_PRODUCTS = "🛒 المنتجات"
BTN_BALANCE = "💰 رصيدي"
BTN_ORDERS = "📦 طلباتي"
BTN_LEDGER = "🧾 سجل المحفظة"
BTN_TOPUP = "➕ شحن الرصيد"
BTN_ADMIN = "🛠 لوحة المالك"
BTN_ACCOUNT = "👤 حسابي"
BTN_TRANSFER = "🔄 تحويل لصديق"
BTN_SUPPORT = "🆘 الدعم الفني"
BTN_STORE = "🛍️ المتجر على الموقع"

log = logging.getLogger(__name__)
# What customers see for the first field of every product (the player ID),
# whatever name the provider gives it.
PLAYER_ID_LABEL = "ايدي الشحن"

STATUS_LABELS = {
    "processing": "⏳ قيد التنفيذ",
    "wait": "⏳ قيد التنفيذ",
    "manual": "⏳ قيد التنفيذ",
    "unknown": "⏳ قيد التحقق",
    "accept": "✅ مكتمل",
    "reject": "❌ مرفوض (تم الاسترجاع)",
}
LEDGER_LABELS = {
    "order": "🛒 طلب",
    "refund": "↩️ استرجاع",
    "owner_credit": "➕ شحن",
    "owner_debit": "➖ خصم",
    "transfer_out": "🔄 تحويل لـ",
    "transfer_in": "🔄 تحويل من",
    "transfer_refund": "↩️ استرجاع تحويل لـ",
    "topup": "💳 شحن إلكتروني",
    "code_redeem": "🎟️ شحن بكود",
    "card_pay": "💳 دفع بالبطاقة",
}
TRANSFER_KINDS = {"transfer_out", "transfer_in", "transfer_refund"}
# Riyadh time for display.
DISPLAY_TZ = timezone(timedelta(hours=3))


@dataclass
class Services:
    settings: Settings
    repo: Repo
    api: G4SClient
    catalog: Catalog
    runtime: RuntimeSettings
    orders: OrderService
    action_limiter: RateLimiter
    order_limiter: RateLimiter
    payments: PaymentService | None = None
    # telegram_id -> (expires_at, banned)
    user_cache: dict[int, tuple[float, bool]] = field(default_factory=dict)

    def is_owner(self, telegram_id: int | None) -> bool:
        return telegram_id is not None and telegram_id in self.settings.owner_ids

    def money(self, amount) -> str:
        return fmt(amount, self.settings.currency_symbol)

    def forget_user(self, telegram_id: int) -> None:
        self.user_cache.pop(telegram_id, None)

    def cached_user(self, telegram_id: int) -> bool | None:
        """Return cached banned flag, or None if not cached."""
        entry = self.user_cache.get(telegram_id)
        if entry and entry[0] > time.monotonic():
            return entry[1]
        return None

    def cache_user(self, telegram_id: int, banned: bool, ttl: float = 600) -> None:
        self.user_cache[telegram_id] = (time.monotonic() + ttl, banned)


def svc(context: ContextTypes.DEFAULT_TYPE) -> Services:
    return context.application.bot_data["svc"]


def bottom_keyboard(is_owner: bool) -> ReplyKeyboardMarkup | ReplyKeyboardRemove:
    """The keyboard under the text box: only the owner's panel button. For
    customers it removes the old full keyboard (the menu now lives in messages)."""
    if is_owner:
        return ReplyKeyboardMarkup([[KeyboardButton(BTN_ADMIN)]], resize_keyboard=True,
                                   is_persistent=True)
    return ReplyKeyboardRemove()


# Inline main menu (callback data "m:<item>").
HOME_ROW = [InlineKeyboardButton("🏠 القائمة", callback_data="m:home")]
# Under screens opened from "👤 حسابي": back to the account, or home.
ACCOUNT_ROW = [InlineKeyboardButton("🔙 حسابي", callback_data="m:acc"), *HOME_ROW]
TOPUP_BUTTON = InlineKeyboardButton(BTN_TOPUP, callback_data="m:top")
def menu_text(user, back: bool = False) -> str:
    """Main menu text. back=True when returning to it with "🏠 القائمة"."""
    greet = "أهلاً بعودتك" if back else "أهلاً"
    return (f"{greet} {esc(user.first_name or '')} 👋\n"
            f"🆔: <code>{user.id}</code>\n\n"
            "اختر من القائمة:")


def support_url(contact: str) -> str | None:
    """SUPPORT_CONTACT ("@name", "name" or a t.me link) as a link that opens
    that Telegram account; None if it is not a Telegram username."""
    c = (contact or "").strip()
    for prefix in ("https://", "http://"):
        if c.startswith(prefix):
            c = c[len(prefix):]
    for prefix in ("t.me/", "telegram.me/"):
        if c.startswith(prefix):
            c = c[len(prefix):]
    name = c.lstrip("@").strip("/")
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,31}", name):
        return f"https://t.me/{name}"
    return None


# ---------------------------------------------------------------------------
# Buttons that open the website already signed in (Telegram "login_url").
# Telegram refuses them if the bot's domain isn't set with /setdomain; then
# they become plain links for the rest of the run, so no menu ever breaks.
# ---------------------------------------------------------------------------
_login_url = {"ok": True}


def site_link(context: ContextTypes.DEFAULT_TYPE, where: str) -> str:
    """https://…/auth/tg/<shop|wallet|admin> when the website serves it, else ""."""
    base = (context.application.bot_data["svc"].settings.webhook_base_url or "").rstrip("/")
    service = "admin" if where == "admin" else "shop"
    if service not in context.application.bot_data or not base.startswith("https://"):
        return ""
    return f"{base}/auth/tg/{where}"


def site_button(text: str, url: str) -> InlineKeyboardButton:
    if _login_url["ok"]:
        return InlineKeyboardButton(text, login_url=LoginUrl(url, request_write_access=False))
    return InlineKeyboardButton(text, url=url)


def without_login_url(markup) -> InlineKeyboardMarkup | None:
    """The same keyboard with plain links instead of sign-in buttons; None if it had none."""
    if not isinstance(markup, InlineKeyboardMarkup):
        return None
    found = False
    rows = []
    for row in markup.inline_keyboard:
        new_row = []
        for button in row:
            if button.login_url is not None:
                found = True
                button = InlineKeyboardButton(button.text, url=button.login_url.url)
            new_row.append(button)
        rows.append(new_row)
    return InlineKeyboardMarkup(rows) if found else None


async def send_with_fallback(send, markup):
    """send(markup); if Telegram refuses a sign-in button, again with plain links."""
    try:
        return await send(markup)
    except BadRequest as exc:
        plain = without_login_url(markup)
        if plain is None:
            raise
        _login_url["ok"] = False
        log.warning("Telegram refused the sign-in button (%s); using plain links. "
                    "Set the domain with /setdomain in @BotFather.", exc)
        return await send(plain)


def menu_markup(support: str = "", store: str = "") -> InlineKeyboardMarkup:
    b = InlineKeyboardButton
    rows = [
        [b(BTN_PRODUCTS, callback_data="m:shop")],
        [b(BTN_BALANCE, callback_data="m:bal"), TOPUP_BUTTON],
        [b(BTN_ACCOUNT, callback_data="m:acc")],
    ]
    if store:
        rows.append([site_button(BTN_STORE, store)])
    if url := support_url(support):
        rows.append([b(BTN_SUPPORT, url=url)])
    return InlineKeyboardMarkup(rows)


def home_markup(*rows) -> InlineKeyboardMarkup:
    """Given rows plus the "🏠 القائمة" row at the bottom."""
    return InlineKeyboardMarkup([*rows, HOME_ROW])


def esc(text) -> str:
    return html.escape(str(text), quote=False)


def when(dt: datetime | None) -> str:
    if not dt:
        return "-"
    return dt.astimezone(DISPLAY_TZ).strftime("%Y-%m-%d %H:%M")


def order_text(order: Order, s: Services, detailed: bool = False) -> str:
    lines = [
        f"<b>{esc(order.product_name)}</b> × {order.qty}",
        f"الحالة: {STATUS_LABELS.get(order.status, order.status)}",
        f"المبلغ: {s.money(order.amount)}",
        f"رقم الطلب: <code>{esc(order.uuid)}</code>",
        f"التاريخ: {when(order.created_at)}",
    ]
    if order.receipt_no:  # 12 digits anyone can check on the website for a few hours
        lines.insert(3, f"🧾 رقم الإيصال: <code>{order.receipt_no}</code>")
    if detailed:
        for i, (key, value) in enumerate(order.params.items()):
            lines.append(f"{esc(param_label(order, i, key))}: <code>{esc(value)}</code>")
        if order.player_name:
            lines.append(f"اسم اللاعب: {esc(order.player_name)}")
        if order.status == "accept" and order.replay and is_balance_id(order.product_id):
            lines.append(f"🎟️ الكود: <code>{esc(_flatten(order.replay))}</code>\n"
                         "اشحن فيه من «➕ شحن الرصيد» ← «🎟️ شحن بكود»، أو أهديه لأحد. يستخدم مرة وحدة وما ينتهي.")
        elif order.status == "accept" and order.replay:
            lines.append(f"الرد: <code>{esc(_flatten(order.replay))}</code>")
    return "\n".join(lines)


def field_label(provider_label: str, index: int, own: bool = False) -> str:
    """Name shown to the customer for a product field: the first field is always
    the player ID; extra fields keep the provider's name. The owner's own
    products keep the names the owner gave."""
    if index == 0 and not own:
        return PLAYER_ID_LABEL
    return provider_label.strip().rstrip(":：").strip()


def param_label(order: Order, index: int, key: str) -> str:
    """The field name the customer saw, not the API key."""
    if is_own_id(order.product_id) and index < len(order.labels) and order.labels[index].strip():
        return order.labels[index].strip()
    if index == 0:
        return PLAYER_ID_LABEL
    if index < len(order.labels) and order.labels[index].strip():
        return field_label(order.labels[index], index)
    return key


def _flatten(replay) -> str:
    """replay_api may be a list of strings, or a list of {"replay": [...]}."""
    out: list[str] = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif x not in (None, ""):
            out.append(str(x))

    walk(replay)
    return "\n".join(out)[:1500]


async def reply(update: Update, text: str, **kwargs) -> None:
    kwargs.setdefault("parse_mode", "HTML")
    if update.callback_query and update.callback_query.message:
        target = update.callback_query.message
    elif update.effective_message:
        target = update.effective_message
    else:
        return
    markup = kwargs.pop("reply_markup", None)
    await send_with_fallback(lambda m: target.reply_text(text, reply_markup=m, **kwargs), markup)
