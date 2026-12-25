"""⭐ Ratings: one per completed order, from the customer who placed it, final once sent.

A rating belongs to the product (the pack) that was bought; a game's rating, shown under its name
on its page, is the sum of its products' ratings. With 3 stars or less the customer may add a short
note that only the owner reads (kept encrypted, like the rest of a customer's words), and 1 or 2
stars tell the owner at once.

Kept in three places, written in one transaction:
  orders/<uuid>            "rating" and "rated_at" (so a page shows it without another read)
  ratings/<uuid>           the rating itself: product, stars, time, who (hash), the note
  rating_totals/<pid>      count, sum and how many of each star, per product
"""
from __future__ import annotations

import logging
import re
import time

from .repo import ORDERS, utcnow

log = logging.getLogger(__name__)

RATINGS, TOTALS = "ratings", "rating_totals"
SHOW_FROM = 5   # a game's rating shows from this many ratings
NOTE_UPTO = 3   # 3 stars or less: the customer may add a note for the owner
TELL_UPTO = 2   # 1 or 2 stars: the owner hears about it at once
NOTE_MAX = 500
TOTALS_TTL = 60  # seconds the totals are kept in memory for the pages
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]")


class RateError(Exception):
    """gone | not_yours | not_done | already | bad, with the customer's message."""

    TEXT = {"gone": "الطلب غير موجود.", "not_yours": "الطلب غير موجود.",
            "not_done": "تقدر تقيّم الطلب بعد ما يتنفذ.", "already": "قيّمت هذا الطلب قبل.",
            "bad": "اختر من نجمة إلى 5 نجوم."}

    def __init__(self, code: str):
        super().__init__(self.TEXT.get(code, code))
        self.code = code


def clean_note(raw) -> str:
    """The customer's note: plain text, at most NOTE_MAX characters, line breaks kept (at most 2 in a row)."""
    text = _CTRL.sub(" ", str(raw or "")).replace("\r\n", "\n").replace("\r", "\n")
    lines = [" ".join(line.split()) for line in text.split("\n")]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return text[:NOTE_MAX].strip()


def stars_text(n: int) -> str:
    return "★" * n + "☆" * (5 - n)


class Ratings:
    def __init__(self, repo, alert=None):
        self.repo = repo
        self.alert = alert  # async (text) -> None: a message to the owner in the bot
        self._totals: dict[int, dict] | None = None
        self._totals_at = 0.0

    # -- the customer --------------------------------------------------------------------
    async def rate(self, order_uuid: str, user_hash: str, stars: int, note: str = "") -> dict:
        """Rate a completed order of this customer's, once. Returns the rating; RateError otherwise."""
        if not isinstance(stars, int) or isinstance(stars, bool) or not 1 <= stars <= 5:
            raise RateError("bad")
        note = clean_note(note) if stars <= NOTE_UPTO else ""

        async def fn(tx):
            doc = await tx.get(ORDERS, order_uuid)
            if not doc:
                raise RateError("gone")
            if doc.get("user_hash") != user_hash:
                raise RateError("not_yours")
            if doc.get("status") != "accept":
                raise RateError("not_done")
            if doc.get("rating"):
                raise RateError("already")
            pid = int(doc["product_id"])
            total = await tx.get(TOTALS, str(pid)) or {}
            now = utcnow()
            tx.merge(ORDERS, order_uuid, {"rating": stars, "rated_at": now})
            row = {"pid": pid, "stars": stars, "at": now, "user_hash": user_hash,
                   "product_name": doc.get("product_name", "")}
            if note:
                row["note_enc"] = self.repo._enc(RATINGS, order_uuid, "note", note)
            tx.set(RATINGS, order_uuid, row)
            new = {"n": int(total.get("n") or 0) + 1, "sum": int(total.get("sum") or 0) + stars, "at": now}
            for k in range(1, 6):
                new[f"s{k}"] = int(total.get(f"s{k}") or 0) + (1 if k == stars else 0)
            tx.set(TOTALS, str(pid), new)
            return {"pid": pid, "stars": stars, "product_name": doc.get("product_name", ""),
                    "receipt_no": str(doc.get("receipt_no") or ""), "note": note}

        got = await self.repo.store.run_transaction(fn)
        self._totals = None
        if stars <= TELL_UPTO or got["note"]:
            await self._tell(order_uuid, got)
        return got

    async def add_note(self, order_uuid: str, user_hash: str, note: str) -> bool:
        """A note after the stars (3 or less, one note): only the owner reads it."""
        note = clean_note(note)
        if not note:
            return False

        async def fn(tx):
            row = await tx.get(RATINGS, order_uuid)
            if (not row or row.get("user_hash") != user_hash or int(row.get("stars") or 0) > NOTE_UPTO
                    or row.get("note_enc")):
                return None
            tx.merge(RATINGS, order_uuid, {"note_enc": self.repo._enc(RATINGS, order_uuid, "note", note)})
            return row

        row = await self.repo.store.run_transaction(fn)
        if row is None:
            return False
        order = await self.repo.get_order(order_uuid)
        await self._tell(order_uuid, {"stars": int(row.get("stars") or 0),
                                      "product_name": row.get("product_name", ""),
                                      "receipt_no": order.receipt_no if order else "", "note": note}, later=True)
        return True

    async def mine(self, order_uuid: str, user_hash: str) -> dict | None:
        """This customer's rating of the order: {"stars", "noted"}, or None."""
        row = await self.repo.store.get(RATINGS, order_uuid)
        if not row or row.get("user_hash") != user_hash:
            return None
        return {"stars": int(row.get("stars") or 0), "noted": bool(row.get("note_enc"))}

    # -- what pages show --------------------------------------------------------------------
    async def totals(self, fresh: bool = False) -> dict[int, dict]:
        """Every product's totals, kept TOTALS_TTL seconds (one small read for all the pages);
        fresh: read them now (the owner's page)."""
        if fresh or self._totals is None or time.monotonic() - self._totals_at > TOTALS_TTL:
            rows = await self.repo.store.query(TOTALS)
            self._totals = {int(i): d for i, d in rows if str(i).isdigit()}
            self._totals_at = time.monotonic()
        return self._totals

    async def summary(self, product_ids) -> tuple[float, int] | None:
        """(average, count) of these products' ratings together; None with none at all."""
        totals = await self.totals()
        n = s = 0
        for pid in product_ids:
            t = totals.get(int(pid))
            if t:
                n += int(t.get("n") or 0)
                s += int(t.get("sum") or 0)
        return (s / n, n) if n else None

    async def latest(self, limit: int = 60) -> list[dict]:
        """The newest ratings for the owner, notes read back."""
        rows = await self.repo.store.query(RATINGS, order_by="at", descending=True, limit=limit)
        out = []
        for oid, r in rows:
            try:
                note = self.repo._dec(RATINGS, oid, "note", r.get("note_enc"))
            except Exception:
                log.warning("A rating note could not be read")
                note = ""
            out.append({"order": oid, "pid": int(r.get("pid") or 0), "stars": int(r.get("stars") or 0),
                        "at": r.get("at"), "product_name": r.get("product_name", ""), "note": note})
        return out

    # -- the owner ------------------------------------------------------------------------
    async def _tell(self, order_uuid: str, got: dict, later: bool = False) -> None:
        if self.alert is None:
            return
        stars = got["stars"]
        head = (f"📝 ملاحظة من عميل على تقييم {stars} من 5" if later or (got["note"] and stars > TELL_UPTO)
                else f"⭐ تقييم منخفض: {stars} من 5")
        lines = [head, stars_text(stars), f"المنتج: {got['product_name']}",
                 f"الطلب: {got['receipt_no'] or order_uuid[:8]}"]
        if got.get("note"):
            lines.append(f"الملاحظة: {got['note']}")
        try:
            await self.alert("\n".join(lines))
        except Exception:
            log.exception("Could not tell the owner about a rating")
