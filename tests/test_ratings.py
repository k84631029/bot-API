"""⭐ Ratings: a customer rates a completed order of theirs once, 1 to 5 stars, from the bot or from
the order's page on the website; with 3 stars or less they may add a note that only the owner reads
(kept encrypted); 1 or 2 stars and every note reach the owner in the bot; a game shows all its
products' ratings together under its name once there are 5; the owner sees everything in the panel."""
from __future__ import annotations

import json
from urllib.parse import urlencode

import pytest

from bot.catalog import category_key
from bot.handlers.rate import RATE_ASK
from bot.jobs import make_notifiers
from bot.ratings import RATINGS, TOTALS, RateError, clean_note, stars_text
from bot.repo import ORDERS
from bot.shop_pages import ratings_word
from tests.test_admin import Site as AdminSite
from tests.test_payments import PayHarness
from tests.test_tglogin import CUSTOMER, OWNER, cookie_of, env, tapped  # noqa: F401

FRIEND = 333333333


async def _bought(h, uid: int = CUSTOMER, result: str = "accept") -> str:
    """An order of 60 UC bought in the bot; returns its uuid."""
    await h.svc.repo.set_products_visible([18], True)
    h.svc.runtime.invalidate()
    await h.text(OWNER, f"/credit {uid} 5")
    await h.press(uid, "p:18")
    await h.text(uid, "5123456789")
    confirm = next(b for b in h.tg.last_buttons(uid) if b.get("callback_data", "").startswith("o:"))
    h.g4s.behaviours.append(result)
    await h.press(uid, confirm["callback_data"])
    order_uuid = confirm["callback_data"][2:]
    assert (await h.svc.repo.get_order(order_uuid)).status == result
    return order_uuid


def _markups(h, uid: int) -> list[list[str]]:
    """The buttons of every message to this chat, sent or changed, oldest first."""
    out = []
    for name, p in h.tg.calls:
        if name in {"sendMessage", "editMessageText", "editMessageReplyMarkup"} and p.get("chat_id") == uid:
            markup = p.get("reply_markup")
            if isinstance(markup, str):
                markup = json.loads(markup)
            if markup and "inline_keyboard" in markup:
                out.append([b.get("callback_data") for row in markup["inline_keyboard"] for b in row])
    return out


def _to(h, uid: int) -> list[str]:
    return [p["text"] for n, p in h.tg.calls if n in {"sendMessage", "editMessageText"} and p.get("chat_id") == uid]


@pytest.fixture
async def h():
    harness = PayHarness()
    await harness.app.initialize()
    for uid in (CUSTOMER, OWNER, FRIEND):
        await harness.text(uid, "/start")
    yield harness
    await harness.app.shutdown()


# -- the rules ------------------------------------------------------------------------------
async def test_one_final_rating_per_completed_order_by_its_customer(h):
    ratings = h.svc.orders.ratings
    mine, friend = h.svc.repo.user_hash(CUSTOMER), h.svc.repo.user_hash(FRIEND)
    order = await _bought(h)
    for bad in (0, 6, -1, True, "5", 4.5):
        with pytest.raises(RateError) as e:
            await ratings.rate(order, mine, bad)
        assert e.value.code == "bad"
    with pytest.raises(RateError) as e:
        await ratings.rate(order, friend, 5)
    assert e.value.code == "not_yours"
    with pytest.raises(RateError) as e:
        await ratings.rate("00000000-0000-4000-8000-000000000000", mine, 5)
    assert e.value.code == "gone"

    got = await ratings.rate(order, mine, 4, note="ما يحتاج ملاحظة")
    assert got["stars"] == 4 and got["note"] == ""  # a note only goes with 3 stars or less
    with pytest.raises(RateError) as e:
        await ratings.rate(order, mine, 1)
    assert e.value.code == "already"  # final: no changing it
    doc = await h.svc.repo.store.get(ORDERS, order)
    assert doc["rating"] == 4 and doc["rated_at"]
    assert (await h.svc.repo.get_order(order)).rating == 4
    row = await h.svc.repo.store.get(RATINGS, order)
    assert row["pid"] == 18 and row["stars"] == 4 and row["user_hash"] == mine and "note_enc" not in row
    assert await h.svc.repo.store.get(TOTALS, "18") == {"n": 1, "sum": 4, "s1": 0, "s2": 0, "s3": 0, "s4": 1,
                                                         "s5": 0, "at": row["at"]}
    assert await ratings.summary([18, 365]) == (4.0, 1)
    assert not await ratings.add_note(order, mine, "متأخرة")  # 4 stars: no note

    rejected = await _bought(h, result="reject")
    with pytest.raises(RateError) as e:
        await ratings.rate(rejected, mine, 5)
    assert e.value.code == "not_done"


async def test_low_ratings_and_notes_reach_the_owner_and_notes_stay_private(h):
    ratings = h.svc.orders.ratings
    mine = h.svc.repo.user_hash(CUSTOMER)
    first, second, third = await _bought(h), await _bought(h), await _bought(h)
    before = len(_to(h, OWNER))
    await ratings.rate(first, mine, 2, note="  الشحن تأخر\n\n\n\nساعة كاملة \u202e ")
    told = _to(h, OWNER)[before:]
    assert len(told) == 1 and "تقييم منخفض: 2 من 5" in told[0] and "الشحن تأخر\n\nساعة كاملة" in told[0]
    row = await h.svc.repo.store.get(RATINGS, first)
    assert "الشحن" not in json.dumps(row, ensure_ascii=False, default=str)  # kept encrypted
    assert [(r["order"], r["stars"], r["note"]) for r in await ratings.latest()] == [
        (first, 2, "الشحن تأخر\n\nساعة كاملة")]
    assert not await ratings.add_note(first, mine, "مرة ثانية")  # one note

    await ratings.rate(second, mine, 3)  # 3 stars: not low enough to tell at once
    assert len(_to(h, OWNER)) == before + 1
    assert await ratings.mine(second, mine) == {"stars": 3, "noted": False}
    assert await ratings.mine(second, h.svc.repo.user_hash(FRIEND)) is None
    assert not await ratings.add_note(second, h.svc.repo.user_hash(FRIEND), "مو طلبي")
    assert not await ratings.add_note(second, mine, "   ")
    assert await ratings.add_note(second, mine, "الباقة وصلت ناقصة")
    assert "ملاحظة من عميل على تقييم 3 من 5" in _to(h, OWNER)[-1] and "الباقة وصلت ناقصة" in _to(h, OWNER)[-1]

    await ratings.rate(third, mine, 5)
    assert len(_to(h, OWNER)) == before + 2  # a good one: nothing to tell
    assert await ratings.summary([18]) == (10 / 3, 3)


def test_words():
    assert clean_note("a\x00b\u202ec") == "a b c" and len(clean_note("x" * 900)) == 500
    assert stars_text(4) == "★★★★☆"
    assert [ratings_word(n) for n in (1, 2, 5, 10, 11, 100, 103)] == [
        "تقييم واحد", "تقييمين", "5 تقييمات", "10 تقييمات", "11 تقييم", "100 تقييم", "103 تقييمات"]


# -- the bot ---------------------------------------------------------------------------------
async def test_the_bot_asks_for_stars_and_sends_them_after_a_second_tap(h):
    order = await _bought(h)
    stars = [f"rt:{order}:{n}" for n in range(1, 6)]
    assert RATE_ASK in h.tg.last_text(CUSTOMER)
    assert _markups(h, CUSTOMER)[-1] == [*stars, "m:home"]

    await h.press(CUSTOMER, f"rt:{order}:2")
    assert _markups(h, CUSTOMER)[-1] == [f"rs:{order}:2", f"rb:{order}", "m:home"]
    assert (await h.svc.repo.get_order(order)).rating == 0  # nothing sent yet
    await h.press(CUSTOMER, f"rb:{order}")
    assert _markups(h, CUSTOMER)[-1] == [*stars, "m:home"]
    await h.press(CUSTOMER, f"rt:{order}:2")
    await h.press(CUSTOMER, f"rs:{order}:2")
    assert (await h.svc.repo.get_order(order)).rating == 2
    assert "rv:2" in _markups(h, CUSTOMER)[-2]  # the order's message shows the stars given
    assert any("⭐ تقييمك: ★★☆☆☆" in t for t in _to(h, CUSTOMER))
    assert "تكتب لنا وش صار" in h.tg.last_text(CUSTOMER)
    assert _markups(h, CUSTOMER)[-1] == [f"rn:{order}", "m:home"]
    assert "تقييم منخفض: 2 من 5" in _to(h, OWNER)[-1]

    await h.press(CUSTOMER, f"rn:{order}")
    assert "اكتب ملاحظتك" in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, "x" * 501)
    assert "الملاحظة طويلة" in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, "وصلني بعد ساعة")
    assert "وصلت ملاحظتك لصاحب المتجر" in h.tg.last_text(CUSTOMER)
    assert "وصلني بعد ساعة" in _to(h, OWNER)[-1]
    assert (await h.svc.orders.ratings.latest())[0]["note"] == "وصلني بعد ساعة"
    await h.press(CUSTOMER, f"rn:{order}")
    assert "وصلتنا ملاحظتك" in h.tg.alerts()[-1]["text"]

    await h.press(CUSTOMER, f"rs:{order}:5")  # a stale button: still final
    assert "قيّمت هذا الطلب قبل" in h.tg.alerts()[-1]["text"]
    assert (await h.svc.repo.get_order(order)).rating == 2
    await h.press(CUSTOMER, f"od:{order}")
    assert "⭐ تقييمك: ★★☆☆☆" in h.tg.last_text(CUSTOMER)
    assert _markups(h, CUSTOMER)[-1] == ["rv:2", "m:ord", "m:home"]

    await h.press(FRIEND, f"rt:{order}:5")  # someone else's order
    assert h.tg.alerts()[-1]["text"] == "الطلب غير موجود."
    await h.press(FRIEND, f"rs:{order}:5")
    assert (await h.svc.repo.get_order(order)).rating == 2


async def test_a_note_is_only_the_next_message_after_asking(h):
    order = await _bought(h)
    await h.press(CUSTOMER, f"rs:{order}:3")
    await h.press(CUSTOMER, f"rn:{order}")
    await h.press(CUSTOMER, "p:18")  # buying again instead: the player ID is not a note
    await h.text(CUSTOMER, "5123456789")
    assert (await h.svc.orders.ratings.mine(order, h.svc.repo.user_hash(CUSTOMER)))["noted"] is False
    assert any(b.startswith("o:") for b in _markups(h, CUSTOMER)[-1])


async def test_an_order_finished_later_comes_with_the_stars(h):
    notify, _ = make_notifiers(h.app)
    order = await h.svc.repo.get_order(await _bought(h))
    await notify(order)
    assert h.tg.last_text(CUSTOMER).startswith("✅ اكتمل طلبك") and RATE_ASK in h.tg.last_text(CUSTOMER)
    assert _markups(h, CUSTOMER)[-1][0] == f"rt:{order.uuid}:1"
    rejected = await h.svc.repo.get_order(await _bought(h, result="reject"))
    await notify(rejected)
    assert RATE_ASK not in h.tg.last_text(CUSTOMER) and _markups(h, CUSTOMER)[-1] == ["m:home"]


# -- the website -----------------------------------------------------------------------------
async def _post(site, path: str, data: dict, cookie: str, origin: bool = True):
    headers = {"Cookie": cookie, "Content-Type": "application/x-www-form-urlencoded"}
    if origin:
        headers["Origin"] = site.url
    return await site.client.fetch(site.url + path, method="POST", body=urlencode(data), headers=headers,
                                   follow_redirects=False, raise_error=False)


async def test_rating_from_the_order_page_once(env):  # noqa: F811
    site, _ = env
    h = site.h
    order = await _bought(h)
    customer = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    page = (await site.get(f"/order/{order}", customer)).body.decode()
    box = page.split('id="rate"', 1)[1].split("</section>", 1)[0]
    assert "قيّم طلبك" in page and f'action="/order/{order}/rate"' in box and box.count('name="stars"') == 5
    assert 'name="note"' in box and "التقييم نهائي بعد الإرسال" in box and "<script" not in box
    listed = (await site.get("/orders", customer)).body.decode()
    assert f'href="/order/{order}#rate"' in listed and "قيّم الطلب" in listed

    r = await _post(site, f"/order/{order}/rate", {"stars": "2", "note": "تأخر"}, customer, origin=False)
    assert r.code == 403  # from another site: refused
    r = await _post(site, f"/order/{order}/rate", {"stars": "2"}, "")
    assert r.code == 302 and r.headers["Location"] == f"/login?next=/order/{order}"
    r = await _post(site, f"/order/{order}/rate", {"note": "بدون نجوم"}, customer)
    assert r.code == 302 and r.headers["Location"] == f"/order/{order}?r=pick#rate"
    owner = cookie_of(await site.get("/auth/tg/shop?" + tapped(OWNER)), "trs")
    r = await _post(site, f"/order/{order}/rate", {"stars": "1"}, owner)
    assert r.code == 302 and r.headers["Location"] == "/orders"  # someone else's order
    r = await _post(site, f"/order/{order}/rate", {"stars": "2", "note": "تأخر الشحن"}, customer)
    assert r.code == 302 and r.headers["Location"] == f"/order/{order}?r=ok#rate"
    assert (await h.svc.repo.get_order(order)).rating == 2
    assert (await h.svc.orders.ratings.latest())[0]["note"] == "تأخر الشحن"

    page = (await site.get(f"/order/{order}?r=ok", customer)).body.decode()
    box = page.split('id="rate"', 1)[1].split("</section>", 1)[0]
    assert "شكراً على تقييمك" in box and "تقييمك 2 من 5" in box and 'name="stars"' not in box
    assert "وصلتنا ملاحظتك" in box and 'name="note"' not in box
    r = await _post(site, f"/order/{order}/rate", {"stars": "5"}, customer)
    assert r.headers["Location"] == f"/order/{order}?r=already#rate"
    assert (await h.svc.repo.get_order(order)).rating == 2
    listed = (await site.get("/orders", customer)).body.decode()
    assert "تقييمك 2 من 5" in listed and f'href="/order/{order}#rate"' not in listed

    # 3 stars without a note: the note can follow, once
    later = await _bought(h)
    await _post(site, f"/order/{later}/rate", {"stars": "3"}, customer)
    box = (await site.get(f"/order/{later}", customer)).body.decode().split('id="rate"', 1)[1]
    assert 'name="do" value="note"' in box and 'name="note"' in box
    r = await _post(site, f"/order/{later}/rate", {"do": "note", "note": "<b>الآيدي غلط</b>"}, customer)
    assert r.headers["Location"] == f"/order/{later}?r=noted#rate"
    r = await _post(site, f"/order/{later}/rate", {"do": "note", "note": "ثانية"}, customer)
    assert r.headers["Location"] == f"/order/{later}?r=note_bad#rate"
    assert [x["note"] for x in await h.svc.orders.ratings.latest()][:1] == ["<b>الآيدي غلط</b>"]

    # not finished: no box at all
    waiting = await _bought(h, result="wait")
    assert 'id="rate"' not in (await site.get(f"/order/{waiting}", customer)).body.decode()
    r = await _post(site, f"/order/{waiting}/rate", {"stars": "5"}, customer)
    assert r.headers["Location"] == f"/order/{waiting}?r=not_done#rate"


async def test_the_game_shows_all_its_products_ratings_from_five(env):  # noqa: F811
    site, _ = env
    h = site.h
    h.g4s.products.append({**h.g4s.products[0], "id": 19, "name": "UC 325", "price": 4.9})
    await h.svc.catalog._refresh(force=True)
    await h.svc.repo.set_products_visible([18, 19], True)
    h.svc.runtime.invalidate()
    key = category_key("PUBG Global ID UC")
    ratings = h.svc.orders.ratings
    mine = h.svc.repo.user_hash(CUSTOMER)
    for stars in (5, 4, 5, 4):
        await ratings.rate(await _bought(h), mine, stars)
    page = (await site.get(f"/c/{key}")).body.decode()
    assert 'class="grate"' not in page  # 4 ratings: not yet
    await h.svc.repo.store.set(TOTALS, "19", {"n": 1, "sum": 5, "s5": 1})  # one on the other pack
    ratings._totals = None
    page = (await site.get(f"/c/{key}")).body.decode()
    head = page.split('<section class="ghero">', 1)[1].split("</section>", 1)[0]
    assert 'class="grate"' in head and "<b class=\"num\" aria-hidden=\"true\">4.6</b>" in head
    assert "(5 تقييمات)" in head and "--fill:92%" in head
    assert head.index("</h1>") < head.index('class="grate"')  # right under the game's name
    assert 'class="grate"' in (await site.get("/i/19")).body.decode()  # a pack's page is the game's page
    for elsewhere in ("/", "/games"):
        assert 'class="grate"' not in (await site.get(elsewhere)).body.decode()


# -- the owner panel ---------------------------------------------------------------------------
async def test_the_owner_sees_the_ratings_and_the_notes(h):
    site = AdminSite(h)
    await site.login()
    try:
        ratings = h.svc.orders.ratings
        mine = h.svc.repo.user_hash(CUSTOMER)
        low, good = await _bought(h), await _bought(h)
        await ratings.rate(low, mine, 1, note="<script>alert(1)</script> ما وصل")
        await ratings.rate(good, mine, 5)
        home = (await site.get("/admin")).body.decode()
        assert 'href="/admin/ratings"' in home and "التقييمات" in home
        page = (await site.get("/admin/ratings")).body.decode()
        assert "⭐ التقييمات" in page and "3.0 من 5" in page and "توزيع النجوم" in page
        assert "PUBG Global ID UC" in page and "★☆☆☆☆" in page and "★★★★★" in page
        assert "&lt;script&gt;alert(1)&lt;/script&gt; ما وصل" in page and "<script>alert" not in page
        assert f'href="/admin/order?q={low}"' in page and "منخفض" in page
        assert "بعد 3 تقييمات" in page  # 2 so far: the game's rating shows from 5
        assert "نجمتين أو أقل" in page
    finally:
        site.close()
