"""Everything that happens, one line each, in the server log (Render → Logs):

    web 200 GET /games 14ms user=1652300694 ip=…    a page or API call on the website
    bot user=1652300694 button p:18                   a tap in the bot
    bot user=1652300694 text (10 chars)               a typed message (its text is not logged)
    act user=1652300694 order_created …               what a customer did (also kept in Firestore)
    owner 1652300694 own_create …                     what the owner did in the panel
    order 1a2b3c4d accept 60 UC 1.25                  an order's final result

Never logged: the bot's secret webhook path, query strings (login links carry
one-time tokens), cookies, form fields, and what customers type in the bot
(player IDs, balance codes): only its length.
"""
from __future__ import annotations

import logging

from tornado import netutil

log = logging.getLogger("activity")

_QUIET_OK = ("/s/", "/favicon", "/img/")  # assets: logged only when they fail


def client_ip(handler) -> str:
    """The visitor's IP for limits and logs. Render sits behind Cloudflare, which writes
    CF-Connecting-IP itself; X-Forwarded-For and X-Real-Ip pass through from the visitor
    and could be anything, so they are not trusted (Tornado's own remote_ip reads them)."""
    ip = (handler.request.headers.get("CF-Connecting-IP") or "").strip()
    if ip and netutil.is_valid_ip(ip):
        return ip[:45]
    return (handler.request.remote_ip or "-")[:45]


def _ip(handler) -> str:
    return client_ip(handler)


def _who(handler) -> str:
    user = getattr(handler, "user", None)
    if user is not None and getattr(user, "telegram_id", None):
        return f" user={user.telegram_id}"
    session = getattr(handler, "session", None)
    if session is not None and getattr(session, "owner_id", None):
        return f" owner={session.owner_id}"
    return ""


def web(handler) -> None:
    """Tornado's log_function: one line per request on the website and panel."""
    status = handler.get_status()
    path = handler.request.path or "/"
    if path.startswith("/tg/"):  # Telegram's webhook: its path is a secret; each update is logged below
        if status < 400:
            return
        path = "/tg/***"
    if status < 400 and path.startswith(_QUIET_OK):
        return
    ms = 1000.0 * handler.request.request_time()
    level = logging.WARNING if status >= 500 else logging.INFO
    log.log(level, "web %s %s %s %.0fms%s ip=%s", status, handler.request.method, path[:120], ms,
            _who(handler), _ip(handler))


async def bot_update(update, context) -> None:
    """A PTB handler (first group): what each person did in the bot, never what they typed."""
    user = update.effective_user
    who = f"user={user.id}" if user else "user=?"
    if update.callback_query is not None:
        log.info("bot %s button %s", who, (update.callback_query.data or "")[:64])
        return
    msg = update.effective_message
    if msg is None:
        return
    text = msg.text or ""
    if text.startswith("/"):
        command = text.split()[0][:32]
        log.info("bot %s command %s%s", who, command, " …" if len(text.split()) > 1 else "")
    elif text in context.bot_data.get("menu_labels", ()):  # a menu button: safe to show
        log.info("bot %s menu %s", who, text)
    elif text:
        log.info("bot %s text (%d chars)", who, len(text))
    elif msg.photo:
        log.info("bot %s photo", who)
    elif msg.document:
        log.info("bot %s file", who)
    else:
        log.info("bot %s message", who)


def act(telegram_id: int, action: str, details: str = "") -> None:
    log.info("act user=%s %s %s", telegram_id, action, (details or "")[:200])


def owner(owner_id: int, action: str, details: str = "") -> None:
    log.info("owner %s %s %s", owner_id, action, (details or "")[:200])


def order(order_uuid: str, status: str, product: str, amount) -> None:
    log.info("order %s %s %s %s", order_uuid[:8], status, (product or "")[:60], amount)
