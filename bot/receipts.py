"""Receipt numbers, and checking that a receipt is real.

Every payment from now on gets a receipt number: 12 random digits (never in
sequence, so nobody can guess someone else's, and nobody can count the store's
sales). One number per payment: a website cart (all its orders share it), a
wallet top-up, an order made in the bot. Older payments keep their old short code.

Anyone can check a number on the public page (/v) for a while after the payment
(10 hours unless the owner changes it): they see when, how much, how it was paid,
what was bought, its state and the player ID. They must sign in with Telegram, and
every check is written, with their account, to a log the owner reads in the panel. Wrong numbers
are limited per visitor (address and Telegram ID): 5 a minute and 20 an hour by
default; past that, every try is refused until the window passes. Log lines older
than the owner's days (30 by default) are deleted on their own, with the counters of
visitors quiet for a day; receipts and their numbers are never deleted.

Collections: receipt_numbers (number -> what it is), receipt_refs (what -> its
number, so asking twice gives the same one), verify_log (one line per check),
verify_limits (recent wrong tries per visitor).
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta

from .repo import SETTINGS, utcnow
from .store import Tx, new_id

RNUMS, RREFS, VLOG, VLIMITS = "receipt_numbers", "receipt_refs", "verify_log", "verify_limits"
KINDS = ("checkout", "topup", "order")
DEFAULTS = {"on": True, "hours": 10, "per_min": 5, "per_hour": 20, "keep_days": 30}
BOUNDS = {"hours": (1, 72), "per_min": (1, 30), "per_hour": (1, 200), "keep_days": (1, 365)}
PRUNE_BATCH = 400
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
RESULTS = {"ok": "✅ حقيقي", "expired": "⏳ منتهي", "missing": "❌ غير موجود", "blocked": "🚫 محظور مؤقتاً",
           "off": "⏸️ التحقق موقوف"}


def fmt(number: str) -> str:
    """4831 2207 9512"""
    n = str(number or "")
    return " ".join(n[i:i + 4] for i in range(0, len(n), 4))


def clean_number(raw) -> str | None:
    digits = "".join(str(raw or "").translate(_AR_DIGITS).split()).replace("-", "")
    return digits if len(digits) == 12 and digits.isdigit() else None


def clean_tg(raw) -> int | None:
    digits = "".join(str(raw or "").translate(_AR_DIGITS).split())
    return int(digits) if digits.isdigit() and 5 <= len(digits) <= 15 else None


def _as_dt(value) -> datetime | None:
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


class Receipts:
    def __init__(self, repo, runtime=None):
        self.repo = repo
        self.runtime = runtime

    @property
    def store(self):
        return self.repo.store

    # -- numbers ------------------------------------------------------------------------
    async def number_for(self, kind: str, ref: str, user_hash: str) -> str:
        """The receipt number of a payment, made the first time it is asked for."""
        ref_id = f"{kind}_{ref}"

        async def fn(tx: Tx):
            have = await tx.get(RREFS, ref_id)
            if have and have.get("number"):
                return have["number"]
            for _ in range(8):  # a clash among 900 billion numbers is all but impossible
                number = str(10 ** 11 + secrets.randbelow(9 * 10 ** 11))
                if await tx.get(RNUMS, number) is None:
                    break
            else:
                raise RuntimeError("no free receipt number")
            now = utcnow()
            tx.set(RNUMS, number, {"kind": kind, "ref": ref, "user_hash": user_hash, "created_at": now})
            tx.set(RREFS, ref_id, {"number": number, "created_at": now})
            return number

        return await self.store.run_transaction(fn)

    async def number_of(self, kind: str, ref: str) -> str:
        doc = await self.store.get(RREFS, f"{kind}_{ref}")
        return (doc or {}).get("number", "")

    async def find(self, number: str) -> dict | None:
        """What a number is: {kind, ref, user_hash, created_at}."""
        return await self.store.get(RNUMS, number) if number else None

    # -- the owner's settings -------------------------------------------------------------
    async def settings(self, fresh: bool = False) -> dict:
        if fresh or self.runtime is None:
            doc = await self.repo.get_settings()
        else:
            doc = await self.runtime.raw()
        out = dict(DEFAULTS)
        saved = doc.get("verify") or {}
        out["on"] = bool(saved.get("on", DEFAULTS["on"]))
        for key, (low, high) in BOUNDS.items():
            try:
                out[key] = max(low, min(high, int(saved.get(key, DEFAULTS[key]))))
            except (TypeError, ValueError):
                pass
        return out

    async def save_settings(self, on: bool, hours: int, per_min: int, per_hour: int,
                            keep_days: int = DEFAULTS["keep_days"]) -> None:
        values = {"on": bool(on)}
        for key, raw in (("hours", hours), ("per_min", per_min), ("per_hour", per_hour), ("keep_days", keep_days)):
            low, high = BOUNDS[key]
            values[key] = max(low, min(high, int(raw)))
        await self.store.merge(SETTINGS, "global", {"verify": values})
        if self.runtime is not None:
            self.runtime.invalidate()

    # -- wrong tries ----------------------------------------------------------------------
    @staticmethod
    def _keys(ip_tag: str, tg_id: int | None) -> list[str]:
        return [f"ip_{ip_tag}"] + ([f"tg_{tg_id}"] if tg_id else [])

    async def blocked_for(self, ip_tag: str, tg_id: int | None, limits: dict) -> int:
        """Seconds until this visitor may try again (0: now)."""
        now = utcnow()
        wait = 0
        for key in self._keys(ip_tag, tg_id):
            doc = await self.store.get(VLIMITS, key) or {}
            fails = [t for t in (_as_dt(x) for x in doc.get("fails") or []) if t and now - t < timedelta(hours=1)]
            minute = [t for t in fails if now - t < timedelta(minutes=1)]
            if len(minute) >= limits["per_min"]:
                wait = max(wait, int(60 - (now - min(minute)).total_seconds()) + 1)
            if len(fails) >= limits["per_hour"]:
                wait = max(wait, int(3600 - (now - min(fails)).total_seconds()) + 1)
        return wait

    async def note_fail(self, ip_tag: str, tg_id: int | None) -> None:
        now = utcnow()
        for key in self._keys(ip_tag, tg_id):

            async def fn(tx: Tx, key=key):
                doc = await tx.get(VLIMITS, key) or {}
                fails = [t for t in (_as_dt(x) for x in doc.get("fails") or []) if t and now - t < timedelta(hours=1)]
                fails = (fails + [now])[-200:]
                tx.set(VLIMITS, key, {"fails": fails, "last": now})

            await self.store.run_transaction(fn)

    async def blocks(self, limits: dict) -> list[dict]:
        """Visitors refused right now: {key, kind ("ip"|"tg"), who, fails, wait}."""
        out = []
        since = utcnow() - timedelta(hours=1)
        for key, doc in await self.store.query(VLIMITS, [("last", ">=", since)], limit=200):
            ip_tag, tg = (key[3:], None) if key.startswith("ip_") else ("-", int(key[3:]))
            wait = await self.blocked_for(ip_tag, tg, limits) if tg else await self.blocked_for(key[3:], None, limits)
            if wait:
                out.append({"key": key, "kind": key[:2], "who": key[3:], "wait": wait,
                            "fails": len(doc.get("fails") or [])})
        return out

    async def unblock(self, key: str) -> None:
        if key.startswith(("ip_", "tg_")):
            await self.store.delete(VLIMITS, key)

    # -- the log --------------------------------------------------------------------------
    async def log(self, *, number: str, tg_id: int | None, signed_in: int | None, ip_tag: str,
                  result: str) -> None:
        await self.store.set(VLOG, new_id(), {
            "at": utcnow(), "number": number or "", "tg_id": tg_id or 0, "signed_in": signed_in or 0,
            "ip": ip_tag, "result": result})

    async def recent(self, limit: int = 200) -> list[dict]:
        rows = await self.store.query(VLOG, [], order_by="at", descending=True, limit=limit)
        return [d for _, d in rows]

    # -- cleaning up ----------------------------------------------------------------------
    async def prune(self) -> tuple[int, int]:
        """Delete log lines older than the owner's days, and the wrong-number counters of
        visitors quiet for a day. Receipts and their numbers stay. Returns (lines, counters)."""
        st = await self.settings(fresh=True)
        now = utcnow()
        lines = counters = 0
        for _ in range(10):  # a bounded run; the next one goes on
            old = await self.store.query(VLOG, [("at", "<", now - timedelta(days=st["keep_days"]))],
                                         limit=PRUNE_BATCH)
            for doc_id, _doc in old:
                await self.store.delete(VLOG, doc_id)
            lines += len(old)
            if len(old) < PRUNE_BATCH:
                break
        for doc_id, _doc in await self.store.query(VLIMITS, [("last", "<", now - timedelta(days=1))],
                                                   limit=PRUNE_BATCH):
            await self.store.delete(VLIMITS, doc_id)
            counters += 1
        return lines, counters
