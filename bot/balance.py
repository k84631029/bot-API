"""🎟️ Balance codes: wallet credit sold as a code, to keep or to give.

A customer buys one in the store (card or wallet) like any of the owner's own
products: its value is fixed by the owner (10, 25, 50, 100 by default), it costs
exactly its value and never expires. Whoever has the code tops up their wallet
with it once, from the bot ("🎟️ شحن بكود") or from the website; the buyer is
told when it is used. The owner can also make codes from the panel (prizes,
selling them elsewhere) and stop any code that was not used yet.

Codes are stored encrypted, one document each, keyed by a keyed hash of the
code, so a code is found without being stored in the clear. Using a code and
crediting the wallet happen in one transaction: a code can never be used twice.
Five wrong codes in a row lock the customer out of codes for 15 minutes.
"""
from __future__ import annotations

import re
import secrets
import time
from datetime import timedelta
from decimal import Decimal

from .money import to_decimal
from .own import BAL_BASE, OwnProduct, is_balance_id  # noqa: F401  (is_balance_id: for callers)
from .repo import LEDGER, USERS, InsufficientFunds, Repo, UserNotFound, utcnow
from .store import Tx, new_id

BAL_CODES = "balance_codes"
CODE_TRIES = "code_tries"
CATEGORY = "أكواد الرصيد"
DEFAULT_VALUES = (10, 25, 50, 100)
MAX_VALUE = 10_000
MAX_VALUES = 8
MAX_GENERATE = 500
MAX_FAILS = 5
LOCK = timedelta(minutes=15)
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # no 0/O, 1/I/L: easy to read out and type
PREFIX = "TR"
GROUPS, GROUP = 3, 4                                 # TR-XXXX-XXXX-XXXX: 60 random bits
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


class RedeemError(Exception):
    """A message for the customer."""


class RedeemLocked(RedeemError):
    pass


def value_of(product_id: int) -> int:
    return int(product_id) - BAL_BASE


def new_code() -> str:
    body = "".join(secrets.choice(ALPHABET) for _ in range(GROUPS * GROUP))
    return "-".join([PREFIX] + [body[i:i + GROUP] for i in range(0, len(body), GROUP)])


def normalize(raw: str) -> str:
    """Whatever the customer typed or pasted → TRXXXXXXXXXXXX (or "" if it can't be a code)."""
    s = re.sub(r"[^A-Z0-9]", "", (raw or "").translate(_AR_DIGITS).upper())
    if len(s) == GROUPS * GROUP:
        s = PREFIX + s
    return s if len(s) == len(PREFIX) + GROUPS * GROUP and s.startswith(PREFIX) else ""


def pretty(norm: str) -> str:
    body = norm[len(PREFIX):]
    return "-".join([PREFIX] + [body[i:i + GROUP] for i in range(0, len(body), GROUP)])


def masked(code: str) -> str:
    """TR-AB••-••••-WXYZ: enough to recognise it in a list or a message."""
    parts = code.split("-")
    if len(parts) != GROUPS + 1:
        return "••••"
    return "-".join([parts[0], parts[1][:2] + "••", "••••", parts[-1]])


class BalanceCodes:
    def __init__(self, repo: Repo, ttl_seconds: int = 20):
        self.repo = repo
        self.ttl = ttl_seconds
        self._conf: dict = {}
        self._loaded_at = float("-inf")
        self.send = None  # async (telegram_id, html text): tell the buyer their code was used

    # -- the owner's settings ---------------------------------------------------------
    def invalidate(self) -> None:
        self._loaded_at = float("-inf")

    async def _settings(self) -> dict:
        if time.monotonic() - self._loaded_at > self.ttl:
            doc = await self.repo.get_settings()
            self._conf = {"on": bool(doc.get("balance_codes_on", True)),
                          "values": clean_values(doc.get("balance_values"), DEFAULT_VALUES)}
            self._loaded_at = time.monotonic()
        return self._conf

    async def enabled(self) -> bool:
        return (await self._settings())["on"]

    async def values(self) -> list[int]:
        return list((await self._settings())["values"])

    async def set_enabled(self, on: bool) -> None:
        await self.repo.update_settings(balance_codes_on=bool(on))
        self.invalidate()

    async def set_values(self, values: list[int]) -> None:
        await self.repo.update_settings(balance_values=list(values))
        self.invalidate()

    # -- as products in the store and the bot -----------------------------------------
    def item(self, value: int, active: bool) -> OwnProduct:
        price = Decimal(value)
        return OwnProduct(id=BAL_BASE + value, name=f"كود رصيد {value}", category=CATEGORY, price=price,
                          cost=price, kind="balance", fields=(), active=active, stock=-1)

    async def items(self) -> dict[int, OwnProduct]:
        conf = await self._settings()
        return {BAL_BASE + v: self.item(v, conf["on"]) for v in conf["values"]}

    async def get(self, product_id: int) -> OwnProduct | None:
        """Any value ever sold (old orders keep a name); for sale only while listed and on."""
        value = value_of(product_id)
        if not 0 < value <= MAX_VALUE:
            return None
        conf = await self._settings()
        return self.item(value, conf["on"] and value in conf["values"])

    # -- making codes -----------------------------------------------------------------
    async def _put(self, value: Decimal, fields: dict) -> str:
        for _ in range(10):  # a clash of 60 random bits: practically never, but never overwrite
            code = new_code()
            key = self.repo.crypto.tag("balcode", normalize(code))

            async def put(tx: Tx, key=key, code=code):
                if await tx.get(BAL_CODES, key):
                    return False
                tx.set(BAL_CODES, key, {"value": str(value), "status": "active", "created_at": utcnow(),
                                        "code_enc": self.repo._enc(BAL_CODES, key, "code", code), **fields})
                return True

            if await self.repo.store.run_transaction(put):
                return code
        raise RuntimeError("could not make a unique code")

    async def issue(self, order) -> str:
        """The code for a store order; the same one again if asked twice (a retry)."""
        mine = await self.repo.store.query(BAL_CODES, [("order_uuid", "==", order.uuid)], limit=1)
        if mine:
            doc_id, d = mine[0]
            return self.repo._dec(BAL_CODES, doc_id, "code", d.get("code_enc"))
        value = Decimal(value_of(order.product_id)) * max(1, int(order.qty or 1))
        return await self._put(value, {"source": "sold", "order_uuid": order.uuid, "buyer_hash": order.user_hash})

    async def generate(self, value: int, count: int, note: str, owner_id: int) -> tuple[str, list[str]]:
        """The owner's codes (prizes, selling elsewhere). Returns (batch id, codes)."""
        batch = new_id()[:12]
        codes = [await self._put(Decimal(value), {"source": "owner", "batch": batch, "note": note[:60],
                                                   "owner": owner_id})
                 for _ in range(max(1, min(count, MAX_GENERATE)))]
        return batch, codes

    # -- using a code -----------------------------------------------------------------
    async def locked_for(self, telegram_id: int) -> int:
        """Minutes left of the lock after too many wrong codes; 0 when free."""
        d = await self.repo.store.get(CODE_TRIES, self.repo.user_hash(telegram_id)) or {}
        until = d.get("until")
        if until and until > utcnow():
            return max(1, int((until - utcnow()).total_seconds() // 60) + 1)
        return 0

    async def _failed(self, uhash: str) -> int:
        """Count a wrong code; returns the tries left before the lock (0: locked now)."""
        async def fn(tx: Tx):
            d = await tx.get(CODE_TRIES, uhash) or {}
            fails = int(d.get("fails", 0)) + 1
            if fails >= MAX_FAILS:
                tx.set(CODE_TRIES, uhash, {"fails": 0, "until": utcnow() + LOCK})
                return 0
            tx.set(CODE_TRIES, uhash, {"fails": fails, "until": None})
            return MAX_FAILS - fails

        return await self.repo.store.run_transaction(fn)

    async def redeem(self, telegram_id: int, raw: str) -> tuple[Decimal, Decimal]:
        """Top up the wallet with a code. Returns (value, new balance); raises RedeemError."""
        if (minutes := await self.locked_for(telegram_id)):
            raise RedeemLocked(f"🔒 كثرت المحاولات الغلط. جرّب بعد {minutes} دقيقة.")
        uhash = self.repo.user_hash(telegram_id)
        norm = normalize(raw)
        key = self.repo.crypto.tag("balcode", norm) if norm else ""
        entry_id = new_id()

        async def fn(tx: Tx):
            d = await tx.get(BAL_CODES, key) if key else None
            if d is None or d.get("status") != "active":
                return None, (d or {}).get("status")
            user = await tx.get(USERS, uhash)
            if user is None:
                raise UserNotFound(telegram_id)
            if user.get("banned"):
                return None, "banned"
            value = to_decimal(d.get("value", "0"))
            balance = to_decimal(self.repo._dec(USERS, uhash, "balance", user.get("balance_enc"), "0"))
            new_balance = balance + value
            if new_balance < 0:  # never, values are positive; keeps the ledger honest anyway
                raise InsufficientFunds(balance, -value)
            tx.merge(USERS, uhash, {"balance_enc": self.repo._enc(USERS, uhash, "balance", str(new_balance))})
            tx.set(LEDGER, entry_id, self.repo._ledger_doc(entry_id, uhash, "code_redeem", value, new_balance,
                                                           key, f"كود {masked(pretty(norm))}", None))
            tx.merge(BAL_CODES, key, {"status": "used", "used_by": uhash, "used_at": utcnow()})
            return (value, new_balance, d), "ok"

        result, state = await self.repo.store.run_transaction(fn)
        if result is None:
            if state == "banned":
                raise RedeemError("حسابك موقوف.")
            left = await self._failed(uhash)
            if left == 0:
                raise RedeemLocked("🔒 كثرت المحاولات الغلط. جرّب بعد 15 دقيقة.")
            reason = {"used": "الكود مستخدم من قبل.", "disabled": "الكود موقوف."}.get(
                state, "الكود غير صحيح.")
            raise RedeemError(f"{reason} باقي لك {left} محاولات.")
        value, new_balance, d = result
        await self.repo.store.delete(CODE_TRIES, uhash)
        await self.repo.log_user(telegram_id, "code_redeem", f"{masked(pretty(norm))} +{value}")
        await self._tell_buyer(d, uhash, value)
        return value, new_balance

    async def _tell_buyer(self, d: dict, user_hash: str, value: Decimal) -> None:
        buyer = d.get("buyer_hash")
        if not buyer or buyer == user_hash or self.send is None:
            return
        user = await self.repo.get_user_by_hash(buyer)
        if user is None:
            return
        try:
            await self.send(user.telegram_id, f"🎟️ كود الرصيد اللي اشتريته (بقيمة {value}) انستخدم الحين.")
        except Exception:  # a blocked bot or a network hiccup must not undo the top-up
            pass

    # -- the owner's list -------------------------------------------------------------
    async def all(self, limit: int = 5000) -> list[dict]:
        rows = await self.repo.store.query(BAL_CODES, limit=limit)
        out = []
        for doc_id, d in rows:
            out.append({"id": doc_id, "code": self.repo._dec(BAL_CODES, doc_id, "code", d.get("code_enc")),
                        "value": to_decimal(d.get("value", "0")), "status": d.get("status", "active"),
                        "source": d.get("source", ""), "note": d.get("note", ""), "batch": d.get("batch", ""),
                        "order_uuid": d.get("order_uuid", ""), "buyer_hash": d.get("buyer_hash", ""),
                        "used_by": d.get("used_by", ""), "created_at": d.get("created_at"),
                        "used_at": d.get("used_at")})
        return sorted(out, key=lambda c: c["created_at"] or utcnow(), reverse=True)

    async def set_disabled(self, doc_id: str, disabled: bool) -> bool:
        """Stop an unused code, or let it work again. Used codes stay as they are."""
        async def fn(tx: Tx):
            d = await tx.get(BAL_CODES, doc_id)
            want, was = ("disabled", "active") if disabled else ("active", "disabled")
            if not d or d.get("status") != was:
                return False
            tx.merge(BAL_CODES, doc_id, {"status": want})
            return True

        return bool(await self.repo.store.run_transaction(fn))


def clean_values(raw, default=()) -> list[int]:
    """The owner's values: whole numbers 1..MAX_VALUE, no repeats, smallest first."""
    out = set()
    for v in (raw if isinstance(raw, (list, tuple)) else re.split(r"[\s,،]+", str(raw or ""))):
        try:
            n = int(str(v).translate(_AR_DIGITS).strip())
        except ValueError:
            continue
        if 0 < n <= MAX_VALUE:
            out.add(n)
    return sorted(out)[:MAX_VALUES] or list(default)
