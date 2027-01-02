"""Web store: catalog for the website, sign-in with a code sent by the bot,
cart quotes and checkout.

The website and the bot share one account and one wallet: a customer signs in
with their Telegram ID and a one-time code the bot sends them. Checkout pays
from the wallet; when the wallet is short, an EdfaPay invoice for the
difference is opened, and the cart is placed from the wallet automatically
once the signed payment notice has credited it (`after_paid`). Orders go
through OrderService exactly like bot orders, so refunds, reconciliation and
notifications are the same.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import hmac
import json
import logging
import re
import secrets
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import ROUND_UP, Decimal

from .catalog import Catalog, RuntimeSettings, category_key
from .guard import CODES_PER_DAY, Decoy
from .manualpay import ManualTopups
from .g4s import G4SClient, G4SError, G4SUnavailable, Product
from .money import CENT, ZERO, InvalidAmount, fmt, parse_user_amount, to_decimal
from .orders import OrderRejectedBeforeDebit, OrderService, PlayerBlocked, PriceChanged
from .payments import PaymentService
from .ratelimit import RateLimiter
from .receipts import clean_number as clean_receipt_number
from .receipts import clean_tg
from .receipts import fmt as fmt_receipt
from .repo import (LEDGER, ORDERS, TOPUP_ID_RE, InsufficientFunds, Order, Repo, TransferLimit, TransferNotAllowed, User,
                   UserBanned, UserNotFound, utcnow)
from .names import PER_HOUR as NAME_CHECKS_PER_HOUR
from .names import NameBook
from .own import is_own_id
from .banners import Banners
from .showcase import Showcase, ordered
from .store import Tx

log = logging.getLogger(__name__)

CODES, SESSIONS, CHECKOUTS = "web_codes", "web_sessions", "web_checkouts"
RECEIPTS = "web_receipts"  # checkout id -> what was bought and how it was paid
ORDERS_PAGE = 10          # «طلباتي»: shown at first, and added by each «تحميل المزيد»
MAX_ORDERS_SHOWN = 500
STATEMENT_PAGE = 20       # «كشف الحساب»: movements shown at first, and added by each «تحميل المزيد»
STATEMENT_MAX = 500       # the newest movements looked at (filters, totals and search work on these)
STATEMENT_KINDS = {       # the chips of «كشف الحساب» and the movements each one shows
    "in": frozenset({"topup", "card_pay", "owner_credit", "code_redeem"}),
    "buy": frozenset({"order", "uc_fee"}),
    "back": frozenset({"refund", "transfer_refund", "uc_fee_back"}),
    "xfer": frozenset({"transfer_out", "transfer_in"}),
}
STATEMENT_DAYS = {"7": 7, "30": 30, "90": 90}
TRANSFER_TYPES = frozenset({"transfer_out", "transfer_in", "transfer_refund"})
TRANSFERS_SHOWN = 100     # «التحويلات»: the newest sent and received
SAVED_IDS = "saved_ids"   # user hash -> the customer's saved player IDs (encrypted)
MAX_SAVED_IDS = 3
ACTIVITY = "web_activity" # user hash -> the account's last sign-ins, sign-outs and transfers (encrypted)
AVATARS = "avatars"       # user hash -> the Telegram profile photo (small, encrypted), fetched on /start
AVATAR_MAX = 80_000
RECENT_RECEIVERS = 3
_IMAGE_KINDS = ((b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG", "image/png"))
ACTIVITY_KEPT = 30
SIGN_OUT_DATA = "w:out"   # the button under «تم تسجيل الدخول» in the bot: sign out everywhere
_BROWSERS = (("Edg/", "Edge"), ("SamsungBrowser", "Samsung Internet"), ("OPR/", "Opera"), ("Firefox/", "Firefox"),
             ("CriOS", "Chrome"), ("FxiOS", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari"))
_SYSTEMS = (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"),
            ("Macintosh", "Mac"), ("CrOS", "Chromebook"), ("Linux", "Linux"))


def device_of(user_agent: str) -> str:
    """A browser and system a person recognises ("Chrome على Android"), never the whole User-Agent."""
    ua = str(user_agent or "")[:400]
    if "Telegram" in ua:
        browser = "تيليجرام"
    elif "; wv)" in ua:  # an app's own browser on Android (Telegram's opens links in one)
        browser = "متصفح داخل تطبيق"
    else:
        browser = next((name for mark, name in _BROWSERS if mark in ua), "متصفح")
    system = next((name for mark, name in _SYSTEMS if mark in ua), "")
    return f"{browser} على {system}" if system else browser


def riyadh_day() -> str:
    """Today in Riyadh: the day the daily number of transfers counts for (as in the bot)."""
    return (utcnow() + timedelta(hours=3)).date().isoformat()


def hide_name(name: str) -> str:
    """The start of a name, enough to recognise a friend, not enough to learn a stranger's name."""
    name = " ".join(str(name or "").split())
    return (name[:2] if len(name) > 2 else name[:1]) + "***"
CODE_TTL = timedelta(minutes=5)
CODE_ATTEMPTS = 5
CODE_RESEND_SECONDS = 60
CODES_PER_HOUR = 6
SESSION_TTL = timedelta(days=30)  # the longest a sign-in lasts, however much it is used
SESSION_IDLE = timedelta(hours=7)  # unused this long, a sign-in ends (each use renews it)
SESSION_RENEW = timedelta(minutes=10)  # its last use is written at most this often
MAX_ITEMS = 10
MAX_QTY_CHOICES = 30
MAX_PARAM_LEN = 120
PLAYER_ID = re.compile(r"[0-9]{7,15}")  # the provider's player ID
PLAYER_ID_LABEL = "ايدي الشحن"
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_TG_ID_RE = re.compile(r"^\d{5,15}$")
_CHECKOUT_NS = uuid.UUID("6f1c2b9e-3d47-4a8e-9b51-7c0e2f4a8d13")


def field_label(provider_label: str, index: int, own: bool = False) -> str:
    """Same wording as the bot: the first field is always the player ID
    (the owner's own products keep their own names)."""
    if index == 0 and not own:
        return PLAYER_ID_LABEL
    return provider_label.strip().rstrip(":：").strip()


def parse_tg_id(raw) -> int | None:
    text = "".join(str(raw or "").split()).translate(_AR_DIGITS)
    return int(text) if _TG_ID_RE.match(text) else None


def parse_code(raw) -> str | None:
    text = "".join(str(raw or "").split()).translate(_AR_DIGITS)
    return text if re.fullmatch(r"\d{6}", text) else None


def line_uuid(checkout_id: str, index: int) -> str:
    """Stable order id per cart line: a repeated checkout never charges twice."""
    return str(uuid.uuid5(_CHECKOUT_NS, f"{checkout_id}:{index}"))


@dataclass
class CartLine:
    index: int
    product: Product
    name: str
    category: str
    qty: int
    values: list[str]
    labels: list[str]
    total: Decimal
    player_name: str = ""
    # for the cart's page only: the game's name, a picture (the pack's own, else the
    # game's) and how it is delivered
    game: str = ""
    image: str = ""
    delivery: str = "id"


@dataclass
class Quote:
    lines: list[CartLine] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)  # {"index", "message"}

    @property
    def total(self) -> Decimal:
        return sum((line.total for line in self.lines), ZERO)


class ShopError(Exception):
    """A message for the customer (Arabic); nothing was charged."""


class ShopService:
    def __init__(self, settings, repo: Repo, catalog: Catalog, runtime: RuntimeSettings,
                 orders: OrderService, payments: PaymentService, api: G4SClient, app,
                 names: NameBook | None = None):
        self.settings = settings
        self.repo = repo
        self.catalog = catalog
        self.runtime = runtime
        self.orders = orders
        self.payments = payments
        self.api = api
        self.app = app
        self.checkout_limiter = RateLimiter(6)
        self.decoy = Decoy(CODE_RESEND_SECONDS, CODES_PER_HOUR, CODE_TTL.total_seconds(), CODE_ATTEMPTS, CODES_PER_DAY)
        self.showcase = Showcase(repo, runtime)
        self.banners = Banners(repo, runtime)  # the owner's offers and notices on the site
        self.manual = ManualTopups(settings, repo, runtime, app, self.money)  # برق and STC Bank (manualpay.py)
        self._nav: tuple[float, list[dict]] | None = None  # the side menu's games, kept a minute
        self._faces: dict[str, tuple[float, str]] = {}  # user hash -> (when, the kept photo's id or ""), 10 minutes
        self.names = names or NameBook(repo, api)  # player names, kept 24 hours (names.py)

    # -- small helpers ----------------------------------------------------------
    def money(self, amount: Decimal) -> str:
        return fmt(amount, self.settings.currency_symbol)

    def is_owner(self, telegram_id: int) -> bool:
        return telegram_id in self.settings.owner_ids

    @property
    def store_name(self) -> str:
        return self.payments.store_name or "TR Store"

    @property
    def bot_username(self) -> str:
        return self.payments.bot_username

    async def _send(self, chat_id: int, text: str, markup=None) -> bool:
        try:
            await self.app.bot.send_message(chat_id, text, parse_mode="HTML",
                                            disable_web_page_preview=True, reply_markup=markup)
            return True
        except Exception as exc:  # blocked the bot, never started it, ...
            log.info("Could not message %s from the web store: %s", chat_id, exc)
            return False

    # -- catalog ------------------------------------------------------------------
    async def visible_ids(self) -> frozenset[int]:
        """Same rule as the bot: shown by the owner and not selling below cost."""
        visible = await self.runtime.visible_products()
        if await self.runtime.fixed_prices():
            try:
                visible -= await self.runtime.losing_ids(await self.catalog.all_products())
            except (G4SError, G4SUnavailable):
                pass  # no list from the provider yet: none of its packs show anyway; the owner's still do
        if self.catalog.own is not None:  # the owner's own products, while switched on
            visible |= await self.catalog.own.active_ids()
        return visible

    @staticmethod
    def min_qty(p: Product) -> int:
        if p.qty.kind == "choices":
            return p.qty.choices[0]
        return p.qty.min if p.qty.kind == "range" else 1

    async def product_info(self, p: Product) -> dict:
        info = {
            "id": p.id,
            "name": await self.runtime.product_name(p),
            "price": await self.runtime.price(p, self.min_qty(p)),
            "qty_kind": p.qty.kind,
            "qty_choices": list(p.qty.choices[:MAX_QTY_CHOICES]),
            "qty_min": p.qty.min,
            "qty_max": p.qty.max,  # codes: no more than are left (below)
            "fields": [field_label(label, i, is_own_id(p.id)) for i, label in enumerate(p.params)],
            "category_key": category_key(p.category_name),
            "stock": await self.stock_of(p),
            "delivery": await self.delivery_of(p),
            "secs": await self.orders.times.secs(p.id),  # how long it takes to arrive; None: not known yet
        }
        if info["stock"] is not None and p.qty.kind == "range":
            info["qty_max"] = max(1, min(p.qty.max, info["stock"]))
        # the owner's crossed-out price, for a provider pack sold one at a time, while it is above the price
        was = None if is_own_id(p.id) or p.qty.kind != "one" else (await self.runtime.was_prices()).get(p.id)
        info["was"] = was if was is not None and was > info["price"] else None
        info["image"] = (await self.runtime.product_images()).get(p.id, "")  # the owner's picture for it, if any
        return info

    async def delivery_of(self, p: Product) -> str:
        """How the customer gets it, for the wording on the page: "id" a top-up to the
        player ID they type, "code" a code shown after paying, "service" the owner does it."""
        if is_own_id(p.id):
            item = await self.catalog.own.get(p.id) if self.catalog.own is not None else None
            return "service" if item is not None and item.kind == "manual" else "code"
        return "id" if p.params else "code"

    async def stock_of(self, p: Product) -> int | None:
        """How many can be bought now: the codes left of an own instant product; None: no limit."""
        if not is_own_id(p.id) or self.catalog.own is None:
            return None
        item = await self.catalog.own.get(p.id)
        return item.stock if item is not None and item.kind == "instant" else None

    async def categories(self) -> list[dict]:
        """Visible categories with their products, in the owner's order (see showcase.py):
        games as he placed them, packs as he placed them or else from the cheapest."""
        images = (await self.repo.get_settings()).get("category_images") or {}
        sc, descs = await self.showcase.data()
        qty_place = self.showcase.qty_place(sc)
        out = []
        for cat in await self.catalog.categories(await self.visible_ids()):
            products = sorted([await self.product_info(p) for p in cat.products], key=lambda p: p["price"])
            products = ordered(products, (sc.get("packs") or {}).get(cat.key), key=lambda p: p["id"])
            for p in products:
                p["desc"] = descs.get(str(p["id"]), "")
            image = str(images.get(cat.key) or "")
            mode, size = self.showcase.game(sc, cat.key)
            out.append({
                "key": cat.key,
                "name": await self.runtime.category_name(cat),
                "image": image if image.startswith(("https://", "/img/")) else "",
                "products": products,
                "from_price": min((p["price"] for p in products), default=ZERO),
                "name_mode": mode, "name_size": size, "qty_place": qty_place,
                "flow": self.showcase.flow(sc, cat.key),
                "name_check": await self.runtime.name_check(cat.key),  # «تحقق من الاسم» in the sheet
            })
        return ordered(out, sc.get("cats"), key=lambda c: c["key"])

    async def nav_games(self, n: int = 5) -> list[dict]:
        """The first games in the owner's order, for the phone's side menu; kept a minute so every
        page does not work out the whole catalogue."""
        now = time.monotonic()
        if self._nav is None or now - self._nav[0] > 60:
            games = [{"key": c["key"], "name": c["name"], "image": c["image"]}
                     for c in await self.categories() if c["products"]]
            self._nav = (now, games)
        return self._nav[1][:n]

    async def category(self, key: str) -> dict | None:
        return next((c for c in await self.categories() if c["key"] == key), None)

    async def product(self, product_id: int) -> tuple[dict, dict] | None:
        """(product info, its category) for a product customers may buy."""
        for cat in await self.categories():
            for info in cat["products"]:
                if info["id"] == product_id:
                    return info, cat
        return None

    # -- sign in with a code from the bot ------------------------------------------------
    def _code_tag(self, uhash: str, code: str) -> str:
        return self.repo.crypto.tag("webcode", f"{uhash}:{code}")

    async def send_code(self, telegram_id: int) -> tuple[str, int]:
        """Send a sign-in code through the bot. Returns (state, seconds):
        sent | wait (seconds until a new code may be sent) | no_account |
        banned | limit | day | unreachable."""
        user = await self.repo.get_user(telegram_id)
        if user is None or user.banned:
            return self._no_code(telegram_id, "no_account" if user is None else "banned")
        uhash = user.hash
        code = f"{secrets.randbelow(1_000_000):06d}"
        now = utcnow()

        async def fn(tx: Tx):
            doc = await tx.get(CODES, uhash) or {}
            sent_at = doc.get("sent_at")
            if sent_at and (now - sent_at).total_seconds() < CODE_RESEND_SECONDS:
                return "wait", CODE_RESEND_SECONDS - int((now - sent_at).total_seconds())
            hour_start = doc.get("hour_start")
            count = int(doc.get("hour_count", 0))
            if not hour_start or now - hour_start > timedelta(hours=1):
                hour_start, count = now, 0
            day_start, today = doc.get("day_start"), int(doc.get("day_count", 0))
            if not day_start or now - day_start > timedelta(days=1):
                day_start, today = now, 0
            if today >= CODES_PER_DAY:
                return "day", 0
            if count >= CODES_PER_HOUR:
                return "limit", 0
            tx.set(CODES, uhash, {
                "code_tag": self._code_tag(uhash, code),
                "expires_at": now + CODE_TTL,
                "expire_at": now + timedelta(days=1),
                "attempts": 0,
                "sent_at": now,
                "hour_start": hour_start,
                "hour_count": count + 1,
                "day_start": day_start,
                "day_count": today + 1,
            })
            return "sent", 0

        state, seconds = await self.repo.store.run_transaction(fn)
        if state != "sent":
            return state, seconds
        minutes = int(CODE_TTL.total_seconds() // 60)
        ok = await self._send(telegram_id,
                              f"🔐 <b>كود الدخول لموقع {self.store_name}</b>\n\n"
                              f"<code>{code}</code>\n\n"
                              f"صالح {minutes} دقائق. لا تعطيه لأي أحد\n"
                              "إذا ما طلبت الدخول تجاهل هذه الرسالة")
        if not ok:
            await self.repo.store.delete(CODES, uhash)
            return self._no_code(telegram_id, "unreachable")
        await self.repo.log_user(telegram_id, "web_code_sent")
        return "sent", 0

    def _no_code(self, telegram_id: int, why: str) -> tuple[str, int]:
        """Nothing was sent. Asked again, the answer is what a customer gets: wait, then the limits."""
        state, seconds = self.decoy.ask(telegram_id)
        return (why if state == "sent" else state), seconds

    @staticmethod
    def _signed_in_markup():
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup

        return InlineKeyboardMarkup([[InlineKeyboardButton("🚪 مو أنا، طلّع كل الأجهزة", callback_data=SIGN_OUT_DATA)]])

    async def verify_code(self, telegram_id: int, code: str, device: str = "") -> tuple[str | None, str]:
        """Returns (session token, "") or (None, Arabic error)."""
        uhash = self.repo.user_hash(telegram_id)
        now = utcnow()
        token = secrets.token_urlsafe(32)
        session_id = self.repo.crypto.tag("websession", token)
        given = self._code_tag(uhash, code)

        async def fn(tx: Tx):
            doc = await tx.get(CODES, uhash)
            user = await tx.get("users", uhash)
            if doc is None or doc.get("used") or doc["expires_at"] <= now:
                return "expired"
            if user is None or user.get("banned"):
                return "banned"
            attempts = int(doc.get("attempts", 0))
            if attempts >= CODE_ATTEMPTS:
                return "too_many"
            if not hmac.compare_digest(given, doc.get("code_tag", "")):
                tx.merge(CODES, uhash, {"attempts": attempts + 1})
                return "wrong"
            tx.merge(CODES, uhash, {"used": True, "attempts": attempts + 1})
            tx.set(SESSIONS, session_id, {"user_hash": uhash, "created_at": now, "seen_at": now,
                                          "device": device[:60], "expires_at": now + SESSION_TTL,
                                          "expire_at": now + SESSION_IDLE})
            return "ok"

        result = await self.repo.store.run_transaction(fn)
        if result in ("expired", "banned"):  # no code was sent to this ID: a wrong code all the same
            result = self.decoy.guess(telegram_id)
        errors = {
            "expired": "الكود انتهى أو غير موجود. اطلب كود جديد",
            "too_many": "محاولات كثيرة. اطلب كود جديد",
            "wrong": "الكود غير صحيح",
        }
        if result != "ok":
            return None, errors[result]
        await self.repo.log_user(telegram_id, "web_login")
        await self.note(uhash, "login", device)
        await self._fresh_face(telegram_id)
        await self._send(telegram_id, f"✅ تم تسجيل الدخول لموقع {self.store_name}"
                                      f"{f' من {_esc(device)}' if device else ''}\n"
                                      "إذا ما كنت أنت، اضغط الزر تحت وتواصل مع الدعم", self._signed_in_markup())
        return token, ""

    async def session_for(self, telegram_id: int, username: str, name: str,
                          notify: bool = True, device: str = "") -> tuple[str | None, str]:
        """Sign in someone Telegram vouched for (Log In With Telegram).
        New people get an account, like /start in the bot."""
        user, _ = await self.repo.ensure_user(telegram_id, username or None, name or None)
        if user.banned:
            return None, "هذا الحساب موقوف"
        token = secrets.token_urlsafe(32)
        now = utcnow()
        await self.repo.store.set(SESSIONS, self.repo.crypto.tag("websession", token), {
            "user_hash": user.hash, "created_at": now, "seen_at": now, "device": device[:60],
            "expires_at": now + SESSION_TTL, "expire_at": now + SESSION_IDLE})
        await self.repo.log_user(telegram_id, "web_login_telegram")
        await self.note(user.hash, "login_tg", device)
        await self._fresh_face(telegram_id)
        if notify:  # a tap on the bot's own store button needs no "was this you?"
            await self._send(telegram_id, f"✅ تم تسجيل الدخول لموقع {self.store_name} عبر تيليجرام"
                                          f"{f' من {_esc(device)}' if device else ''}\n"
                                          "إذا ما كنت أنت، اضغط الزر تحت وتواصل مع الدعم", self._signed_in_markup())
        return token, ""

    @staticmethod
    def _live(doc: dict, now) -> bool:
        """A sign-in counts until 30 days after it began, and while it was used in the last 7 hours.
        (Those from before seen_at count from when they began.)"""
        seen = doc.get("seen_at") or doc.get("created_at")
        return bool(doc.get("expires_at") and doc["expires_at"] > now and seen and now - seen < SESSION_IDLE)

    async def session_user(self, token: str | None) -> User | None:
        if not token or len(token) > 100:
            return None
        sid = self.repo.crypto.tag("websession", token)
        doc = await self.repo.store.get(SESSIONS, sid)
        now = utcnow()
        if doc is None:
            return None
        if not self._live(doc, now):
            await self.repo.store.delete(SESSIONS, sid)  # unused for 7 hours (or 30 days old): sign in again
            return None
        user = await self.repo.get_user_by_hash(doc["user_hash"])
        if user is None or user.banned:
            return None
        if now - (doc.get("seen_at") or doc["created_at"]) >= SESSION_RENEW:  # in use: 7 more hours
            await self.repo.store.merge(SESSIONS, sid, {"seen_at": now,
                                                        "expire_at": min(doc["expires_at"], now + SESSION_IDLE)})
        return user

    async def logout(self, token: str | None) -> None:
        if token and len(token) <= 100:
            await self.repo.store.delete(SESSIONS, self.repo.crypto.tag("websession", token))

    # -- 🛡️ «الأمان»: where the account is signed in, and what it did lately --------------
    def session_id(self, token: str | None) -> str:
        return self.repo.crypto.tag("websession", token) if token and len(token) <= 100 else ""

    async def sessions_of(self, uhash: str) -> list[dict]:
        """The account's live sign-ins, the latest used first: {id, device, at (signed in), seen (last used)}."""
        now = utcnow()
        rows = await self.repo.store.query(SESSIONS, [("user_hash", "==", uhash)], limit=200)
        out = [{"id": i, "device": str(d.get("device") or ""), "at": d.get("created_at"),
                "seen": d.get("seen_at") or d.get("created_at")}
               for i, d in rows if self._live(d, now)]
        return sorted(out, key=lambda s: s["seen"] or now, reverse=True)

    async def end_sessions(self, uhash: str, keep: str = "", only: str = "") -> int:
        """Sign the account out: of one session (`only`), or of all but `keep`. Returns how many."""
        n = 0
        for s in await self.sessions_of(uhash):
            if (only and s["id"] != only) or s["id"] == keep:
                continue
            await self.repo.store.delete(SESSIONS, s["id"])
            n += 1
        return n

    async def note(self, uhash: str, kind: str, detail: str = "") -> None:
        """Keep a line of the account's activity (the newest ACTIVITY_KEPT)."""
        now = utcnow()

        async def fn(tx: Tx):
            doc = await tx.get(ACTIVITY, uhash)
            items = self._activity_of(uhash, doc)
            items.insert(0, {"k": kind, "d": str(detail or "")[:80], "t": now.isoformat()})
            tx.set(ACTIVITY, uhash, {"items_enc": self.repo._enc(ACTIVITY, uhash, "items", json.dumps(
                items[:ACTIVITY_KEPT], ensure_ascii=False)), "updated_at": now})

        try:
            await self.repo.store.run_transaction(fn)
        except Exception as exc:  # the activity list is a convenience; never block a sign-in for it
            log.warning("Could not note the account's activity: %s", exc)

    def _activity_of(self, uhash: str, doc: dict | None) -> list[dict]:
        try:
            raw = json.loads(self.repo._dec(ACTIVITY, uhash, "items", (doc or {}).get("items_enc"), "[]"))
        except (ValueError, TypeError):
            return []
        return [i for i in raw if isinstance(i, dict)] if isinstance(raw, list) else []

    async def security(self, user: User, token: str | None) -> dict:
        current = self.session_id(token)
        sessions = await self.sessions_of(user.hash)
        for s in sessions:
            s["current"] = s["id"] == current
        activity = []
        for i in self._activity_of(user.hash, await self.repo.store.get(ACTIVITY, user.hash))[:20]:
            try:
                at = datetime.fromisoformat(str(i.get("t")))
            except ValueError:
                at = None
            activity.append({"kind": str(i.get("k", "")), "detail": str(i.get("d", "")), "at": at})
        return {"sessions": sessions, "activity": activity}

    async def sign_out(self, user: User, token: str | None, which: str, session_id: str = "") -> dict:
        """«الأمان» buttons: one device, the other devices, or all of them (this one too)."""
        current = self.session_id(token)
        if which == "one":
            if not session_id or session_id == current:
                raise ShopError("اختر جهاز ثاني")
            n = await self.end_sessions(user.hash, only=session_id)
            if n:
                await self.note(user.hash, "logout_one")
        elif which == "others":
            n = await self.end_sessions(user.hash, keep=current)
            await self.note(user.hash, "logout_others", str(n))
        elif which == "all":
            n = await self.end_sessions(user.hash)
            await self.note(user.hash, "logout_all", str(n))
            return {"ok": True, "count": n, "url": "/"}
        else:
            raise ShopError("طلب غير صالح")
        return {"ok": True, "count": n}

    # -- cart ------------------------------------------------------------------------
    async def player_name(self, p: Product, values: list[str]) -> str:
        """PUBG name behind the player ID, for categories where the owner turned it on: only a
        name the book already has (the customer pressed «تحقق من الاسم»); never the provider."""
        if not values:
            return ""
        return await self._player_name(category_key(p.category_name), values[0])

    async def _player_name(self, cat_key: str, key: str) -> str:
        if not await self.runtime.name_check(cat_key):
            return ""
        return await self.names.known_name(key)

    async def check_player(self, user: User | None, product_id: int, raw: str) -> dict:
        """«تحقق من الاسم» in the order sheet, the only place on the website that asks the provider:
        the PUBG name behind the ID typed for one of the provider's packs, in a game where the owner
        turned the name check on. Signed-in customers only; an answer the book already has is free,
        a new one takes one of the account's PER_HOUR checks; the answer is kept 24 hours, so the
        cart, checkout and the payment page show it. {"state": found | unknown | down | busy |
        limit | login | off, ...}"""
        if user is None:
            return {"state": "login"}
        value = "".join(ch for ch in str(raw or "").translate(_AR_DIGITS) if ch.isdigit())
        if not PLAYER_ID.fullmatch(value):
            return {"state": "bad"}
        found = await self.product(product_id)
        if found is None or is_own_id(product_id) or found[0].get("delivery") != "id" or not found[1].get("name_check"):
            return {"state": "off"}
        out = await self.names.lookup_for(user.hash, value)
        if out["state"] == "limit":
            out["per_hour"] = NAME_CHECKS_PER_HOUR
        return out

    @staticmethod
    def _clean_items(raw) -> list[dict]:
        if not isinstance(raw, list) or not raw:
            raise ShopError("السلة فاضية")
        if len(raw) > MAX_ITEMS:
            raise ShopError(f"أقصى عدد في السلة {MAX_ITEMS} منتجات")
        items = []
        for item in raw:
            if not isinstance(item, dict):
                raise ShopError("السلة فيها بيانات غير صالحة")
            try:
                pid, qty = int(item.get("pid")), int(item.get("qty", 1))
            except (TypeError, ValueError):
                raise ShopError("السلة فيها بيانات غير صالحة") from None
            values = item.get("values") or []
            if not isinstance(values, list):
                raise ShopError("السلة فيها بيانات غير صالحة")
            items.append({"pid": pid, "qty": qty,
                          "values": [" ".join(str(v).split()) for v in values][:5]})
        return items

    async def quote(self, raw_items, fresh: bool = False, with_names: bool = True) -> Quote:
        """Price every cart line now. fresh=True asks the provider for live prices
        (right before charging); otherwise the cached catalog is used."""
        items = self._clean_items(raw_items)
        visible = await self.visible_ids()
        out = Quote()
        wanted: dict[int, int] = {}  # product -> how many so far in this cart
        for index, item in enumerate(items):
            def fail(message: str) -> None:
                out.errors.append({"index": index, "message": message})

            if item["pid"] not in visible:
                fail("المنتج غير متوفر حالياً")
                continue
            try:
                p = (await self.catalog.fresh_product(item["pid"]) if fresh
                     else await self.catalog.product(item["pid"]))
            except (G4SError, G4SUnavailable):
                raise ShopError("الخدمة غير متاحة الحين، جرّب بعد شوي") from None
            if p is None or not p.available or await self.runtime.losing(p):
                fail("المنتج غير متوفر حالياً")
                continue
            if (err := p.qty.validate(item["qty"])):
                fail(err)
                continue
            stock = await self.stock_of(p)
            wanted[p.id] = wanted.get(p.id, 0) + item["qty"]
            if stock is not None and wanted[p.id] > stock:
                fail(f"الكمية المتوفرة {stock} فقط")
                continue
            values = item["values"]
            if len(values) != len(p.params) or any(not v for v in values):
                fail("أكمل البيانات المطلوبة")
                continue
            if any(len(v) > MAX_PARAM_LEN for v in values):
                fail("قيمة طويلة جداً")
                continue
            if not is_own_id(p.id) and await self.delivery_of(p) == "id" and not PLAYER_ID.fullmatch(values[0]):
                fail("ادخل الايدي بشكل صحيح")  # the provider's player ID: English digits, 7 to 15
                continue
            if await self.repo.first_blocked(values) is not None:
                fail("هذا الآيدي محظور ولا يمكن الشحن له")
                continue
            out.lines.append(CartLine(
                index=index, product=p, name=await self.runtime.product_name(p),
                category=p.category_name, qty=item["qty"], values=values,
                labels=[field_label(label, i, is_own_id(p.id)) for i, label in enumerate(p.params)],
                total=await self.runtime.price(p, item["qty"]),
                player_name=await self.player_name(p, values) if with_names else "",
                **await self._looks(p)))
        return out

    async def _looks(self, p: Product) -> dict:
        """What the cart shows beside a line: the game's name as the owner calls it, the
        pack's own picture or else the game's, and how it is delivered."""
        st = await self.runtime.raw()  # the short cache: no extra read per line
        key = category_key(p.category_name)
        image = (await self.runtime.product_images()).get(p.id, "")
        image = image or str((st.get("category_images") or {}).get(key) or "")
        return {"game": (st.get("category_names") or {}).get(key) or p.category_name,
                "image": image if image.startswith(("https://", "/img/")) else "",
                "delivery": await self.delivery_of(p)}

    def quote_json(self, quote: Quote, user: User | None) -> dict:
        lines = [{
            "index": line.index, "pid": line.product.id, "name": line.name, "qty": line.qty,
            "values": line.values, "labels": line.labels, "player_name": line.player_name,
            "total": str(line.total), "total_text": self.money(line.total),
            "game": line.game or line.category, "image": line.image, "delivery": line.delivery,
            "qty_kind": line.product.qty.kind, "qty_min": line.product.qty.min, "qty_max": line.product.qty.max,
        } for line in quote.lines]
        data = {"lines": lines, "errors": quote.errors, "total": str(quote.total),
                "total_text": self.money(quote.total), "signed_in": user is not None}
        if user is not None:
            data["balance"] = str(user.balance)
            data["balance_text"] = self.money(user.balance)
        return data

    # -- checkout ------------------------------------------------------------------
    async def checkout(self, user: User, raw_items, expected_total: str, method: str,
                       checkout_id: str) -> dict:
        """method: "wallet" (balance must cover the total) or "card" (EdfaPay pays
        what the wallet does not cover, then the cart is placed from the wallet).
        Returns {"state": "done"|"pay"|"price_changed", ...}; raises ShopError."""
        if await self.runtime.maintenance() and not self.is_owner(user.telegram_id):
            raise ShopError("المتجر تحت الصيانة حالياً، نرجع قريب")
        if not await self.runtime.store_open() and not self.is_owner(user.telegram_id):
            raise ShopError("المتجر مغلق حالياً. تقدر تطلب من البوت")
        if not re.fullmatch(r"[0-9a-f-]{36}", checkout_id or ""):
            raise ShopError("طلب غير صالح، حدّث الصفحة وحاول مرة ثانية")
        if not self.is_owner(user.telegram_id) and not self.checkout_limiter.allow(user.telegram_id):
            raise ShopError("طلبات كثيرة، انتظر دقيقة")
        if not await self._checkout_is_free(checkout_id, user):  # another customer's checkout (from a shared link)
            await self.repo.log_user(user.telegram_id, "web_checkout_taken", checkout_id[:8])
            raise ShopError("طلب غير صالح، حدّث الصفحة وحاول مرة ثانية")
        quote = await self.quote(raw_items, fresh=True)
        if quote.errors or not quote.lines:
            return {"state": "price_changed", "quote": self.quote_json(quote, user),
                    "message": "في منتجات تحتاج مراجعة"}
        try:
            expected = to_decimal(expected_total)
        except Exception:
            expected = None
        if expected != quote.total:
            return {"state": "price_changed", "quote": self.quote_json(quote, user),
                    "message": "الأسعار تغيّرت، راجع الإجمالي الجديد"}

        fresh_user = await self.repo.get_user_by_hash(user.hash) or user
        if method == "wallet":
            if fresh_user.balance < quote.total:
                raise ShopError("رصيدك ما يكفي، اختر الدفع بالبطاقة")
            number = await self.receipts.number_for("checkout", checkout_id, fresh_user.hash)
            results = await self.place(fresh_user.telegram_id, checkout_id, quote, number)
            await self._receipt(fresh_user, checkout_id, quote, "wallet", number=number)
            return {"state": "done", "results": results, "receipt": f"/receipt/{checkout_id}"}
        if method != "card":
            raise ShopError("اختر طريقة الدفع")
        if not await self.payments.enabled():
            raise ShopError("الدفع الإلكتروني غير متاح الحين. اشحن رصيدك من البوت أو تواصل مع الدعم")
        _, high = await self.payments.limits()
        amount = card_share(quote.total, fresh_user.balance)
        if amount > high:
            raise ShopError(f"المبلغ المطلوب {self.money(amount)} أكبر من حد الدفع الواحد "
                            f"({self.money(high)}). قلّل السلة أو اشحن رصيدك على دفعات")
        topup = await self.payments.create_invoice(fresh_user.telegram_id, amount)
        number = await self.receipts.number_for("checkout", checkout_id, fresh_user.hash)
        cart = [{"pid": line.product.id, "qty": line.qty, "values": line.values,
                 "total": str(line.total), "player_name": line.player_name}
                for line in quote.lines]
        await self.repo.store.set(CHECKOUTS, topup.id, {
            "user_hash": fresh_user.hash,
            "checkout_id": checkout_id,
            "status": "pending",
            "cart_enc": self.repo._enc(CHECKOUTS, topup.id, "cart", json.dumps(cart, ensure_ascii=False)),
            "created_at": utcnow(),
        })
        await self._receipt(fresh_user, checkout_id, quote, "card", card=amount, topup_id=topup.id, number=number)
        await self.repo.log_user(fresh_user.telegram_id, "web_checkout_card",
                                 f"{topup.id} {amount} total={quote.total}")
        return {"state": "pay", "url": self.payments.link(topup), "amount_text": self.money(amount)}

    async def place(self, telegram_id: int, checkout_id: str, quote: Quote, number: str = "") -> list[dict]:
        """Place every line from the wallet, in order. Stops at the first line
        the wallet cannot cover; earlier lines stay placed."""
        results = []
        stop_reason = ""
        for line in quote.lines:
            if stop_reason:
                results.append({"name": line.name, "status": "skipped", "message": stop_reason})
                continue
            order_uuid = line_uuid(checkout_id, line.index)
            try:
                res = await self.orders.place(telegram_id, order_uuid, line.product.id, line.qty,
                                              line.values, line.total, player_name=line.player_name,
                                              receipt_no=number)
                # The order knows its checkout: its own page shows how it was paid.
                await self.repo.store.merge(ORDERS, order_uuid, {"checkout_id": checkout_id})
                results.append(self._result(res.order))
            except InsufficientFunds:
                stop_reason = "رصيدك ما كفّى لباقي السلة"
                results.append({"name": line.name, "status": "skipped", "message": stop_reason})
            except PriceChanged as exc:
                results.append({"name": line.name, "status": "skipped",
                                "message": f"السعر تغيّر إلى {self.money(exc.new_total)}، أضفه من جديد"})
            except PlayerBlocked:
                results.append({"name": line.name, "status": "skipped",
                                "message": "هذا الآيدي محظور ولا يمكن الشحن له"})
                await self.orders.alert_owner(f"⚠️ عميل من الموقع حاول يشحن لآيدي محظور\n"
                                              f"العميل: {telegram_id}\nالمنتج: {line.name}")
            except OrderRejectedBeforeDebit as exc:
                results.append({"name": line.name, "status": "skipped", "message": str(exc)})
            except (UserBanned, UserNotFound):
                stop_reason = "الحساب غير متاح"
                results.append({"name": line.name, "status": "skipped", "message": stop_reason})
        await self.repo.log_user(telegram_id, "web_checkout",
                                 f"{checkout_id} {len(quote.lines)} lines")
        return results

    def _result(self, order: Order) -> dict:
        return {"name": order.product_name, "status": order.status, "uuid": order.uuid,
                "amount_text": self.money(order.amount)}

    async def after_paid(self, topup) -> None:
        """Called once an EdfaPay notice credited a top-up. If that top-up paid
        for a website cart, place the cart now from the wallet."""
        doc_id = topup.id
        now = utcnow()

        async def claim(tx: Tx):
            doc = await tx.get(CHECKOUTS, doc_id)
            if doc is None or doc.get("status") != "pending":
                return None
            tx.merge(CHECKOUTS, doc_id, {"status": "placing", "paid_at": now})
            return doc

        doc = await self.repo.store.run_transaction(claim)
        if doc is None:
            return
        # In the customer's statement: "💳 دفع بالبطاقة", then the order(s) it paid for.
        await self.repo.store.merge(LEDGER, f"topup_{doc_id}", {"type": "card_pay"})
        user = await self.repo.get_user_by_hash(doc["user_hash"])
        if user is None:
            return
        cart = json.loads(self.repo._dec(CHECKOUTS, doc_id, "cart", doc.get("cart_enc"), "[]"))
        lines = []
        for index, item in enumerate(cart):
            p = await self.catalog.product(int(item["pid"]))
            if p is None:
                continue
            lines.append(CartLine(index=index, product=p, name=await self.runtime.product_name(p),
                                  category=p.category_name, qty=int(item["qty"]),
                                  values=list(item["values"]), labels=[],
                                  total=to_decimal(item["total"]),
                                  player_name=item.get("player_name", "")))
        number = await self.receipts.number_for("checkout", doc["checkout_id"], user.hash)
        results = await self.place(user.telegram_id, doc["checkout_id"], Quote(lines=lines), number)
        await self.repo.store.merge(CHECKOUTS, doc_id, {"status": "done", "done_at": utcnow()})
        await self._send(user.telegram_id, f"💳 تم الدفع بالبطاقة: <b>{self.money(topup.amount)}</b>\n\n"
                                           + self.results_text(results))

    def results_text(self, results: list[dict]) -> str:
        icons = {"accept": "✅", "reject": "❌", "skipped": "⚠️"}
        lines = ["🛒 <b>طلبك من الموقع</b>\n"]
        for r in results:
            icon = icons.get(r["status"], "⏳")
            extra = f" — {r['message']}" if r.get("message") else ""
            lines.append(f"{icon} {_esc(r['name'])}{_esc(extra)}")
        lines.append("\nتابع حالة طلباتك من «📦 طلباتي» هنا أو من صفحة طلباتي في الموقع")
        return "\n".join(lines)

    async def checkout_state(self, topup_id: str, user: User) -> str | None:
        """pending | placing | done for the customer's own website checkout."""
        doc = await self.repo.store.get(CHECKOUTS, topup_id)
        if doc is None or doc.get("user_hash") != user.hash:
            return None
        if doc.get("status") == "pending":
            outcome = await self.payments.check(topup_id)
            if outcome == "paid":
                doc = await self.repo.store.get(CHECKOUTS, topup_id) or doc
            elif outcome == "failed":
                return "failed"  # declined or ran out: back to the cart (/cart?failed=…)
        return doc.get("status")

    async def is_web_checkout(self, topup_id: str) -> bool:
        return await self.repo.store.get(CHECKOUTS, topup_id) is not None

    async def return_url(self, topup_id: str, result: str = "ok") -> str | None:
        """Where the customer lands back from the payment page, on the website:
        a cart → its receipt (or the cart again, still full, if the payment failed);
        a wallet top-up → its receipt (or the top-up page again)."""
        topup = await self.repo.get_topup(topup_id) if TOPUP_ID_RE.match(topup_id or "") else None
        if topup is None:
            return None
        failed = result == "fail" and topup.status != "paid"
        doc = await self.repo.store.get(CHECKOUTS, topup_id)
        if doc is not None:
            if failed and doc.get("status") == "pending":
                return f"/cart?failed={topup_id}"
            return f"/receipt/{doc['checkout_id']}" if doc.get("checkout_id") else f"/checkout/{topup_id}"
        return f"/wallet?failed={topup_id}" if failed else f"/topup/{topup_id}"

    async def failed_payment(self, topup_id: str, user: User) -> dict | None:
        """A payment of the customer's that did not go through: what to show and
        to put back (the cart's items); None if it is not theirs or was paid."""
        if not TOPUP_ID_RE.match(topup_id or ""):
            return None
        topup = await self.repo.get_topup(topup_id)
        if topup is None or topup.user_hash != user.hash or topup.status == "paid":
            return None
        out = {"id": topup.id, "amount": topup.amount, "retry": not topup.expired(utcnow()), "items": []}
        doc = await self.repo.store.get(CHECKOUTS, topup_id)
        if doc is not None:
            if doc.get("status") != "pending":
                return None
            cart = json.loads(self.repo._dec(CHECKOUTS, topup_id, "cart", doc.get("cart_enc"), "[]"))
            out["items"] = [{"pid": int(i["pid"]), "qty": int(i.get("qty") or 1),
                             "values": [str(v) for v in i.get("values") or []]} for i in cart]
        return out

    async def topup_receipt(self, topup_id: str, user: User) -> dict | None:
        """A wallet top-up of the customer's: amount, when, and the balance now."""
        if not TOPUP_ID_RE.match(topup_id or ""):
            return None
        topup = await self.repo.get_topup(topup_id)
        if topup is None or topup.user_hash != user.hash or await self.is_web_checkout(topup_id):
            return None
        state = "paid" if topup.status == "paid" else await self.payments.check(topup.id)
        if state == "paid":
            topup = await self.repo.get_topup(topup_id) or topup
        fresh = await self.repo.get_user_by_hash(user.hash) or user
        return {"id": topup.id, "number": topup.id.replace("-", "")[:8].upper(), "amount": topup.amount,
                "rn": await self.rn_info(await self.receipts.number_of("topup", topup.id)),
                "state": state, "at": topup.paid_at or topup.created_at, "balance": fresh.balance}

    # -- «طلباتي» and each order's page ---------------------------------------------------
    async def my_orders(self, user: User, offset: int = 0, size: int = ORDERS_PAGE) -> tuple[list[Order], bool]:
        """A page of the customer's orders, newest first, and whether there are more."""
        offset = max(0, min(int(offset), MAX_ORDERS_SHOWN))
        rows = await self.repo.latest_orders_by_hash(user.hash, limit=offset + size + 1)
        page = rows[offset:offset + size]
        return page, len(rows) > offset + size and offset + size < MAX_ORDERS_SHOWN

    async def my_order(self, order_uuid: str, user: User) -> tuple[Order, str] | None:
        """One of the customer's own orders and how it was paid (card | wallet)."""
        if not re.fullmatch(r"[0-9a-f-]{36}", order_uuid or ""):
            return None
        order = await self.repo.get_order(order_uuid)
        if order is None or order.user_hash != user.hash:
            return None
        doc = await self.repo.store.get(ORDERS, order_uuid) or {}
        receipt = None
        if doc.get("checkout_id"):
            receipt = await self.repo.store.get(RECEIPTS, doc["checkout_id"])
            if receipt is not None and receipt.get("user_hash") != user.hash:
                receipt = None
        else:  # a website order from before orders kept their checkout: find it among the receipts
            for checkout_id, r in await self.repo.store.query(RECEIPTS, [("user_hash", "==", user.hash)],
                                                              limit=500):
                if any(line_uuid(checkout_id, i) == order_uuid for i in range(len(r.get("lines") or []))):
                    receipt = r
                    await self.repo.store.merge(ORDERS, order_uuid, {"checkout_id": checkout_id})
                    break
        # No receipt: ordered in the bot (always from the wallet).
        return order, (receipt or {}).get("method", "wallet")

    # -- «كشف الحساب»: every movement of the wallet ------------------------------------
    async def statement(self, user: User, kind: str = "", period: str = "", query: str = "",
                        count=STATEMENT_PAGE) -> dict:
        """The customer's wallet movements, newest first, filtered, with what came in and went out."""
        entries = await self.repo.ledger_by_hash(user.hash, limit=STATEMENT_MAX)
        kind = kind if kind in STATEMENT_KINDS else ""
        period = period if period in STATEMENT_DAYS else ""
        if kind:
            entries = [e for e in entries if e.type in STATEMENT_KINDS[kind]]
        if period:
            since = utcnow() - timedelta(days=STATEMENT_DAYS[period])
            entries = [e for e in entries if e.created_at and e.created_at >= since]
        query = " ".join(str(query or "").split())[:40]
        if query:
            entries = await self._find_movements(user, entries, query)
        try:
            count = int(count)
        except (TypeError, ValueError):
            count = STATEMENT_PAGE
        count = max(STATEMENT_PAGE, min(count, STATEMENT_MAX))
        return {"entries": entries[:count], "more": len(entries) > count, "next": count + STATEMENT_PAGE,
                "total_in": sum((e.amount for e in entries if e.amount > 0), ZERO),
                "total_out": -sum((e.amount for e in entries if e.amount < 0), ZERO),
                "kind": kind, "period": period, "query": query}

    async def _find_movements(self, user: User, entries: list, query: str) -> list:
        """The movements of a receipt number, of a player ID, or whose product or person has the words."""
        words = query.translate(_AR_DIGITS).lower()
        digits = "".join(ch for ch in words if ch.isdigit())
        number = clean_receipt_number(query)
        refs: set[str] = set()
        if number:
            found = await self.receipts.find(number)
            if found and found.get("user_hash") == user.hash and found.get("ref"):
                refs.add(str(found["ref"]))
        orders = {o.uuid: o for o in await self.repo.latest_orders_by_hash(user.hash, limit=STATEMENT_MAX)}

        def ids(o: Order) -> set[str]:
            return {"".join(ch for ch in str(v).translate(_AR_DIGITS) if ch.isdigit()) for v in o.params.values()}

        out = []
        for e in entries:
            hit = words in (e.note or "").lower() or (e.ref or "") in refs
            o = orders.get(e.ref or "")
            if not hit and o is not None:
                hit = (bool(number) and o.receipt_no == number) or (len(digits) >= 5 and digits in ids(o))
            if hit:
                out.append(e)
        return out

    async def movement(self, user: User, entry_id: str) -> dict | None:
        """One of the customer's wallet movements, with what it was for."""
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", entry_id or ""):
            return None
        got = await self.repo.ledger_entry(entry_id)
        if got is None or got[0] != user.hash:
            return None
        e = got[1]
        out = {"entry": e, "order": None, "method": "", "number": "", "transfer": None, "other": None}
        if e.type in ("order", "refund") and e.ref:
            found = await self.my_order(e.ref, user)
            if found is not None:
                out["order"], out["method"] = found
                out["number"] = found[0].receipt_no
        elif e.type in ("topup", "card_pay") and e.ref:
            out["method"] = "card"
            out["number"] = await self.receipts.number_of("topup", e.ref)
        elif e.type in TRANSFER_TYPES and e.ref:
            t = out["transfer"] = await self.repo.get_transfer(e.ref)
            if t is not None:  # who it went to (or came from): name, Telegram ID, photo
                other = t.from_hash if e.type == "transfer_in" else t.to_hash
                u = await self.repo.get_user_by_hash(other)
                if u is not None:
                    out["other"] = {"id": u.telegram_id, "name": u.first_name or (e.note or ""),
                                    "avatar": await self.avatar(other)}
        return out

    # -- 🖼️ profile photos: kept on /start and on each sign-in to the website; shown on the customer's
    # own pages (the side menu, the wallet card), to whoever sends them a transfer, and to the owner --
    async def refresh_avatar(self, telegram_id: int) -> None:
        """Keep the customer's Telegram profile photo (a small size), as Telegram lets bots see it.
        No photo (or a hidden one) removes the kept one. Never raises."""
        uhash = self.repo.user_hash(telegram_id)
        try:
            photos = await self.app.bot.get_user_profile_photos(telegram_id, limit=1)
            sizes = list(photos.photos[0]) if photos.total_count and photos.photos else []
            if not sizes:
                await self.repo.store.delete(AVATARS, uhash)
                self._faces.pop(uhash, None)
                return
            pick = next((p for p in sizes if p.width >= 120), sizes[-1])
            doc = await self.repo.store.get(AVATARS, uhash)
            if doc and doc.get("fid") == pick.file_unique_id:
                return
            data = bytes(await (await self.app.bot.get_file(pick.file_id)).download_as_bytearray())
            if not data or len(data) > AVATAR_MAX or not any(data.startswith(m) for m, _ in _IMAGE_KINDS):
                return
            await self.repo.store.set(AVATARS, uhash, {
                "img_enc": self.repo._enc(AVATARS, uhash, "img", base64.b64encode(data).decode()),
                "fid": pick.file_unique_id, "updated_at": utcnow()})
            self._faces.pop(uhash, None)
        except Exception as exc:  # a photo is a nicety; /start goes on without it
            log.info("Profile photo refresh failed: %s", exc)

    async def _fresh_face(self, telegram_id: int) -> None:
        """On a sign-in to the website: the photo as it is on Telegram now (a few seconds at most)."""
        with contextlib.suppress(Exception):
            await asyncio.wait_for(self.refresh_avatar(telegram_id), 4)

    async def avatar_ref(self, uhash: str) -> str:
        """The kept photo's id ("" for none), for the pages' /me/photo?v=…; kept 10 minutes in memory
        so a page doesn't read the database for it."""
        now = time.monotonic()
        hit = self._faces.get(uhash)
        if hit and now - hit[0] < 600:
            return hit[1]
        doc = await self.repo.store.get(AVATARS, uhash)
        ref = str((doc or {}).get("fid") or "") if doc and doc.get("img_enc") else ""
        if len(self._faces) > 5000:
            self._faces.clear()
        self._faces[uhash] = (now, ref)
        return ref

    async def avatar_file(self, uhash: str) -> tuple[bytes, str] | None:
        """The kept photo itself (bytes, type), for /me/photo."""
        doc = await self.repo.store.get(AVATARS, uhash)
        b64 = self.repo._dec(AVATARS, uhash, "img", (doc or {}).get("img_enc"), "") if doc else ""
        try:
            data = base64.b64decode(b64) if b64 else b""
        except ValueError:
            return None
        kind = next((k for m, k in _IMAGE_KINDS if data.startswith(m)), "")
        return (data, kind) if kind else None

    async def avatar(self, uhash: str) -> str:
        """The customer's photo as a data: URL for <img>, or "" (the page shows initials)."""
        doc = await self.repo.store.get(AVATARS, uhash)
        b64 = self.repo._dec(AVATARS, uhash, "img", (doc or {}).get("img_enc"), "") if doc else ""
        try:
            head = base64.b64decode(b64[:12] + "==")[:4] if b64 else b""
        except ValueError:
            return ""
        kind = next((k for m, k in _IMAGE_KINDS if head.startswith(m)), "")
        return f"data:{kind};base64,{b64}" if kind else ""

    # -- 🔄 transfers between customers (the amount is held until the owner decides) --------
    async def transfer_info(self, user: User) -> dict:
        """The transfer page: on or off, the limits, transfers left today, recent receivers."""
        cfg = self.settings
        sent, _ = await self.repo.transfers_of(user.hash)
        sent.sort(key=lambda t: t.created_at or utcnow(), reverse=True)
        recent, seen = [], set()
        for t in sent:
            if len(recent) == RECENT_RECEIVERS:
                break
            if t.to_hash in seen:
                continue
            seen.add(t.to_hash)
            u = await self.repo.get_user_by_hash(t.to_hash)
            if u is not None and not u.banned:
                recent.append((u.telegram_id, u.first_name or str(u.telegram_id), await self.avatar(t.to_hash)))
        used = await self.repo.transfers_today(user.telegram_id, riyadh_day())
        return {"on": await self.runtime.transfers_enabled(), "min": cfg.transfer_min, "max": cfg.transfer_max,
                "per_day": cfg.transfers_per_day, "left": max(0, cfg.transfers_per_day - used), "recent": recent}

    async def transfer_check(self, user: User, raw_to, raw_amount) -> dict:
        """Everything about a transfer before it is confirmed. Raises ShopError with the reason."""
        if not await self.runtime.transfers_enabled():
            raise ShopError("التحويل بين العملاء متوقف حالياً")
        to_id = clean_tg(str(raw_to or "")[:20])
        if to_id is None:
            raise ShopError("اكتب آيدي صحيح بالأرقام")
        if to_id == user.telegram_id:
            raise ShopError("ما تقدر تحوّل لنفسك")
        target = await self.repo.get_user(to_id)
        if target is None:
            raise ShopError("هذا الآيدي غير مسجّل عندنا. تأكد منه")
        if target.banned:
            raise ShopError("ما تقدر تحوّل لهذا الحساب")
        try:
            amount = parse_user_amount(str(raw_amount or "")[:12])
        except InvalidAmount:
            raise ShopError("اكتب مبلغ صحيح بالأرقام") from None
        cfg = self.settings
        if amount < cfg.transfer_min:
            raise ShopError(f"أقل مبلغ للتحويل {self.money(cfg.transfer_min)}")
        if amount > cfg.transfer_max:
            raise ShopError(f"أعلى مبلغ للتحويل {self.money(cfg.transfer_max)}")
        fresh = await self.repo.get_user_by_hash(user.hash) or user
        if fresh.balance < amount:
            raise ShopError(f"رصيدك ما يكفي. رصيدك {self.money(fresh.balance)}")
        if await self.repo.transfers_today(user.telegram_id, riyadh_day()) >= cfg.transfers_per_day:
            raise ShopError(f"وصلت حد التحويلات اليومي ({cfg.transfers_per_day}). جرّب بكرة")
        return {"to": to_id, "name": hide_name(target.first_name or ""), "full_name": target.first_name or str(to_id),
                "amount": amount, "after": fresh.balance - amount, "tid": uuid.uuid4().hex,
                "avatar": await self.avatar(target.hash)}

    async def transfer(self, user: User, raw_to, raw_amount, raw_tid) -> dict:
        """Send a checked transfer: the amount leaves the wallet and waits for the owner.
        Returns {"url": its movement}. A second tap on the same confirmation sends nothing more."""
        tid = str(raw_tid or "")
        if not re.fullmatch(r"[0-9a-f]{32}", tid):
            raise ShopError("انتهت صلاحية التحويل، ابدأ من جديد")
        done = {"url": f"/statement/xfer_out_{tid}"}
        existing = await self.repo.get_transfer(tid)
        if existing is not None:
            if existing.from_hash != user.hash:
                raise ShopError("انتهت صلاحية التحويل، ابدأ من جديد")
            return done
        check = await self.transfer_check(user, raw_to, raw_amount)
        try:
            transfer, _, created = await self.repo.create_transfer(
                tid, user.telegram_id, check["to"], check["amount"], riyadh_day(), self.settings.transfers_per_day)
        except InsufficientFunds as exc:
            raise ShopError(f"رصيدك ما يكفي. رصيدك {self.money(exc.balance)}") from None
        except TransferLimit:
            raise ShopError(f"وصلت حد التحويلات اليومي ({self.settings.transfers_per_day}). جرّب بكرة") from None
        except (TransferNotAllowed, UserBanned, UserNotFound):
            raise ShopError("ما تقدر تحوّل لهذا الحساب") from None
        if not created:
            return done
        sender = user.first_name or str(user.telegram_id)
        await self.repo.log_user(user.telegram_id, "transfer_requested",
                                 f"{tid} -> {check['to']} {check['amount']} web")
        await self.note(user.hash, "transfer", f"{self.money(check['amount'])} إلى {check['name']}")
        await self._send(check["to"], f"💰 وصلك تحويل!\nالمبلغ محجوز لدى البوت\n⏳ بانتظار موافقة المالك\n\n"
                                      f"من: {_esc(sender)}\nالمبلغ: {self.money(check['amount'])}\n"
                                      "يوصل لمحفظتك أول ما يوافق المالك")
        try:
            from .handlers.owner import send_transfer_alert

            await send_transfer_alert(self.app.bot, self, transfer, user.telegram_id, sender, check["to"],
                                      check["full_name"], "\n🌐 من الموقع")
        except Exception as exc:  # the transfer stands; the owner still finds it in the pending list
            log.warning("Could not alert the owners about a website transfer: %s", exc)
        return done

    async def transfer_history(self, user: User, which: str = "") -> list[dict]:
        """«التحويلات»: what the customer sent and received, newest first, with the other person's name."""
        sent, got = await self.repo.transfers_of(user.hash)
        rows = ([("out", t) for t in sent] if which != "in" else []) + ([("in", t) for t in got] if which != "out" else [])
        rows.sort(key=lambda r: r[1].created_at or utcnow(), reverse=True)
        names: dict[str, str] = {}
        out = []
        for way, t in rows[:TRANSFERS_SHOWN]:
            other = t.to_hash if way == "out" else t.from_hash
            if other not in names:
                u = await self.repo.get_user_by_hash(other)
                names[other] = (u.first_name or str(u.telegram_id)) if u else "—"
            link = (f"/statement/xfer_out_{t.id}" if way == "out"
                    else f"/statement/xfer_in_{t.id}" if t.status == "approved" else "")
            out.append({"way": way, "transfer": t, "name": names[other], "link": link})
        return out

    # -- 🎮 «آيدياتي المحفوظة»: player IDs kept to pick with one tap when buying ----------
    async def id_games(self) -> dict[str, str]:
        """{category key: name} of the games topped up to a player ID, as the store sells them now."""
        try:
            cats = await self.categories()
        except (G4SError, G4SUnavailable):
            return {}
        return {c["key"]: c["name"] for c in cats if any(p.get("delivery") == "id" for p in c["products"])}

    async def saved_ids(self, user: User) -> list[dict]:
        """The customer's saved IDs: [{k, g (game key), v (the ID), l (label), n (player name), d (default)}]."""
        doc = await self.repo.store.get(SAVED_IDS, user.hash)
        return self._ids_of(user.hash, doc)

    def _ids_of(self, uhash: str, doc: dict | None) -> list[dict]:
        try:
            raw = json.loads(self.repo._dec(SAVED_IDS, uhash, "items", (doc or {}).get("items_enc"), "[]"))
        except (ValueError, TypeError):
            return []
        out = []
        for i in raw if isinstance(raw, list) else []:
            if isinstance(i, dict) and PLAYER_ID.fullmatch(str(i.get("v", ""))):
                out.append({"k": str(i.get("k", "")), "g": str(i.get("g", "")), "v": str(i["v"]),
                            "l": str(i.get("l", ""))[:20], "n": str(i.get("n", ""))[:40], "d": bool(i.get("d"))})
        return out

    async def saved_for(self, user: User | None, cat_key: str) -> list[dict]:
        """A game's saved IDs to offer in its purchase sheet: the default first, none that are blocked."""
        if user is None:
            return []
        items = [i for i in await self.saved_ids(user) if i["g"] == cat_key]
        items = [i for i in items if not await self.repo.is_player_blocked(i["v"])]
        return sorted(items, key=lambda i: not i["d"])

    async def saved_page(self, user: User) -> dict:
        items = await self.saved_ids(user)
        for i in items:
            i["blocked"] = await self.repo.is_player_blocked(i["v"])
        return {"items": items, "games": await self.id_games(), "max": MAX_SAVED_IDS}

    async def saved_op(self, user: User, data: dict) -> dict:
        """Add, rename, make default or delete a saved ID. Raises ShopError with the reason."""
        op = str(data.get("op") or "")
        label = " ".join(str(data.get("label") or "").split())[:20]
        k = str(data.get("k") or "")[:16]
        extra: dict = {}
        if op == "add":
            games = await self.id_games()
            game = str(data.get("game") or "")[:20]
            if game not in games:
                raise ShopError("اختر اللعبة")
            value = "".join(ch for ch in str(data.get("value") or "").translate(_AR_DIGITS) if ch.isdigit())[:20]
            if not PLAYER_ID.fullmatch(value):
                raise ShopError("ادخل الايدي بشكل صحيح")
            if await self.repo.first_blocked([value]) is not None:
                raise ShopError("هذا الآيدي محظور ولا يمكن الشحن له")
            try:
                extra["n"] = await self._player_name(game, value)
            except Exception:  # the name is a nicety; the ID is saved without it
                extra["n"] = ""
            extra.update(g=game, v=value)
        elif op not in ("rename", "default", "del"):
            raise ShopError("طلب غير صالح")

        async def fn(tx: Tx):
            items = self._ids_of(user.hash, await tx.get(SAVED_IDS, user.hash))
            if op == "add":
                if any(i["g"] == extra["g"] and i["v"] == extra["v"] for i in items):
                    return "dup"
                if len(items) >= MAX_SAVED_IDS:
                    return "full"
                first = not any(i["g"] == extra["g"] for i in items)
                items.append({"k": secrets.token_hex(4), "l": label, "d": first, **extra})
            else:
                mine = next((i for i in items if i["k"] == k), None)
                if mine is None:
                    return "missing"
                if op == "rename":
                    mine["l"] = label
                elif op == "default":
                    for i in items:
                        if i["g"] == mine["g"]:
                            i["d"] = i is mine
                else:
                    items.remove(mine)
                    same = [i for i in items if i["g"] == mine["g"]]
                    if mine["d"] and same:
                        same[0]["d"] = True
            tx.set(SAVED_IDS, user.hash, {
                "items_enc": self.repo._enc(SAVED_IDS, user.hash, "items", json.dumps(items, ensure_ascii=False)),
                "updated_at": utcnow()})
            return "ok"

        result = await self.repo.store.run_transaction(fn)
        errors = {"dup": "هذا الآيدي محفوظ من قبل", "full": f"وصلت الحد: {MAX_SAVED_IDS} آيديات. احذف واحد أول",
                  "missing": "ما لقينا هذا الآيدي، حدّث الصفحة"}
        if result != "ok":
            raise ShopError(errors[result])
        return {"ok": True}

    # -- receipts: what the customer sees after paying ---------------------------------
    async def _checkout_is_free(self, checkout_id: str, user: User) -> bool:
        """A checkout id is the customer's own: new, or already theirs (a second tap, a retry).
        It is also the receipt's link (/receipt/<id>), so someone who saw that link must never
        place a cart under it: the receipt would show them the other customer's orders and codes."""
        doc = await self.repo.store.get(RECEIPTS, checkout_id)
        if doc is not None and doc.get("user_hash") != user.hash:
            return False
        found = await self.receipts.find(await self.receipts.number_of("checkout", checkout_id))
        return found is None or found.get("user_hash") == user.hash

    async def _receipt(self, user: User, checkout_id: str, quote: Quote, method: str,
                       card: Decimal = ZERO, topup_id: str = "", number: str = "") -> None:
        lines = [{"name": line.name, "total": str(line.total), "qty": line.qty} for line in quote.lines]

        async def fn(tx: Tx):
            have = await tx.get(RECEIPTS, checkout_id)
            if have is not None and have.get("user_hash") != user.hash:
                return False  # never over another customer's receipt
            tx.set(RECEIPTS, checkout_id, {
                "user_hash": user.hash, "method": method, "card": str(card), "total": str(quote.total),
                "topup_id": topup_id, "lines": lines, "created_at": utcnow(), "receipt_no": number})
            return True

        if not await self.repo.store.run_transaction(fn):
            raise ShopError("طلب غير صالح، حدّث الصفحة وحاول مرة ثانية")

    async def receipt(self, checkout_id: str, user: User) -> dict | None:
        """The receipt of one of the customer's own checkouts, with its orders now."""
        if not re.fullmatch(r"[0-9a-f-]{36}", checkout_id or ""):
            return None
        doc = await self.repo.store.get(RECEIPTS, checkout_id)
        if doc is None or doc.get("user_hash") != user.hash:
            return None
        paid, failed = True, False
        if doc.get("method") == "card":
            state = await self.checkout_state(doc.get("topup_id", ""), user)
            paid, failed = state == "done", state == "failed"
        items = []
        for index, line in enumerate(doc.get("lines") or []):
            order = await self.repo.get_order(line_uuid(checkout_id, index)) if paid else None
            if order is not None and order.user_hash != user.hash:  # only ever the customer's own orders
                order = None
            items.append({"name": line["name"], "qty": int(line.get("qty") or 1),
                          "total": to_decimal(line["total"]), "order": order})
        total = to_decimal(doc.get("total", "0"))
        card = to_decimal(doc.get("card", "0"))
        return {"id": checkout_id, "number": checkout_id.replace("-", "")[:8].upper(),
                "rn": await self.rn_info(doc.get("receipt_no", "")),
                "method": doc.get("method", "wallet"), "card": card, "total": total,
                "wallet": max(total - card, ZERO) if doc.get("method") == "card" else total,
                "created_at": doc.get("created_at"), "paid": paid, "items": items,
                "failed": failed, "topup_id": doc.get("topup_id", "")}

    # -- receipt numbers, and checking a receipt is real (receipts.py) -------------------
    @property
    def receipts(self):
        return self.orders.receipts

    async def rn_info(self, number: str) -> dict | None:
        """What a receipt shows of its number: the number, and until when anyone may check it."""
        if not number:
            return None
        st = await self.receipts.settings()
        found = await self.receipts.find(number)
        at = (found or {}).get("created_at")
        until = at + timedelta(hours=st["hours"]) if st["on"] and isinstance(at, datetime) else None
        return {"number": number, "text": fmt_receipt(number), "until": until}

    async def receipt_details(self, number: str, found: dict | None = None) -> dict | None:
        """A receipt by its number, for whoever checks it (and the owner): when, how much,
        how it was paid, and each order with its state and the details typed for it.
        Never who paid."""
        found = found if found is not None else await self.receipts.find(number)
        if found is None:
            return None
        kind, ref = found.get("kind"), str(found.get("ref", ""))
        out = {"number": number, "text": fmt_receipt(number), "kind": kind, "at": found.get("created_at"),
               "method": "wallet", "total": ZERO, "pay": "paid", "lines": [], "user_hash": found.get("user_hash", "")}
        if kind == "checkout":
            doc = await self.repo.store.get(RECEIPTS, ref)
            if doc is None or doc.get("user_hash") != found.get("user_hash"):  # missing, or not the number's own
                return out | {"pay": "gone"}
            out.update(method=doc.get("method", "wallet"), total=to_decimal(doc.get("total", "0")))
            if out["method"] == "card":
                chk = await self.repo.store.get(CHECKOUTS, doc.get("topup_id", "")) or {}
                if chk.get("status") == "pending":
                    topup = await self.repo.get_topup(doc.get("topup_id", ""))
                    out["pay"] = "failed" if topup is None or topup.last_error or topup.expired(utcnow()) \
                        else "waiting"
            for index, line in enumerate(doc.get("lines") or []):
                order = await self.repo.get_order(line_uuid(ref, index)) if out["pay"] == "paid" else None
                if order is not None and order.user_hash != found.get("user_hash"):
                    order = None
                out["lines"].append({"name": line["name"], "qty": int(line.get("qty") or 1),
                                     "total": to_decimal(line["total"]), "order": order})
        elif kind == "topup":
            topup = await self.repo.get_topup(ref)
            if topup is None:
                return out | {"pay": "gone"}
            out.update(method="card", total=topup.amount, kind="topup",
                       pay="paid" if topup.status == "paid" else ("failed" if topup.last_error
                                                                  or topup.expired(utcnow()) else "waiting"))
        else:
            order = await self.repo.get_order(ref)
            if order is None:
                return out | {"pay": "gone"}
            out.update(total=order.amount, lines=[{"name": order.product_name, "qty": order.qty,
                                                   "total": order.amount, "order": order}])
        return out

    async def verify(self, raw_number, tg_id: int, ip: str) -> dict:
        """The public check of a receipt number (the /v page), by a visitor signed in with
        Telegram (tg_id). Returns {"state", ...}: ok (with "details"), expired, missing,
        blocked (with "wait" seconds), bad_number or off. Every real try is logged for the owner."""
        st = await self.receipts.settings()
        if not st["on"]:
            return {"state": "off"}
        number = clean_receipt_number(raw_number)
        if number is None:
            return {"state": "bad_number"}
        signed_in = tg_id
        ip_tag = self.repo.crypto.tag("verify-ip", ip or "-")[:10]
        note = {"number": number, "tg_id": tg_id, "signed_in": signed_in, "ip_tag": ip_tag}
        wait = await self.receipts.blocked_for(ip_tag, tg_id, st)
        if wait:
            await self.receipts.log(result="blocked", **note)
            return {"state": "blocked", "wait": wait}
        found = await self.receipts.find(number)
        if found is None:
            await self.receipts.note_fail(ip_tag, tg_id)
            await self.receipts.log(result="missing", **note)
            return {"state": "missing"}
        at = found.get("created_at")
        until = at + timedelta(hours=st["hours"]) if isinstance(at, datetime) else utcnow()
        if utcnow() >= until:
            await self.receipts.log(result="expired", **note)
            return {"state": "expired", "until": until}
        await self.receipts.log(result="ok", **note)
        return {"state": "ok", "until": until, "details": await self.receipt_details(number, found)}

    # -- the wallet, topped up on the website (the bot no longer takes cards) ------------
    async def wallet_topup(self, user: User, raw_amount) -> dict:
        """An invoice to top up the wallet; returns {"url": payment page}. Raises ShopError."""
        owner = self.is_owner(user.telegram_id)
        if await self.runtime.maintenance() and not owner:
            raise ShopError("المتجر تحت الصيانة حالياً، نرجع قريب")
        if not await self.payments.enabled():
            raise ShopError("الدفع الإلكتروني غير متاح الحين. تواصل مع الدعم")
        try:
            amount = parse_user_amount(str(raw_amount or "")[:12])
        except InvalidAmount:
            raise ShopError("اكتب مبلغ صحيح بالأرقام") from None
        low, high = await self.payments.limits()
        if not low <= amount <= high:
            raise ShopError(f"المبلغ لازم يكون من {self.money(low)} إلى {self.money(high)}")
        fresh = await self.repo.get_user_by_hash(user.hash) or user
        if fresh.banned:
            raise ShopError("هذا الحساب موقوف")
        if not owner and not self.checkout_limiter.allow(user.telegram_id):
            raise ShopError("فواتير كثيرة، انتظر دقيقة")
        topup = await self.payments.create_invoice(fresh.telegram_id, amount)
        await self.receipts.number_for("topup", topup.id, fresh.hash)
        await self.repo.log_user(fresh.telegram_id, "web_topup", f"{topup.id} {amount}")
        return {"url": self.payments.link(topup)}

    async def invoice_lines(self, topup_id: str) -> list[dict] | None:
        """What a website order pays for, line by line, for the payment page and
        EdfaPay: the product, and who it goes to (the ID the customer typed).
        None for a wallet top-up."""
        doc = await self.repo.store.get(CHECKOUTS, topup_id)
        if doc is None:
            return None
        cart = json.loads(self.repo._dec(CHECKOUTS, topup_id, "cart", doc.get("cart_enc"), "[]"))
        lines = []
        for item in cart:
            p = await self.catalog.product(int(item["pid"]))
            title = await self.runtime.product_name(p) if p is not None else "منتج"
            qty = int(item.get("qty") or 1)
            if qty > 1:
                title = f"{title} × {qty}"
            values = [str(v) for v in item.get("values") or [] if str(v).strip()]
            subtitle, player = "", str(item.get("player_name") or "")
            if values:
                who = f"{player} · " if player else ""
                subtitle = f"التسليم إلى: {who}{values[0]}"  # EdfaPay's line description
            total = to_decimal(item["total"]).quantize(CENT)
            # the payment page: the ID and the player's name (kept from checkout) each on its own line
            lines.append({"title": title, "subtitle": subtitle, "qty": 1, "unit": total, "total": total,
                          "id": values[0] if values else "", "player": player})
        return lines or None


CARD_FLOOR = Decimal("1.00")  # the smallest card payment; below it the wallet covers less


def card_share(total: Decimal, balance: Decimal) -> Decimal:
    """What the card pays for a cart: what the wallet does not cover, never more
    than the cart (nothing extra lands in the wallet). A wallet that covers the
    whole cart is left alone: the card pays all of it."""
    covered = min(balance, total) if balance > 0 else ZERO
    amount = (total - covered).quantize(CENT, rounding=ROUND_UP)
    if amount <= 0:
        return total
    return min(total, max(amount, CARD_FLOOR))


def _esc(value) -> str:
    import html
    return html.escape(str(value), quote=False)
