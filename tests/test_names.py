"""PUBG player names: the book that keeps them (found 5 hours, unknown 30 minutes, nothing when
the provider can't answer), and «تحقق من الاسم» in the order sheet: signed-in customers, the
owner's games with the name check on, 10 checks an hour per account that reach the provider."""
from __future__ import annotations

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


async def test_the_book_keeps_answers_and_asks_the_provider_once(env):  # noqa: F811
    site, _ = env
    h, shop, _ = await _ready(site)
    book = shop.names
    assert h.app.bot_data["svc"].names is book  # one book for the bot and the store
    assert await book.lookup(PLAYER) == ("found", "بو゜خالد") and asked(h) == 1
    assert await book.lookup(PLAYER) == ("found", "بو゜خالد") and asked(h) == 1  # kept
    # after a restart: from the store, not the provider; the ID only as a hash, the name encrypted
    fresh = NameBook(h.svc.repo, h.svc.api)
    assert await fresh.known(PLAYER) == ("found", "بو゜خالد") and asked(h) == 1
    docs = h.store.data[NAMES]
    assert len(docs) == 1 and PLAYER not in str(docs) and "خالد" not in str(docs)
    doc = next(iter(docs.values()))
    assert timedelta(hours=4, minutes=59) < doc["expire_at"] - doc["at"] <= timedelta(hours=5)

    # no player: kept 30 minutes, then asked again
    assert await book.lookup(NOBODY) == ("unknown", "") and asked(h) == 2
    assert await fresh.lookup(NOBODY) == ("unknown", "") and asked(h) == 2
    tag = book._tag("pubgm", NOBODY)
    assert h.store.data[NAMES][tag]["expire_at"] - h.store.data[NAMES][tag]["at"] == timedelta(minutes=30)
    h.store.data[NAMES][tag]["expire_at"] = utcnow() - timedelta(seconds=1)
    assert await NameBook(h.svc.repo, h.svc.api).lookup(NOBODY) == ("unknown", "") and asked(h) == 3

    # the provider can't answer: nothing kept, the next try asks again
    async def down(game, user_id):
        return "down", ""
    book.api = type("Down", (), {"check_name_state": staticmethod(down)})()
    assert await book.lookup("7654321") == ("down", "") and book._tag("pubgm", "7654321") not in h.store.data[NAMES]
    assert await book.name("7654321") == ""
    book.api = h.svc.api


async def test_the_whole_store_asks_at_most_so_many_a_minute(env, monkeypatch):  # noqa: F811
    site, _ = env
    h, shop, _ = await _ready(site)
    monkeypatch.setattr(N, "STORE_PER_MINUTE", 2)
    book = NameBook(h.svc.repo, h.svc.api)
    assert (await book.ask("1111111"))[0] == "unknown" and (await book.ask("2222222"))[0] == "unknown"
    assert await book.ask("3333333") == ("busy", "") and asked(h) == 2
    assert await book.lookup("1111111") == ("unknown", "")  # what the book knows is still there


async def test_check_the_name_from_the_order_sheet(env):  # noqa: F811
    site, _ = env
    h, shop, user = await _ready(site)
    assert await shop.check_player(None, 18, PLAYER) == {"state": "login"}  # signed in only
    assert (await shop.check_player(user, 18, "123"))["state"] == "bad"
    r = await shop.check_player(user, 18, "٥٣٩٨٧٧٠٩٤١")  # Arabic digits are fine
    assert r == {"state": "found", "name": "بو゜خالد", "left": 9}
    r = await shop.check_player(user, 18, PLAYER)  # known: costs nothing
    assert r["state"] == "found" and r["left"] == 9 and asked(h) == 1
    assert (await shop.check_player(user, 18, NOBODY))["state"] == "unknown"

    # 10 an hour that reach the provider; then the limit, with the minutes to wait
    for i in range(8):
        assert (await shop.check_player(user, 18, f"70000000{i}"))["state"] == "unknown"
    r = await shop.check_player(user, 18, "7999999")
    assert r["state"] == "limit" and 55 <= r["wait"] <= 61 and r["per_hour"] == 10 and asked(h) == 10
    assert (await shop.check_player(user, 18, PLAYER))["state"] == "found"  # known ones still answer
    # another account has its own 10
    other = await h.svc.repo.get_user(OWNER)
    assert (await shop.check_player(other, 18, "7999999"))["state"] == "unknown"
    # an hour later: 10 again
    h.store.data[N.CHECKS][user.hash]["hour_start"] -= timedelta(hours=1)
    assert (await shop.check_player(user, 18, "7888888"))["left"] == 9

    # only on the provider's packs of a game with the check on
    await h.svc.repo.toggle_name_check(category_key(PUBG))
    h.svc.runtime.invalidate()
    assert (await shop.check_player(user, 18, PLAYER))["state"] == "off"
    assert (await shop.check_player(user, 999, PLAYER))["state"] == "off"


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
    page = P.category(ctx, cat, shop.money, prefill=PLAYER)
    assert "data-ncheck-go>" in page  # an ID already there: the button is ready
    assert 'data-in="1"' not in P.category({**ctx, "user": None}, cat, shop.money)
    await h.svc.repo.toggle_name_check(category_key(PUBG))
    h.svc.runtime.invalidate()
    page = P.category(ctx, await shop.category(category_key(PUBG)), shop.money)
    assert "data-ncheck" not in page and "data-names" not in page
    js = (await site.get("/s/app.js")).body.decode()
    assert 'api("/api/name", { pid: +p.value, id: v })' in js and "setTimeout(function () { ncResting = false; ncButton(); }, 5000);" in js
    assert 'nout.dataset.sure = "1"; fail("ما لقينا لاعب بهذا الآيدي. لو متأكد منه اضغط مرة ثانية")' in js


async def test_the_name_api(env):  # noqa: F811
    site, _ = env
    await _ready(site)
    import json

    r = await site.client.fetch(site.url + "/api/name", method="POST", raise_error=False,
                                headers={"Content-Type": "application/json", "X-Requested-With": "tr"},
                                body=json.dumps({"pid": 18, "id": PLAYER}))
    assert r.code == 200 and json.loads(r.body) == {"state": "login"}
    r = await site.client.fetch(site.url + "/api/name", method="POST", raise_error=False,
                                headers={"Content-Type": "application/json", "X-Requested-With": "tr"},
                                body=json.dumps({"pid": "x", "id": PLAYER}))
    assert r.code == 400
