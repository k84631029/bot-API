"""Find a Telegram ID from a @username, even for someone who never opened the bot.

The Bot API can't do that; Telegram's own protocol (MTProto) can, with an app's
api_id and api_hash from my.telegram.org. We sign in as the bot itself (its
token), never as a person, and take no updates on that connection, so the
webhook keeps getting everything as before. It connects on first use only.
"""
from __future__ import annotations

import asyncio
import logging
import re

log = logging.getLogger(__name__)

USERNAME_RE = re.compile(r"^@?([A-Za-z][A-Za-z0-9_]{3,31})$")


class ResolveError(Exception):
    """Shown to the owner in Arabic."""


def clean_username(raw: str) -> str | None:
    """"@Ahmed_1", "ahmed_1" or "t.me/ahmed_1" → "Ahmed_1"; None if it isn't a username."""
    text = (raw or "").strip()
    for prefix in ("https://", "http://"):
        text = text.removeprefix(prefix)
    text = text.removeprefix("t.me/").removeprefix("telegram.me/").split("?")[0].rstrip("/")
    match = USERNAME_RE.match(text)
    return match.group(1) if match else None


class UsernameResolver:
    def __init__(self, api_id: int, api_hash: str, bot_token: str):
        self.api_id = api_id
        self.api_hash = api_hash
        self.bot_token = bot_token
        self._client = None
        self._lock = asyncio.Lock()

    async def _connect(self):
        if self._client is not None and self._client.is_connected():
            return self._client
        from telethon import TelegramClient
        from telethon.sessions import StringSession

        client = TelegramClient(StringSession(), self.api_id, self.api_hash, receive_updates=False)
        await client.start(bot_token=self.bot_token)
        self._client = client
        return client

    async def resolve(self, username: str) -> int | None:
        """The person's Telegram ID, or None if no one has that username.
        Raises ResolveError when Telegram can't be asked right now."""
        from telethon import errors, functions

        async with self._lock:
            try:
                client = await self._connect()
                found = await client(functions.contacts.ResolveUsernameRequest(username=username))
            except (errors.UsernameNotOccupiedError, errors.UsernameInvalidError):
                return None
            except errors.FloodWaitError as exc:
                raise ResolveError(f"تيليجرام طلب الانتظار {exc.seconds} ثانية قبل البحث التالي.") from None
            except Exception as exc:
                log.warning("Username lookup failed: %s", type(exc).__name__)
                self._client = None
                raise ResolveError("ما قدرت أسأل تيليجرام الحين. جرّب بعد شوي أو استخدم الآيدي.") from None
        user_id = getattr(found.peer, "user_id", None)
        if user_id is None:  # a channel or a group, not a person
            return None
        return int(user_id)

    async def aclose(self) -> None:
        if self._client is not None:
            try:
                await self._client.disconnect()
            except Exception:
                pass
            self._client = None
