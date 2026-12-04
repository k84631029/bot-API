"""Telegram rich messages (Bot API 10.1+: tables, headings, collapsible
sections), sent as HTML. python-telegram-bot 22.8 knows Bot API up to 10.0, so
the call goes through Bot.do_api_request. If Telegram refuses it (an old app on
the owner's side never reaches the server, but an API change could), the same
information goes out as an ordinary message instead, so nothing is lost.

Used for the owner only: customers' apps may be too old for rich messages.
"""
from __future__ import annotations

import html
import logging
import warnings

from telegram import InlineKeyboardMarkup
from telegram.error import TelegramError
from telegram.warnings import PTBUserWarning

log = logging.getLogger(__name__)
# PTB suggests Bot.edit_message_text for "editMessageText", but that method
# can't carry rich_message yet; going through do_api_request is on purpose.
warnings.filterwarnings("ignore", message=r"Please use 'Bot\.editMessageText' instead of",
                        category=PTBUserWarning)
MAX_LENGTH = 32000  # Telegram allows 32768 characters


def esc(value) -> str:
    """Text for rich HTML. Only a few named entities are allowed there, and
    html.escape uses only those plus numeric ones."""
    return html.escape(str(value), quote=True)


def table(header: list[str], rows: list[list[str]], caption: str = "") -> str:
    """Cells are already-escaped inline HTML. An all-empty header is left out."""
    head = ("<tr>" + "".join(f"<th>{h}</th>" for h in header) + "</tr>") if any(header) else ""
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    cap = f"<caption>{caption}</caption>" if caption else ""
    return f"<table bordered striped compact>{cap}{head}{body}</table>"


async def send_rich(bot, chat_id: int, rich_html: str, fallback_html: str,
                    reply_markup: InlineKeyboardMarkup | None = None,
                    fallback_markup: InlineKeyboardMarkup | None = None) -> bool:
    """Send a rich message; on any refusal send `fallback_html` as a normal
    HTML message (with `fallback_markup` if given). Returns True if the rich
    version was delivered."""
    params: dict = {"chat_id": chat_id,
                    "rich_message": {"html": rich_html[:MAX_LENGTH], "is_rtl": True}}
    if reply_markup is not None:
        params["reply_markup"] = reply_markup
    try:
        await bot.do_api_request("sendRichMessage", api_kwargs=params)
        return True
    except TelegramError as exc:
        log.warning("Rich message refused, sending plain text: %s", exc)
    await bot.send_message(chat_id, fallback_html[:4096], parse_mode="HTML",
                           reply_markup=fallback_markup or reply_markup)
    return False


async def edit_rich(bot, chat_id: int, message_id: int, rich_html: str,
                    reply_markup: InlineKeyboardMarkup | None = None) -> bool:
    """Replace a message with a rich one in place (page turns). False if Telegram
    refuses, so the caller can send a new message instead."""
    params: dict = {"chat_id": chat_id, "message_id": message_id,
                    "rich_message": {"html": rich_html[:MAX_LENGTH], "is_rtl": True}}
    if reply_markup is not None:
        params["reply_markup"] = reply_markup
    try:
        await bot.do_api_request("editMessageText", api_kwargs=params)
        return True
    except TelegramError as exc:
        if "not modified" in str(exc).lower():
            return True  # "🔄 تحديث" with nothing new: the screen is already right
        log.info("Rich edit refused, sending a new message: %s", exc)
        return False
