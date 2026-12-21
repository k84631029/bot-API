"""PUBG player names behind IDs (the provider's checkName), kept in our own store for a while so
the provider is not asked about the same ID again and again: a name found is kept 24 hours, "no
player with this ID" 30 minutes, and when the provider could not answer nothing is kept (the next
try asks again). One book for the bot and the store.

On the website only the «تحقق من الاسم» button in the order sheet asks the provider; the cart,
checkout, the payment page and saved IDs show only what the book has (known_name). In the bot the
order confirmation asks. An order keeps the name it was paid with (orders.player_name): «طلباتي»,
the receipt and the receipt check read it from the order, never from here or the provider.

What the provider is sent: the game ("pubgm"), the ID and our API token; nothing about the customer.

Who may make us ask the provider (an answer the book already has is free, for anyone):
  - signed-in customers only: a visitor who is not signed in sees only names the book has;
  - each account: PER_HOUR asks an hour, the button and the bot together (an ask the provider
    did not answer, or the store's limit stopped, is given back); and once BAD_PER_HOUR of
    its asks found no player, none more for that hour (someone trying random IDs gets most of them
    wrong); the owner gets a message about it, once an hour;
  - the whole store: at most STORE_PER_MINUTE a minute and STORE_PER_HOUR an hour.
Past any of these the answer is just "no name": orders and sales go on as when the provider is down.
The IDs asked are never logged.
"""
from __future__ import annotations

import logging
import time
from collections import deque
from datetime import timedelta
from typing import Awaitable, Callable

from .repo import Repo, utcnow

log = logging.getLogger(__name__)

NAMES = "player_names"   # {tag}: found, name_enc, at, expire_at
CHECKS = "name_checks"   # {user hash}: hour_start, hour_count, hour_bad, warned, expire_at
FOUND_FOR = timedelta(hours=24)
UNKNOWN_FOR = timedelta(minutes=30)
PER_HOUR = 10
BAD_PER_HOUR = 5
STORE_PER_MINUTE = 30
STORE_PER_HOUR = 300
_MEMORY_SECONDS = 600  # the last answers also stay in memory, so a cart's refresh reads nothing


class NameBook:
    def __init__(self, repo: Repo, api, alert: Callable[[str], Awaitable[None]] | None = None):
        self.repo = repo
        self.api = api
        self.alert = alert                                   # a message to the owner
        self._mem: dict[str, tuple[float, bool, str]] = {}  # tag -> (until, found, name)
        self._asked: deque[float] = deque()                 # when the provider was asked, this hour

    def _tag(self, game: str, player_id: str) -> str:
        return self.repo.crypto.tag("player_name", f"{game}:{player_id}")

    # -- the book ----------------------------------------------------------------------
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
        ("found", name) | ("unknown", "") | ("down", "") | ("busy", "") (the store's limit)."""
        now = time.monotonic()
        while self._asked and now - self._asked[0] > 3600:
            self._asked.popleft()
        if (len(self._asked) >= STORE_PER_HOUR
                or sum(1 for at in self._asked if now - at <= 60) >= STORE_PER_MINUTE):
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

    def _remember(self, tag: str, found: bool, name: str, seconds: float) -> None:
        if len(self._mem) > 5000:
            self._mem.clear()
        self._mem[tag] = (time.monotonic() + max(0.0, seconds), found, name)

    # -- for a customer ----------------------------------------------------------------
    async def lookup_for(self, user_hash: str | None, player_id: str, game: str = "pubgm") -> dict:
        """The answer for one customer. What the book knows is free; otherwise, signed in only,
        one of the account's asks. {"state": found | unknown | down | busy | limit | login,
        "name", "left" (asks left this hour), "wait" (minutes, on limit), "why" (count | wrong)}."""
        known = await self.known(player_id, game)
        if known is not None:
            out = {"state": known[0], "name": known[1]}
            if user_hash:
                out["left"] = await self.checks_left(user_hash)
            return out
        if not user_hash:
            return {"state": "login", "name": ""}
        ok, left, wait, why = await self._take(user_hash)
        if not ok:
            return {"state": "limit", "name": "", "wait": wait, "why": why}
        try:
            state, name = await self.ask(player_id, game)
        except Exception:
            await self._give_back(user_hash)
            raise
        if state in ("down", "busy"):  # no answer (the provider, or the store's limit): not counted
            await self._give_back(user_hash)
            left = await self.checks_left(user_hash)
        elif state == "unknown":
            await self._wrong(user_hash)
            left = await self.checks_left(user_hash)
        return {"state": state, "name": name, "left": left}

    async def known_name(self, player_id: str, game: str = "pubgm") -> str:
        """The name the book has ("" when none): the website's cart, checkout and saved IDs. Never
        asks the provider; never in the way of an order."""
        try:
            known = await self.known(player_id, game)
        except Exception:
            log.exception("Player name read failed")
            return ""
        return known[1] if known and known[0] == "found" else ""

    async def name_for(self, user_hash: str | None, player_id: str, game: str = "pubgm") -> str:
        """Just the name ("" when there is none to show), asking the provider if need be (one of the
        account's asks): the bot's order confirmation. Never in the way of an order."""
        try:
            r = await self.lookup_for(user_hash, player_id, game)
        except Exception:
            log.exception("Player name lookup failed")
            return ""
        return r["name"] if r["state"] == "found" else ""

    # -- each account's allowance ------------------------------------------------------
    @staticmethod
    def _hour(doc: dict, now) -> tuple:
        start = doc.get("hour_start")
        if not start or now - start >= timedelta(hours=1):
            return now, 0, 0, False
        return start, int(doc.get("hour_count", 0)), int(doc.get("hour_bad", 0)), bool(doc.get("warned"))

    async def _take(self, user_hash: str) -> tuple[bool, int, int, str]:
        """One ask for this account: (allowed, asks left this hour, minutes to wait, why not)."""
        now = utcnow()

        async def fn(tx):
            start, count, bad, warned = self._hour(await tx.get(CHECKS, user_hash) or {}, now)
            wait = max(1, int((start + timedelta(hours=1) - now).total_seconds() // 60) + 1)
            if bad >= BAD_PER_HOUR:
                return False, 0, wait, "wrong"
            if count >= PER_HOUR:
                return False, 0, wait, "count"
            tx.set(CHECKS, user_hash, {"hour_start": start, "hour_count": count + 1, "hour_bad": bad,
                                       "warned": warned, "expire_at": start + timedelta(hours=2)})
            return True, PER_HOUR - count - 1, 0, ""

        return await self.repo.store.run_transaction(fn)

    async def _give_back(self, user_hash: str) -> None:
        """An ask that got no answer: the account has it again (within the same hour)."""
        now = utcnow()

        async def fn(tx):
            doc = await tx.get(CHECKS, user_hash) or {}
            start, count, bad, warned = self._hour(doc, now)
            if count <= 0 or start != doc.get("hour_start"):
                return  # a new hour began meanwhile: nothing to give back
            tx.set(CHECKS, user_hash, {"hour_start": start, "hour_count": count - 1, "hour_bad": bad,
                                       "warned": warned, "expire_at": start + timedelta(hours=2)})

        try:
            await self.repo.store.run_transaction(fn)
        except Exception:
            log.exception("Could not give a name check back")

    async def _wrong(self, user_hash: str) -> None:
        """An ask that found no player; the BAD_PER_HOUR-th stops the account's asks for the hour
        and tells the owner (once an hour)."""
        now = utcnow()

        async def fn(tx):
            start, count, bad, warned = self._hour(await tx.get(CHECKS, user_hash) or {}, now)
            bad += 1
            tell = bad >= BAD_PER_HOUR and not warned
            tx.set(CHECKS, user_hash, {"hour_start": start, "hour_count": count, "hour_bad": bad,
                                       "warned": warned or tell, "expire_at": start + timedelta(hours=2)})
            return tell

        if await self.repo.store.run_transaction(fn) and self.alert is not None:
            await self._tell_owner(user_hash)

    async def _tell_owner(self, user_hash: str) -> None:
        try:
            user = await self.repo.get_user_by_hash(user_hash)
            who = "حساب"
            if user is not None:
                who = ((user.first_name or "-") + (f" (@{user.username})" if user.username else "")
                       + f" · 🆔 {user.telegram_id}")
            await self.alert(f"🔍 {who}\nجرّب {BAD_PER_HOUR} آيديات ما لها لاعب في أقل من ساعة.\n"
                             "وقفنا له «تحقق من الاسم» لين تخلص الساعة، والشراء شغّال له عادي.")
        except Exception:
            log.exception("Could not tell the owner about name checks")

    async def checks_left(self, user_hash: str) -> int:
        start, count, bad, _ = self._hour(await self.repo.store.get(CHECKS, user_hash) or {}, utcnow())
        return 0 if bad >= BAD_PER_HOUR else max(0, PER_HOUR - count)
