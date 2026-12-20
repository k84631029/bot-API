"""The owner's own products: codes handed over at once, manual orders delivered
(with a text) or refunded from the bot, sold beside the provider's products and
never sent to the provider. Plus the picture compression for category images."""
from __future__ import annotations

import io
from decimal import Decimal

import pytest

from bot.images import BadImage, compress
from bot.own import OWN_BASE, is_own_id
from tests.test_admin import PNG, Site, _card
from tests.test_bot_flow import CUSTOMER, OWNER, Harness
from tests.test_payments import PayHarness


@pytest.fixture
async def h():
    harness = Harness()
    await harness.app.initialize()
    await harness.svc.repo.set_products_visible([18, 365], True)
    await harness.text(CUSTOMER, "/start")
    await harness.text(OWNER, "/start")
    await harness.svc.repo.adjust_balance(CUSTOMER, Decimal("100"), "owner_credit")
    yield harness
    await harness.app.shutdown()


def own(h):
    return h.svc.catalog.own


async def buy(h, pid: int, *answers: str):
    await h.press(CUSTOMER, f"p:{pid}")
    for text in answers:
        await h.text(CUSTOMER, text)
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b.get("callback_data", "").startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    return (await h.svc.repo.orders_for_user(CUSTOMER, limit=1))[0]


async def balance(h, uid=CUSTOMER):
    return (await h.svc.repo.get_user(uid)).balance


async def test_codes_are_handed_over_at_once(h):
    pid = await own(h).create("بطاقة آيتونز 50$", "بطاقات آيتونز", Decimal("190"), Decimal("180"), "instant", [])
    assert is_own_id(pid) and pid > OWN_BASE
    assert await own(h).add_codes(pid, "AAA-111\nBBB-222\nAAA-111\n\n") == (2, 1)  # the repeat is skipped
    assert await own(h).add_codes(pid, "BBB-222") == (0, 1)

    # Sold beside the provider's categories, at the owner's price.
    cats = await h.svc.catalog.categories(await h.svc.runtime.visible_products())
    assert "بطاقات آيتونز" in [c.name for c in cats] and len(cats) >= 2
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("300"), "owner_credit")

    first = await buy(h, pid)
    assert first.status == "accept" and first.amount == Decimal("190")
    code1 = first.replay[0]
    assert code1 in ("AAA-111", "BBB-222") and code1 in h.tg.last_text(CUSTOMER)
    second = await buy(h, pid)
    assert {code1, second.replay[0]} == {"AAA-111", "BBB-222"}  # never the same code twice
    assert await balance(h) == Decimal("400") - Decimal("380")
    assert "باقي 0 كود" in h.tg.last_text(OWNER)

    # Out of codes: no longer offered, and nothing is charged.
    assert await own(h).stock(pid) == 0
    cats = await h.svc.catalog.categories(await h.svc.runtime.visible_products())
    assert "بطاقات آيتونز" not in [c.name for c in cats]
    assert not [r for r in h.g4s.requests if "newOrder" in str(r.url)]  # never sent to the provider


async def test_a_code_race_refunds(h, monkeypatch):
    pid = await own(h).create("بطاقة", "بطاقات", Decimal("10"), Decimal("0"), "instant", [])
    await own(h).add_codes(pid, "ONLY")

    async def gone(*args):
        return None

    monkeypatch.setattr(own(h), "_take", gone)  # someone took the last code a moment earlier
    order = await buy(h, pid)
    assert order.status == "reject" and order.refunded
    assert await balance(h) == Decimal("100")
    assert "نفدت أكواد" in h.tg.last_text(OWNER)


async def test_low_stock_is_reported(h):
    pid = await own(h).create("بطاقة", "بطاقات", Decimal("5"), Decimal("0"), "instant", [])
    await own(h).add_codes(pid, "1\n2\n3\n4")
    await buy(h, pid)
    assert "باقي 3 كود" in h.tg.last_text(OWNER)


async def test_manual_order_delivered_with_a_text(h):
    pid = await own(h).create("نتفلكس شهر", "اشتراكات", Decimal("25"), Decimal("15"), "manual", ["الإيميل"])
    await h.press(CUSTOMER, f"p:{pid}")
    assert "الإيميل" in h.tg.last_text(CUSTOMER)  # the owner's own field name, not "ايدي الشحن"
    await h.text(CUSTOMER, "me@mail.com")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b.get("callback_data", "").startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    order = (await h.svc.repo.orders_for_user(CUSTOMER, limit=1))[0]
    assert order.status == "manual" and await balance(h) == Decimal("75")
    assert "قيد التنفيذ" in h.tg.last_text(CUSTOMER)

    card = h.tg.last_text(OWNER)
    assert "طلب يدوي" in card and "me@mail.com" in card and "نتفلكس شهر" in card
    buttons = [b["callback_data"] for b in h.tg.last_buttons(OWNER)]
    assert buttons == [f"a:jo:{order.uuid}", f"a:jx:{order.uuid}"]

    await h.press(OWNER, f"a:jo:{order.uuid}")
    assert "أرسل الحين النص" in h.tg.last_text(OWNER)
    await h.text(OWNER, "user: me@mail.com\npass: 1234")
    done = await h.svc.repo.get_order(order.uuid)
    assert done.status == "accept" and done.replay == ["user: me@mail.com\npass: 1234"]
    news = h.tg.last_text(CUSTOMER)
    assert "اكتمل طلبك" in news and "pass: 1234" in news and "الإيميل" in news
    assert "تم التسليم" in h.tg.last_text(OWNER)

    await h.press(OWNER, f"a:jo:{order.uuid}")  # an old card: nothing happens twice
    assert "تم تسليمه" in h.tg.last_text(OWNER)
    assert not [r for r in h.g4s.requests if "newOrder" in str(r.url)]


async def test_manual_order_refunded_or_delivered_without_text(h):
    pid = await own(h).create("خدمة", "خدمات", Decimal("20"), Decimal("0"), "manual", ["الآيدي"])
    order = await buy(h, pid, "123")
    await h.press(OWNER, f"a:jx:{order.uuid}")
    assert "متأكد" in h.tg.last_text(OWNER)
    assert (await h.svc.repo.get_order(order.uuid)).status == "manual"  # nothing before confirming
    await h.press(OWNER, f"a:jr:{order.uuid}")
    refunded = await h.svc.repo.get_order(order.uuid)
    assert refunded.status == "reject" and refunded.refunded and await balance(h) == Decimal("100")
    assert "رجع المبلغ" in h.tg.last_text(CUSTOMER)

    second = await buy(h, pid, "456")
    await h.press(OWNER, f"a:jo:{second.uuid}")
    await h.press(OWNER, f"a:jd:{second.uuid}")
    assert (await h.svc.repo.get_order(second.uuid)).status == "accept"
    assert "اكتمل طلبك" in h.tg.last_text(CUSTOMER)


async def test_the_minute_check_leaves_own_orders_alone(h):
    pid = await own(h).create("خدمة", "خدمات", Decimal("20"), Decimal("0"), "manual", [])
    order = await buy(h, pid)
    before = len(h.g4s.requests)
    await h.svc.orders.reconcile()
    assert len(h.g4s.requests) == before
    assert (await h.svc.repo.get_order(order.uuid)).status == "manual"


async def test_switched_off_and_customers_cannot_see_it(h):
    pid = await own(h).create("خدمة", "خدمات", Decimal("20"), Decimal("0"), "manual", [])
    await own(h).update(pid, active=False)
    assert not await h.svc.runtime.is_visible(pid)
    cats = await h.svc.catalog.categories(await h.svc.runtime.visible_products())
    assert "خدمات" not in [c.name for c in cats]
    assert await h.svc.catalog.all_products() == [p for p in await h.svc.catalog.all_products()
                                                  if not is_own_id(p.id)]  # owner's provider list


@pytest.fixture
async def site():
    h = PayHarness()
    await h.app.initialize()
    await h.text(OWNER, "/start")
    s = Site(h)
    yield s
    s.close()
    await h.app.shutdown()


async def test_managed_from_the_owner_panel(site):
    h = site.h
    await site.login()
    page = (await site.get("/admin/own")).body.decode()
    assert "منتجاتي" in page and "منتج جديد" in page
    assert 'href="/admin/own"' in (await site.get("/admin")).body.decode()

    token = await site.csrf("/admin/own")
    r = await site.post("/admin/own", {"csrf": token, "name": "بطاقة بلايستيشن 20$", "category": "بطاقات بلايستيشن",
                                       "price": "80", "cost": "", "kind": "instant", "fields": ""})
    assert r.code == 302 and r.headers["Location"].endswith("?m=own_added")
    url = r.headers["Location"].split("?")[0]
    pid = int(url.rsplit("/", 1)[1])
    assert (await h.svc.catalog.own.get(pid, fresh=True)).price == Decimal("80")

    r = await site.post(url, {"csrf": token, "do": "codes", "codes": "PS-1\nPS-2\nPS-1"})
    assert r.headers["Location"] == f"{url}?m=codes"
    assert await h.svc.catalog.own.stock(pid) == 2
    detail = (await site.get(url)).body.decode()
    assert "المتبقي: <b>2</b>" in detail and "📋 الأكواد" in detail
    assert '<code dir="ltr" style="word-break:break-all">PS-1</code>' in detail  # behind a tap
    found = (await site.get(url + "?q=ps-2")).body.decode()
    assert ">PS-2</code>" in found and ">PS-1</code>" not in found
    [unused] = [c for c in await h.svc.catalog.own.codes(pid) if c["code"] == "PS-2"]
    r = await site.post(url, {"csrf": token, "do": "delcode", "code": unused["id"]})
    assert r.headers["Location"] == f"{url}?m=code_deleted" and await h.svc.catalog.own.stock(pid) == 1

    await site.post(url, {"csrf": token, "do": "edit", "name": "بطاقة PS 20$", "category": "بطاقات بلايستيشن",
                          "price": "85", "cost": "70", "max_qty": "4"})
    item = await h.svc.catalog.own.get(pid, fresh=True)
    assert item.name == "بطاقة PS 20$" and item.price == Decimal("85") and item.cost == Decimal("70")
    assert item.max_qty == 4 and 'name="max_qty" type="text" value="4"' in (await site.get(url)).body.decode()
    await site.post(f"{url}?do=active", {"csrf": token, "on": "0"})
    assert not (await h.svc.catalog.own.get(pid, fresh=True)).active
    assert (await site.post("/admin/own", {"csrf": token, "name": "", "category": "x", "price": "1",
                                           "kind": "instant"})).headers["Location"].endswith("m=bad")
    assert (await site.post(url, {"csrf": "wrong", "do": "delete"})).headers["Location"].endswith("m=csrf")

    r = await site.post(url, {"csrf": token, "do": "delete"})
    assert r.headers["Location"] == "/admin/own?m=own_deleted"
    assert await h.svc.catalog.own.get(pid, fresh=True) is None
    assert await h.svc.catalog.own.stock(pid) == 0


def test_pictures_are_made_small():
    from PIL import Image

    buf = io.BytesIO()
    big = Image.new("RGB", (3000, 4000), (200, 120, 30))
    exif = Image.Exif()
    exif[0x0110] = "Phone X"  # camera model
    big.save(buf, "JPEG", quality=95, exif=exif)
    out = compress(buf.getvalue())
    small = Image.open(io.BytesIO(out))
    assert small.format == "WEBP" and small.size == (600, 800)
    assert len(out) < len(buf.getvalue()) and not small.getexif()

    with pytest.raises(BadImage):
        compress(b"<svg onload=alert(1)>")
    with pytest.raises(BadImage):
        compress(b"\x89PNG\r\n\x1a\n" + b"0" * 50)
    huge = io.BytesIO()
    Image.new("1", (10000, 10000)).save(huge, "PNG")  # tiny file, huge picture
    with pytest.raises(BadImage, match="أبعاد"):
        compress(huge.getvalue())


async def test_sold_in_the_web_store_too(site):
    h = site.h
    shop = h.app.bot_data["shop"]
    await h.text(CUSTOMER, "/start")
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("50"), "owner_credit")
    pid = await h.svc.catalog.own.create("نتفلكس", "اشتراكات", Decimal("25"), Decimal("0"), "manual", ["الإيميل"])
    cats = await shop.categories()
    [cat] = [c for c in cats if c["name"] == "اشتراكات"]
    assert cat["products"][0]["fields"] == ["الإيميل"] and cat["products"][0]["price"] == Decimal("25")
    user = await h.svc.repo.get_user(CUSTOMER)
    items = [{"pid": pid, "qty": 1, "values": ["me@mail.com"]}]
    total = (await shop.quote(items)).total
    result = await shop.checkout(user, items, str(total), "wallet", "55555555-5555-4555-8555-555555555555")
    assert result["state"] == "done"
    order = (await h.svc.repo.orders_for_user(CUSTOMER, limit=1))[0]
    assert order.status == "manual" and order.labels == ["الإيميل"]
    assert "طلب يدوي" in h.tg.last_text(OWNER)



async def test_codes_by_quantity_come_in_one_order(h):
    """3 of a code product: one order, 3 codes, 3 times the price; the low-stock alert still comes."""
    pid = await own(h).create("بطاقة", "بطاقات", Decimal("10"), Decimal("4"), "instant", [], max_qty=5)
    await own(h).add_codes(pid, "C1\nC2\nC3\nC4")
    order = await buy(h, pid, "3")
    assert order.status == "accept" and order.qty == 3 and order.amount == Decimal("30")
    assert sorted(order.replay) == sorted(set(order.replay)) and len(order.replay) == 3
    assert set(order.replay) <= {"C1", "C2", "C3", "C4"}
    assert await balance(h) == Decimal("70") and await own(h).stock(pid) == 1
    assert "باقي 1 كود" in h.tg.last_text(OWNER)


async def test_not_enough_codes_refunds_and_puts_them_back(h, monkeypatch):
    """The codes ran short while the order was being filled: nothing is handed over,
    the codes it took go back on sale and the whole amount comes back."""
    pid = await own(h).create("بطاقة", "بطاقات", Decimal("10"), Decimal("0"), "instant", [], max_qty=5)
    await own(h).add_codes(pid, "C1\nC2")
    taken = []
    real = own(h)._take

    async def two_then_none(p, uuid):
        if len(taken) == 2:
            return None  # someone else bought the third a moment earlier
        taken.append(await real(p, uuid))
        return taken[-1]

    monkeypatch.setattr(own(h), "_take", two_then_none)
    order = await buy(h, pid, "3")
    assert order.status == "reject" and order.refunded and not order.replay
    assert await balance(h) == Decimal("100") and await own(h).stock(pid) == 2
    assert "ما كفت أكواد" in h.tg.last_text(OWNER)


async def test_manual_quantity_reaches_the_owner(h):
    pid = await own(h).create("شغلة", "خدمات", Decimal("20"), Decimal("0"), "manual", ["اليوزر"], max_qty=3)
    order = await buy(h, pid, "player_1", "2")  # the bot asks for the fields, then how many
    assert order.status == "manual" and order.qty == 2 and order.amount == Decimal("40")
    assert "الكمية: 2" in h.tg.last_text(OWNER)


async def test_max_qty_is_kept_in_range(h):
    pid = await own(h).create("بطاقة", "بطاقات", Decimal("10"), Decimal("0"), "instant", [], max_qty=999)
    assert (await own(h).get(pid, fresh=True)).max_qty == 50
    await own(h).update(pid, max_qty="x")
    item = await own(h).get(pid, fresh=True)
    assert item.max_qty == 1 and item.as_product().qty.kind == "one"


async def test_own_product_picture(site):
    """A picture for one of the owner's own products, from its page in «منتجاتي»: it fills the
    product's card on the site (the whole name under it) and shows in the cart; deleting it,
    or the product, takes it away."""
    h = site.h
    await site.login()
    token = await site.csrf("/admin/own")
    r = await site.post("/admin/own", {"csrf": token, "name": "اشتراك نتفلكس شهر", "category": "اشتراكات",
                                       "price": "30", "cost": "", "kind": "manual", "fields": "الإيميل"})
    url = r.headers["Location"].split("?")[0]
    pid = int(url.rsplit("/", 1)[1])
    page = (await site.get(url)).body.decode()
    assert "🖼️ صورة المنتج" in page and 'name="do" value="image"' in page and "رفع الصورة" in page

    def form(data: bytes) -> bytes:
        return (f"--XyZ\r\nContent-Disposition: form-data; name=\"csrf\"\r\n\r\n{token}\r\n"
                "--XyZ\r\nContent-Disposition: form-data; name=\"do\"\r\n\r\nimage\r\n"
                "--XyZ\r\nContent-Disposition: form-data; name=\"image\"; filename=\"a.png\"\r\n"
                "Content-Type: image/png\r\n\r\n").encode() + data + b"\r\n--XyZ--\r\n"

    multipart = "multipart/form-data; boundary=XyZ"
    r = await site.post(url, {}, body=form(b"<svg onload=alert(1)>"), content_type=multipart)
    assert r.headers["Location"] == f"{url}?m=image_bad" and pid not in await h.svc.runtime.product_images()
    r = await site.post(url, {}, body=form(PNG), content_type=multipart)
    assert r.headers["Location"] == f"{url}?m=image"
    img = (await h.svc.runtime.product_images())[pid]
    assert img.startswith(f"/img/p{pid}?v=")
    r = await site.get(f"/img/p{pid}")
    assert r.code == 200 and r.body[8:12] == b"WEBP"
    card = await _card(h, pid)
    assert f'<img class="gcard__img" src="{img}"' in card and "اشتراك نتفلكس شهر" in card
    looks = await h.app.bot_data["shop"]._looks(await h.svc.catalog.product(pid))
    assert looks["image"] == img  # the cart too
    from bot.shop_pages import _game
    shop = h.app.bot_data["shop"]
    info = await shop.product_info(await h.svc.catalog.product(pid))
    plain = {**info, "id": pid + 1, "image": "", "name": "اشتراك 3 شهور"}
    ctx = {"store": "Bot", "user": None, "bot_username": "", "support": "", "whatsapp": "", "logo": None}
    game = _game(ctx, {"key": "a1b2c3d4e5", "name": "اشتراكات", "products": [info, plain]}, shop.money, None)
    assert game.count('class="pack-slot pack-slot--card"') == 2 and 'class="pack pack--' not in game  # one look
    assert "بيانات الطلب" in game  # its details stay a step on the page
    game = _game(ctx, {"key": "a1b2c3d4e5", "name": "اشتراكات", "products": [{**info, "image": ""}, plain]}, shop.money, None)
    assert 'class="pack-slot pack-slot--card"' not in game  # no pictures: the tickets as before
    page = (await site.get(url)).body.decode()
    assert f'src="{img}"' in page and "حذف الصورة" in page and "تغيير الصورة" in page

    r = await site.post(url, {"csrf": token, "do": "delimage"})
    assert r.headers["Location"] == f"{url}?m=image_del"
    assert pid not in await h.svc.runtime.product_images() and (await site.get(f"/img/p{pid}")).code == 404
    assert "gcard__img" not in await _card(h, pid)

    await site.post(url, {}, body=form(PNG), content_type=multipart)
    assert pid in await h.svc.runtime.product_images()
    await site.post(url, {"csrf": token, "do": "delete"})
    assert pid not in await h.svc.runtime.product_images() and (await site.get(f"/img/p{pid}")).code == 404
    await h.app.shutdown()
