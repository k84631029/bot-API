"""The owner's own Telegram account, signed in on the server (TG_USER_SESSION).

It listens only to messages the account itself sends (outgoing), and only to
commands this file knows: /pu for a quick charge (see quick.py) and /بحث to look
someone up (see lookup.py). It never reads other people's messages for anything
else and never sends on its own.
It refuses to start unless the signed-in account is one of OWNER_IDS.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


class TelethonChat:
    """quick.Chat over a Telethon client."""

    def __init__(self, client, me_id: int = 0):
        self.client = client
        self.me_id = me_id

    def _peer(self, chat_id: int):
        return "me" if chat_id == self.me_id else chat_id  # Saved Messages: always reachable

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

    async def send_html(self, chat_id: int, text: str) -> None:
        peer = self._peer(chat_id)
        await self._retry(lambda: self.client.send_message(peer, text, parse_mode="html", link_preview=False))

    async def edit_html(self, chat_id: int, message_id: int, text: str) -> None:
        peer = self._peer(chat_id)
        await self._retry(lambda: self.client.edit_message(peer, message_id, text, parse_mode="html",
                                                           link_preview=False))


def _seen(status) -> str:
    """Last seen, as the Telegram app would say it."""
    from telethon import types

    if isinstance(status, types.UserStatusOnline):
        return "متصل الحين"
    if isinstance(status, types.UserStatusOffline):
        from .handlers.common import when
        return when(status.was_online)
    return {types.UserStatusRecently: "مؤخراً", types.UserStatusLastWeek: "خلال أسبوع",
            types.UserStatusLastMonth: "خلال شهر"}.get(type(status), "")


class TelethonFinder:
    """lookup.Finder over the owner's Telegram account."""

    def __init__(self, client):
        self.client = client

    async def _entity(self, target):
        try:
            return await self.client.get_entity(target)
        except ValueError:
            if not isinstance(target, int):
                raise
            # an ID is known only after the account has seen it: load the chats once, then try again
            await self.client.get_dialogs(limit=300)
            return await self.client.get_entity(target)

    async def find(self, query, here=None):
        from telethon import errors, functions, types

        from .lookup import Profile

        try:
            if query.kind == "here":
                entity = here
            elif query.kind == "id":
                entity = await self._entity(int(query.value))
            else:
                entity = await self._entity(query.value)
        except errors.FloodWaitError as exc:
            return f"تيليجرام طلب انتظار {exc.seconds} ثانية قبل البحث الجاي."
        except (ValueError, TypeError, errors.RPCError):
            if query.kind == "id":
                return ("ما أقدر أجيبه برقمه، لأن حسابك ما شافه قبل (ما بينكم محادثة ولا قروب مشترك). "
                        "جرّب بمعرّفه، أو افتحه بالروابط تحت.")
            return "ما فيه حساب ولا قناة بهذا المعرّف."

        usernames = [u.username for u in (getattr(entity, "usernames", None) or []) if getattr(u, "active", True)]
        if getattr(entity, "username", None) and entity.username not in usernames:
            usernames.insert(0, entity.username)
        common = dict(verified=bool(getattr(entity, "verified", False)), scam=bool(getattr(entity, "scam", False)),
                      fake=bool(getattr(entity, "fake", False)),
                      restricted=bool(getattr(entity, "restricted", False)), usernames=usernames,
                      photo=bool(getattr(entity, "photo", None)) and not isinstance(
                          entity.photo, (types.UserProfilePhotoEmpty, types.ChatPhotoEmpty)),
                      dc=int(getattr(getattr(entity, "photo", None), "dc_id", 0) or 0))
        if isinstance(entity, types.User):
            name = " ".join(filter(None, (entity.first_name, entity.last_name)))
            bio, mutual = "", None
            try:
                full = await self.client(functions.users.GetFullUserRequest(entity))
                bio = full.full_user.about or ""
                mutual = full.full_user.common_chats_count
            except errors.RPCError:
                pass
            return Profile(id=entity.id, kind="bot" if entity.bot else "user", name=name, bio=bio,
                           phone=entity.phone or "", seen=_seen(entity.status), premium=bool(entity.premium),
                           deleted=bool(entity.deleted), contact=bool(entity.contact), common=mutual, **common)
        bio, members = "", getattr(entity, "participants_count", None)
        try:
            if isinstance(entity, types.Channel):
                full = await self.client(functions.channels.GetFullChannelRequest(entity))
            else:
                full = await self.client(functions.messages.GetFullChatRequest(entity.id))
            bio = full.full_chat.about or ""
            members = getattr(full.full_chat, "participants_count", None) or members
        except errors.RPCError:
            pass
        kind = "channel" if getattr(entity, "broadcast", False) else "group"
        marked = int(f"-100{entity.id}") if isinstance(entity, types.Channel) else -entity.id
        return Profile(id=marked, kind=kind, name=getattr(entity, "title", "") or "", bio=bio, members=members,
                       **common)


class UserBot:
    def __init__(self, api_id: int, api_hash: str, session: str, owner_ids: frozenset[int]):
        self.api_id = api_id
        self.api_hash = api_hash
        self.session = session
        self.owner_ids = owner_ids
        self.client = None
        self.me_id = 0

    async def start(self, make_quick, make_lookup=None) -> str:
        """Connect and listen. make_quick(chat, owner_id) -> QuickCharge,
        make_lookup(finder, chat, owner_id) -> Lookup.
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

        if make_lookup is not None:
            lookup = make_lookup(TelethonFinder(client), TelethonChat(client, me.id), me.id)

            from .lookup import TRIGGER

            @client.on(events.NewMessage(outgoing=True, pattern=TRIGGER))
            async def on_lookup(event) -> None:
                if event.sender_id != self.me_id:
                    return
                here = None
                if event.is_private and event.chat_id != self.me_id:
                    try:
                        here = await event.get_chat()  # /بحث alone: the person in this chat
                    except Exception:
                        here = None
                try:
                    await lookup.handle(event.chat_id, event.message.id, event.raw_text, here)
                except Exception as exc:  # say so in Saved Messages instead of staying silent
                    log.exception("/بحث failed")
                    try:
                        await client.send_message("me", f"⚠️ /بحث ما اشتغل ({type(exc).__name__}). "
                                                        "جرّبه من البوت، وأرسل سجل Render.")
                    except Exception:
                        pass

        log.info("Owner account listening for /pu and /بحث")
        return ""

    async def stop(self) -> None:
        if self.client is not None:
            try:
                await self.client.disconnect()
            except Exception:
                pass
            self.client = None
