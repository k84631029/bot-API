"""Owner web panel: the services behind /admin.

Only an owner can sign in, with a code the bot sends to their Telegram. A
session lasts 12 hours and carries a CSRF token for every form. Money and ban
actions (credit, debit, ban, unban, refund, transfer decisions, the account
customers transfer to) never run from the website directly: the page asks, the bot sends the owner ✅ / ❌ buttons,
and the action runs only after the tap, once, before it expires.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import html
import io
import logging
import re
import secrets
import time
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from .guard import CODES_PER_DAY, Decoy
from .money import fmt
from .repo import InsufficientFunds, Repo, UserNotFound, utcnow
from .banners import Banners
from .images import BANNER_SIZE, LOGO_SIZE, compress
from .store import Tx

log = logging.getLogger(__name__)

CODES, SESSIONS, ACTIONS, IMAGES = "admin_codes", "admin_sessions", "admin_actions", "web_images"
CODE_TTL = timedelta(minutes=5)
CODE_ATTEMPTS = 5
CODE_RESEND_SECONDS = 60
CODES_PER_HOUR = 6
LIVE_SECONDS = 3600  # how long after a page of the panel a picture may still be sent
BANNER_BYTES = 650_000  # a banner's WebP; base64 of it stays well inside one Firestore document
SESSION_TTL = timedelta(hours=12)
ACTION_TTL = timedelta(minutes=10)
ACTION_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_IMAGE_TYPES = ((b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg"))

# What each confirmed action is called in the bot message and the owner log.
KINDS = {"credit": "شحن رصيد", "debit": "خصم من الرصيد", "ban": "حظر عميل", "unban": "فك حظر عميل",
         "refund": "استرجاع مبلغ طلب", "transfer_approve": "الموافقة على تحويل",
         "transfer_reject": "رفض تحويل", "way": "تغيير حساب التحويل"}
LOGGED = ("tg_id", "uuid", "id", "way", "amount")  # of an action's details, all the server log gets


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=False)


def parse_tg_id(raw) -> int | None:
    text = "".join(str(raw or "").split()).translate(_AR_DIGITS)
    return int(text) if re.fullmatch(r"\d{5,15}", text) else None


def _size_of(data: bytes) -> tuple[int, int]:
    from PIL import Image as PILImage

    with PILImage.open(io.BytesIO(data), formats=("WEBP",)) as image:
        return image.size


def image_type(data: bytes) -> str | None:
    """PNG, JPEG or WebP by their first bytes; anything else is refused."""
    for magic, kind in _IMAGE_TYPES:
        if data.startswith(magic):
            return kind
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


@dataclass
class Session:
    owner_id: int
    csrf: str


class AdminService:
    def __init__(self, settings, repo: Repo, catalog, runtime, orders, api, app, payments=None):
        self.settings = settings
        self.repo = repo
        self.catalog = catalog
        self.runtime = runtime
        self.banners = Banners(repo, runtime)  # «لافتات الرئيسية»
        self.orders = orders
        self.api = api
        self.app = app
        self.payments = payments
        self.forget_user = lambda tg_id: None  # set by main: drop the bot's ban cache
        self._images: dict[str, tuple[str, bytes, str]] = {}
        self._live: dict[str, float] = {}  # sign-ins seen lately, for is_live
        self.decoy = Decoy(CODE_RESEND_SECONDS, CODES_PER_HOUR, CODE_TTL.total_seconds(), CODE_ATTEMPTS, CODES_PER_DAY)

    def money(self, amount) -> str:
        return fmt(amount, self.settings.currency_symbol)

    def is_owner(self, telegram_id: int) -> bool:
        return telegram_id in self.settings.owner_ids

    async def _send(self, chat_id: int, text: str, markup=None) -> bool:
        try:
            await self.app.bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=markup,
                                            disable_web_page_preview=True)
            return True
        except Exception as exc:  # blocked the bot, never started it, ...
            log.info("Could not message %s from the web panel: %s", chat_id, exc)
            return False

    async def log(self, owner_id: int, action: str, details: str, shown: str | None = None) -> None:
        """shown: what the server log gets when the details hold something private."""
        await self.repo.log_owner(owner_id, f"web_{action}", details, shown)

    # -- sign in ----------------------------------------------------------------------------
    def _tag(self, kind: str, value: str) -> str:
        return self.repo.crypto.tag(kind, value)

    async def send_code(self, telegram_id: int) -> tuple[str, int]:
        """(state, seconds): sent | wait | limit | unreachable. A non-owner ID gets the same
        answers and nothing is sent, so the page never tells who the owners are."""
        if not self.is_owner(telegram_id):
            return self.decoy.ask(telegram_id)
        key = self._tag("admincode-id", str(telegram_id))
        code = f"{secrets.randbelow(1_000_000):06d}"
        now = utcnow()

        async def fn(tx: Tx):
            doc = await tx.get(CODES, key) or {}
            sent_at = doc.get("sent_at")
            if sent_at and (now - sent_at).total_seconds() < CODE_RESEND_SECONDS:
                return "wait", int(CODE_RESEND_SECONDS - (now - sent_at).total_seconds()) + 1
            hour_start, count = doc.get("hour_start"), int(doc.get("hour_count", 0))
            if not hour_start or (now - hour_start) > timedelta(hours=1):
                hour_start, count = now, 0
            day_start, today = doc.get("day_start"), int(doc.get("day_count", 0))
            if not day_start or (now - day_start) > timedelta(days=1):
                day_start, today = now, 0
            if today >= CODES_PER_DAY:
                return "day", 0
            if count >= CODES_PER_HOUR:
                return "limit", 0
            tx.set(CODES, key, {"code_tag": self._tag("admincode", f"{key}:{code}"),
                                "expires_at": now + CODE_TTL, "expire_at": now + timedelta(days=1),
                                "attempts": 0, "sent_at": now, "hour_start": hour_start,
                                "hour_count": count + 1, "day_start": day_start, "day_count": today + 1})
            return "sent", 0

        state, seconds = await self.repo.store.run_transaction(fn)
        if state != "sent":
            return state, seconds
        ok = await self._send(telegram_id,
                              "🔐 <b>كود الدخول للوحة المالك على الموقع</b>\n\n"
                              f"<code>{code}</code>\n\n"
                              "صالح 5 دقائق. لا تعطيه لأي أحد.\n"
                              "إذا ما طلبت الدخول، أحد يحاول يدخل لوحتك: تجاهل الرسالة.")
        if not ok:
            await self.repo.store.delete(CODES, key)
            return "unreachable", 0
        return "sent", 0

    async def verify_code(self, telegram_id: int, code: str) -> tuple[str | None, str]:
        """(session token, "") or (None, Arabic error)."""
        errors = {"expired": "الكود انتهى. اطلب كود جديد.",
                  "locked": "محاولات كثيرة. اطلب كود جديد.", "too_many": "محاولات كثيرة. اطلب كود جديد.",
                  "wrong": "الكود غير صحيح."}
        if not self.is_owner(telegram_id):
            return None, errors[self.decoy.guess(telegram_id)]
        key = self._tag("admincode-id", str(telegram_id))
        token = secrets.token_urlsafe(32)
        now = utcnow()

        async def fn(tx: Tx):
            doc = await tx.get(CODES, key)
            if doc is None or doc.get("used") or doc.get("expires_at") is None or doc["expires_at"] < now:
                return "expired"
            attempts = int(doc.get("attempts", 0))
            if attempts >= CODE_ATTEMPTS:
                return "locked"
            if not hmac.compare_digest(self._tag("admincode", f"{key}:{code}"), doc.get("code_tag", "")):
                tx.merge(CODES, key, {"attempts": attempts + 1})
                return "wrong"
            tx.merge(CODES, key, {"used": True, "attempts": attempts + 1})
            tx.set(SESSIONS, self._tag("adminsession", token), self._session_doc(telegram_id, now))
            return "ok"

        state = await self.repo.store.run_transaction(fn)
        if state != "ok":
            return None, errors[state]
        await self._signed_in(telegram_id, "login")
        return token, ""

    def _session_doc(self, owner_id: int, now) -> dict:
        return {"owner_id": owner_id, "csrf": secrets.token_urlsafe(24), "created_at": now,
                "expires_at": now + SESSION_TTL, "expire_at": now + SESSION_TTL}

    async def _signed_in(self, owner_id: int, how: str) -> None:
        await self.log(owner_id, how, "")
        await self._send(owner_id, "✅ دخلت لوحة المالك على الموقع.\nإذا ما كنت أنت، اضغط الزر تحت.",
                         InlineKeyboardMarkup([[InlineKeyboardButton("🚪 إنهاء كل جلسات الموقع",
                                                                     callback_data="a:wl")]]))

    async def session_for(self, telegram_id: int) -> tuple[str | None, str]:
        """Log In With Telegram: owners only."""
        if not self.is_owner(telegram_id):
            return None, "هذا الحساب ما له صلاحية لوحة المالك."
        token = secrets.token_urlsafe(32)
        await self.repo.store.set(SESSIONS, self._tag("adminsession", token),
                                  self._session_doc(telegram_id, utcnow()))
        await self._signed_in(telegram_id, "login_telegram")
        return token, ""

    async def session(self, token: str | None) -> Session | None:
        if not token or len(token) > 100:
            return None
        doc = await self.repo.store.get(SESSIONS, self._tag("adminsession", token))
        if not doc or doc.get("expires_at") is None or doc["expires_at"] < utcnow():
            return None
        owner_id = int(doc.get("owner_id", 0))
        if not self.is_owner(owner_id):
            return None
        self._live = {k: t for k, t in self._live.items() if t > time.monotonic()}
        self._live[hashlib.sha256(token.encode()).hexdigest()] = time.monotonic() + LIVE_SECONDS
        return Session(owner_id, doc.get("csrf", ""))

    def is_live(self, token: str) -> bool:
        """Whether this sign-in opened a page of the panel in the last hour (known without asking the
        database): only then may a request bring a picture's worth of data (guard.GuardedApp)."""
        until = self._live.get(hashlib.sha256((token or "").encode()).hexdigest())
        return until is not None and until > time.monotonic()

    async def logout(self, token: str | None) -> None:
        if token and len(token) <= 100:
            self._live.pop(hashlib.sha256(token.encode()).hexdigest(), None)
            await self.repo.store.delete(SESSIONS, self._tag("adminsession", token))

    async def logout_all(self) -> int:
        """Every web panel session ends (from the bot, if a sign-in wasn't you)."""
        self._live.clear()
        rows = await self.repo.store.query(SESSIONS, limit=1000)
        for key, _ in rows:
            await self.repo.store.delete(SESSIONS, key)
        return len(rows)

    # -- actions confirmed in the bot -------------------------------------------------------
    async def request(self, owner_id: int, kind: str, params: dict, summary: str, private: str = "") -> str:
        """Save the action and send the owner ✅ / ❌ buttons in the bot. private: more lines for that
        message only (an account's number), not kept with the action."""
        action_id = secrets.token_hex(16)
        now = utcnow()
        await self.repo.store.set(ACTIONS, action_id, {
            "owner_id": owner_id, "kind": kind, "params": params, "summary": summary,
            "status": "pending", "created_at": now, "expires_at": now + ACTION_TTL,
            "expire_at": now + timedelta(days=2)})
        rows = [[InlineKeyboardButton("✅ تنفيذ", callback_data=f"a:wk:{action_id}"),
                 InlineKeyboardButton("❌ إلغاء", callback_data=f"a:wx:{action_id}")]]
        text = _esc(f"{summary}\n{private}".strip())
        if kind == "way":  # a stranger in the panel would change this first
            rows.append([InlineKeyboardButton("🚪 مو أنا، أنهِ كل جلسات الموقع", callback_data="a:wl")])
        sent = await self._send(owner_id, f"🌐 <b>طلب من لوحة الموقع: {KINDS[kind]}</b>\n\n{text}\n\n"
                                          "ينفذ بس لما تضغط «✅ تنفيذ» خلال 10 دقائق.", InlineKeyboardMarkup(rows))
        if not sent:
            await self.repo.store.merge(ACTIONS, action_id, {"status": "failed",
                                                             "result": "ما قدرنا نرسل التأكيد للبوت."})
        return action_id

    async def action(self, action_id: str, owner_id: int) -> dict | None:
        if not ACTION_ID_RE.match(action_id or ""):
            return None
        doc = await self.repo.store.get(ACTIONS, action_id)
        if not doc or int(doc.get("owner_id", 0)) != owner_id:
            return None
        if doc.get("status") == "pending" and doc["expires_at"] < utcnow():
            doc["status"], doc["result"] = "expired", "انتهت مهلة التأكيد."
        return doc

    async def decide(self, action_id: str, owner_id: int, approve: bool) -> str:
        """From the bot buttons. Claims the action once, then runs it."""
        if not ACTION_ID_RE.match(action_id or ""):
            return "طلب غير صالح."
        now = utcnow()

        async def claim(tx: Tx):
            doc = await tx.get(ACTIONS, action_id)
            if not doc or int(doc.get("owner_id", 0)) != owner_id:
                return None, "الطلب غير موجود."
            if doc.get("status") != "pending":
                return None, "هذا الطلب تقرر مسبقاً."
            if doc["expires_at"] < now:
                tx.merge(ACTIONS, action_id, {"status": "expired", "result": "انتهت مهلة التأكيد."})
                return None, "انتهت مهلة التأكيد. اطلبه من الموقع مرة ثانية."
            if not approve:
                tx.merge(ACTIONS, action_id, {"status": "cancelled", "result": "ألغيته من البوت."})
                return None, "❌ تم الإلغاء."
            tx.merge(ACTIONS, action_id, {"status": "running"})
            return doc, ""

        doc, message = await self.repo.store.run_transaction(claim)
        if doc is None:
            return message
        try:
            ok, result = await self._run(doc["kind"], doc.get("params") or {}, owner_id)
        except Exception:
            log.exception("Web action %s failed", action_id)
            ok, result = False, "صار خطأ وما تنفذ شي."
        await self.repo.store.merge(ACTIONS, action_id, {"status": "done" if ok else "failed",
                                                         "result": result, "decided_at": utcnow()})
        if ok:
            params = doc.get("params") or {}
            await self.log(owner_id, doc["kind"], doc.get("summary", "")[:300],
                           shown=" ".join(str(params[k]) for k in LOGGED if k in params))
        return ("✅ " if ok else "⚠️ ") + result

    async def _run(self, kind: str, p: dict, owner_id: int) -> tuple[bool, str]:
        if kind in ("credit", "debit"):
            return await self._adjust(int(p["tg_id"]), Decimal(p["amount"]), 1 if kind == "credit" else -1,
                                      p.get("note", ""), owner_id)
        if kind in ("ban", "unban"):
            return await self._ban(int(p["tg_id"]), kind == "ban")
        if kind == "refund":
            return await self._refund(p["uuid"])
        if kind in ("transfer_approve", "transfer_reject"):
            return await self._decide_transfer(p["id"], kind == "transfer_approve", owner_id)
        if kind == "way":
            shop = self.app.bot_data.get("shop")
            if shop is None or not await shop.manual.apply_way(p):
                return False, "ما تغيّر شي. جرّب من اللوحة مرة ثانية."
            return True, "تم، والعملاء يشوفونه الحين." if p.get("on") else "تم الحفظ، وما يظهر للعملاء."
        return False, "نوع غير معروف."

    async def _adjust(self, tg_id: int, amount: Decimal, sign: int, note: str,
                      owner_id: int) -> tuple[bool, str]:
        kind = "owner_credit" if sign > 0 else "owner_debit"
        try:
            balance = await self.repo.adjust_balance(tg_id, amount * sign, kind, note=note,
                                                     actor=self.repo.user_hash(owner_id))
        except UserNotFound:
            return False, "العميل غير مسجّل."
        except InsufficientFunds as exc:
            return False, f"رصيد العميل ما يكفي للخصم ({self.money(exc.balance)})."
        verb = "إضافة" if sign > 0 else "خصم"
        await self._send(tg_id, f"💰 تم {verb} {self.money(amount)} {'إلى' if sign > 0 else 'من'} رصيدك.\n"
                                f"رصيدك الحالي: {self.money(balance)}")
        return True, f"رصيد العميل {tg_id} الجديد: {self.money(balance)}"

    async def _ban(self, tg_id: int, banned: bool) -> tuple[bool, str]:
        if banned and self.is_owner(tg_id):
            return False, "ما تقدر تحظر مالك."
        try:
            await self.repo.set_banned(tg_id, banned)
        except UserNotFound:
            return False, "العميل غير مسجّل."
        self.forget_user(tg_id)
        return True, f"تم {'حظر' if banned else 'فك حظر'} {tg_id}."

    async def _refund(self, order_uuid: str) -> tuple[bool, str]:
        order = await self.orders.owner_refund(order_uuid)
        if order is None:
            return False, "الطلب صار نهائي مسبقاً، ما تم أي استرجاع."
        user = await self.repo.get_user_by_hash(order.user_hash)
        if user:
            await self._send(user.telegram_id, "↩️ تم إلغاء طلبك ورجع المبلغ لمحفظتك.\n"
                                               f"المنتج: {_esc(order.product_name)}\n"
                                               f"المبلغ: {self.money(order.amount)}")
        return True, f"تم استرجاع {self.money(order.amount)} للعميل."

    async def _decide_transfer(self, transfer_id: str, approve: bool, owner_id: int) -> tuple[bool, str]:
        result = await self.repo.decide_transfer(transfer_id, approve, owner_id)
        if result is None:
            return False, "هذا التحويل تقرر مسبقاً."
        transfer, balance = result
        sender = await self.repo.get_user_by_hash(transfer.from_hash)
        receiver = await self.repo.get_user_by_hash(transfer.to_hash)
        amount = self.money(transfer.amount)
        if approve:
            if receiver:
                await self._send(receiver.telegram_id,
                                 f"✅ تمت الموافقة على التحويل\n\nمن: {_esc(sender.first_name if sender else '?')}\n"
                                 f"المبلغ: {amount}\nرصيدك الحالي: {self.money(balance)}")
            if sender:
                await self._send(sender.telegram_id,
                                 f"✅ وصل تحويلك إلى {_esc(receiver.first_name if receiver else '?')} ({amount})")
            return True, f"تمت الموافقة على تحويل {amount}."
        if sender:
            await self._send(sender.telegram_id, "❌ المالك رفض التحويل، ورجع المبلغ لمحفظتك.\n"
                                                 f"المبلغ: {amount}\nرصيدك الحالي: {self.money(balance)}")
        if receiver:
            await self._send(receiver.telegram_id,
                             f"❌ تم إلغاء التحويل من {_esc(sender.first_name if sender else '?')}.")
        return True, f"تم رفض تحويل {amount} ورجع المبلغ للمرسل."

    # -- game images for the website ---------------------------------------------------------
    async def save_image(self, cat_key: str, data: bytes) -> str:
        """Any PNG/JPEG/WebP up to 8 MB, stored small (see images.compress)."""
        if image_type(data) is None:
            raise ValueError("الصورة لازم تكون PNG أو JPG أو WebP.")
        data = await asyncio.to_thread(compress, data)
        kind = "image/webp"
        version = secrets.token_hex(4)
        await self.repo.store.set(IMAGES, cat_key, {"type": kind, "v": version,
                                                    "data": base64.b64encode(data).decode()})
        await self._set_image_url(cat_key, f"/img/{cat_key}?v={version}")
        self._images.pop(cat_key, None)
        return version

    async def delete_image(self, cat_key: str) -> None:
        await self.repo.store.delete(IMAGES, cat_key)
        await self._set_image_url(cat_key, None)
        self._images.pop(cat_key, None)

    # a picture for one provider pack, in its card's tile (kept as "p<id>" beside the games')
    async def save_pack_image(self, product_id: int, data: bytes) -> str:
        if image_type(data) is None:
            raise ValueError("الصورة لازم تكون PNG أو JPG أو WebP.")
        data = await asyncio.to_thread(compress, data)
        key, version = f"p{product_id}", secrets.token_hex(4)
        await self.repo.store.set(IMAGES, key, {"type": "image/webp", "v": version,
                                                "data": base64.b64encode(data).decode()})
        await self._set_image_url(str(product_id), f"/img/{key}?v={version}", "product_images")
        self._images.pop(key, None)
        return version

    async def delete_pack_image(self, product_id: int) -> None:
        key = f"p{product_id}"
        await self.repo.store.delete(IMAGES, key)
        await self._set_image_url(str(product_id), None, "product_images")
        self._images.pop(key, None)

    # the store's logo: top right of every page of the site, in place of the mark and the name
    async def save_logo(self, data: bytes) -> str:
        if image_type(data) is None:
            raise ValueError("الصورة لازم تكون PNG أو JPG أو WebP.")
        data = await asyncio.to_thread(compress, data, LOGO_SIZE, True)
        width, height = await asyncio.to_thread(_size_of, data)
        version = secrets.token_hex(4)
        await self.repo.store.set(IMAGES, "logo", {"type": "image/webp", "v": version,
                                                   "data": base64.b64encode(data).decode()})
        await self.repo.update_settings(store_logo={"url": f"/img/logo?v={version}", "w": width, "h": height})
        self.runtime.invalidate()
        self._images.pop("logo", None)
        return version

    async def delete_logo(self) -> None:
        await self.repo.store.delete(IMAGES, "logo")
        await self.repo.update_settings(store_logo=None)
        self.runtime.invalidate()
        self._images.pop("logo", None)

    # a picture for one of the home page's offers (kept as its banner id, "b" + 8 hex)
    async def banner_image(self, data: bytes) -> bytes:
        """The WebP a banner keeps, or ValueError (checked before the banner itself is saved)."""
        if image_type(data) is None:
            raise ValueError("الصورة لازم تكون PNG أو JPG أو WebP.")
        small = await asyncio.to_thread(compress, data, BANNER_SIZE)
        if len(small) > BANNER_BYTES:  # a busy photo: a little softer, so it fits one document
            small = await asyncio.to_thread(compress, data, BANNER_SIZE, False, 68)
        if len(small) > BANNER_BYTES:
            raise ValueError("الصورة ثقيلة. جرّب صورة أبسط أو أصغر.")
        return small

    async def save_banner_image(self, bid: str, data: bytes, ready: bool = False) -> str:
        """ready: data is already banner_image's WebP."""
        data = data if ready else await self.banner_image(data)
        version = secrets.token_hex(4)
        await self.repo.store.set(IMAGES, bid, {"type": "image/webp", "v": version,
                                                "data": base64.b64encode(data).decode()})
        await self.banners.set_image(bid, f"/img/{bid}?v={version}")
        self._images.pop(bid, None)
        return version

    async def delete_banner_image(self, bid: str) -> None:
        await self.repo.store.delete(IMAGES, bid)
        await self.banners.set_image(bid, "")
        self._images.pop(bid, None)

    async def _set_image_url(self, cat_key: str, url: str | None, field: str = "category_images") -> None:
        async def fn(tx: Tx):
            doc = await tx.get("settings", "global") or {}
            images = dict(doc.get(field) or {})
            if url:
                images[cat_key] = url
            else:
                images.pop(cat_key, None)
            tx.set("settings", "global", {**doc, field: images})

        await self.repo.store.run_transaction(fn)
        self.runtime.invalidate()

    async def _has_image(self, key: str) -> bool:
        raw = await self.runtime.raw()
        if key == "logo":
            return bool(raw.get("store_logo"))
        if key in (raw.get("category_images") or {}):
            return True
        if key[1:] in (raw.get("product_images") or {}) and key[0] == "p":
            return True
        return any(b["id"] == key and b["img"] for b in await self.banners.all())

    async def image(self, cat_key: str) -> tuple[str, bytes, str] | None:
        """(content type, bytes, version), kept in memory after the first read. Only a picture the
        settings (also in memory) know of is looked up: made-up addresses cost no database reads."""
        if cat_key in self._images:
            return self._images[cat_key]
        if not await self._has_image(cat_key):
            return None
        doc = await self.repo.store.get(IMAGES, cat_key)
        if not doc:
            return None
        found = (doc["type"], base64.b64decode(doc["data"]), doc.get("v", ""))
        if len(self._images) < 200:
            self._images[cat_key] = found
        return found
