"""The home page's banners: offers the owner puts above the games, and a notice bar for the
store's pages (maintenance and the like).

All of them live in the settings document ("home_banners"), in the owner's order. A banner
shows only while it is switched on and between its start and end; the owner types those in
Riyadh time and they are kept in UTC. Customers see at most MAX_SHOWN offers at once, and one
notice. What a page shows comes from the short settings cache (catalog.RuntimeSettings), so
it costs no extra reads; a tap goes through /b/<id>, which counts it and sends the customer on.

Everything here is owner input shown to customers, so it is cleaned on the way in and again
on the way out: one line of plain text, and a link that is either a page of the store or an
https address (nothing else can run or redirect anywhere odd).
"""
from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from .repo import SETTINGS, utcnow

FIELD = "home_banners"
CLICKS = "banner_clicks"
KINDS = ("offer", "notice")
MAX_STORED = 10
MAX_SHOWN = 3  # offers above the games at once
TITLE_MAX, TEXT_MAX, BUTTON_MAX, LINK_MAX = 40, 90, 20, 300
ID_RE = re.compile(r"b[0-9a-f]{8}")
RIYADH = timezone(timedelta(hours=3))
_PATH = re.compile(r"/[A-Za-z0-9/_\-.~%?=&#]*")
# control characters, and the bidi overrides that can make a line read differently from what it is
_CTRL = re.compile(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]")


def clean_text(raw, limit: int) -> str:
    """One line of plain text, at most `limit` characters."""
    return " ".join(_CTRL.sub(" ", str(raw or "")).split())[:limit].strip()


def clean_link(raw) -> str:
    """"" (no link), a page of the store ("/c/…"), or an https address; ValueError otherwise."""
    link = str(raw or "").strip()
    if not link:
        return ""
    if len(link) > LINK_MAX or any(ch.isspace() for ch in link) or _CTRL.search(link) or "\\" in link:
        raise ValueError("bad link")
    if link.startswith("/"):
        if link.startswith("//") or not _PATH.fullmatch(link):
            raise ValueError("bad link")
        return link
    parts = urlsplit(link)
    if parts.scheme != "https" or not parts.hostname or "@" in parts.netloc:
        raise ValueError("bad link")
    return link


def is_outside(link: str) -> bool:
    return link.startswith("https://")


def parse_when(raw) -> str:
    """"" or the UTC time (ISO) of a "YYYY-MM-DDTHH:MM" typed in Riyadh time; ValueError if unreadable."""
    raw = str(raw or "").strip()
    if not raw:
        return ""
    try:
        local = datetime.strptime(raw[:16], "%Y-%m-%dT%H:%M")
    except ValueError:
        raise ValueError("bad time") from None
    return local.replace(tzinfo=RIYADH).astimezone(timezone.utc).isoformat()


def as_time(value) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def local_input(value) -> str:
    """A stored time back as "YYYY-MM-DDTHH:MM" in Riyadh time, for the owner's form."""
    dt = as_time(value)
    return dt.astimezone(RIYADH).strftime("%Y-%m-%dT%H:%M") if dt else ""


def _clean(b) -> dict | None:
    """One stored banner, read defensively (a hand-edited settings document can't break a page)."""
    if not isinstance(b, dict) or not ID_RE.fullmatch(str(b.get("id", ""))):
        return None
    bid = str(b["id"])
    kind = b.get("kind") if b.get("kind") in KINDS else "offer"
    img = str(b.get("img") or "")
    try:
        link = clean_link(b.get("link"))
    except ValueError:
        link = ""
    return {"id": bid, "kind": kind,
            "title": clean_text(b.get("title"), TITLE_MAX), "text": clean_text(b.get("text"), TEXT_MAX),
            "button": clean_text(b.get("button"), BUTTON_MAX), "link": link,
            "img": img if kind == "offer" and img.startswith(f"/img/{bid}?v=") else "",
            "start": str(b.get("start")) if as_time(b.get("start")) else "",
            "end": str(b.get("end")) if as_time(b.get("end")) else "",
            "on": bool(b.get("on", True))}


def read(raw) -> list[dict]:
    """The stored list, cleaned, in the owner's order."""
    if not isinstance(raw, list):
        return []
    return [b for b in (_clean(x) for x in raw[:MAX_STORED]) if b]


def state(b: dict, now: datetime) -> str:
    """"live", "soon" (starts later), "off" (switched off) or "ended"."""
    end, start = as_time(b.get("end")), as_time(b.get("start"))
    if end and now >= end:
        return "ended"
    if not b.get("on"):
        return "off"
    if start and now < start:
        return "soon"
    return "live"


def showable(b: dict) -> bool:
    """An offer needs a picture or a title; a notice needs its line."""
    return bool(b["title"]) if b["kind"] == "notice" else bool(b["img"] or b["title"])


def home_offers(items: list[dict], now: datetime, preview: bool = False) -> list[dict]:
    """The offers above the games: the live ones in the owner's order, MAX_SHOWN at most.
    The owner's preview shows every offer that hasn't ended, with its state."""
    out = [{**b, "state": state(b, now)} for b in items if b["kind"] == "offer" and showable(b)]
    if preview:
        return [b for b in out if b["state"] != "ended"]
    return [b for b in out if b["state"] == "live"][:MAX_SHOWN]


def page_notice(items: list[dict], now: datetime) -> dict | None:
    """The first live notice, for the bar under the header."""
    return next((b for b in items if b["kind"] == "notice" and showable(b) and state(b, now) == "live"), None)


class Banners:
    """The owner's banners in the settings document; the shop reads, the owner panel writes."""

    def __init__(self, repo, runtime):
        self.repo = repo
        self.runtime = runtime

    async def all(self, fresh: bool = False) -> list[dict]:
        doc = await self.repo.get_settings() if fresh else await self.runtime.raw()
        return read(doc.get(FIELD))

    async def get(self, bid: str) -> dict | None:
        return next((b for b in await self.all(fresh=True) if b["id"] == bid), None)

    async def _edit(self, change) -> list[dict]:
        async def fn(tx):
            doc = await tx.get(SETTINGS, "global") or {}
            items = change(read(doc.get(FIELD)))
            tx.set(SETTINGS, "global", {**doc, FIELD: items})
            return items

        items = await self.repo.store.run_transaction(fn)
        self.runtime.invalidate()
        return items

    async def save(self, fields: dict, bid: str = "") -> str:
        """Add a banner (no bid) or change one; returns its id. ValueError("full") / ("gone")."""
        new_id = bid or "b" + secrets.token_hex(4)
        keep = {k: fields[k] for k in ("kind", "title", "text", "button", "link", "start", "end", "on") if k in fields}

        def change(items):
            if bid:
                for i, b in enumerate(items):
                    if b["id"] == bid:
                        items[i] = {**b, **keep, "id": bid}
                        return items
                raise ValueError("gone")
            if len(items) >= MAX_STORED:
                raise ValueError("full")
            return items + [{"img": "", "on": True, **keep, "id": new_id}]

        await self._edit(change)
        return new_id

    async def delete(self, bid: str) -> bool:
        found = []

        def change(items):
            found.extend(b for b in items if b["id"] == bid)
            return [b for b in items if b["id"] != bid]

        await self._edit(change)
        if found:
            await self.repo.store.delete(CLICKS, bid)
        return bool(found)

    async def move(self, bid: str, step: int) -> None:
        def change(items):
            i = next((n for n, b in enumerate(items) if b["id"] == bid), None)
            j = None if i is None else i + (1 if step > 0 else -1)
            if i is not None and 0 <= j < len(items):
                items[i], items[j] = items[j], items[i]
            return items

        await self._edit(change)

    async def switch(self, bid: str, on: bool) -> None:
        await self._edit(lambda items: [{**b, "on": on} if b["id"] == bid else b for b in items])

    async def set_image(self, bid: str, url: str) -> None:
        await self._edit(lambda items: [{**b, "img": url} if b["id"] == bid else b for b in items])

    async def click(self, bid: str, now: datetime | None = None) -> str | None:
        """Where a tap on a live banner goes (counted), or None: not live, or nowhere to go."""
        b = next((x for x in await self.all() if x["id"] == bid), None)
        if b is None or not b["link"] or state(b, now or utcnow()) != "live":
            return None

        async def fn(tx):
            doc = await tx.get(CLICKS, bid) or {}
            tx.set(CLICKS, bid, {"n": int(doc.get("n") or 0) + 1, "at": utcnow()})

        await self.repo.store.run_transaction(fn)
        return b["link"]

    async def clicks(self, ids) -> dict[str, int]:
        out = {}
        for bid in ids:
            doc = await self.repo.store.get(CLICKS, bid)
            out[bid] = int((doc or {}).get("n") or 0)
        return out
