"""What the website lets a stranger do to the server: how much they may send, how long they may
take, how often they may ask, and what a sign-in tells about who has an account."""
from __future__ import annotations

import asyncio
import ipaddress
import time
from http.cookies import CookieError, SimpleCookie

from tornado.web import Application

from .activity import client_ip

VISITOR_BODY = 100 * 1024       # forms and the JSON calls (those stop at 64 KB themselves)
NOTICE_BODY = 512 * 1024        # Telegram's updates and EdfaPay's notices
PROOF_BODY = 1600 * 1024        # a customer's picture of a transfer (the page makes it smaller first)
OWNER_BODY = 9 * 1024 * 1024    # pictures from the owner panel (8 MB), only with a live sign-in
PROOF_PATH = "/api/wallet/manual"
VISITOR_SECONDS, PROOF_SECONDS, OWNER_SECONDS = 20, 60, 180  # to send it all
CODES_PER_DAY = 15              # sign-in codes for one account: guessing them stays hopeless for years
STEADY_SECONDS = 0.7            # how long asking for a code takes, sent or not
IDLE_SECONDS = 150              # an open connection with nothing on it (longer than Render's proxy keeps one)


def _cookie(header: str, name: str) -> str:
    try:
        found = SimpleCookie(header).get(name)
    except CookieError:
        return ""
    return found.value if found is not None else ""


class GuardedApp(Application):
    """Decides from a request's first lines, before its body is read, how big and slow it may be.
    A bigger or slower one is dropped, so a few visitors can't fill the memory."""

    def __init__(self, handlers, admin=None, notice_paths: tuple[str, ...] = (), may_upload=None, **settings):
        """may_upload(store sign-in) -> whether it may send a picture to PROOF_PATH."""
        self._admin = admin
        self._may_upload = may_upload
        self._notice_paths = notice_paths
        super().__init__(handlers, **settings)

    def body_limit(self, path: str, cookies: str) -> tuple[int, int]:
        """(bytes, seconds) for a request."""
        path = path.partition("?")[0]
        if path.startswith("/admin/") and self._admin is not None and self._admin.is_live(_cookie(cookies, "tra")):
            return OWNER_BODY, OWNER_SECONDS
        if path == PROOF_PATH and self._may_upload is not None and self._may_upload(_cookie(cookies, "trs")):
            return PROOF_BODY, PROOF_SECONDS
        if path.rstrip("/") in self._notice_paths:
            return NOTICE_BODY, VISITOR_SECONDS
        return VISITOR_BODY, VISITOR_SECONDS

    def start_request(self, server_conn, request_conn):
        delegate = super().start_request(server_conn, request_conn)
        begin = delegate.headers_received

        def headers_received(start_line, headers):
            size, seconds = self.body_limit(start_line.path, headers.get("Cookie", ""))
            request_conn.set_max_body_size(size)
            request_conn.set_body_timeout(seconds)
            return begin(start_line, headers)

        delegate.headers_received = headers_received
        return delegate


def visitor_key(handler) -> str:
    """Who a limit counts: the address, or for IPv6 the /64 it is in. One home or phone gets a whole
    /64, so counting single addresses would let one person ask without end."""
    ip = client_ip(handler)
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if address.version == 4:
        return ip
    if address.ipv4_mapped is not None:
        return str(address.ipv4_mapped)
    return str(ipaddress.ip_network((address, 64), strict=False))


async def steady(began: float) -> None:
    """Waits until STEADY_SECONDS after `began` (time.monotonic()). Sending a code takes a moment and
    refusing doesn't, so an answer given at once would tell which it was."""
    await asyncio.sleep(max(0.0, STEADY_SECONDS - (time.monotonic() - began)))


class Limiter:
    """So many requests a minute for each key. It never forgets someone who is at the limit to make
    room: first those idle for a minute go, then (past MOST keys) the oldest."""
    MANY, MOST = 5_000, 50_000

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, list[float]] = {}
        self._next_sweep = 0.0

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        if len(self.hits) > self.MANY and now >= self._next_sweep:
            self._next_sweep = now + 5
            self.hits = {k: t for k, t in self.hits.items() if t and now - t[-1] < 60}
        recent = [t for t in self.hits.get(key, []) if now - t < 60]
        allowed = len(recent) < self.per_minute
        if allowed:
            recent.append(now)
        if key not in self.hits and len(self.hits) >= self.MOST:
            del self.hits[next(iter(self.hits))]
        self.hits[key] = recent
        return allowed


class Decoy:
    """Sign-in codes that are never sent. An ID with no account (or that the bot can't reach) gets
    here the answers a real one gets: wait a minute, the hour's and the day's limit, a wrong code, too many tries.
    Otherwise asking twice would tell who is a customer, and who the owner is."""
    MOST = 10_000

    def __init__(self, resend: int, per_hour: int, ttl: float, attempts: int, per_day: int = CODES_PER_DAY):
        self.resend, self.per_hour, self.ttl, self.attempts, self.per_day = resend, per_hour, ttl, attempts, per_day
        self._asked: dict[int, dict] = {}

    def ask(self, telegram_id: int) -> tuple[str, int]:
        """("sent", 0), ("wait", seconds), ("day", 0) or ("limit", 0)."""
        now = time.monotonic()
        doc = self._asked.get(telegram_id)
        if doc is not None and now - doc["sent"] < self.resend:
            return "wait", self.resend - int(now - doc["sent"])
        doc = dict(doc or {"hour": now, "count": 0, "day": now, "today": 0})
        if now - doc["hour"] > 3600:
            doc.update(hour=now, count=0)
        if now - doc["day"] > 86400:
            doc.update(day=now, today=0)
        if doc["today"] >= self.per_day:
            return "day", 0
        if doc["count"] >= self.per_hour:
            return "limit", 0
        self._asked.pop(telegram_id, None)  # the newest last, so the oldest makes room
        if len(self._asked) >= self.MOST:
            del self._asked[next(iter(self._asked))]
        self._asked[telegram_id] = {**doc, "count": doc["count"] + 1, "today": doc["today"] + 1, "sent": now, "tries": 0}
        return "sent", 0

    def guess(self, telegram_id: int) -> str:
        """What a wrong code gets: "wrong", "too_many" or "expired"."""
        doc = self._asked.get(telegram_id)
        if doc is None or time.monotonic() - doc["sent"] >= self.ttl:
            return "expired"
        if doc["tries"] >= self.attempts:
            return "too_many"
        doc["tries"] += 1
        return "wrong"
