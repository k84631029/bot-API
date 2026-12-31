"""How long each pack really takes to arrive: from the order's payment to its completion, over the
pack's last completed orders. The pages say it beside the price («غالباً يوصل خلال دقيقة») and in the
pack's details; a pack with too few orders shows no time.

An order already keeps both moments (created_at, and updated_at, which stays at its completion), so
nothing is added to an order and none is touched. Once an hour refresh() reads the orders that changed
since the last time and keeps, in one small document, each pack's last durations; the pages use the
copy in memory. No customer, player ID or amount is read into it.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta

from .repo import ORDERS, utcnow

log = logging.getLogger(__name__)

TIMES, DOC = "delivery_times", "all"
KEEP = 20                       # a pack's last completed orders
SHOW_FROM = 5                   # its time shows from this many
WINDOW = timedelta(days=30)     # older orders say nothing about today
SETTLE = timedelta(minutes=2)   # leave the last moments to the next time: an order may still be on its way in
PAGE, PAGES = 500, 10           # how much one refresh may read (the first one goes back over WINDOW)
SLOW = 300                      # longer than this and the page doesn't call it instant


def within(secs: int) -> str:
    """«خلال دقيقة»: the time in words, always rounded up, so it never promises less than it takes."""
    if secs <= 10:
        return "خلال ثواني"
    if secs <= 30:
        return "خلال 30 ثانية"
    minutes = -(-secs // 60)
    if minutes > 10:
        minutes = -(-minutes // 5) * 5
    if minutes < 60:
        return "خلال " + _count(minutes, "دقيقة", "دقيقتين", "دقائق")
    hours = -(-secs // 3600)
    if hours < 24:
        return "خلال " + _count(hours, "ساعة", "ساعتين", "ساعات")
    return "خلال " + _count(-(-secs // 86400), "يوم", "يومين", "أيام")


def _count(n: int, one: str, two: str, few: str) -> str:
    if n <= 2:
        return one if n == 1 else two
    return f"{n} {few if n <= 10 else one}"


def typical(durations: list[int]) -> int | None:
    """The time that covers four orders out of five (seconds), or None with too few to say."""
    n = len(durations)
    return sorted(durations)[(4 * n + 4) // 5 - 1] if n >= SHOW_FROM else None


class DeliveryTimes:
    def __init__(self, repo):
        self.repo = repo
        self._rows: dict[int, list[tuple[int, int]]] | None = None  # pack -> [(completed at, seconds)], oldest first
        self._retry = 0.0

    @staticmethod
    def _parse(doc: dict | None) -> dict[int, list[tuple[int, int]]]:
        saved = json.loads((doc or {}).get("rows") or "{}")
        return {int(pid): [(int(at), int(secs)) for at, secs in rows] for pid, rows in saved.items()}

    async def secs(self, product_id: int) -> int | None:
        """What the pages show for a pack, in seconds; None: nothing to show. Never in the way of a page."""
        if self._rows is None:  # just started: what was kept, read once
            if time.monotonic() < self._retry:
                return None
            self._retry = time.monotonic() + 60
            try:
                self._rows = self._parse(await self.repo.store.get(TIMES, DOC))
            except Exception:
                log.exception("Could not read the delivery times")
                return None
        since = (utcnow() - WINDOW).timestamp()
        return typical([secs for at, secs in self._rows.get(product_id, ()) if at >= since])

    async def refresh(self) -> int:
        """Adds the orders completed since the last time; returns how many."""
        doc = await self.repo.store.get(TIMES, DOC)
        rows, now = self._parse(doc), utcnow()
        end = now - SETTLE
        start = max((doc or {}).get("upto") or end - WINDOW, end - WINDOW)
        added = read = 0
        for _ in range(PAGES):
            if start >= end:
                break
            got = await self.repo.store.query(ORDERS, [("updated_at", ">=", start), ("updated_at", "<", end)],
                                              order_by="updated_at", limit=PAGE)
            read += len(got)
            stop = end
            if len(got) == PAGE:  # more to come: the last moment is read whole the next time round
                stop = max(got[-1][1]["updated_at"], start + timedelta(microseconds=1))
            for _, d in got:
                if d["updated_at"] < stop and self._add(rows, d):
                    added += 1
            start = stop
        if read:  # nothing new: nothing written
            since = (now - WINDOW).timestamp()
            rows = {pid: kept for pid, r in rows.items() if (kept := [x for x in r if x[0] >= since][-KEEP:])}
            await self.repo.store.set(TIMES, DOC, {"upto": start, "rows": json.dumps(rows, separators=(",", ":"))})
        self._rows = rows
        return added

    @staticmethod
    def _add(rows: dict[int, list[tuple[int, int]]], d: dict) -> bool:
        began, done = d.get("created_at"), d.get("updated_at")
        if d.get("status") != "accept" or not isinstance(began, datetime):
            return False
        took = max(0, round((done - began).total_seconds()))
        rows.setdefault(int(d["product_id"]), []).append((int(done.timestamp()), took))
        return True
