"""«لافتات الرئيسية»: offers above the games and a notice bar, set by the owner in the panel.
Only live ones show (switched on, between start and end), at most three offers at once; the
text is plain text, the links only pages of the store or https; a tap is counted."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest

from bot.banners import (FIELD, MAX_SHOWN, MAX_STORED, clean_link, clean_text, home_offers, local_input, page_notice,
                         parse_when, read, state)
from bot.repo import utcnow
from tests.test_admin import PNG, Site as AdminSite
from tests.test_payments import PayHarness
from tests.test_tglogin import (CUSTOMER, OWNER, _login_buttons_on, cookie_of, env, tapped)  # noqa: F401

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)


def _b(i: int, **kw) -> dict:
    base = {"id": f"b{i:08x}", "kind": "offer", "title": f"عرض {i}", "text": "", "button": "", "link": "/games",
            "img": "", "start": "", "end": "", "on": True}
    return {**base, **kw}


# -- the rules ------------------------------------------------------------------------------
def test_links_are_store_pages_or_https_only():
    for good in ("/games", "/c/0123456789", "/redeem", "/c/ab?x=1#top", "https://t.me/trpay",
                 "https://example.com/a?b=c"):
        assert clean_link(good) == good
    assert clean_link("") == "" and clean_link("  ") == ""
    for bad in ("javascript:alert(1)", "//evil.com", "http://example.com", "/\\evil.com", "https://user@evil.com",
                "https://", "/a b", "data:text/html,x", "ftp://x.com", "/a\u202eb", "games", "https://a.com/" + "x" * 300):
        with pytest.raises(ValueError):
            clean_link(bad)


def test_text_is_one_clean_line():
    assert clean_text("  عرض\nرمضان\t  الحين ", 40) == "عرض رمضان الحين"
    assert clean_text("a\u202eb\x00c", 40) == "a b c"  # no bidi tricks, no control characters
    assert clean_text("x" * 60, 40) == "x" * 40


def test_times_are_typed_in_riyadh_and_kept_in_utc():
    assert parse_when("2026-12-25T06:00") == "2026-12-25T03:00:00+00:00"
    assert parse_when("") == ""
    assert local_input("2026-12-25T03:00:00+00:00") == "2026-12-25T06:00"
    with pytest.raises(ValueError):
        parse_when("25/12/2026")


def test_states():
    assert state(_b(1), NOW) == "live"
    assert state(_b(1, on=False), NOW) == "off"
    assert state(_b(1, start=(NOW + timedelta(hours=1)).isoformat()), NOW) == "soon"
    assert state(_b(1, end=NOW.isoformat()), NOW) == "ended"  # the end itself is over
    assert state(_b(1, on=False, end=(NOW - timedelta(days=1)).isoformat()), NOW) == "ended"


def test_the_home_page_gets_three_live_offers_in_order():
    items = [_b(1), _b(2, kind="notice"), _b(3, on=False), _b(4, start=(NOW + timedelta(days=1)).isoformat()),
             _b(5, end=(NOW - timedelta(minutes=1)).isoformat()), _b(6, title="", img=""), _b(7), _b(8), _b(9)]
    assert [b["id"] for b in home_offers(items, NOW)] == ["b00000001", "b00000007", "b00000008"]
    assert MAX_SHOWN == 3
    # the owner's preview: every offer that hasn't ended (switched off or not yet started too)
    preview = home_offers(items, NOW, preview=True)
    assert [b["id"] for b in preview] == ["b00000001", "b00000003", "b00000004", "b00000007", "b00000008",
                                          "b00000009"]
    assert {b["id"]: b["state"] for b in preview}["b00000004"] == "soon"


def test_the_notice_is_the_first_live_one():
    items = [_b(1), _b(2, kind="notice", on=False), _b(3, kind="notice", title=""), _b(4, kind="notice"),
             _b(5, kind="notice")]
    assert page_notice(items, NOW)["id"] == "b00000004"
    assert page_notice([_b(1)], NOW) is None


def test_whatever_is_stored_is_read_safely():
    assert read(None) == [] and read({"a": 1}) == [] and read("x") == []
    items = read([{"id": "../x"}, {"id": "b00000001", "kind": "weird", "link": "javascript:x", "title": "<b>",
                                   "img": "/img/b99999999?v=1", "start": "soon"},
                  {"id": "b00000002", "kind": "offer", "img": "/img/b00000002?v=ab"}])
    assert [b["id"] for b in items] == ["b00000001", "b00000002"]
    first, second = items
    assert first["kind"] == "offer" and first["link"] == "" and first["img"] == "" and first["start"] == ""
    assert first["title"] == "<b>"  # stored as typed; every page escapes it
    assert second["img"] == "/img/b00000002?v=ab"
    assert len(read([_b(i) for i in range(MAX_STORED + 5)])) == MAX_STORED


# -- the owner panel ------------------------------------------------------------------------
@pytest.fixture
async def panel():
    h = PayHarness()
    await h.app.initialize()
    await h.svc.repo.set_products_visible([18, 365], True)
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, "/start")
    s = AdminSite(h)
    await s.login()
    yield s
    s.close()
    await h.app.shutdown()


def _multipart(fields: dict, image: bytes | None = None) -> tuple[bytes, str]:
    boundary = "BnR"
    body = b"".join(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
                    for k, v in fields.items())
    if image is not None:
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"a.png\"\r\n"
                 "Content-Type: image/png\r\n\r\n").encode() + image + b"\r\n"
    return body + f"--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


async def _save(site, image: bytes | None = None, **fields):
    token = await site.csrf("/admin/banners")
    body, kind = _multipart({"csrf": token, "op": "save", "kind": "offer", "on": "1", **fields}, image)
    return await site.post("/admin/banners", {}, body=body, content_type=kind)


async def test_the_owner_adds_edits_orders_and_removes_banners(panel):
    site = panel
    admin = site.h.app.bot_data["admin"]
    home = (await site.get("/admin")).body.decode()
    assert 'href="/admin/banners"' in home and "لافتات الرئيسية" in home
    page = (await site.get("/admin/banners")).body.decode()
    assert "إضافة اللافتة" in page and 'name="start" type="datetime-local"' in page and "script" not in page.lower()

    r = await _save(site, title="عروض رمضان", text="خصم على الشدات", button="اشحن الحين", link_pick="/games",
                    start="2026-12-25T06:00", end="")
    assert r.code == 302 and r.headers["Location"].endswith("m=banner_saved")
    r = await _save(site, kind="notice", title="صيانة سيرفرات ببجي", link_custom="https://t.me/trpay")
    assert r.code == 302
    items = await admin.banners.all(fresh=True)
    assert [(b["kind"], b["title"]) for b in items] == [("offer", "عروض رمضان"), ("notice", "صيانة سيرفرات ببجي")]
    offer, notice = items
    assert offer["link"] == "/games" and offer["start"] == "2026-12-25T03:00:00+00:00" and offer["button"] == "اشحن الحين"
    assert notice["link"] == "https://t.me/trpay"

    # a picture for the offer: kept small as WebP, served from the site
    r = await _save(site, image=PNG, id=offer["id"], title="عروض رمضان", link_pick="/games")
    assert r.code == 302
    offer = await admin.banners.get(offer["id"])
    assert re.fullmatch(rf"/img/{offer['id']}\?v=[0-9a-f]{{8}}", offer["img"])
    img = await site.get(offer["img"])
    assert img.code == 200 and img.headers["Content-Type"] == "image/webp" and img.body[8:12] == b"WEBP"
    assert offer["text"] == ""  # an edit saves what the form sends

    # order, on/off, picture off, delete
    token = await site.csrf("/admin/banners")
    await site.post("/admin/banners", {"csrf": token, "op": "move", "id": notice["id"], "dir": "up"})
    assert [b["kind"] for b in await admin.banners.all(fresh=True)] == ["notice", "offer"]
    await site.post("/admin/banners", {"csrf": token, "op": "switch", "id": offer["id"], "on": "0"})
    assert (await admin.banners.get(offer["id"]))["on"] is False
    await site.post("/admin/banners", {"csrf": token, "op": "image_delete", "id": offer["id"]})
    assert (await admin.banners.get(offer["id"]))["img"] == ""
    assert (await site.get(offer["img"])).code == 404
    r = await site.post("/admin/banners", {"csrf": token, "op": "delete", "id": notice["id"]})
    assert r.headers["Location"].endswith("m=banner_deleted")
    assert [b["id"] for b in await admin.banners.all(fresh=True)] == [offer["id"]]
    actions = [a for _, _, a, _ in await site.h.svc.repo.owner_logs(limit=100)]
    for done in ("web_banner_add", "web_banner_edit", "web_banner_move", "web_banner_off", "web_banner_image_delete",
                 "web_banner_delete"):
        assert done in actions


async def test_the_panel_refuses_bad_banners_and_keeps_what_was_typed(panel):
    site = panel
    admin = site.h.app.bot_data["admin"]
    r = await _save(site, title="عرض الويكند", link_custom="javascript:alert(1)")
    page = r.body.decode()
    assert r.code == 400 and "الرابط لازم يكون صفحة من المتجر" in page and 'value="عرض الويكند"' in page
    r = await _save(site, title="عرض", start="2026-12-26T10:00", end="2026-12-26T09:00")
    assert r.code == 400 and "تاريخ النهاية لازم يكون بعد البداية" in r.body.decode()
    r = await _save(site, kind="notice", title="")
    assert r.code == 400 and "التنبيه يحتاج عنوان" in r.body.decode()
    r = await _save(site, title="", link_pick="/games")
    assert r.code == 400 and "العرض يحتاج صورة أو عنوان" in r.body.decode()
    r = await _save(site, image=b"not a picture", title="عرض")
    assert r.code == 400 and "الصورة لازم تكون" in r.body.decode()
    assert await admin.banners.all(fresh=True) == []  # nothing half-saved
    r = await _save(site, title="<script>alert(1)</script>", link_pick="/games")
    page = (await site.get("/admin/banners")).body.decode()
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


async def test_ten_banners_at_most(panel):
    site = panel
    admin = site.h.app.bot_data["admin"]
    for i in range(MAX_STORED):
        await admin.banners.save({"kind": "offer", "title": f"عرض {i}", "on": True})
    page = (await site.get("/admin/banners")).body.decode()
    assert "وصلت الحد" in page and "إضافة اللافتة" not in page
    r = await _save(site, title="واحد زيادة")
    assert r.headers["Location"].endswith("m=banner_full")
    assert len(await admin.banners.all(fresh=True)) == MAX_STORED


# -- the store ------------------------------------------------------------------------------
async def _store_banners(h, items: list[dict]) -> None:
    await h.svc.repo.update_settings(**{FIELD: items})
    h.svc.runtime.invalidate()


async def test_customers_see_live_offers_and_the_notice(env):  # noqa: F811
    site, _ = env
    h = site.h
    await h.svc.repo.set_products_visible([18], True)
    soon = (utcnow() + timedelta(days=2)).isoformat()
    await _store_banners(h, [
        _b(1, title="عروض <b>رمضان</b>", text="خصم على الشدات", button="اشحن"),
        _b(2, title="عرض بكرة", start=soon),
        _b(3, kind="notice", title="صيانة سيرفرات ببجي", text="نرجع الساعة 6", link="https://t.me/trpay"),
        _b(4, title="عرض متوقف", on=False),
    ])
    page = (await site.get("/")).body.decode()
    strip = page.split('<section class="promos', 1)[1].split("</section>", 1)[0]
    assert "عروض &lt;b&gt;رمضان&lt;/b&gt;" in strip and 'href="/b/b00000001"' in strip and "اشحن" in strip
    assert strip.count('class="fx-beam"') == 1 and "promos__dot" not in strip  # one offer: no dots to turn
    assert "عرض بكرة" not in page and "عرض متوقف" not in page
    assert page.index('class="promos') < page.index('<h1 class="page__title">الألعاب</h1>')
    assert 'class="notice"' in page and "صيانة سيرفرات ببجي" in page and 'href="/b/b00000003"' in page
    assert 'target="_blank" rel="noopener noreferrer"' in page  # the notice's link leaves the site
    games = (await site.get("/games")).body.decode()
    assert "صيانة سيرفرات ببجي" in games and 'class="promos' not in games  # offers: the home page only
    cart = (await site.get("/cart")).body.decode()
    assert "صيانة سيرفرات ببجي" not in cart  # never in the way of paying


async def test_three_offers_at_most_and_the_owners_preview(env):  # noqa: F811
    site, _ = env
    h = site.h
    await h.svc.repo.set_products_visible([18], True)
    soon = (utcnow() + timedelta(days=1)).isoformat()
    await _store_banners(h, [_b(1), _b(2), _b(3), _b(4), _b(5, title="عرض الويكند", start=soon)])
    page = (await site.get("/")).body.decode()
    assert page.count('class="promo"') == 3 and "promos--3" in page and "عرض 4" not in page
    # every card has the running light; dots for turning them on a phone, the first one marked
    assert page.count('class="fx-beam"') == 3
    assert page.count('<button class="promos__dot') == 3
    assert '<button class="promos__dot is-on" aria-current="true" type="button" aria-label="العرض 1">' in page

    customer = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    page = (await site.get("/?preview=1", customer)).body.decode()
    assert "عرض الويكند" not in page and "promos__pv" not in page  # customers never get the preview
    owner = cookie_of(await site.get("/auth/tg/shop?" + tapped(OWNER)), "trs")
    page = (await site.get("/?preview=1", owner)).body.decode()
    assert "عرض الويكند" in page and "تبدأ" in page and "promos__pv" in page and page.count('class="promo"') == 5


async def test_a_tap_is_counted_and_goes_where_the_banner_points(env):  # noqa: F811
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    soon = (utcnow() + timedelta(days=1)).isoformat()
    await _store_banners(h, [_b(1, link="/c/0123456789"), _b(2, link="https://t.me/trpay"), _b(3, start=soon),
                             _b(4, link="")])
    r = await site.get("/b/b00000001")
    assert r.code == 302 and r.headers["Location"] == "/c/0123456789"
    r = await site.get("/b/b00000002")
    assert r.code == 302 and r.headers["Location"] == "https://t.me/trpay"
    await site.get("/b/b00000001")
    assert (await shop.banners.clicks(["b00000001", "b00000002", "b00000003"])) == {
        "b00000001": 2, "b00000002": 1, "b00000003": 0}
    for gone in ("/b/b00000003", "/b/b00000004", "/b/b0000abcd"):  # not started, nowhere to go, unknown
        r = await site.get(gone)
        assert r.code == 302 and r.headers["Location"] == "/"
    assert (await site.get("/b/evil")).code == 404
