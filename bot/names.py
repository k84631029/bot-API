"""PUBG player names behind IDs (the provider's checkName), kept in our own store for a while so
the provider is not asked about the same ID again and again: a name found is kept 5 hours, "no
player with this ID" 30 minutes, and when the provider could not answer nothing is kept (the next
try asks again). One book for the bot and the store: the order confirmation, the cart, saved IDs
and the «تحقق من الاسم» button in the order sheet.

The ID is kept only as a keyed hash and the name encrypted. However many ask, the provider is
asked at most STORE_PER_MINUTE times a minute; past that the answer is "busy" and orders go on
without a name, as when the provider is down.

The button is for signed-in customers: each account may make PER_HOUR checks an hour that reach
the provider (one the book already knows costs nothing), counted in name_checks/{user hash}.
"""
from __future__ import annotations

import time
from collections import deque
from datetime import timedelta

from .repo import Repo, utcnow

NAMES = "player_names"   # {tag}: found, name_enc, at, expire_at
CHECKS = "name_checks"   # {user hash}: hour_start, hour_count, expire_at
FOUND_FOR = timedelta(hours=5)
UNKNOWN_FOR = timedelta(minutes=30)
PER_HOUR = 10
STORE_PER_MINUTE = 30
_MEMORY_SECONDS = 600  # the last answers also stay in memory, so a cart's refresh reads nothing


class NameBook:
    def __init__(self, repo: Repo, api):
        self.repo = repo
        self.api = api
        self._mem: dict[str, tuple[float, bool, str]] = {}  # tag -> (until, found, name)
        self._asked: deque[float] = deque()                 # when the provider was asked, this minute

    def _tag(self, game: str, player_id: str) -> str:
        return self.repo.crypto.tag("player_name", f"{game}:{player_id}")

    async def known(self, player_id: str, game: str = "pubgm") -> tuple[str, str] | None:
        """("found", name) or ("unknown", "") when the book has a fresh answer; None when it has none."""
        tag = self._tag(game, player_id)
        hit = self._mem.get(tag)
        if hit and hit[0] > time.monotonic():
            return ("found", hit[2]) if hit[1] else ("unknown", "")
        doc = await self.repo.store.get(NAMES, tag)
        if not doc or not doc.get("expire_at") or doc["expire_at"] <= utcnow():
            return None
        found = bool(doc.get("found"))
        name = self.repo._dec(NAMES, tag, "name", doc.get("name_enc")) if found else ""
        if found and not name:
            return None
        left = min(_MEMORY_SECONDS, (doc["expire_at"] - utcnow()).total_seconds())
        self._remember(tag, found, name, left)
        return ("found", name) if found else ("unknown", "")

    async def ask(self, player_id: str, game: str = "pubgm") -> tuple[str, str]:
        """Ask the provider (the book is not looked at) and keep the answer.
        ("found", name) | ("unknown", "") | ("down", "") | ("busy", "") (too many asks this minute)."""
        now = time.monotonic()
        while self._asked and now - self._asked[0] > 60:
            self._asked.popleft()
        if len(self._asked) >= STORE_PER_MINUTE:
            return "busy", ""
        self._asked.append(now)
        state, name = await self.api.check_name_state(game, player_id)
        if state in ("found", "unknown"):
            tag, at = self._tag(game, player_id), utcnow()
            keep = FOUND_FOR if state == "found" else UNKNOWN_FOR
            await self.repo.store.set(NAMES, tag, {
                "found": state == "found",
                "name_enc": self.repo._enc(NAMES, tag, "name", name) if name else None,
                "at": at, "expire_at": at + keep})
            self._remember(tag, state == "found", name, min(_MEMORY_SECONDS, keep.total_seconds()))
        return state, name

    async def lookup(self, player_id: str, game: str = "pubgm") -> tuple[str, str]:
        """The book's answer, or the provider's when the book has none."""
        return await self.known(player_id, game) or await self.ask(player_id, game)

    async def name(self, player_id: str, game: str = "pubgm") -> str:
        """Just the name ("" when there is none to show): for the cart, the bot and saved IDs."""
        try:
            state, name = await self.lookup(player_id, game)
        except Exception:  # the name is a nicety: never in the way of an order
            return ""
        return name if state == "found" else ""

    def _remember(self, tag: str, found: bool, name: str, seconds: float) -> None:
        if len(self._mem) > 5000:
            self._mem.clear()
        self._mem[tag] = (time.monotonic() + max(0.0, seconds), found, name)

    # -- the button's allowance, per account ----------------------------------------
    async def take_check(self, user_hash: str) -> tuple[bool, int, int]:
        """One check that reaches the provider for this account: (allowed, left this hour, minutes
        until the hour starts again when not allowed)."""
        now = utcnow()

        async def fn(tx):
            doc = await tx.get(CHECKS, user_hash) or {}
            start, count = doc.get("hour_start"), int(doc.get("hour_count", 0))
            if not start or now - start >= timedelta(hours=1):
                start, count = now, 0
            if count >= PER_HOUR:
                wait = max(1, int((start + timedelta(hours=1) - now).total_seconds() // 60) + 1)
                return False, 0, wait
            tx.set(CHECKS, user_hash, {"hour_start": start, "hour_count": count + 1,
                                       "expire_at": start + timedelta(hours=2)})
            return True, PER_HOUR - count - 1, 0

        return await self.repo.store.run_transaction(fn)

    async def checks_left(self, user_hash: str) -> int:
        doc = await self.repo.store.get(CHECKS, user_hash) or {}
        start = doc.get("hour_start")
        if not start or utcnow() - start >= timedelta(hours=1):
            return PER_HOUR
        return max(0, PER_HOUR - int(doc.get("hour_count", 0)))
