"""The owner's own products, sold beside the provider's in the bot and the store.

    instant: the owner uploads codes (gift cards…); each buyer gets one at once.
    manual:  the order waits for the owner, who delivers it (with a text for the
             customer if they like) or refunds it, from buttons in the bot.

They live in their own categories and take part in everything else as ordinary
products: prices, the cart, the wallet, orders and refunds. Their IDs start at
OWN_BASE so they can never be mistaken for a provider product (and are never
sent to the provider).

Codes are stored encrypted, one document each, keyed by a keyed hash of the
product and the code, so the same code can't be added twice; a code is taken in
a transaction, so two buyers can never get the same one.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from decimal import Decimal

from .g4s import Product, QtyRule
from .money import to_decimal
from .repo import Repo, utcnow
from .store import Tx

OWN_PRODUCTS = "own_products"
OWN_CODES = "own_codes"
OWN_BASE = 900_000_000
KINDS = ("instant", "manual")
LOW_STOCK = 3          # tell the owner when this many codes are left (and at 0)
MAX_FIELDS = 3
MAX_CODES_AT_ONCE = 1000
MAX_CODE_LEN = 500


BAL_BASE = 990_000_000  # balance codes (balance.py): BAL_BASE + the code's value
BAL_TOP = BAL_BASE + 1_000_000


def is_own_id(product_id: int) -> bool:
    return int(product_id) >= OWN_BASE


def is_balance_id(product_id: int) -> bool:
    return BAL_BASE <= int(product_id) < BAL_TOP


@dataclass(frozen=True)
class OwnProduct:
    id: int
    name: str
    category: str
    price: Decimal      # what customers pay
    cost: Decimal       # what it costs the owner (for the profit figures), 0 if not given
    kind: str           # instant | manual | balance (a balance code, see balance.py)
    fields: tuple[str, ...]
    active: bool
    stock: int          # unused codes (instant); -1 for manual

    @property
    def available(self) -> bool:
        return self.active and (self.kind in ("manual", "balance") or self.stock > 0)

    def as_product(self) -> Product:
        return Product(id=self.id, name=self.name, price=self.cost, params=self.fields,
                       category_name=self.category, available=self.available, qty=QtyRule("one"),
                       product_type="package", parent_id=0)


class OwnCatalog:
    def __init__(self, repo: Repo, ttl_seconds: int = 20):
        self.repo = repo
        self.ttl = ttl_seconds
        self._items: dict[int, OwnProduct] = {}
        self._loaded_at = float("-inf")
        self.balance = None  # balance.BalanceCodes: sold beside these, in their own category

    def invalidate(self) -> None:
        self._loaded_at = float("-inf")

    # -- reading ----------------------------------------------------------------------
    async def items(self, fresh: bool = False) -> dict[int, OwnProduct]:
        if fresh or time.monotonic() - self._loaded_at > self.ttl:
            rows = await self.repo.store.query(OWN_PRODUCTS, limit=500)
            items = {}
            for doc_id, d in rows:
                pid = int(doc_id)
                stock = await self.stock(pid) if d.get("kind") == "instant" else -1
                items[pid] = self._from_doc(pid, d, stock)
            self._items, self._loaded_at = items, time.monotonic()
        return self._items

    @staticmethod
    def _from_doc(pid: int, d: dict, stock: int) -> OwnProduct:
        return OwnProduct(id=pid, name=str(d.get("name", "")), category=str(d.get("category", "")),
                          price=to_decimal(d.get("price", "0")), cost=to_decimal(d.get("cost", "0")),
                          kind=str(d.get("kind", "manual")), fields=tuple(d.get("fields") or ()),
                          active=bool(d.get("active", True)), stock=stock)

    async def get(self, pid: int, fresh: bool = False) -> OwnProduct | None:
        if is_balance_id(pid):
            return await self.balance.get(pid) if self.balance is not None else None
        if fresh:
            d = await self.repo.store.get(OWN_PRODUCTS, str(pid))
            if d is None:
                return None
            return self._from_doc(pid, d, await self.stock(pid) if d.get("kind") == "instant" else -1)
        return (await self.items()).get(pid)

    async def _for_sale(self) -> dict[int, OwnProduct]:
        """The owner's products and, when on, the balance codes."""
        items = dict(await self.items())
        if self.balance is not None:
            items.update(await self.balance.items())
        return items

    async def products(self) -> list[Product]:
        return [p.as_product() for p in (await self._for_sale()).values()]

    async def product(self, pid: int, fresh: bool = False) -> Product | None:
        item = await self.get(pid, fresh)
        return item.as_product() if item else None

    async def prices(self) -> dict[int, Decimal]:
        return {pid: p.price for pid, p in (await self._for_sale()).items()}

    async def active_ids(self) -> frozenset[int]:
        return frozenset(pid for pid, p in (await self._for_sale()).items() if p.active)

    # -- the owner's changes ----------------------------------------------------------
    async def create(self, name: str, category: str, price: Decimal, cost: Decimal, kind: str,
                     fields: list[str]) -> int:
        assert kind in KINDS

        async def next_id(tx: Tx):
            doc = await tx.get("settings", "own_seq") or {}
            pid = max(int(doc.get("last", OWN_BASE)), OWN_BASE) + 1
            tx.set("settings", "own_seq", {"last": pid})
            return pid

        pid = await self.repo.store.run_transaction(next_id)
        await self.repo.store.set(OWN_PRODUCTS, str(pid), {
            "name": name, "category": category, "price": str(price), "cost": str(cost), "kind": kind,
            "fields": list(fields if kind == "manual" else [])[:MAX_FIELDS], "active": True,
            "created_at": utcnow()})
        self.invalidate()
        return pid

    async def update(self, pid: int, **fields) -> None:
        for k in ("price", "cost"):
            if k in fields:
                fields[k] = str(fields[k])
        await self.repo.store.merge(OWN_PRODUCTS, str(pid), fields)
        self.invalidate()

    async def delete(self, pid: int) -> int:
        """Remove the product and its unused codes. Orders keep their history."""
        unused = await self.repo.store.query(OWN_CODES, [("product_id", "==", pid), ("used", "==", False)],
                                             limit=5000)
        for doc_id, _ in unused:
            await self.repo.store.delete(OWN_CODES, doc_id)
        await self.repo.store.delete(OWN_PRODUCTS, str(pid))
        self.invalidate()
        return len(unused)

    # -- codes ------------------------------------------------------------------------
    async def stock(self, pid: int) -> int:
        rows = await self.repo.store.query(OWN_CODES, [("product_id", "==", pid), ("used", "==", False)],
                                           limit=5000)
        return len(rows)

    async def sold(self, pid: int) -> int:
        rows = await self.repo.store.query(OWN_CODES, [("product_id", "==", pid), ("used", "==", True)],
                                           limit=5000)
        return len(rows)

    async def codes(self, pid: int) -> list[dict]:
        """Every code of a product, newest first, for the owner's list."""
        rows = await self.repo.store.query(OWN_CODES, [("product_id", "==", pid)], limit=5000)
        out = [{"id": doc_id, "code": self.repo._dec(OWN_CODES, doc_id, "code", d.get("code_enc")),
                "used": bool(d.get("used")), "order_uuid": d.get("order_uuid", ""),
                "added_at": d.get("added_at"), "used_at": d.get("used_at")} for doc_id, d in rows]
        return sorted(out, key=lambda c: (c["used_at"] or c["added_at"] or utcnow()), reverse=True)

    async def delete_code(self, pid: int, doc_id: str) -> bool:
        """Remove an unused code (added by mistake)."""
        async def fn(tx: Tx):
            d = await tx.get(OWN_CODES, doc_id)
            if not d or d.get("used") or d.get("product_id") != pid:
                return False
            tx.merge(OWN_CODES, doc_id, {"used": True, "deleted": True})  # out of stock at once
            return True

        done = await self.repo.store.run_transaction(fn)
        if done:
            await self.repo.store.delete(OWN_CODES, doc_id)
        self.invalidate()
        return bool(done)

    async def add_codes(self, pid: int, text: str) -> tuple[int, int]:
        """One code per line. Returns (added, skipped as duplicates or empty)."""
        lines = [line.strip() for line in (text or "").splitlines()]
        codes = [c for c in lines if c and len(c) <= MAX_CODE_LEN][:MAX_CODES_AT_ONCE]
        added = 0
        now = utcnow()
        for code in dict.fromkeys(codes):  # same code twice in the paste counts once
            key = self.repo.crypto.tag("owncode", f"{pid}:{code}")

            async def put(tx: Tx, key=key, code=code):
                if await tx.get(OWN_CODES, key):
                    return False
                tx.set(OWN_CODES, key, {"product_id": pid, "used": False, "added_at": now,
                                        "code_enc": self.repo._enc(OWN_CODES, key, "code", code)})
                return True

            added += bool(await self.repo.store.run_transaction(put))
        self.invalidate()
        return added, len([c for c in lines if c]) - added

    async def claim(self, pid: int, order_uuid: str) -> str | None:
        """A code for this order: the one it already took (a retry), or a fresh
        one taken atomically. None when there is none left."""
        mine = await self.repo.store.query(OWN_CODES, [("order_uuid", "==", order_uuid)], limit=1)
        if mine:
            doc_id, d = mine[0]
            return self.repo._dec(OWN_CODES, doc_id, "code", d.get("code_enc"))
        for _ in range(5):  # someone may take the same candidate at the same moment
            candidates = await self.repo.store.query(
                OWN_CODES, [("product_id", "==", pid), ("used", "==", False)], limit=5)
            if not candidates:
                return None
            for doc_id, _ in candidates:

                async def take(tx: Tx, doc_id=doc_id):
                    d = await tx.get(OWN_CODES, doc_id)
                    if not d or d.get("used"):
                        return None
                    tx.merge(OWN_CODES, doc_id, {"used": True, "order_uuid": order_uuid,
                                                 "used_at": utcnow()})
                    return d

                d = await self.repo.store.run_transaction(take)
                if d is not None:
                    self.invalidate()
                    return self.repo._dec(OWN_CODES, doc_id, "code", d.get("code_enc"))
        return None
