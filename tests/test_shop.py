"""Web store: sign-in with a code from the bot, wallet and card checkout."""
from __future__ import annotations

import re
from decimal import Decimal

import pytest

from bot import shop_pages as P
from bot.catalog import Catalog, RuntimeSettings, category_key
from bot.config import Settings
from bot.g4s import G4SClient
from bot.orders import OrderService
from bot.payments import PaymentService
from bot.ratelimit import RateLimiter
from bot.repo import Repo
from bot.shop import ShopError, ShopService
from bot.shop_web import _flatten, _params_of
from bot.store import MemoryStore
from tests.fakes import FakeG4S, make_crypto

TG = 5551234
PLAYER = "5398770941"


class _Bot:
    first_name = "TR Store"
    username = "trstore_bot"

    def __init__(self):
        self.sent: list[tuple[int, str]] = []

    async def send_message(self, chat_id, text, **kwargs):
        self.sent.append((chat_id, text))


class _App:
    def __init__(self):
        self.bot = _Bot()


class Env:
    def __init__(self):
        self.fake = FakeG4S()
        self.store = MemoryStore()
        self.repo = Repo(self.store, make_crypto())
        self.api = G4SClient("test-token", transport=self.fake.transport())
        self.catalog = Catalog(self.api)
        self.runtime = RuntimeSettings(self.repo, Decimal("10"))
        self.app = _App()
        self.settings = Settings(bot_token="t", g4s_api_token="test-token", owner_ids=frozenset({1}),
                                 encryption_keys="x", hmac_key="y",
                                 webhook_base_url="https://bot.example.com", currency_symbol="ر.س",
                                 web_store=True)
        self.orders = OrderService(self.repo, self.api, self.catalog, self.runtime)
        self.payments = PaymentService(self.settings, self.repo, self.runtime, object(), self.app)
        self.shop = ShopService(self.settings, self.repo, self.catalog, self.runtime, self.orders,
                                self.payments, self.api, self.app)
        self.shop.checkout_limiter = RateLimiter(100)
        self.payments.after_paid = self.shop.after_paid

    async def login(self) -> str:
        await self.repo.ensure_user(TG, "ziad", "زياد")
        assert await self.shop.send_code(TG) == ("sent", 0)
        code = re.search(r"<code>(\d{6})</code>", self.app.bot.sent[-1][1]).group(1)
        token, error = await self.shop.verify_code(TG, code)
        assert token and not error
        return token


@pytest.fixture
async def env():
    e = Env()
    await e.repo.set_products_visible([18, 365], True)
    yield e
    await e.api.aclose()


async def test_login_with_code_from_bot(env):
    assert (await env.shop.send_code(TG))[0] == "no_account"
    await env.repo.ensure_user(TG, "ziad", "زياد")
    assert await env.shop.send_code(TG) == ("sent", 0)
    assert (await env.shop.send_code(TG))[0] == "wait"  # one code a minute
    code = re.search(r"<code>(\d{6})</code>", env.app.bot.sent[-1][1]).group(1)
    wrong = "000000" if code != "000000" else "111111"
    assert (await env.shop.verify_code(TG, wrong))[0] is None
    token, _ = await env.shop.verify_code(TG, code)
    assert token
    assert (await env.shop.verify_code(TG, code))[0] is None  # a code works once
    user = await env.shop.session_user(token)
    assert user.telegram_id == TG
    await env.shop.logout(token)
    assert await env.shop.session_user(token) is None


async def test_quote_flags_bad_lines_and_shows_player_name(env):
    await env.repo.update_settings(name_check=[category_key("PUBG Global ID UC")])
    quote = await env.shop.quote([
        {"pid": 18, "qty": 1, "values": [PLAYER]},
        {"pid": 999, "qty": 1, "values": ["1"]},
        {"pid": 365, "qty": 100, "values": [""]},
    ])
    assert [line.product.id for line in quote.lines] == [18]
    assert quote.lines[0].player_name == ""  # the cart never asks the provider (names.py)
    assert {e["index"] for e in quote.errors} == {1, 2}
    assert await env.shop.names.ask(PLAYER) == ("found", "بو゜خالد")  # «تحقق من الاسم» was pressed
    quote = await env.shop.quote([{"pid": 18, "qty": 1, "values": [PLAYER]}])
    assert quote.lines[0].player_name == "بو゜خالد"
    with pytest.raises(ShopError):
        await env.shop.quote([])


async def test_the_providers_player_id_is_7_to_15_english_digits(env):
    """«ادخل الايدي بشكل صحيح»: the provider's player ID is English digits only, 7 to 15 of
    them; letters, spaces, signs and Arabic digits are refused."""
    bad = ["123456", "1234567890123456", "51234 5678", "abc1234567", "٥١٢٣٤٥٦٧٨٩", "+5123456789", "51234-56789"]
    good = ["1234567", "123456789012345", PLAYER]
    quote = await env.shop.quote([{"pid": 18, "qty": 1, "values": [v]} for v in bad + good])
    assert sorted(e["index"] for e in quote.errors) == list(range(len(bad)))
    assert {e["message"] for e in quote.errors} == {"ادخل الايدي بشكل صحيح"}
    assert [line.values[0] for line in quote.lines] == good


async def test_wallet_checkout_places_once(env):
    token = await env.login()
    items = [{"pid": 18, "qty": 1, "values": [PLAYER]}, {"pid": 365, "qty": 100, "values": [PLAYER]}]
    total = (await env.shop.quote(items)).total
    user = await env.shop.session_user(token)
    with pytest.raises(ShopError):
        await env.shop.checkout(user, items, str(total), "wallet", "11111111-1111-4111-8111-111111111111")
    await env.repo.adjust_balance(TG, Decimal("50"), "owner_credit")
    user = await env.shop.session_user(token)
    changed = await env.shop.checkout(user, items, "0.01", "wallet", "11111111-1111-4111-8111-111111111111")
    assert changed["state"] == "price_changed"
    cid = "22222222-2222-4222-8222-222222222222"
    result = await env.shop.checkout(user, items, str(total), "wallet", cid)
    assert result["state"] == "done"
    assert [r["status"] for r in result["results"]] == ["accept", "accept"]
    balance = (await env.repo.get_user(TG)).balance
    assert balance == Decimal("50") - total
    await env.shop.checkout(user, items, str(total), "wallet", cid)  # double submit
    assert (await env.repo.get_user(TG)).balance == balance
    assert len(env.fake.orders) == 2


async def test_card_checkout_places_cart_after_payment(env):
    token = await env.login()
    await env.repo.adjust_balance(TG, Decimal("5"), "owner_credit")
    items = [{"pid": 365, "qty": 100, "values": [PLAYER]}]
    total = (await env.shop.quote(items)).total
    user = await env.shop.session_user(token)
    result = await env.shop.checkout(user, items, str(total), "card", "33333333-3333-4333-8333-333333333333")
    assert result["state"] == "pay"
    topup_id = result["url"].rsplit("/", 1)[1]
    topup = await env.repo.get_topup(topup_id)
    assert topup.amount == total - Decimal("5")  # what the wallet does not cover, nothing more
    # After paying, the customer lands on the receipt of this checkout.
    assert await env.shop.return_url(topup_id) == "/receipt/33333333-3333-4333-8333-333333333333"
    pending = await env.shop.receipt("33333333-3333-4333-8333-333333333333", user)
    assert pending["method"] == "card" and not pending["paid"] and pending["card"] == topup.amount
    assert not env.fake.orders  # nothing placed before the money arrives
    # The payment page and EdfaPay list the product and who it goes to, not "بطاقة رصيد".
    [line] = await env.shop.invoice_lines(topup_id)
    assert line["total"] == total and "رصيد" not in line["title"]
    assert line["subtitle"].startswith("التسليم إلى: ") and line["subtitle"].endswith(PLAYER)
    assert line["id"] == PLAYER  # the payment page: the ID, and the name when it was checked
    assert await env.shop.invoice_lines("f" * 32) is None

    paid = await env.repo.apply_payment({"order_id": f"{topup_id}-1", "txn": "T1", "type": "PURCHASE",
                                         "status": "Approved", "amount": topup.amount, "reason": ""})
    assert paid.result == "paid"
    await env.shop.after_paid(paid.topup)
    await env.shop.after_paid(paid.topup)  # a repeated notice places nothing more
    assert len(env.fake.orders) == 1
    assert await env.shop.checkout_state(topup_id, user) == "done"
    assert (await env.repo.get_user(TG)).balance == Decimal("0")  # the wallet paid its 5, nothing extra
    # The statement says "paid by card", not "wallet topped up".
    kinds = [e.type for e in await env.repo.ledger_for_user(TG, limit=10)]
    assert "card_pay" in kinds and "topup" not in kinds


async def test_card_pays_exactly_the_cart_even_below_the_top_up_minimum(env):
    """A small cart: the card pays its price, not the wallet top-up minimum,
    so nothing extra lands in the wallet."""
    from bot.shop import card_share

    assert card_share(Decimal("3.50"), Decimal("0")) == Decimal("3.50")
    assert card_share(Decimal("3.50"), Decimal("3.00")) == Decimal("1.00")   # the card's floor
    assert card_share(Decimal("0.60"), Decimal("0")) == Decimal("0.60")
    assert card_share(Decimal("20"), Decimal("50")) == Decimal("20")         # card chosen: the card pays
    token = await env.login()
    user = await env.shop.session_user(token)
    items = [{"pid": 18, "qty": 1, "values": [PLAYER]}]
    total = (await env.shop.quote(items)).total
    assert total < env.settings.topup_min
    result = await env.shop.checkout(user, items, str(total), "card", "44444444-4444-4444-8444-444444444444")
    topup_id = result["url"].rsplit("/", 1)[1]
    topup = await env.repo.get_topup(topup_id)
    assert topup.amount == total
    paid = await env.repo.apply_payment({"order_id": f"{topup_id}-1", "txn": "T2", "type": "PURCHASE",
                                         "status": "Approved", "amount": topup.amount, "reason": ""})
    await env.shop.after_paid(paid.topup)
    assert (await env.repo.get_user(TG)).balance == Decimal("0")


async def test_pages_render(env):
    token = await env.login()
    user = await env.shop.session_user(token)
    cats = await env.shop.categories()
    info, cat = await env.shop.product(365)
    ctx = {"store": "TR Store", "bot_username": "trstore_bot",
           "user": {"name": user.first_name, "balance_text": env.shop.money(user.balance)}}
    pages = [
        P.home(ctx, cats, env.shop.money), P.games(ctx, cats), P.category(ctx, cat, env.shop.money),
        P.product(ctx, info, cat, env.shop.money), P.cart(ctx, True, "10"), P.login(ctx, "/cart"),
        P.orders(ctx, [], env.shop.money, _params_of, _flatten),
        P.account(ctx, user, env.shop.money), P.waiting(ctx, "a" * 32),
        P.wallet(ctx, user, env.shop.money, [Decimal("20"), Decimal("50")], Decimal("10"), Decimal("150"), True),
        P.wallet(ctx, user, env.shop.money, [], Decimal("10"), Decimal("150"), False),
        P.home({"store": "S", "bot_username": "", "user": None}, [], env.shop.money),
    ]
    for body in pages:
        assert body.startswith("<!doctype html>") and body.rstrip().endswith("</html>")
        assert "<script>" not in body  # strict CSP: no inline scripts


async def test_closed_store_refuses_checkout(env):
    token = await env.login()
    user = await env.shop.session_user(token)
    await env.repo.update_settings(store_open=False)
    env.runtime.invalidate()
    with pytest.raises(ShopError):
        await env.shop.checkout(user, [{"pid": 18, "qty": 1, "values": [PLAYER]}], "1.21", "wallet",
                                "0" * 8 + "-0000-4000-8000-" + "0" * 12)
    await env.repo.update_settings(category_images={category_key("PUBG Global ID UC"): "/img/abc"})
    env.runtime.invalidate()
    assert any(c["image"] == "/img/abc" for c in await env.shop.categories())


async def test_fixed_prices_dont_close_the_store_while_the_provider_is_down(monkeypatch):
    """With fixed prices the store checks the provider's list for packs sold below cost.
    Right after a restart, with the provider refusing, there is no list: the store stays
    open with the owner's own products instead of «الخدمة غير متاحة»."""
    from bot.g4s import G4SUnavailable
    env = Env()
    await env.repo.update_settings(product_prices={"18": "1.00"})
    env.runtime.invalidate()

    async def refuse(ids=None):
        raise G4SUnavailable("Non-JSON response (HTTP 403)")

    class Own:
        async def active_ids(self):
            return frozenset({900_000_001})

    monkeypatch.setattr(env.catalog.api, "products", refuse)
    monkeypatch.setattr(env.catalog, "own", Own())
    assert await env.shop.visible_ids() == frozenset({900_000_001})


async def test_the_provider_s_refusal_page_is_named_in_the_log():
    """A refusal that is not the API (a firewall, Cloudflare) says what it is in the log."""
    import httpx

    from bot.g4s import G4SClient, G4SUnavailable

    def answer(request):
        return httpx.Response(403, headers={"server": "cloudflare", "cf-ray": "x", "content-type": "text/html"},
                              text="<html><head><title>Attention Required! | Cloudflare</title></head><body>blocked</body></html>")

    api = G4SClient("token", transport=httpx.MockTransport(answer))
    with pytest.raises(G4SUnavailable) as caught:
        await api.products()
    assert str(caught.value) == "Non-JSON response (HTTP 403): server=cloudflare cf-ray, page='Attention Required! | Cloudflare'"
    assert "token" not in str(caught.value)
    await api.aclose()


async def test_the_store_stays_open_when_the_provider_is_down(monkeypatch, caplog):
    """The provider fails: customers keep the last list (or, with none yet, the owner's
    own products); the owner's manager still says the provider is down."""
    from bot import catalog as C
    from bot.g4s import G4SUnavailable

    calls = {"n": 0}

    class Api:
        async def products(self, ids=None):
            calls["n"] += 1
            raise G4SUnavailable("down")

    class Own:
        async def products(self):
            from bot.g4s import Product, QtyRule
            return [Product(id=900_000_001, name="كود", price=1, params=[], category_name="أكوادي", available=True,
                            qty=QtyRule("one"), product_type="package", parent_id=0)]

    cat = C.Catalog(Api())
    cat.own = Own()
    shown = await cat.categories(frozenset())  # nothing kept yet: the owner's products only
    assert [c.name for c in shown] == ["أكوادي"]
    await cat.categories(frozenset())
    assert calls["n"] == 1  # failed a moment ago: not asked again on every page
    why = [r.getMessage() for r in caplog.records if "Provider product list failed" in r.getMessage()]
    assert why == ["Provider product list failed: G4SUnavailable: down"]  # the log says why, once
    with pytest.raises(G4SUnavailable):
        await cat.categories(None)  # the owner's manager
    with pytest.raises(G4SUnavailable):
        await cat.all_products()  # jobs never take "no list" for "no products"

    h = Env()
    await h.catalog.all_products()  # a list from when the provider worked
    kept = len(await h.catalog.all_products())

    async def down(ids=None):
        raise G4SUnavailable("down")

    monkeypatch.setattr(h.catalog.api, "products", down)
    monkeypatch.setattr(h.catalog, "_loaded_at", 0.0)  # the list is old: time to ask again
    assert len(await h.catalog.all_products()) == kept  # the provider failed: the last list stays
