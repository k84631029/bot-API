"""PUBG player names: the book that keeps them (found 5 hours, unknown 30 minutes, nothing when
the provider can't answer), and who may make us ask the provider: signed-in customers only, 10
asks an hour per account from the button, the cart, saved IDs and the bot together, none more
that hour once 5 found no player (the owner is told), and the whole store 30 a minute, 300 an hour."""
from __future__ import annotations

import json
from datetime import timedelta

from bot import names as N
from bot import shop_pages as P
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
    assert timedelta(hours=4, minutes=59) < doc["expire_at"] - doc["at"] <= timedelta(hours=5)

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


async def test_signed_out_visitors_never_make_us_ask(env):  # noqa: F811
    site, _ = env
    h, shop, user = await _ready(site)
    items = [{"pid": 18, "qty": 1, "values": [PLAYER]}]
    quote = await shop.quote(items)  # the cart, signed out
    assert quote.lines[0].player_name == "" and asked(h) == 0
    assert (await shop.names.lookup_for(None, PLAYER))["state"] == "login"
    quote = await shop.quote(items, user=user)  # signed in: one of their asks
    assert quote.lines[0].player_name == "بو゜خالد" and asked(h) == 1
    assert await shop.names.checks_left(user.hash) == 9
    assert (await shop.quote(items)).lines[0].player_name == "بو゜خالد"
    assert asked(h) == 1  # now known: everyone sees it, nobody asks again
    data = shop.quote_json(await shop.quote(items), None)
    assert data["lines"][0]["player_name"] == "بو゜خالد"


async def test_ten_an_hour_from_every_place_together(env):  # noqa: F811
    site, _ = env
    h, shop, user = await _ready(site)
    for i in range(12):
        h.g4s.player_names[f"80000000{i:02d}"] = f"لاعب {i}"
    # the button, the cart, saved IDs: one allowance
    assert (await shop.check_player(user, 18, "8000000000"))["left"] == 9
    await shop.quote([{"pid": 18, "qty": 1, "values": ["8000000001"]}], user=user)
    assert await shop.names.checks_left(user.hash) == 8
    for i in range(2, 10):
        assert (await shop.check_player(user, 18, f"80000000{i:02d}"))["state"] == "found"
    r = await shop.check_player(user, 18, "8000000010")
    assert r["state"] == "limit" and r["why"] == "count" and r["per_hour"] == 10 and 55 <= r["wait"] <= 61
    assert asked(h) == 10
    assert (await shop.quote([{"pid": 18, "qty": 1, "values": ["8000000011"]}], user=user)).lines[0].player_name == ""
    assert asked(h) == 10  # the cart too: no name, the order still goes on
    assert (await shop.check_player(user, 18, "8000000005"))["state"] == "found"  # known ones still answer
    # another account has its own 10; an hour later, 10 again
    assert (await shop.check_player(await h.svc.repo.get_user(OWNER), 18, "8000000010"))["state"] == "found"
    h.store.data[N.CHECKS][user.hash]["hour_start"] -= timedelta(hours=1)
    assert (await shop.check_player(user, 18, "8000000011"))["left"] == 9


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
