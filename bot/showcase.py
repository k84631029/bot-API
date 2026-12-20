"""The store as the owner arranges it: the order of the games and of the packs in each
game, how pack names show, where the quantity sits, a description for any pack
(shown in its details sheet), and how a game of his own products takes orders: its steps
on the page, or the provider's way for gifts he sends inside the game ("friend": cards, a
sheet for the fields, and «كذا توصلك الهدية» on the friend request and the mode).

All of it lives in the settings document: "showcase" (order and display) and
"product_desc" (pack id -> text). Whatever the owner never set follows the defaults:
games in the catalog's order, packs from the cheapest, names shown automatically,
the quantity inside the order details card.
"""
from __future__ import annotations

import copy

from .repo import SETTINGS

NAME_MODES = ("auto", "full")   # auto: a number big and the rest under it; full: the name as written
NAME_SIZES = ("s", "m", "l")
QTY_PLACES = ("card", "packs", "step")
MAX_DESC = 600
FLOWS = ("page", "friend")
MAX_MODE = 40
DEFAULT_MODE = "Brainrot Royale"


def clean_mode(text: str) -> str:
    """The name of the mode the gift is sent in: one line, short, or the default."""
    return " ".join(str(text or "").split())[:MAX_MODE] or DEFAULT_MODE


def ordered(items: list, saved: list, key=lambda x: x) -> list:
    """items in the owner's saved order; the ones he never placed keep their order, after."""
    rank = {str(v): i for i, v in enumerate(saved or [])}
    return sorted(items, key=lambda x: rank.get(str(key(x)), len(rank)))  # sorted() is stable


def moved(order: list[str], item: str, how: str) -> list[str]:
    """The order after moving one item: "up", "down" or "top"."""
    order = [str(v) for v in order]
    item = str(item)
    if item not in order:
        return order
    i = order.index(item)
    if how == "top":
        return [item] + order[:i] + order[i + 1:]
    j = i - 1 if how == "up" else i + 1 if how == "down" else i
    if 0 <= j < len(order):
        order[i], order[j] = order[j], order[i]
    return order


class Showcase:
    def __init__(self, repo, runtime):
        self.repo = repo
        self.runtime = runtime

    async def data(self, fresh: bool = False) -> tuple[dict, dict]:
        """(showcase, descriptions) as saved; fresh skips the short settings cache."""
        doc = await self.repo.get_settings() if fresh else await self.runtime.raw()
        return dict(doc.get("showcase") or {}), dict(doc.get("product_desc") or {})

    @staticmethod
    def game(sc: dict, key: str) -> tuple[str, str]:
        """(name mode, name size) of one game."""
        mode = (sc.get("name_mode") or {}).get(key, "auto")
        size = (sc.get("name_size") or {}).get(key, "m")
        return (mode if mode in NAME_MODES else "auto"), (size if size in NAME_SIZES else "m")

    @staticmethod
    def flow(sc: dict, key: str) -> dict | None:
        """How a game of the owner's products takes orders: None, its steps on the page; or
        {"kind": "friend", "mode": name}, gifts sent inside the game, the provider's way."""
        f = (sc.get("flow") or {}).get(key)
        if not isinstance(f, dict) or f.get("kind") != "friend":
            return None
        return {"kind": "friend", "mode": clean_mode(f.get("mode", ""))}

    @staticmethod
    def qty_place(sc: dict) -> str:
        place = sc.get("qty_place", "card")
        return place if place in QTY_PLACES else "card"

    # -- the owner's changes ----------------------------------------------------------
    async def _edit(self, change) -> None:
        async def fn(tx):
            doc = await tx.get(SETTINGS, "global") or {}
            sc = copy.deepcopy(doc.get("showcase") or {})
            descs = dict(doc.get("product_desc") or {})
            change(sc, descs)
            # set (not merge): merge would keep a removed key inside the maps
            tx.set(SETTINGS, "global", {**doc, "showcase": sc, "product_desc": descs})

        await self.repo.store.run_transaction(fn)
        self.runtime.invalidate()

    async def set_games_order(self, keys: list[str]) -> None:
        await self._edit(lambda sc, d: sc.__setitem__("cats", [str(k) for k in keys]))

    async def set_packs_order(self, key: str, pids: list) -> None:
        await self._edit(lambda sc, d: sc.setdefault("packs", {}).__setitem__(key, [str(p) for p in pids]))

    async def reset_games_order(self) -> None:
        await self._edit(lambda sc, d: sc.pop("cats", None))

    async def reset_packs_order(self, key: str) -> None:
        await self._edit(lambda sc, d: (sc.get("packs") or {}).pop(key, None))

    async def set_game(self, key: str, mode: str, size: str) -> None:
        if mode not in NAME_MODES or size not in NAME_SIZES:
            raise ValueError("bad display")

        def change(sc, d):
            sc.setdefault("name_mode", {})[key] = mode
            sc.setdefault("name_size", {})[key] = size

        await self._edit(change)

    async def set_flow(self, key: str, kind: str, mode: str = "") -> None:
        if kind not in FLOWS:
            raise ValueError("bad flow")

        def change(sc, d):
            flows = sc.setdefault("flow", {})
            if kind == "page":
                flows.pop(key, None)
            else:
                flows[key] = {"kind": kind, "mode": clean_mode(mode)}

        await self._edit(change)

    async def set_qty_place(self, place: str) -> None:
        if place not in QTY_PLACES:
            raise ValueError("bad place")
        await self._edit(lambda sc, d: sc.__setitem__("qty_place", place))

    async def set_desc(self, pid: int, text: str) -> None:
        text = "\n".join(line.rstrip() for line in text.replace("\r", "").strip().split("\n"))[:MAX_DESC]

        def change(sc, d):
            if text:
                d[str(pid)] = text
            else:
                d.pop(str(pid), None)

        await self._edit(change)
