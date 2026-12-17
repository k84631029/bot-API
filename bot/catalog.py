"""Product catalog cache, pricing and runtime settings."""
from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass
from decimal import Decimal

from .g4s import G4SClient, G4SError, G4SUnavailable, Product
from .money import sell_total, to_decimal
from .own import is_own_id
from .repo import Repo


log = logging.getLogger(__name__)
RETRY_SECONDS = 60  # after the provider fails, ask it again no sooner than this


def category_key(name: str) -> str:
    return hashlib.sha1(name.encode()).hexdigest()[:10]


@dataclass
class Category:
    key: str
    name: str
    products: list[Product]


class Catalog:
    """Cached provider catalog.

    Customers see only products that are available AND that the owner made
    visible. The owner's product manager sees every product.

    When the provider can't be reached, customers keep the last list it gave
    (and, right after a restart with no list yet, the owner's own products),
    so the store stays open; paying still checks the live price first.
    """

    def __init__(self, api: G4SClient, ttl_seconds: int = 300):
        self.api = api
        self.ttl = ttl_seconds
        self._products: dict[int, Product] = {}
        self._loaded_at = 0.0
        self._failed_at = float("-inf")
        self.own = None  # own.OwnCatalog: the owner's own products, in their own categories

    async def _refresh(self, force: bool = False) -> None:
        now = time.monotonic()
        failed_lately = now - self._failed_at < RETRY_SECONDS
        if not force and self._products and (now - self._loaded_at < self.ttl or failed_lately):
            return
        if not force and failed_lately:  # no list yet, and the provider just failed: don't wait on it again
            raise G4SUnavailable("provider catalog failed a moment ago")
        try:
            products = await self.api.products()
        except (G4SError, G4SUnavailable) as exc:
            self._failed_at = now
            kept = bool(self._products) and not force
            log.warning("Provider product list failed: %s: %s%s", type(exc).__name__, exc,
                        "; keeping the last list" if kept else "")
            if kept:
                return
            raise
        self._products = {p.id: p for p in products}
        self._loaded_at = time.monotonic()

    @staticmethod
    def _group(products) -> list[Category]:
        grouped: dict[str, list[Product]] = {}
        for p in products:
            grouped.setdefault(p.category_name, []).append(p)
        return [
            Category(category_key(name), name, sorted(items, key=lambda p: (p.price, p.name)))
            for name, items in sorted(grouped.items())
        ]

    def _pick(self, visible: frozenset[int] | None):
        """visible=None -> every product (owner manager); otherwise only
        available products whose id is in `visible` (customers)."""
        if visible is None:
            return self._products.values()
        return [p for p in self._products.values() if p.available and p.id in visible]

    async def categories(self, visible: frozenset[int] | None = None) -> list[Category]:
        try:
            await self._refresh()
        except (G4SError, G4SUnavailable):
            if visible is None or self.own is None:  # the owner's manager says the provider is down
                raise
            # customers: the owner's own products only, until the provider answers
        products = list(self._pick(visible))
        if self.own is not None and visible is not None:  # customers: the owner's products too
            products += [p for p in await self.own.products() if p.available]
        return self._group(products)

    async def category(self, key: str, visible: frozenset[int] | None = None) -> Category | None:
        return next((c for c in await self.categories(visible) if c.key == key), None)

    async def product(self, product_id: int) -> Product | None:
        if self.own is not None and is_own_id(product_id):
            return await self.own.product(product_id)
        await self._refresh()
        return self._products.get(product_id)

    async def all_products(self) -> list[Product]:
        await self._refresh()
        return list(self._products.values())

    async def fresh_product(self, product_id: int) -> Product | None:
        if self.own is not None and is_own_id(product_id):
            return await self.own.product(product_id, fresh=True)
        return await self._fresh_provider_product(product_id)

    async def _fresh_provider_product(self, product_id: int) -> Product | None:
        """Live price/availability right before charging the customer."""
        found = await self.api.products([product_id])
        product = next((p for p in found if p.id == product_id), None)
        if product:
            self._products[product_id] = product
        return product


def api_params(product: Product, values: list[str]) -> dict[str, str]:
    """Map the customer's answers to API query params.

    game4station documents `playerId` for the player field and accepts any extra
    key=value pairs. The first requested field is sent as playerId; further
    fields are sent under their label.
    """
    out: dict[str, str] = {}
    for i, value in enumerate(values):
        key = "playerId" if i == 0 else (product.params[i] if i < len(product.params) else f"param{i + 1}")
        out[key] = value
    return out


class RuntimeSettings:
    """Owner-editable settings stored in Firestore, cached briefly."""

    def __init__(self, repo: Repo, default_margin: Decimal, ttl_seconds: int = 30):
        self.repo = repo
        self.default_margin = default_margin
        self.ttl = ttl_seconds
        self._cache: dict = {}
        # -inf, not 0: the monotonic clock counts from boot, so on a machine up for
        # less than ttl seconds "0" would look fresh and the settings never load.
        self._loaded_at = float("-inf")
        self.own = None  # own.OwnCatalog: its prices and on/off take part here
        # Products already reported as selling below cost: id -> provider cost.
        self.losing_reported: dict[int, Decimal] = {}

    async def _get(self) -> dict:
        if time.monotonic() - self._loaded_at > self.ttl:
            self._cache = await self.repo.get_settings()
            self._loaded_at = time.monotonic()
        return self._cache

    def invalidate(self) -> None:
        self._loaded_at = float("-inf")

    async def raw(self) -> dict:
        """The whole settings document, from the short cache."""
        return await self._get()

    async def maintenance(self) -> bool:
        return bool((await self._get()).get("maintenance", False))

    async def margin(self) -> Decimal:
        raw = (await self._get()).get("margin_percent")
        return to_decimal(raw) if raw is not None else self.default_margin

    async def fixed_prices(self) -> dict[int, Decimal]:
        """The owner's fixed customer prices: product id -> price."""
        raw = (await self._get()).get("product_prices") or {}
        return {int(k): to_decimal(v) for k, v in raw.items()}

    async def product_images(self) -> dict[int, str]:
        """The owner's picture for a provider pack: product id -> its address on the site."""
        raw = (await self._get()).get("product_images") or {}
        return {int(k): v for k, v in raw.items() if str(v).startswith("/img/p")}

    async def was_prices(self) -> dict[int, Decimal]:
        """The owner's crossed-out "before the discount" prices: product id -> price."""
        raw = (await self._get()).get("product_was") or {}
        return {int(k): to_decimal(v) for k, v in raw.items()}

    async def fixed_price(self, product: Product) -> Decimal | None:
        """Only products sold one at a time have a fixed price; the others
        always follow the general margin."""
        if self.own is not None and is_own_id(product.id):  # the owner's own price
            item = await self.own.get(product.id)
            return item.price if item else None
        if product.qty.kind != "one":
            return None
        return (await self.fixed_prices()).get(product.id)

    async def losing(self, product: Product) -> bool:
        """A fixed price below the provider's cost: the product is not sold."""
        if is_own_id(product.id):  # the owner prices their own products as they like
            return False
        fixed = await self.fixed_price(product)
        return fixed is not None and product.price > fixed

    async def losing_ids(self, products) -> frozenset[int]:
        prices = await self.fixed_prices()
        return frozenset(p.id for p in products
                         if p.qty.kind == "one" and p.id in prices and p.price > prices[p.id])

    async def category_name(self, cat: Category) -> str:
        """Owner's custom name for the category, else the provider's."""
        return ((await self._get()).get("category_names") or {}).get(cat.key) or cat.name

    async def product_name(self, product: Product) -> str:
        """Owner's custom name for the product, else the provider's."""
        return ((await self._get()).get("product_names") or {}).get(str(product.id)) or product.name

    async def store_open(self) -> bool:
        """The website store; on unless the owner closed it."""
        return bool((await self._get()).get("store_open", True))

    async def store_logo(self) -> dict | None:
        """The owner's logo for the site's header: {"url", "w", "h"}, or None for the name."""
        raw = (await self._get()).get("store_logo")
        if not isinstance(raw, dict) or not str(raw.get("url", "")).startswith("/img/logo?v="):
            return None
        try:
            return {"url": str(raw["url"]), "w": int(raw.get("w") or 0), "h": int(raw.get("h") or 0)}
        except (TypeError, ValueError):
            return None

    async def transfers_enabled(self) -> bool:
        return bool((await self._get()).get("transfers_enabled", False))

    async def name_check(self, cat_key: str) -> bool:
        """Show the PUBG player name for this category's orders."""
        return cat_key in ((await self._get()).get("name_check") or [])

    async def daily_report(self) -> bool:
        """Owner's nightly report (on by default)."""
        return bool((await self._get()).get("daily_report", True))

    async def payments_enabled(self) -> bool:
        """Online top-up switch (on by default once EdfaPay is configured)."""
        return bool((await self._get()).get("payments_enabled", True))

    async def topup_limits(self, default_min: Decimal, default_max: Decimal) -> tuple[Decimal, Decimal]:
        """Smallest and largest online top-up invoice, as set by the owner."""
        doc = await self._get()
        low = to_decimal(doc["topup_min"]) if doc.get("topup_min") else default_min
        high = to_decimal(doc["topup_max"]) if doc.get("topup_max") else default_max
        return (low, high) if low <= high else (default_min, default_max)

    async def visible_products(self) -> frozenset[int]:
        """Product IDs the owner allowed customers to see. Empty = none."""
        return frozenset(int(i) for i in (await self._get()).get("visible_products") or [])

    async def is_visible(self, product_id: int) -> bool:
        if self.own is not None and is_own_id(product_id):  # own products: while switched on
            item = await self.own.get(product_id)
            return bool(item and item.active)
        return product_id in await self.visible_products()

    async def price(self, product: Product, qty: int) -> Decimal:
        fixed = await self.fixed_price(product)
        if fixed is not None:
            return fixed * qty  # qty is always 1 here
        return sell_total(product.price, qty, await self.margin())
