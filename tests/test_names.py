"""PUBG player names: the book that keeps them (found 24 hours, unknown 30 minutes, nothing when
the provider can't answer), and who may make us ask the provider: signed-in customers only, 10
asks an hour per account from the button and the bot together (the website's cart, checkout and
saved IDs never ask, they show what the button kept), none more
that hour once 5 found no player (the owner is told), and the whole store 30 a minute, 300 an hour."""
from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal

from bot import names as N
from bot import shop_pages as P
from bot import shop_web as W
from bot.catalog import category_key
from bot.names import NAMES, NameBook
from bot.repo import utcnow
from tests.test_bot_flow import OWNER
from tests.test_tglogin import CUSTOMER, env  # noqa: F401

PLAYER, NOBODY = "5398770941", "1234567"
PUBG = "PUBG Global ID UC"


def asked(h) -> int:
    return sum(1 for r in h.g4s.requests if r.url.path == "/client/api/checkName")


async def _ready(site):
    h = site.h
    await h.svc.repo.set_products_visible([18], True)
    await h.svc.repo.toggle_name_check(category_key(PUBG))
    h.svc.runtime.invalidate()
    shop = h.app.bot_data["shop"]
    return h, shop, await h.svc.repo.get_user(CUSTOMER)


async def test_the_book_keeps_answers(env):  # noqa: F811
    site, _ = env
    h, shop, user = await _ready(site)
    book = shop.names
    assert h.app.bot_data["svc"].names is book  # one book for the bot and the store
    assert await book.ask(PLAYER) == ("found", "بو゜خالد") and asked(h) == 1
    assert await book.lookup_for(None, PLAYER) == {"state": "found", "name": "بو゜خالد"} and asked(h) == 1
    # after a restart: from the store, not the provider; the ID only as a hash, the name encrypted
    fresh = NameBook(h.svc.repo, h.svc.api)
    assert await fresh.known(PLAYER) == ("found", "بو゜خالد") and asked(h) == 1
    docs = h.store.data[NAMES]
    assert len(docs) == 1 and PLAYER not in str(docs) and "خالد" not in str(docs)
    doc = next(iter(docs.values()))
    assert doc["expire_at"] - doc["at"] == timedelta(hours=24)

    # no player: kept 30 minutes, then asked again
    assert await book.ask(NOBODY) == ("unknown", "") and asked(h) == 2
    assert (await fresh.lookup_for(user.hash, NOBODY))["state"] == "unknown" and asked(h) == 2
    tag = book._tag("pubgm", NOBODY)
    assert h.store.data[NAMES][tag]["expire_at"] - h.store.data[NAMES][tag]["at"] == timedelta(minutes=30)
    h.store.data[NAMES][tag]["expire_at"] = utcnow() - timedelta(seconds=1)
    assert (await NameBook(h.svc.repo, h.svc.api).lookup_for(user.hash, NOBODY))["state"] == "unknown"
    assert asked(h) == 3

    # the provider can't answer: nothing kept, the next try asks again
    async def down(game, user_id):
        return "down", ""
    book.api = type("Down", (), {"check_name_state": staticmethod(down)})()
    assert (await book.lookup_for(user.hash, "7654321"))["state"] == "down"
    assert book._tag("pubgm", "7654321") not in h.store.data[NAMES]
    assert await book.name_for(user.hash, "7654321") == ""
    book.api = h.svc.api


async def test_the_whole_store_asks_at_most_so_many(env, monkeypatch):  # noqa: F811
    site, _ = env
    h, shop, _ = await _ready(site)
    monkeypatch.setattr(N, "STORE_PER_MINUTE", 2)
    book = NameBook(h.svc.repo, h.svc.api)
    assert (await book.ask("1111111"))[0] == "unknown" and (await book.ask("2222222"))[0] == "unknown"
    assert await book.ask("3333333") == ("busy", "") and asked(h) == 2
    assert await book.known("1111111") == ("unknown", "")  # what the book knows is still there
    monkeypatch.setattr(N, "STORE_PER_MINUTE", 100)
    monkeypatch.setattr(N, "STORE_PER_HOUR", 3)
    assert (await book.ask("3333333"))[0] == "unknown" and await book.ask("4444444") == ("busy", "")


async def test_on_the_website_only_the_button_asks(env):  # noqa: F811
    """The cart, checkout and saved IDs never ask the provider, signed in or not: they show a name
    only once the customer pressed «تحقق من الاسم» (kept 24 hours)."""
    site, _ = env
    h, shop, user = await _ready(site)
    items = [{"pid": 18, "qty": 1, "values": [PLAYER]}]
    assert (await shop.quote(items)).lines[0].player_name == "" and asked(h) == 0
    await shop.saved_op(user, {"op": "add", "game": category_key(PUBG), "value": PLAYER, "csrf": ""})
    assert [i["n"] for i in await shop.saved_ids(user)] == [""] and asked(h) == 0
    assert await shop.names.checks_left(user.hash) == 10  # nothing spent
    # the button: asked once, kept; then the cart and saved IDs show it, asking nobody
    assert (await shop.check_player(user, 18, PLAYER))["name"] == "بو゜خالد" and asked(h) == 1
    assert (await shop.quote(items)).lines[0].player_name == "بو゜خالد"
    assert shop.quote_json(await shop.quote(items), None)["lines"][0]["player_name"] == "بو゜خالد"
    await shop.saved_op(user, {"op": "add", "game": category_key(PUBG), "value": "7000001", "csrf": ""})
    assert asked(h) == 1


async def test_ten_an_hour_from_the_button_and_the_bot_together(env):  # noqa: F811
    site, _ = env
    h, shop, user = await _ready(site)
    for i in range(12):
        h.g4s.player_names[f"80000000{i:02d}"] = f"لاعب {i}"
    assert (await shop.check_player(user, 18, "8000000000"))["left"] == 9
    assert await h.svc.names.name_for(h.svc.repo.user_hash(CUSTOMER), "8000000001") == "لاعب 1"  # the bot
    assert await shop.names.checks_left(user.hash) == 8
    for i in range(2, 10):
        assert (await shop.check_player(user, 18, f"80000000{i:02d}"))["state"] == "found"
    r = await shop.check_player(user, 18, "8000000010")
    assert r["state"] == "limit" and r["why"] == "count" and r["per_hour"] == 10 and 55 <= r["wait"] <= 61
    assert asked(h) == 10
    assert await h.svc.names.name_for(h.svc.repo.user_hash(CUSTOMER), "8000000011") == ""  # the bot: no name
    assert asked(h) == 10
    assert (await shop.check_player(user, 18, "8000000005"))["state"] == "found"  # known ones still answer
    # another account has its own 10; an hour later, 10 again
    assert (await shop.check_player(await h.svc.repo.get_user(OWNER), 18, "8000000010"))["state"] == "found"
    h.store.data[N.CHECKS][user.hash]["hour_start"] -= timedelta(hours=1)
    assert (await shop.check_player(user, 18, "8000000011"))["left"] == 9


async def test_the_order_keeps_the_name_it_was_paid_with(env):  # noqa: F811
    """Checked, then paid: the order keeps the name; «طلباتي», the receipt and the receipt check show
    it on its own line, from the order, even once the book has forgotten it."""
    site, _ = env
    h, shop, user = await _ready(site)
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("50"), "owner_credit")
    await shop.check_player(user, 18, PLAYER)
    items = [{"pid": 18, "qty": 1, "values": [PLAYER]}]
    quote = await shop.quote(items)
    cid = "55555555-5555-4555-8555-555555555555"
    result = await shop.checkout(await h.svc.repo.get_user(CUSTOMER), items, str(quote.total), "wallet", cid)
    assert result["state"] == "done"
    h.store.data[NAMES].clear()
    shop.names._mem.clear()
    [order] = await h.svc.repo.orders_for_user(CUSTOMER, 5)
    assert order.player_name == "بو゜خالد" and asked(h) == 1
    card = P.order_card(order, shop.money, W._params_of, W._flatten)
    assert '<span>التسليم إلى</span><b dir="ltr">5398770941</b>' in card
    assert '<span>اسم اللاعب</span><b dir="auto">بو゜خالد</b>' in card
    details = (await shop.verify(order.receipt_no, OWNER, "1.2.3.4"))["details"]
    facts = P.receipt_facts(details, shop.money, W._params_of)
    assert '<span>اسم اللاعب</span><b dir="auto">بو゜خالد</b>' in facts and asked(h) == 1


async def test_five_ids_with_no_player_stop_the_hour_and_tell_the_owner(env):  # noqa: F811
    site, _ = env
    h, shop, user = await _ready(site)
    before = len(h.tg.sent(OWNER))
    for i in range(4):
        assert (await shop.check_player(user, 18, f"700000{i}"))["state"] == "unknown"
    assert len(h.tg.sent(OWNER)) == before
    assert (await shop.check_player(user, 18, "7000004"))["state"] == "unknown"
    alert = h.tg.last_text(OWNER)
    assert "جرّب 5 آيديات ما لها لاعب" in alert and str(CUSTOMER) in alert and "7000004" not in alert
    r = await shop.check_player(user, 18, PLAYER)
    assert r["state"] == "limit" and r["why"] == "wrong" and asked(h) == 5
    assert (await shop.check_player(user, 18, "7000001"))["state"] == "unknown"  # known: still free
    for i in range(3):  # told once an hour
        await shop.names._wrong(user.hash)
    assert len(h.tg.sent(OWNER)) == before + 1


async def test_the_button_and_the_bot(env):  # noqa: F811
    site, _ = env
    h, shop, user = await _ready(site)
    assert await shop.check_player(None, 18, PLAYER) == {"state": "login"}
    assert (await shop.check_player(user, 18, "123"))["state"] == "bad"
    assert (await shop.check_player(user, 18, "٥٣٩٨٧٧٠٩٤١"))["name"] == "بو゜خالد"  # Arabic digits are fine
    await h.svc.repo.toggle_name_check(category_key(PUBG))
    h.svc.runtime.invalidate()
    assert (await shop.check_player(user, 18, PLAYER))["state"] == "off"
    assert (await shop.check_player(user, 999, PLAYER))["state"] == "off"
    # the bot's confirmation takes from the same allowance
    await h.svc.repo.toggle_name_check(category_key(PUBG))
    h.svc.runtime.invalidate()
    h.g4s.player_names["9000000001"] = "من البوت"
    assert await h.svc.names.name_for(h.svc.repo.user_hash(CUSTOMER), "9000000001") == "من البوت"
    assert await shop.names.checks_left(user.hash) == 8


async def test_the_button_under_the_id(env):  # noqa: F811
    site, _ = env
    h, shop, _ = await _ready(site)
    cat = await shop.category(category_key(PUBG))
    assert cat["name_check"] is True
    ctx = {"store": "TR", "bot_username": "", "user": {"name": "س", "balance_text": "0"}}
    page = P.category(ctx, cat, shop.money)
    sheet = page.split("data-isheet hidden", 1)[1]
    assert 'data-names="1"' in page and 'data-in="1"' in page
    assert sheet.index('name="f0"') < sheet.index("data-ncheck-go disabled") and "تحقق من الاسم" in sheet
    assert "data-ncheck-go>" in P.category(ctx, cat, shop.money, prefill=PLAYER)  # an ID there: ready
    assert 'data-in="1"' not in P.category({**ctx, "user": None}, cat, shop.money)
    await h.svc.repo.toggle_name_check(category_key(PUBG))
    h.svc.runtime.invalidate()
    page = P.category(ctx, await shop.category(category_key(PUBG)), shop.money)
    assert "data-ncheck" not in page and "data-names" not in page
    js = (await site.get("/s/app.js")).body.decode()
    assert 'api("/api/name", { pid: +p.value, id: v })' in js and "setTimeout(function () { ncResting = false; ncButton(); }, 5000);" in js
    assert 'nout.dataset.sure = "1"; fail("ما لقينا لاعب بهذا الآيدي. لو متأكد منه اضغط مرة ثانية")' in js
    assert 'd.why === "wrong"' in js


async def test_the_name_api(env):  # noqa: F811
    site, _ = env
    await _ready(site)
    headers = {"Content-Type": "application/json", "X-Requested-With": "tr"}
    r = await site.client.fetch(site.url + "/api/name", method="POST", raise_error=False, headers=headers,
                                body=json.dumps({"pid": 18, "id": PLAYER}))
    assert r.code == 200 and json.loads(r.body) == {"state": "login"}
    r = await site.client.fetch(site.url + "/api/name", method="POST", raise_error=False, headers=headers,
                                body=json.dumps({"pid": "x", "id": PLAYER}))
    assert r.code == 400


def test_the_payment_page_shows_the_id_and_the_name_apart():
    from bot import pages

    lines = [{"title": "UC 60", "subtitle": "التسليم إلى: بو゜خالد · 5398770941", "id": "5398770941",
              "player": "بو゜خالد", "amount": "1.21 ر.س"},
             {"title": "UC 325", "subtitle": "التسليم إلى: 7000001", "id": "7000001", "player": "", "amount": "5 ر.س"}]
    page = pages.invoice_page(topup_id="t" * 32, amount=Decimal("6.21"), seconds_left=600, store="TR", lines=lines)
    assert '<small>الآيدي: <bdi dir="ltr">5398770941</bdi></small><small>اسم اللاعب: <bdi>بو゜خالد</bdi></small>' in page
    assert '<small>الآيدي: <bdi dir="ltr">7000001</bdi></small></div>' in page  # not checked: the ID only


async def test_a_check_with_no_answer_is_given_back(env, monkeypatch):  # noqa: F811
    """The provider did not answer (a timeout), or the store's own limit stopped the ask: the
    customer gets the check back, so «تحقق من الاسم» again costs nothing extra."""
    site, _ = env
    h, shop, user = await _ready(site)
    book = shop.names
    assert await book.checks_left(user.hash) == N.PER_HOUR

    async def down(game, user_id):
        return "down", ""
    book.api = type("Down", (), {"check_name_state": staticmethod(down)})()
    for _ in range(N.PER_HOUR + 2):  # more tries than an hour allows: none counted
        out = await book.lookup_for(user.hash, "7654321")
        assert out["state"] == "down" and out["left"] == N.PER_HOUR
    assert await book.checks_left(user.hash) == N.PER_HOUR

    async def broken(game, user_id):
        raise RuntimeError("network")
    book.api = type("Broken", (), {"check_name_state": staticmethod(broken)})()
    try:
        await book.lookup_for(user.hash, "7654321")
    except RuntimeError:
        pass
    assert await book.checks_left(user.hash) == N.PER_HOUR

    book.api = h.svc.api  # the store's limit
    monkeypatch.setattr(N, "STORE_PER_MINUTE", 0)
    assert (await book.lookup_for(user.hash, "7654321"))["state"] == "busy"
    assert await book.checks_left(user.hash) == N.PER_HOUR
    monkeypatch.setattr(N, "STORE_PER_MINUTE", 30)
    assert (await book.lookup_for(user.hash, "5398770941"))["state"] == "found"  # an answer counts
    assert await book.checks_left(user.hash) == N.PER_HOUR - 1
