"""Topping up by a transfer to the owner's own account: برق or STC Bank.

The customer transfers, then sends from the website how much, from whose account, and a picture of
the transfer. Nothing is added by itself: every owner gets the picture in the bot with «قبول» and
«رفض», and only «قبول» adds the amount, once, however often it is pressed. A way shows on the site
only after the owner wrote its number and turned it on (owner panel → الدفع الإلكتروني) and confirmed
it in the bot: whoever gets into the panel can't point the customers' money at another account.

The picture is made small, goes to the owner in Telegram and is not kept here; the account numbers,
the amounts and the senders' names are kept encrypted, and none of them is logged.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from .handlers.common import esc, when
from .images import BadImage, compress
from .money import InvalidAmount, parse_user_amount, to_decimal
from .repo import LEDGER, SETTINGS, USERS, utcnow

log = logging.getLogger(__name__)

WAYS = {"barq": "برق", "stc": "STC Bank"}
REQUESTS = "manual_topups"
FIELD = "manual_ways"                     # in the settings document
LOW, HIGH = Decimal(1), Decimal(5000)  # the owner sees the amount before it counts
MAX_OPEN = 2                              # requests of one customer waiting at a time
PROOF_SIZE = (1400, 2200)                 # a phone's screenshot, readable
PROOF_PIXELS = 4_000_000                  # the page sends PROOF_SIZE at most; a small file can claim far more
ARM_SECONDS, ARMED_MOST = 3600, 5_000
REQUEST_ID = re.compile(r"[0-9a-f]{32}")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


class ManualError(ValueError):
    """Refused; the text is for the customer."""


@dataclass(frozen=True)
class Way:
    key: str
    title: str
    on: bool = False
    number: str = ""   # a mobile (05…) or an IBAN (SA…)
    holder: str = ""

    @property
    def iban(self) -> bool:
        return self.number.startswith("SA")

    @property
    def shown(self) -> str:
        """The number in groups, as people read it."""
        if self.iban:
            return " ".join(self.number[i:i + 4] for i in range(0, len(self.number), 4))
        return f"{self.number[:3]} {self.number[3:6]} {self.number[6:]}"


@dataclass(frozen=True)
class Request:
    id: str
    user_hash: str
    way: str
    amount: Decimal
    sender: str
    status: str  # pending | approved | rejected
    created_at: datetime | None
    decided_at: datetime | None

    @property
    def title(self) -> str:
        return WAYS.get(self.way, self.way)


def clean_number(raw: str) -> str:
    """A Saudi mobile as 05xxxxxxxx or a Saudi IBAN as SA + 22 digits; "" if it is neither."""
    text = re.sub(r"[\s\-()]", "", str(raw or "").translate(_DIGITS)).upper()
    if re.fullmatch(r"SA\d{22}", text):
        return text
    local = re.fullmatch(r"(?:\+?966|00966|0)?(5\d{8})", text)
    return "0" + local.group(1) if local else ""


class ManualTopups:
    def __init__(self, settings, repo, runtime, app, money):
        self.settings, self.repo, self.runtime, self.app, self.money = settings, repo, runtime, app, money
        self._busy: set[str] = set()  # customers with a request on its way to the owner
        self._opening = asyncio.Lock()  # one picture in memory at a time, whoever sent it
        self._armed: dict[str, float] = {}  # sign-ins with the transfer page open, for may_upload

    # -- the ways (owner) --------------------------------------------------------------
    async def ways(self) -> dict[str, Way]:
        saved = (await self.runtime.raw()).get(FIELD) or {}
        out = {}
        for key, title in WAYS.items():
            d = saved.get(key) or {}
            account = json.loads(self.repo._dec(SETTINGS, FIELD, key, d.get("account_enc"), "{}"))
            out[key] = Way(key, title, bool(d.get("on")) and bool(account.get("number")),
                           account.get("number", ""), account.get("holder", ""))
        return out

    async def open_ways(self) -> list[Way]:
        """What the customers see."""
        return [w for w in (await self.ways()).values() if w.on]

    @staticmethod
    def typed(key: str, on: bool, number: str, holder: str) -> Way | None:
        """What the owner typed as a Way, or None: an unknown way, no name, or a number that isn't one."""
        number, holder = clean_number(number), " ".join(str(holder or "").split())[:60]
        return Way(key, WAYS[key], on, number, holder) if key in WAYS and number and holder else None

    def sealed(self, way: Way) -> dict:
        """A Way for apply_way, its account encrypted (it waits in the database for the owner's answer)."""
        account = json.dumps({"number": way.number, "holder": way.holder}, ensure_ascii=False)
        return {"way": way.key, "on": way.on, "account_enc": self.repo._enc(SETTINGS, FIELD, way.key, account)}

    async def save_way(self, key: str, on: bool, number: str, holder: str) -> bool:
        way = self.typed(key, on, number, holder)
        return way is not None and await self.apply_way(self.sealed(way))

    async def apply_way(self, params: dict) -> bool:
        key, on, account = params.get("way"), bool(params.get("on")), params.get("account_enc")
        if key not in WAYS or not account:
            return False

        async def fn(tx):
            doc = await tx.get(SETTINGS, "global") or {}
            tx.set(SETTINGS, "global", {**doc, FIELD: {**(doc.get(FIELD) or {}), key: {"on": on, "account_enc": account}}})

        await self.repo.store.run_transaction(fn)
        self.runtime.invalidate()
        return True

    # -- who may send a picture (guard.GuardedApp asks before reading it) -----------------
    def arm(self, token: str | None) -> None:
        if not token:
            return
        now = time.monotonic()
        self._armed.pop(self._tag(token), None)
        if len(self._armed) >= ARMED_MOST:
            self._armed = {k: t for k, t in self._armed.items() if t > now}
        if len(self._armed) >= ARMED_MOST:
            del self._armed[next(iter(self._armed))]
        self._armed[self._tag(token)] = now + ARM_SECONDS

    def may_upload(self, token: str) -> bool:
        """Whether this sign-in opened the transfer page in the last hour (known without the database)."""
        return self._armed.get(self._tag(token), 0.0) > time.monotonic()

    @staticmethod
    def _tag(token: str) -> str:
        return hashlib.sha256(str(token or "").encode()).hexdigest()

    # -- the customer's request -----------------------------------------------------------
    def _request(self, rid: str, d: dict) -> Request:
        return Request(rid, d["user_hash"], d["way"],
                       to_decimal(self.repo._dec(REQUESTS, rid, "amount", d.get("amount_enc"), "0")),
                       self.repo._dec(REQUESTS, rid, "sender", d.get("sender_enc")), d["status"],
                       d.get("created_at"), d.get("decided_at"))

    async def get(self, rid: str, user_hash: str | None = None) -> Request | None:
        """user_hash: only if it is this customer's."""
        doc = await self.repo.store.get(REQUESTS, rid) if REQUEST_ID.fullmatch(rid or "") else None
        return self._request(rid, doc) if doc and user_hash in (None, doc["user_hash"]) else None

    async def waiting(self, user_hash: str | None = None, limit: int = 50) -> list[Request]:
        """Those not decided yet, oldest first: one customer's, or everyone's."""
        filters = [("status", "==", "pending")] + ([("user_hash", "==", user_hash)] if user_hash else [])
        rows = [self._request(i, d) for i, d in await self.repo.store.query(REQUESTS, filters, limit=200)]
        return sorted(rows, key=lambda r: r.created_at or utcnow())[:limit]

    async def submit(self, user, rid: str, way: str, raw_amount: str, sender: str, picture: bytes) -> Request:
        """Keeps the request and sends it to the owner. `rid` comes from the page, so sending the
        same page twice makes one request. Raises ManualError."""
        if not REQUEST_ID.fullmatch(rid or ""):
            raise ManualError("حدّث الصفحة وحاول مرة ثانية")
        if user.hash in self._busy:  # one at a time, so MAX_OPEN counts them all
            raise ManualError("طلبك ينرسل الحين، لحظات")
        self._busy.add(user.hash)
        try:
            return await self._submit(user, rid, way, raw_amount, sender, picture)
        finally:
            self._busy.discard(user.hash)

    async def _submit(self, user, rid: str, way: str, raw_amount: str, sender: str, picture: bytes) -> Request:
        mine = await self.repo.store.get(REQUESTS, rid)
        if mine is not None:
            if mine["user_hash"] != user.hash:
                raise ManualError("حدّث الصفحة وحاول مرة ثانية")
            return self._request(rid, mine)
        chosen = next((w for w in await self.open_ways() if w.key == way), None)
        if chosen is None:
            raise ManualError("طريقة الشحن هذي متوقفة الحين")
        try:
            amount = parse_user_amount(str(raw_amount or "")[:12])
        except InvalidAmount:
            raise ManualError("اكتب المبلغ اللي حوّلته بالأرقام") from None
        if not LOW <= amount <= HIGH:
            raise ManualError(f"المبلغ لازم يكون من {self.money(LOW)} إلى {self.money(HIGH)}")
        sender = " ".join("".join(c for c in str(sender or "") if c.isprintable()).split())[:60]
        if len(sender) < 2:
            raise ManualError("اكتب الاسم اللي حوّلت منه")
        if not picture:
            raise ManualError("ارفع صورة التحويل")
        if len(await self.waiting(user.hash)) >= MAX_OPEN:
            raise ManualError("عندك تحويلات قيد المراجعة، انتظر لين نراجعها")
        try:
            async with self._opening:
                jpeg = await asyncio.to_thread(compress, picture, PROOF_SIZE, kind="JPEG", max_pixels=PROOF_PIXELS)
        except BadImage as exc:
            raise ManualError(str(exc)) from None
        mark = self.repo.crypto.tag("transfer-proof", hashlib.sha256(picture).hexdigest())
        again = [d for _, d in await self.repo.store.query(REQUESTS, [("proof", "==", mark)], limit=20)
                 if d.get("status") != "rejected"]
        doc = {"user_hash": user.hash, "way": way, "status": "pending", "created_at": utcnow(), "proof": mark,
               "amount_enc": self.repo._enc(REQUESTS, rid, "amount", str(amount)),
               "sender_enc": self.repo._enc(REQUESTS, rid, "sender", sender)}
        await self.repo.store.set(REQUESTS, rid, doc)
        request = self._request(rid, doc)
        file_id = await self._tell_owners(request, user, jpeg, used_before=bool(again))
        if file_id is None and await self._withdraw(rid):  # no owner has it: no answer would come
            raise ManualError("ما قدرنا نستلم الصورة الحين، حاول مرة ثانية")
        await self.repo.store.merge(REQUESTS, rid, {"file_id": file_id or "", "again": bool(again)})
        await self.repo.log_user(user.telegram_id, "manual_topup", f"{rid} {way}")
        return request

    async def _withdraw(self, rid: str) -> bool:
        """Removes a request that didn't reach an owner. False if one answered it all the same (the
        picture arrived, only Telegram's reply was late): then it stays, so it can't count twice."""
        async def fn(tx):
            doc = await tx.get(REQUESTS, rid)
            if doc is None or doc["status"] != "pending":
                return False
            tx.merge(REQUESTS, rid, {"status": "unsent"})
            return True

        if not await self.repo.store.run_transaction(fn):
            return False
        await self.repo.store.delete(REQUESTS, rid)
        return True

    # -- the owner's side -----------------------------------------------------------------
    def caption(self, request: Request, user, used_before: bool = False) -> str:
        name = (user.first_name if user else "") or "?"
        return (f"🏦 <b>تحويل جديد عن طريق {esc(request.title)}</b>\n\n"
                f"المبلغ: <b>{self.money(request.amount)}</b>\n"
                f"اسم المحوّل: {esc(request.sender)}\n"
                f"العميل: {esc(name)} (<code>{user.telegram_id if user else '?'}</code>)\n"
                f"الوقت: {when(request.created_at)}\n\n"
                + ("🔴 <b>نفس الصورة انرسلت في طلب قبل هذا</b>\n" if used_before else "")
                + "⚠️ اقبل بعد ما تشوف المبلغ في حسابك، الصورة وحدها ما تكفي.")

    @staticmethod
    def buttons(rid: str) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([[InlineKeyboardButton("✅ وصل، أضف الرصيد", callback_data=f"mp:a:{rid}"),
                                      InlineKeyboardButton("❌ رفض", callback_data=f"mp:r:{rid}")]])

    async def _tell_owners(self, request: Request, user, picture, used_before: bool = False,
                           only: int | None = None) -> str | None:
        """Telegram's id of the picture, or None if no owner got it. picture: bytes, or that id."""
        file_id = None
        for owner_id in ([only] if only else self.settings.owner_ids):
            try:
                message = await self.app.bot.send_photo(owner_id, file_id or picture,
                                                        caption=self.caption(request, user, used_before),
                                                        parse_mode="HTML", reply_markup=self.buttons(request.id),
                                                        read_timeout=30, write_timeout=30)
                file_id = file_id or (message.photo[-1].file_id if message.photo else "")
            except Exception as exc:
                log.warning("Could not send a transfer to owner %s: %s", owner_id, type(exc).__name__)
        return file_id

    async def send_again(self, rid: str, owner_id: int) -> bool:
        """A waiting request once more in the owner's chat, with its buttons."""
        doc = await self.repo.store.get(REQUESTS, rid) if REQUEST_ID.fullmatch(rid or "") else None
        if not doc or doc["status"] != "pending" or not doc.get("file_id"):
            return False
        user = await self.repo.get_user_by_hash(doc["user_hash"])
        return await self._tell_owners(self._request(rid, doc), user, doc["file_id"], bool(doc.get("again")),
                                       only=owner_id) is not None

    async def decide(self, rid: str, approve: bool, owner_id: int) -> tuple[Request, Decimal] | None:
        """(request, the wallet's balance), or None if it was decided before. Approving adds the
        amount in the same step that closes the request, so it can't be added twice."""
        async def fn(tx):
            doc = await tx.get(REQUESTS, rid)
            if doc is None or doc["status"] != "pending":
                return None
            uhash = doc["user_hash"]
            user = await tx.get(USERS, uhash)
            if user is None:
                return None
            request = self._request(rid, doc)
            balance = to_decimal(self.repo._dec(USERS, uhash, "balance", user.get("balance_enc"), "0"))
            if approve:
                balance += request.amount
                tx.merge(USERS, uhash, {"balance_enc": self.repo._enc(USERS, uhash, "balance", str(balance))})
                entry = f"manual_{rid}"
                tx.set(LEDGER, entry, self.repo._ledger_doc(entry, uhash, "owner_credit", request.amount, balance,
                                                            rid, f"تحويل عن طريق {request.title}", str(owner_id)))
            patch = {"status": "approved" if approve else "rejected", "decided_at": utcnow(),
                     "decided_by": self.repo.user_hash(owner_id)}
            tx.merge(REQUESTS, rid, patch)
            return self._request(rid, {**doc, **patch}), balance

        return await self.repo.store.run_transaction(fn)
