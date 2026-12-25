"""The store as the owner arranges it from the panel: the order of games and packs,
how pack names show, where the quantity sits, and each pack's description."""
from __future__ import annotations

import re
from decimal import Decimal

import pytest

from bot import shop_pages as P
from bot.own import is_own_id
from bot.showcase import moved, ordered
from tests.test_admin import Site
from tests.test_bot_flow import OWNER
from tests.test_payments import PayHarness
from tests.test_tglogin import env  # noqa: F401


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


async def test_a_game_of_gifts_sent_inside_the_game(site):
    """A game of the owner's own products delivered inside PUBG, set to the provider's way from the
    panel: cards, «اطلب الآن» opening a sheet for the fields (the one asking for the ID in digits,
    wherever it is), the note on the friend request and the mode, and «كذا يوصلك طلبك» under the
    products in five steps, with the very fields and quantity. Back to the page's steps after."""
    import html as H
    import json

    h = site.h
    shop = h.app.bot_data["shop"]
    own = h.svc.catalog.own
    a = await own.create("تنين ماكس شعلة", "هبات برين روت رويال", Decimal("33"), Decimal("0"), "manual",
                         ["اسم اللاعب", "ايدي ببجي"], max_qty=10)
    await own.create("بطة برين روت", "هبات برين روت رويال", Decimal("25"), Decimal("0"), "manual", ["ايدي اللاعب"])
    await h.svc.repo.set_products_visible([18], True)  # and a game of the provider's
    h.svc.runtime.invalidate()
    await site.login()
    cats = await shop.categories()
    gifts = next(x for x in cats if x["name"] == "هبات برين روت رويال")
    assert gifts["flow"] is None
    path = f"/admin/showcase/{gifts['key']}"
    page = (await site.get(path)).body.decode()
    assert "طريقة الطلب في هذي اللعبة" in page and 'name="kind" value="page" checked' in page
    provider = next(x for x in cats if not any(is_own_id(p["id"]) for p in x["products"]))
    assert "طريقة الطلب" not in (await site.get(f"/admin/showcase/{provider['key']}")).body.decode()

    token = await site.csrf(path)
    assert (await site.post(path, {"csrf": token, "do": "flow", "kind": "x"})).headers["Location"].endswith("m=bad")
    r = await site.post(path, {"csrf": token, "do": "flow", "kind": "friend", "mode": "  Brainrot   Royale "})
    assert r.headers["Location"] == f"{path}?m=saved"
    h.svc.runtime.invalidate()
    gifts = next(x for x in await shop.categories() if x["name"] == "هبات برين روت رويال")
    assert gifts["flow"] == {"kind": "friend", "mode": "Brainrot Royale"}
    assert 'name="kind" value="friend" checked' in (await site.get(path)).body.decode()

    ctx = {"store": "TR Store", "bot_username": "", "user": None}
    page = P.product(ctx, next(x for x in gifts["products"] if x["id"] == a), gifts, shop.money)
    assert page.count('class="pack-slot pack-slot--card"') == 2 and "data-isheet hidden" in page
    assert 'data-idat="1"' in page and 'data-idat="0"' in page  # the ID field: second, or first
    assert "اطلب الآن" in page and "اشحن الآن" not in page
    sheet = page.split("data-isheet hidden", 1)[1]
    assert 'name="f0" required autocomplete="off" maxlength="120"' in sheet  # the name: their own words
    assert 'name="f1" required autocomplete="off" maxlength="15" inputmode="numeric"' in sheet  # the ID: digits
    assert "قبل لا تكمل" in sheet and "Brainrot Royale" in sheet and "ويصير مكتمل أول ما يوصلك طلبك" in sheet
    assert 'class="h3d h3d--5" data-h3d' in page and "كذا يوصلك طلبك" in page and "/s/phone3d.js?v=" in page
    cfg = json.loads(H.unescape(page.split('data-cfg="', 1)[1].split('"', 1)[0]))
    assert cfg["flow"] == "friend" and cfg["mode"] == "Brainrot Royale" and '>اختر الهيبة<small class="step__count">' in page
    assert [s[0] for s in cfg["steps"]] == ["اختر الهيبة", "اكتب بياناتك", "ادفع", "نضيفك داخل ببجي", "الطلب في الطور"]
    assert len(cfg["shots"]) == 6 and cfg["shots"][0].startswith("/s/g/1.webp?v=")  # the owner's screenshots
    assert "Brainrot Royale" in cfg["steps"][4][1] and len(cfg["notes"]) == 5 and cfg["buy"] == "اطلب الآن"
    # the phone shows what the customer fills in: the same fields, in order, the ID one, the quantity
    assert cfg["packs"][cfg["pick"]]["name"] == "تنين ماكس شعلة" and cfg["fields"] == ["اسم اللاعب", "ايدي ببجي"]
    assert cfg["idAt"] == 1 and cfg["qty"] == {"min": 1, "max": 10}
    assert "هدية" not in json.dumps([cfg["steps"], cfg["short"], cfg["notes"], cfg["say"]], ensure_ascii=False)
    assert page.index("data-h3d") > page.index('class="buybar"')

    # an empty name: the default; back to the steps on the page
    await site.post(path, {"csrf": token, "do": "flow", "kind": "friend", "mode": " "})
    h.svc.runtime.invalidate()
    assert next(x for x in await shop.categories() if x["key"] == gifts["key"])["flow"]["mode"] == "Brainrot Royale"
    await site.post(path, {"csrf": token, "do": "flow", "kind": "page"})
    h.svc.runtime.invalidate()
    gifts = next(x for x in await shop.categories() if x["key"] == gifts["key"])
    assert gifts["flow"] is None
    page = P.category(ctx, gifts, shop.money)
    assert "data-isheet" not in page and "data-h3d" not in page and "data-idat" not in page and "اشحن الآن" in page
    assert a in [p["id"] for p in gifts["products"]]


async def test_the_gift_screenshots_are_served(env):  # noqa: F811
    """The owner's PUBG screenshots for «كذا يوصلك طلبك»: small WebP files, cached for good."""
    site, _ = env
    r = await site.get("/s/g/1.webp?v=x")
    assert r.code == 200 and r.headers["Content-Type"] == "image/webp" and r.body[8:12] == b"WEBP"
    assert "immutable" in r.headers["Cache-Control"] and len(P.GIFT_SHOTS_DATA) == 6
    assert all(len(b) < 250_000 for b in P.GIFT_SHOTS_DATA.values())
    assert (await site.get("/s/g/7.webp")).code == 404
