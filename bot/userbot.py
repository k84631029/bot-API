"""The owner's own Telegram account, signed in on the server (TG_USER_SESSION).

It listens only to messages the account itself sends (outgoing), and only to
commands this file knows: /pu for a quick charge (see quick.py). It never
reads other people's messages for anything else and never sends on its own.
It refuses to start unless the signed-in account is one of OWNER_IDS.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


class TelethonChat:
    """quick.Chat over a Telethon client."""

    def __init__(self, client):
        self.client = client

    async def _retry(self, call):
        """After a restart Telethon may not know the chat yet: load the recent chats once."""
        try:
            return await call()
        except ValueError:
            await self.client.get_dialogs(limit=200)
            return await call()

    async def edit(self, chat_id: int, message_id: int, text: str) -> None:
        await self._retry(lambda: self.client.edit_message(chat_id, message_id, text))

    async def send(self, chat_id: int, text: str) -> None:
        await self._retry(lambda: self.client.send_message(chat_id, text))

    async def delete(self, chat_id: int, message_id: int) -> None:
        await self._retry(lambda: self.client.delete_messages(chat_id, [message_id], revoke=True))


class UserBot:
    def __init__(self, api_id: int, api_hash: str, session: str, owner_ids: frozenset[int]):
        self.api_id = api_id
        self.api_hash = api_hash
        self.session = session
        self.owner_ids = owner_ids
        self.client = None
        self.me_id = 0

    async def start(self, make_quick) -> str:
        """Connect and listen. make_quick(chat, owner_id) -> QuickCharge.
        Returns "" when listening, else why not (for the owner)."""
        from telethon import TelegramClient, events
        from telethon.sessions import StringSession

        client = TelegramClient(StringSession(self.session), self.api_id, self.api_hash)
        client.parse_mode = None  # our texts are sent as written
        await client.connect()
        if not await client.is_user_authorized():
            await client.disconnect()
            return "الجلسة TG_USER_SESSION منتهية أو غلط. سوّ جلسة جديدة."
        me = await client.get_me()
        if me.id not in self.owner_ids:
            await client.disconnect()
            return "الجلسة TG_USER_SESSION لحساب مو من المالكين (OWNER_IDS)، فما شغّلتها."
        self.client, self.me_id = client, me.id
        quick = make_quick(TelethonChat(client), me.id)

        @client.on(events.NewMessage(outgoing=True, pattern=r"(?i)^/pu(@\w+)?(\s|$)"))
        async def on_quick(event) -> None:
            if event.sender_id != self.me_id:  # belt and braces: only this account
                return
            name = ""
            try:
                chat = await event.get_chat()
                name = getattr(chat, "title", None) or " ".join(
                    filter(None, (getattr(chat, "first_name", ""), getattr(chat, "last_name", "")))) or ""
                if getattr(chat, "username", None):
                    name += f" (@{chat.username})"
            except Exception:
                pass
            await quick.handle(event.chat_id, event.message.id, event.raw_text, name)

        log.info("Owner account listening for /pu")
        return ""

    async def stop(self) -> None:
        if self.client is not None:
            try:
                await self.client.disconnect()
            except Exception:
                pass
            self.client = None
