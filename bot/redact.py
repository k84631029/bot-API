"""Keeps the keys out of the server log (Render → Logs).

Every line passes through here on its way out, tracebacks included: the value of each secret
variable (config.SECRET_VARS) becomes ***, and so do a link's query string (sign-in links carry
one-time tokens) and the address Telegram's updates arrive at.
"""
from __future__ import annotations

import base64
import binascii
import logging
import os
import re
import sys
import threading
from collections.abc import Iterable, Mapping
from urllib.parse import quote, urlsplit

from .config import SECRET_VARS

HIDDEN = "***"
FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_SHORTEST = 6  # a shorter piece would hide ordinary words
_ID = 16  # before «:», anything longer than an ID or a version is a key written the wrong way round

_LINKS = (
    (re.compile(r"((?:https?://|(?<![\w/])/)[^\s?'\"<>]*)\?[^\s'\"<>)]+"), rf"\1?{HIDDEN}"),
    (re.compile(r"(?<!/auth)/tg/[\w-]{6,}"), f"/tg/{HIDDEN}"),
)
_PEM = re.compile(r"-----BEGIN [A-Z ]+-----(.+?)-----END", re.DOTALL)


def _pieces(value: str) -> set[str]:
    """The value and the parts of it that are secret alone: the token after «id:», each
    encryption key, a proxy's password, and the lines of a private key (JSON or base64)."""
    out = {value}
    if "://" in value:
        try:
            password = urlsplit(value).password
        except ValueError:
            password = None
        rest = value.split("://", 1)[1].rpartition("@")[0]  # also when the address is mistyped
        out |= {rest, rest.partition(":")[2], password or ""}
        return out
    text = value
    if not value.startswith("{"):
        try:
            decoded = base64.b64decode(value, validate=True).decode()
            text = decoded if decoded.lstrip().startswith("{") else value
        except (binascii.Error, ValueError):
            pass
    if text.lstrip().startswith("{"):
        plain = text.replace("\\n", "\n")
        for body in _PEM.findall(plain):
            out |= {line.strip() for line in body.splitlines()}
        out |= set(re.findall(r'"private_key_id"\s*:\s*"([^"]+)"', plain))
        return out | {text}
    for entry in value.split(","):
        before, _, after = entry.strip().partition(":")
        out |= {entry.strip(), after.strip()}
        if len(before) > _ID:
            out.add(before.strip())
    return out


class Redactor:
    """redactor(text) -> the text without any of the secrets."""

    def __init__(self, secrets: Iterable[str]):
        pieces: set[str] = set()
        for value in secrets:
            if value and value.strip():
                pieces |= _pieces(value.strip())
        pieces |= {quote(p, safe="") for p in pieces}
        words = sorted((p for p in pieces if len(p) >= _SHORTEST), key=len, reverse=True)
        self._words = re.compile("|".join(map(re.escape, words))) if words else None

    def __call__(self, text: str) -> str:
        if self._words is not None:
            text = self._words.sub(HIDDEN, text)
        for pattern, shown in _LINKS:
            text = pattern.sub(shown, text)
        return text


class SafeFormatter(logging.Formatter):
    """The last step before a line is written, so messages and tracebacks are both covered."""

    def __init__(self, redact: Redactor, fmt: str = FORMAT):
        super().__init__(fmt)
        self._redact = redact

    def format(self, record: logging.LogRecord) -> str:
        return self._redact(super().format(record))


def protect_log(env: Mapping[str, str] = os.environ) -> None:
    """Call right after the log is set up and before anything reads a key. An error that stops
    the bot is written by the log too, not by Python itself (it would print the bot's token
    when Telegram refuses it)."""
    formatter = SafeFormatter(Redactor(env.get(name, "") for name in SECRET_VARS))
    for handler in logging.getLogger().handlers:
        handler.setFormatter(formatter)
    log = logging.getLogger("bot")

    def stopped(kind, exc, tb) -> None:
        if issubclass(kind, KeyboardInterrupt):
            sys.__excepthook__(kind, exc, tb)
        else:
            log.critical("Stopped by an error", exc_info=(kind, exc, tb))

    def thread_failed(args) -> None:
        if args.exc_type is not SystemExit:
            log.error("Error in a background thread", exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = stopped
    threading.excepthook = thread_failed
