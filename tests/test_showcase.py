"""The store as the owner arranges it from the panel: the order of games and packs,
how pack names show, where the quantity sits, and each pack's description."""
from __future__ import annotations

import re
from decimal import Decimal

import pytest

from bot import shop_pages as P
from bot.showcase import moved, ordered
from tests.test_admin import Site
from tests.test_bot_flow import OWNER
from tests.test_payments import PayHarness


def test_order_helpers():
    assert ordered(["a", "b", "c", "d"], ["c", "a"]) == ["c", "a", "b", "d"]  # the rest keep their order, after
    assert ordered([3, 1, 2], None) == [3, 1, 2]
    assert moved(["a", "b", "c"], "c", "up") == ["a", "c", "b"]
    assert moved(["a", "b", "c"], "a", "up") == ["a", "b", "c"]
    assert moved(["a", "b", "c"], "a", "down") == ["b", "a", "c"]
    assert moved(["a", "b", "c"], "c", "top") == ["c", "a", "b"]
    assert moved(["a", "b"], "x", "up") == ["a", "b"]


def test_description_marks_and_escaping():
    html = P.rich("# وش تحصل\n- 60 **شدة**\n- فوري\n\n> تأكد من الآيدي\nسطر <b>عادي</b>\nوسطر ثاني")
    assert '<h3 class="rt-h">وش تحصل</h3>' in html
    assert '<ul class="rt-list"><li>60 <b>شدة</b></li><li>فوري</li></ul>' in html
    assert '<p class="rt-note">تأكد من الآيدي</p>' in html
    assert "<p>سطر &lt;b&gt;عادي&lt;/b&gt;<br>وسطر ثاني</p>" in html
    assert P.rich("") == ""


@pytest.fixture
async def site():
    h = PayHarness()
    await h.app.initialize()
    await h.text(OWNER, "/start")
    s = Site(h)
    yield s
    s.close()
    await h.app.shutdown()


async def test_arranged_from_the_owner_panel(site):
    h = site.h
    shop = h.app.bot_data["shop"]
    own = h.svc.catalog.own
    a = await own.create("60 شدة", "شدات", Decimal("5"), Decimal("0"), "manual", ["ايدي"])
    b = await own.create("325 شدة", "شدات", Decimal("20"), Decimal("0"), "manual", ["ايدي"])
    c = await own.create("تنين ماكس", "خدمات", Decimal("99"), Decimal("0"), "manual", [])
    await site.login()
    assert 'href="/admin/showcase"' in (await site.get("/admin")).body.decode()

    cats = await shop.categories()
    keys = [x["key"] for x in cats]
    services = next(x for x in cats if x["name"] == "خدمات")
    shoot = next(x for x in cats if x["name"] == "شدات")
    assert [p["id"] for p in shoot["products"]] == [a, b]  # from the cheapest by default

    page = (await site.get("/admin/showcase")).body.decode()
    assert "الألعاب بالترتيب" in page and "مكان خانة الكمية" in page and f'href="/admin/showcase/{services["key"]}"' in page
    token = await site.csrf("/admin/showcase")

    # a game to the top, on the store's pages too
    r = await site.post("/admin/showcase", {"csrf": token, "do": "move", "key": services["key"], "how": "top"})
    assert r.code == 302 and r.headers["Location"] == f"/admin/showcase?m=moved#c-{services['key']}"
    h.svc.runtime.invalidate()
    assert [x["key"] for x in await shop.categories()][0] == services["key"]
    assert len(await shop.categories()) == len(keys)

    # packs: the dearer first, a description, whole names in large type, the quantity as its own step
    path = f"/admin/showcase/{shoot['key']}"
    game = (await site.get(path)).body.decode()
    assert "الباقات بالترتيب" in game and "شكل الباقات في هذي اللعبة" in game and 'href="/admin/showcase"' in game
    r = await site.post(path, {"csrf": token, "do": "move", "pid": str(b), "how": "up"})
    assert r.headers["Location"] == f"{path}?m=moved#p-{b}"
    r = await site.post(path, {"csrf": token, "do": "desc", "pid": str(b), "desc": "# وش تحصل\n- 325 **شدة**"})
    assert r.headers["Location"] == f"{path}?m=desc_saved&p={b}#p-{b}"
    await site.post(path, {"csrf": token, "do": "display", "mode": "full", "size": "l"})
    await site.post("/admin/showcase", {"csrf": token, "do": "qty", "place": "step"})
    assert (await site.post(path, {"csrf": token, "do": "display", "mode": "x", "size": "l"})).headers[
        "Location"].endswith("m=bad")
    assert (await site.post(path, {"csrf": token, "do": "desc", "pid": str(c), "desc": "x"})).headers[
        "Location"].endswith("m=notfound")  # not a pack of this game

    h.svc.runtime.invalidate()
    shoot = next(x for x in await shop.categories() if x["name"] == "شدات")
    assert [p["id"] for p in shoot["products"]] == [b, a]
    assert shoot["name_mode"] == "full" and shoot["name_size"] == "l" and shoot["qty_place"] == "step"
    assert shoot["products"][0]["desc"].startswith("# وش تحصل")
    html = P.category({"store": "TR", "bot_username": "", "user": None}, shoot, shop.money)
    assert html.index(f'value="{b}"') < html.index(f'value="{a}"')
    assert 'class="pack pack--l"' in html and '<span class="pack__name" dir="auto">325 شدة</span>' in html
    assert "data-qty-step hidden" in html  # one at a time: the step stays hidden
    assert '<h3 class="rt-h">وش تحصل</h3>' in html and "<b>شدة</b>" in html
    game = (await site.get(path + f"?p={b}")).body.decode()
    assert re.search(r'<details class="sc-more" open>', game) and '<h3 class="rt-h">وش تحصل</h3>' in game

    # back to the defaults
    await site.post(path, {"csrf": token, "do": "reset"})
    await site.post("/admin/showcase", {"csrf": token, "do": "reset"})
    await site.post(path, {"csrf": token, "do": "desc", "pid": str(b), "desc": "  "})
    h.svc.runtime.invalidate()
    shoot = next(x for x in await shop.categories() if x["name"] == "شدات")
    assert [p["id"] for p in shoot["products"]] == [a, b] and shoot["products"][1]["desc"] == ""
    assert [x["key"] for x in await shop.categories()] == keys
