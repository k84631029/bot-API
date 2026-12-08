"""/بحث from the owner's own account: who is this ID or username.

    /بحث 1652300694      /بحث @name      /بحث t.me/name
    /بحث                  (alone, inside a private chat: the person on the other side)

The answer is what Telegram shows this account about them (name, usernames, bio,
last seen, premium, common groups, ...), what the store knows (customer since,
balance, orders), and links that open the chat on Android and iPhone.

It always lands in the owner's Saved Messages. Typed in someone else's chat, the
command is deleted for both sides first, so they never keep seeing it. Nothing of
the search is written to the logs (only that one happened). Telegram is reached
through a Finder (see userbot.py), so this file has no Telethon in it.
"""
from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass, field
from typing import Protocol

from . import activity
from .handlers.common import STATUS_LABELS, when

log = logging.getLogger(__name__)

COMMAND_RE = re.compile(r"^/بحث(?:@\w+)?(?:\s+(.*))?$", re.S)
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_USERNAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")
_LINK = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z0-9_]+)/?$", re.I)
USAGE = ("🔎 اكتب الآيدي أو المعرّف بعد /بحث:\n"
         "/بحث 1652300694\n/بحث @username\n"
         "أو اكتب /بحث لحاله داخل محادثة الشخص.")


@dataclass
class Query:
    kind: str            # "id", "username" or "here"
    value: str = ""


def parse(text: str) -> Query | None:
    """What /بحث asks for; None if the text isn't /بحث or what follows makes no sense."""
    match = COMMAND_RE.match((text or "").strip())
    if not match:
        return None
    arg = (match.group(1) or "").strip().translate(_AR_DIGITS)
    if not arg:
        return Query("here")
    if re.fullmatch(r"-?\d{4,20}", arg):
        return Query("id", arg)
    link = _LINK.match(arg)
    name = link.group(1) if link else arg.lstrip("@")
    if _USERNAME.match(name):
        return Query("username", name)
    return None


@dataclass
class Profile:
    """What Telegram shows about a user, a bot, a channel or a group."""
    id: int
    kind: str                     # "user", "bot", "channel", "group"
    name: str
    usernames: list[str] = field(default_factory=list)
    bio: str = ""
    phone: str = ""
    seen: str = ""                # last seen, in words ("" when Telegram gives nothing)
    premium: bool = False
    verified: bool = False
    scam: bool = False
    fake: bool = False
    deleted: bool = False
    restricted: bool = False
    contact: bool = False
    photo: bool = False
    dc: int = 0
    common: int | None = None     # groups in common (users)
    members: int | None = None    # channels and groups


class Finder(Protocol):
    async def find(self, query: Query, here=None) -> Profile | str: ...


class Chat(Protocol):
    async def send_html(self, chat_id: int, text: str) -> None: ...
    async def edit_html(self, chat_id: int, message_id: int, text: str) -> None: ...
    async def delete(self, chat_id: int, message_id: int) -> None: ...


def _e(text) -> str:
    return html.escape(str(text), quote=False)


def links(uid: int, usernames: list[str], kind: str) -> list[str]:
    out = []
    if kind in ("user", "bot") and uid > 0:
        out += [f"🤖 أندرويد: <code>tg://openmessage?user_id={uid}</code>",
                f"🍎 آيفون: <code>tg://user?id={uid}</code>"]
    if usernames:
        out += [f"🌐 رابط: https://t.me/{usernames[0]}"]
    return out


def render(query: Query, found: Profile | str, customer: list[str]) -> str:
    """The answer, in Telegram HTML."""
    lines = ["🔎 <b>نتيجة البحث</b>"]
    if isinstance(found, str):  # Telegram had nothing to say: what we have, and why
        lines += ["", f"⚠️ {_e(found)}"]
        uid = int(query.value) if query.kind == "id" else 0
        if uid:
            lines += [f"🆔 الآيدي: <code>{uid}</code>"]
        if customer:
            lines += ["", "🛒 <b>في متجرك</b>"] + customer
        if uid > 0:
            lines += ["", "📲 <b>روابط فتح المحادثة</b>"] + links(uid, [], "user")
        return "\n".join(lines)
    p = found
    kinds = {"user": "حساب", "bot": "بوت", "channel": "قناة", "group": "قروب"}
    lines += ["", f"👤 الاسم: <b>{_e(p.name or '—')}</b>",
              f"🆔 الآيدي: <code>{p.id}</code>",
              f"📂 النوع: {kinds.get(p.kind, p.kind)}"]
    if p.usernames:
        lines.append("🔗 المعرّف: " + "، ".join(f"@{_e(u)}" for u in p.usernames))
    else:
        lines.append("🔗 المعرّف: ما عنده")
    if p.bio:
        lines.append(f"📝 النبذة: {_e(p.bio)}")
    if p.phone:
        lines.append(f"📱 الرقم: <code>+{_e(p.phone)}</code>")
    if p.kind in ("user", "bot"):
        lines.append(f"🕒 آخر ظهور: {_e(p.seen or 'مخفي')}")
        lines.append(f"⭐ بريميوم: {'نعم' if p.premium else 'لا'}")
        lines.append(f"🖼️ صورة شخصية: {'موجودة' if p.photo else 'ما فيه'}")
        if p.common is not None:
            lines.append(f"👥 قروبات مشتركة معك: {p.common}")
        if p.contact:
            lines.append("📇 في جهات اتصالك")
    if p.members is not None:
        lines.append(f"👥 الأعضاء: {p.members}")
    if p.dc:
        lines.append(f"🌍 سيرفر تيليجرام: DC{p.dc}")
    flags = [w for on, w in ((p.verified, "✔️ موثّق"), (p.scam, "🚫 مبلّغ عنه كاحتيال (Scam)"),
                             (p.fake, "🚫 مبلّغ عنه كمزيّف (Fake)"), (p.deleted, "🗑️ الحساب محذوف"),
                             (p.restricted, "⛔ مقيّد من تيليجرام")) if on]
    if flags:
        lines.append("⚠️ علامات: " + "، ".join(flags))
    if p.kind in ("user", "bot"):
        lines += ["", "🛒 <b>في متجرك</b>"] + (customer or ["مو عميل في المتجر."])
    link_lines = links(p.id, p.usernames, p.kind)
    if link_lines:
        lines += ["", "📲 <b>روابط فتح المحادثة</b>"] + link_lines
    return "\n".join(lines)


class Lookup:
    def __init__(self, svc, finder: Finder, chat: Chat, owner_id: int):
        self.svc = svc
        self.finder = finder
        self.chat = chat
        self.owner_id = owner_id  # Saved Messages are the chat with oneself

    async def customer(self, uid: int) -> list[str]:
        """What the store knows about this Telegram account (empty: not a customer)."""
        if uid <= 0:
            return []
        repo = self.svc.repo
        user = await repo.get_user(uid)
        if user is None:
            return []
        out = [f"عميل من {when(user.created_at)}",
               f"💰 الرصيد: {self.svc.money(user.balance)}"]
        if user.first_name or user.username:
            saved = " ".join(filter(None, (_e(user.first_name), f"@{_e(user.username)}" if user.username else "")))
            out.append(f"🪪 باسمه عندنا: {saved}")
        if user.banned:
            out.append("🚫 محظور من المتجر")
        orders = await repo.latest_orders_by_hash(user.hash, limit=51)
        if orders:
            count = "50+" if len(orders) > 50 else str(len(orders))
            last = orders[0]
            out.append(f"🧾 الطلبات: {count}")
            out.append(f"آخر طلب: {_e(last.product_name)} × {last.qty}، "
                       f"{STATUS_LABELS.get(last.status, last.status)}، {when(last.created_at)}")
        else:
            out.append("🧾 ما طلب شي للحين")
        return out

    async def handle(self, chat_id: int, message_id: int, text: str, here=None) -> None:
        saved = chat_id == self.owner_id
        query = parse(text)
        if not saved:  # never leave the command (or anything after it) in someone else's chat
            try:
                await self.chat.delete(chat_id, message_id)
            except Exception:
                log.warning("Could not delete a /بحث message")
        if query is None or (query.kind == "here" and here is None):
            return await self._answer(saved, message_id, USAGE)
        activity.owner(self.owner_id, "lookup", query.kind)  # what was searched stays out of the logs
        try:
            found = await self.finder.find(query, here)
        except Exception as exc:
            log.warning("Lookup failed (%s)", type(exc).__name__)
            found = "ما قدرت أوصل لتيليجرام الحين. جرّب بعد شوي."
        if isinstance(found, str) and query.kind == "id":
            # the account never saw this ID, but a customer may have left his username with the store
            user = await self.svc.repo.get_user(int(query.value)) if int(query.value) > 0 else None
            if user is not None and user.username:
                again = await self.finder.find(Query("username", user.username))
                if not isinstance(again, str) and again.id == user.telegram_id:
                    found = again
        uid = found.id if not isinstance(found, str) else (int(query.value) if query.kind == "id" else 0)
        customer = await self.customer(uid) if uid else []
        await self._answer(saved, message_id, render(query, found, customer))

    async def _answer(self, saved: bool, message_id: int, text: str) -> None:
        if saved:
            await self.chat.edit_html(self.owner_id, message_id, text)
        else:
            await self.chat.send_html(self.owner_id, text)
