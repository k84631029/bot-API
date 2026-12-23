"""«حسابي» and «كشف الحساب» on the website: the account's links, every movement of
the wallet with filters, totals and search, and one movement's own page."""
import re
from decimal import Decimal
from urllib.parse import quote_plus

from tests.test_tglogin import (  # noqa: F401  (env, _login_buttons_on: fixtures)
    CUSTOMER, OWNER, _login_buttons_on, code_product, cookie_of, env, tapped)


async def _signed_in(site, who=CUSTOMER) -> str:
    return cookie_of(await site.get("/auth/tg/shop?" + tapped(who)), "trs")


async def test_account_page_links(env):  # noqa: F811
    site, _ = env
    me = await _signed_in(site)
    page = (await site.get("/account", me)).body.decode()
    for href in ('href="/statement"', 'href="/orders"', 'href="/security"', 'href="/support"', 'href="/wallet"'):
        assert href in page
    assert "كشف الحساب" in page and "شحن الرصيد" in page and "data-logout" in page
    # top-up and transfer live in the side menu, not again as shortcuts on this page
    assert '<a class="qa" href="/statement">' in page and '<a class="qa" href="/ids">' in page
    assert '<a class="qa" href="/wallet">' not in page and '<a class="qa" href="/transfer">' not in page
    assert (await site.get("/statement")).headers["Location"].startswith("/login")  # signed in only


async def test_statement_lists_filters_and_finds(env):  # noqa: F811
    from bot.repo import ORDERS
    from tests.test_payments import signed

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    me = await _signed_in(site)

    empty = (await site.get("/statement", me)).body.decode()
    assert "ما فيه حركات على محفظتك" in empty

    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("100"), "owner_credit", "هدية افتتاح")
    card = await code_product(h, "10")
    own = h.svc.catalog.own
    manual = await own.create("60 شده", "شدات", Decimal("4.50"), Decimal("0"), "manual", ["ايدي اللاعب"])
    user = await h.svc.repo.get_user(CUSTOMER)
    items = [{"pid": card, "qty": 1, "values": []}]
    assert (await shop.checkout(user, items, "10", "wallet", "11111111-1111-4111-8111-111111111111"))["state"] == "done"
    user = await h.svc.repo.get_user(CUSTOMER)
    items = [{"pid": manual, "qty": 1, "values": ["5123456789"]}]
    assert (await shop.checkout(user, items, "4.50", "wallet", "22222222-2222-4222-8222-222222222222"))["state"] == "done"
    tid = (await shop.wallet_topup(user, "50"))["url"].rsplit("/", 1)[1]
    raw, sig = signed(f"{tid}-1", amount="50.00")
    await h.pay.handle_notice(raw, sig)

    page = (await site.get("/statement", me)).body.decode()
    titles = re.findall(r'<span class="mv__t"><b>([^<]+)</b>', page)
    assert titles == ["شحن المحفظة", "شراء", "شراء", "إضافة رصيد"]  # newest first
    assert "+50.00" in page and "−4.50" in page and "−10.00" in page and "+100.00" in page
    assert "الرصيد 135.50" in page and "هدية افتتاح" in page and "اليوم" in page
    assert "+150.00" in page and "−14.50" in page  # what came in, what went out

    buys = (await site.get("/statement?t=buy", me)).body.decode()
    assert re.findall(r'<span class="mv__t"><b>([^<]+)</b>', buys) == ["شراء", "شراء"]
    assert 'aria-current="true">شراء</a>' in buys and "+0.00" in buys and "−14.50" in buys
    ins = (await site.get("/statement?t=in&p=7", me)).body.decode()
    assert re.findall(r'<span class="mv__t"><b>([^<]+)</b>', ins) == ["شحن المحفظة", "إضافة رصيد"]

    by_id = (await site.get("/statement?q=5123456789", me)).body.decode()
    assert re.findall(r'<span class="mv__t"><b>([^<]+)</b>', by_id) == ["شراء"] and "60 شده" in by_id
    [card_order] = [o for o in await h.svc.repo.orders_for_user(CUSTOMER, limit=5) if o.product_name == "بطاقة 10"]
    number = card_order.receipt_no
    spaced = " ".join(number[i:i + 4] for i in range(0, 12, 4))
    by_no = (await site.get("/statement?q=" + quote_plus(spaced), me)).body.decode()
    assert re.findall(r'<span class="mv__t"><b>([^<]+)</b>', by_no) == ["شراء"] and "بطاقة 10" in by_no
    by_name = (await site.get("/statement?q=" + quote_plus("بطاقة"), me)).body.decode()
    assert "بطاقة 10" in by_name and "60 شده" not in by_name
    nothing = (await site.get("/statement?q=zzzz", me)).body.decode()
    assert "ما لقينا حركات" in nothing and 'href="/statement"' in nothing

    # One movement's page: only its owner sees it.
    ids = re.findall(r'href="/statement/([A-Za-z0-9_-]+)"', page)
    assert len(ids) == 4
    top_up, card_buy = ids[0], ids[2]
    p = (await site.get(f"/statement/{top_up}", me)).body.decode()
    assert "+50.00" in p and "بطاقة" in p and f'href="/topup/{tid}"' in p and "الرصيد بعد العملية" in p
    topup_no = await h.svc.orders.receipts.number_of("topup", tid)
    assert f'data-copy="{topup_no}"' in p
    p = (await site.get(f"/statement/{card_buy}", me)).body.decode()
    assert "بطاقة 10" in p and "المحفظة" in p and f'href="/order/{card_order.uuid}"' in p
    assert f'data-copy="{number}"' in p
    other = await _signed_in(site, OWNER)
    assert (await site.get(f"/statement/{card_buy}", other)).headers["Location"] == "/statement"
    assert (await site.get("/statement/nope", me)).headers["Location"] == "/statement"

    # A refused order: the money back, shown as such.
    doc = await h.svc.repo.store.get(ORDERS, card_order.uuid)
    assert doc is not None
    [manual_order] = [o for o in await h.svc.repo.orders_for_user(CUSTOMER, limit=5) if o.product_name == "60 شده"]
    await h.svc.repo.finalize(manual_order.uuid, "reject")
    backs = (await site.get("/statement?t=back", me)).body.decode()
    assert re.findall(r'<span class="mv__t"><b>([^<]+)</b>', backs) == ["استرجاع"] and "+4.50" in backs


async def test_statement_pages_and_transfers(env):  # noqa: F811
    site, _ = env
    h = site.h
    me = await _signed_in(site)
    await h.text(OWNER, "/start")
    for i in range(25):
        await h.svc.repo.adjust_balance(CUSTOMER, Decimal("1"), "owner_credit", f"دفعة {i}")
    first = (await site.get("/statement", me)).body.decode()
    assert len(re.findall(r'<a class="mv[ "]', first)) == 20 and 'href="/statement?n=40"' in first and "تحميل المزيد" in first
    rest = (await site.get("/statement?n=40", me)).body.decode()
    assert len(re.findall(r'<a class="mv[ "]', rest)) == 25 and "تحميل المزيد" not in rest

    await h.svc.repo.create_transfer("t" * 32, CUSTOMER, OWNER, Decimal("5"), "2026-12-18", 10)
    sent = (await site.get("/statement?t=xfer", me)).body.decode()
    assert re.findall(r'<span class="mv__t"><b>([^<]+)</b>', sent) == ["تحويل مرسل"] and "−5.00" in sent
    [xfer] = re.findall(r'href="/statement/(xfer_out_[a-z]+)"', sent)
    p = (await site.get(f"/statement/{xfer}", me)).body.decode()
    assert "بانتظار موافقة المتجر" in p and "إلى" in p
    await h.svc.repo.decide_transfer("t" * 32, False, OWNER)
    p = (await site.get(f"/statement/{xfer}", me)).body.decode()
    assert "ما تم، ورجع المبلغ لمحفظتك" in p
    backs = (await site.get("/statement?t=back", me)).body.decode()
    assert "رجع لك تحويل" in backs and "+5.00" in backs


async def _post(site, cookie, path, body):
    import json
    r = await site.client.fetch(site.url + path, method="POST", raise_error=False, body=json.dumps(body),
                                headers={"Cookie": cookie, "Content-Type": "application/json",
                                         "X-Requested-With": "tr", "Origin": site.url})
    return r.code, json.loads(r.body)


async def test_transfers_off_by_default(env):  # noqa: F811
    site, _ = env
    me = await _signed_in(site)
    assert 'href="/transfer"' not in (await site.get("/account", me)).body.decode()
    assert "متوقف حالياً" in (await site.get("/transfer", me)).body.decode()
    page = (await site.get(f"/transfer/confirm?to={OWNER}&amount=5", me)).body.decode()
    assert "التحويل بين العملاء متوقف حالياً" in page
    assert (await _post(site, me, "/api/transfer", {"to": OWNER, "amount": "5", "tid": "a" * 32}))[0] == 400


async def test_transfer_from_the_website(env):  # noqa: F811
    site, _ = env
    h = site.h
    await h.svc.repo.update_settings(transfers_enabled=True)
    h.svc.runtime.invalidate()
    await h.text(OWNER, "/start")
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("50"), "owner_credit")
    me = await _signed_in(site)
    assert 'href="/transfer"' in (await site.get("/account", me)).body.decode()
    page = (await site.get("/transfer", me)).body.decode()
    assert 'name="to"' in page and 'data-fill="amount" data-value="20"' in page and "باقي لك اليوم 10 من 10" in page

    async def confirm(to, amount):
        return (await site.get(f"/transfer/confirm?to={to}&amount={amount}", me)).body.decode()

    assert "اكتب آيدي صحيح" in await confirm("abc", 5)
    assert "ما تقدر تحوّل لنفسك" in await confirm(CUSTOMER, 5)
    assert "غير مسجّل" in await confirm(987654321, 5)
    assert "أقل مبلغ للتحويل" in await confirm(OWNER, 1)
    assert "أعلى مبلغ للتحويل" in await confirm(OWNER, 500)
    assert "رصيدك ما يكفي" in await confirm(OWNER, 60)
    page = await confirm(OWNER, 20)
    assert "تأكيد التحويل" in page and f"#{OWNER}" in page and "30.00" in page  # the balance after
    assert "U1***" in page and "U111111111" not in page  # only the start of the name
    [tid] = re.findall(r'data-tid="([0-9a-f]{32})"', page)

    code, d = await _post(site, me, "/api/transfer", {"to": str(OWNER), "amount": "20", "tid": tid})
    assert code == 200 and d["url"] == f"/statement/xfer_out_{tid}"
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("30")
    assert (await _post(site, me, "/api/transfer", {"to": str(OWNER), "amount": "20", "tid": tid}))[1] == d
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("30")  # a second tap sends nothing more
    assert (await h.svc.repo.get_transfer(tid)).status == "pending"
    owner_said = "\n".join(m["text"] for m in h.tg.sent(OWNER))
    assert "طلب تحويل جديد" in owner_said and "من الموقع" in owner_said and "وصلك تحويل" in owner_said
    other = await _signed_in(site, OWNER)
    code, d2 = await _post(site, other, "/api/transfer", {"to": str(CUSTOMER), "amount": "5", "tid": tid})
    assert code == 400 and "انتهت صلاحية" in d2["error"]

    mine = (await site.get("/transfers", me)).body.decode()
    assert "بانتظار موافقة المتجر" in mine and "−20.00" in mine and f'href="/statement/xfer_out_{tid}"' in mine
    theirs = (await site.get("/transfers?f=in", other)).body.decode()
    assert "من <bdi>Sara</bdi>" in theirs and "+20.00" in theirs and "xfer_in_" not in theirs
    assert "ما فيه تحويلات" in (await site.get("/transfers?f=out", other)).body.decode()
    await h.svc.repo.decide_transfer(tid, True, OWNER)
    theirs = (await site.get("/transfers", other)).body.decode()
    assert f'href="/statement/xfer_in_{tid}"' in theirs and ">وصل<" in theirs
    again = (await site.get("/transfer", me)).body.decode()
    assert f'href="/transfer?to={OWNER}"' in again and "باقي لك اليوم 9 من 10" in again


async def test_saved_player_ids(env):  # noqa: F811
    from bot.catalog import category_key

    site, _ = env
    h = site.h
    await h.svc.repo.set_products_visible([18], True)
    h.svc.runtime.invalidate()
    key = category_key("PUBG Global ID UC")
    me = await _signed_in(site)
    assert 'href="/ids"' in (await site.get("/account", me)).body.decode()
    page = (await site.get("/ids", me)).body.decode()
    assert "ما عندك آيديات محفوظة للحين. احفظ آيدي اللعب حقك وحق صاحبك، وتختاره بضغطة وقت الشراء<" in page
    assert f'name="game" value="{key}"' in page and "0 من 3" in page

    async def op(**body):
        return await _post(site, me, "/api/ids", body)

    assert (await op(op="add", game=key, label="أنا", value="12ab"))[1]["error"] == "ادخل الايدي بشكل صحيح"
    assert "اختر اللعبة" in (await op(op="add", game="nope", label="", value="5123456789"))[1]["error"]
    assert (await op(op="add", game=key, label="أنا", value="٥١٢٣٤٥٦٧٨٩")) == (200, {"ok": True})  # Arabic digits
    assert (await op(op="add", game=key, label="أخوي", value="5234567891"))[0] == 200
    assert "محفوظ من قبل" in (await op(op="add", game=key, label="", value="5123456789"))[1]["error"]
    items = await h.app.bot_data["shop"].saved_ids(await h.svc.repo.get_user(CUSTOMER))
    assert [(i["l"], i["v"], i["d"]) for i in items] == [("أنا", "5123456789", True), ("أخوي", "5234567891", False)]
    me_k, bro_k = items[0]["k"], items[1]["k"]

    page = (await site.get("/ids", me)).body.decode()
    assert "PUBG Global ID UC" in page and "الافتراضي" in page and f'href="/c/{key}?id=5234567891"' in page
    game = (await site.get(f"/c/{key}", me)).body.decode()
    assert 'data-use-id="5123456789"' in game and 'data-use-id="5234567891"' in game
    assert 'value="5123456789"' not in game and 'value="5234567891"' not in game  # empty until one is picked
    game = (await site.get(f"/c/{key}?id=5234567891", me)).body.decode()
    assert 'value="5234567891"' in game and 'value="5123456789"' not in game
    assert "data-use-id" not in (await site.get(f"/c/{key}")).body.decode()  # signed out: nothing saved
    other = await _signed_in(site, OWNER)
    assert "data-use-id" not in (await site.get(f"/c/{key}", other)).body.decode()
    assert "ما لقينا" in (await _post(site, other, "/api/ids", {"op": "del", "k": me_k}))[1]["error"]

    assert (await op(op="default", k=bro_k))[0] == 200
    assert (await op(op="rename", k=bro_k, label="  أخوي   محمد "))[0] == 200
    items = await h.app.bot_data["shop"].saved_ids(await h.svc.repo.get_user(CUSTOMER))
    assert [(i["l"], i["d"]) for i in items] == [("أنا", False), ("أخوي محمد", True)]
    assert (await op(op="del", k=bro_k))[0] == 200
    items = await h.app.bot_data["shop"].saved_ids(await h.svc.repo.get_user(CUSTOMER))
    assert [(i["v"], i["d"]) for i in items] == [("5123456789", True)]  # the one left is the default now

    await h.svc.repo.block_player("5123456789", OWNER)
    assert "محظور" in (await site.get("/ids", me)).body.decode()
    assert "data-use-id" not in (await site.get(f"/c/{key}", me)).body.decode()
    assert "محظور" in (await op(op="add", game=key, label="", value="5123456789"))[1]["error"]
    for n in range(2):
        assert (await op(op="add", game=key, label="", value=f"700000000{n}"))[0] == 200
    assert "وصلت الحد" in (await op(op="add", game=key, label="", value="7999999999"))[1]["error"]
    assert "وصلت الحد" in (await site.get("/ids", me)).body.decode()


def test_device_names():
    from bot.shop import device_of

    assert device_of("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
                     "Version/17.5 Mobile/15E148 Safari/604.1") == "Safari على iPhone"
    assert device_of("Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) "
                     "Chrome/126.0 Mobile Safari/537.36") == "Chrome على Android"
    assert device_of("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                     "Chrome/126.0 Safari/537.36 Edg/126.0") == "Edge على Windows"
    assert device_of("") == "متصفح"


async def test_security_page_devices_and_signing_out(env):  # noqa: F811
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    me = await _signed_in(site)
    account = (await site.get("/account", me)).body.decode()
    assert "data-hide-bal" in account and 'class="bal"' in account
    phone, _ = await shop.session_for(CUSTOMER, "", "Sara", device="Chrome على Android")
    said = h.tg.last_text(CUSTOMER)
    assert "Chrome على Android" in said and any(b.get("callback_data") == "w:out" for b in h.tg.last_buttons(CUSTOMER))
    laptop, _ = await shop.session_for(CUSTOMER, "", "Sara", device="Safari على Mac")

    page = (await site.get("/security", me)).body.decode()
    assert "3 جهاز داخل على حسابك" in page and "هذا الجهاز" in page
    assert "Chrome على Android" in page and "Safari على Mac" in page and "تسجيل دخول عبر تيليجرام" in page
    assert "data-hide-bal-switch" in page and "تسجيل الخروج من الأجهزة الثانية" in page
    phone_id = shop.session_id(phone)
    assert f'data-id="{phone_id}"' in page
    assert (await _post(site, me, "/api/sessions", {"which": "one", "id": shop.session_id(me.split("=", 1)[1])}))[0] == 400
    assert (await _post(site, me, "/api/sessions", {"which": "one", "id": phone_id})) == (200, {"ok": True, "count": 1})
    assert await shop.session_user(phone) is None and await shop.session_user(laptop) is not None
    assert (await _post(site, me, "/api/sessions", {"which": "others"})) == (200, {"ok": True, "count": 1})
    assert await shop.session_user(laptop) is None
    page = (await site.get("/security", me)).body.decode()
    assert "1 جهاز داخل على حسابك" in page and "تسجيل الخروج من الأجهزة الثانية" not in page
    assert "تسجيل خروج جهاز" in page and "تسجيل خروج الأجهزة الثانية" in page

    other, _ = await shop.session_for(CUSTOMER, "", "Sara", device="Firefox على Linux")
    await h.press(CUSTOMER, "w:out")  # «مو أنا» under the sign-in message in the bot
    assert "تم تسجيل الخروج من كل الأجهزة" in h.tg.last_text(CUSTOMER)
    assert await shop.session_user(other) is None
    assert (await site.get("/security", me)).headers["Location"].startswith("/login")  # this one too

    token, _ = await shop.session_for(CUSTOMER, "", "Sara", notify=False, device="Safari على iPhone")
    me = f"trs={token}"
    code, d = await _post(site, me, "/api/sessions", {"which": "all"})
    assert code == 200 and d["url"] == "/" and (await site.get("/account", me)).headers["Location"].startswith("/login")


async def test_support_page(env):  # noqa: F811
    from dataclasses import replace

    from bot.shop_web import whatsapp_url

    site, _ = env
    page = (await site.get("/support")).body.decode()
    for href in ('href="/v"', 'href="/orders"', 'href="/terms"', 'href="/refund"', 'href="https://t.me/'):
        assert href in page
    assert "الأسئلة الشائعة" in page and "كتبت الآيدي غلط" in page and "خطوات الشحن" not in page
    assert "على مدار" not in page and "wa.me" not in page and "كلمنا في تيليجرام، ونرد عليك بأسرع وقت<" in page
    shop = site.h.app.bot_data["shop"]
    shop.settings = replace(shop.settings, support_whatsapp="+966 55 123 4567")
    page = (await site.get("/support")).body.decode()
    assert 'href="https://wa.me/966551234567"' in page and "btn--wa" in page and "help-talk--two" in page
    assert "كلمنا في تيليجرام أو واتساب، ونرد عليك بأسرع وقت" in page
    assert whatsapp_url("0551234567") == whatsapp_url("https://wa.me/966551234567") == "https://wa.me/966551234567"
    assert whatsapp_url("٠٥٥١٢٣٤٥٦٧") == "https://wa.me/966551234567" and whatsapp_url("abc") == ""



async def test_your_own_photo_on_your_pages(env):  # noqa: F811
    """Signing in on the website keeps the Telegram photo; the side menu and the wallet card show it,
    from /me/photo, which gives each customer their own photo and no one else's."""
    site, _ = env
    h = site.h
    face = b"\xff\xd8\xff\xe0" + bytes(range(200))
    h.tg.photos[CUSTOMER] = face
    me = await _signed_in(site)
    page = (await site.get("/account", me)).body.decode()
    srcs = re.findall(r'<img class="who__av face-img" src="(/me/photo\?v=[^"]+)"', page)
    assert len(srcs) == 2 and len(set(srcs)) == 1  # the side menu and the wallet card
    r = await site.get(srcs[0], me)
    assert r.code == 200 and r.body == face and r.headers["Content-Type"] == "image/jpeg"
    assert r.headers["Cache-Control"].startswith("private")
    assert (await site.get("/me/photo")).code == 404  # no one signed in: no photo
    from bot.shop_pages import person_initials
    assert person_initials("بو خالد {TR}") == "ب" and person_initials("Sara Ali") == "SA" and person_initials("") == "•"
    h.tg.photos.pop(CUSTOMER)
    await h.text(CUSTOMER, "/start")  # the photo removed on Telegram: letters again
    page = (await site.get("/account", me)).body.decode()
    assert "/me/photo" not in page and (await site.get("/me/photo", me)).code == 404


async def test_profile_photos_in_transfers(env):  # noqa: F811
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    await h.svc.repo.update_settings(transfers_enabled=True)
    h.svc.runtime.invalidate()
    face = b"\xff\xd8\xff\xe0" + bytes(range(200))
    h.tg.photos[OWNER] = face
    await h.text(OWNER, "/start")  # /start keeps the photo
    src = await shop.avatar(h.svc.repo.user_hash(OWNER))
    assert src.startswith("data:image/jpeg;base64,/9j/")
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("100"), "owner_credit")
    me = await _signed_in(site)
    page = (await site.get(f"/transfer/confirm?to={OWNER}&amount=10", me)).body.decode()
    assert f'src="{src}"' in page and "rcpt__face" in page
    [tid] = re.findall(r'data-tid="([0-9a-f]{32})"', page)
    assert (await _post(site, me, "/api/transfer", {"to": str(OWNER), "amount": "10", "tid": tid}))[0] == 200
    again = (await site.get("/transfer", me)).body.decode()
    assert f'<img class="who__av face-img" src="{src}"' in again
    moved = (await site.get(f"/statement/xfer_out_{tid}", me)).body.decode()
    assert "تحويل إلى U111111111" in moved and "آيدي الحساب" in moved and f'data-copy="{OWNER}"' in moved
    assert f'src="{src}"' in moved

    h.tg.photos.pop(OWNER)
    await h.text(OWNER, "/start")  # the photo removed on Telegram: gone here too
    assert await shop.avatar(h.svc.repo.user_hash(OWNER)) == ""
    assert "face-img" not in (await site.get("/transfer", me)).body.decode()

    # Only the last 3 people
    for n in range(4):
        await h.text(700 + n, "/start")
        await h.svc.repo.create_transfer(f"{n:032x}", CUSTOMER, 700 + n, Decimal("5"), f"2026-12-1{n}", 10)
    page = (await site.get("/transfer", me)).body.decode()
    assert len(re.findall(r'class="who" href="/transfer\?to=', page)) == 3


async def test_footer_and_privacy_page(env):  # noqa: F811
    site, _ = env
    me = await _signed_in(site)
    for path in ("/", "/games", "/orders", "/account", "/support", "/login"):
        page = (await site.get(path, me if path != "/login" else "")).body.decode()
        assert page.count('<footer class="sf">') == 1, path
        for href in ('href="/terms"', 'href="/refund"', 'href="/privacy"', 'href="/v"', 'href="/support"'):
            assert href in page, (path, href)
        assert "تحتاج مساعدة؟" in page and "جميع الحقوق محفوظة" in page and "مدى" in page
    home = (await site.get("/", me)).body.decode()
    assert 'class="sf__mark' not in home and 'class="foot"' not in home
    end = home.split('<section class="sf__end">')[1]  # the ways to pay, the wallet first, then the rights
    assert [n in end for n in ("المحفظة", "مدى", "Apple Pay", "فيزا", "ماستركارد")] == [True] * 5
    assert end.index('class="is-wallet"') < end.index('class="is-card"') and 'class="sf__copy"' in end
    account = (await site.get("/account", me)).body.decode()
    assert '<span>حسابي</span></a>' in account.split('<footer class="sf">')[1]
    foot = home.split('<footer class="sf">')[1]  # four groups, each a button that opens its links
    assert foot.count('<details class="sf__dd" name="sfdd">') == 4
    for group, links in (("المتجر", ("/games", "/cart", "/orders")), ("حسابي", ("/account", "/wallet", "/statement")),
                         ("المساعدة", ("/support", "/v")), ("السياسات", ("/terms", "/refund", "/privacy"))):
        menu = foot.split(f'<span class="sf__ddt">{group}</span>')[1].split("</details>")[0]
        assert all(f'href="{h}"' in menu for h in links), group
    guest = (await site.get("/login", "")).body.decode().split('<footer class="sf">')[1]
    assert 'href="/login">' in guest.split('<span class="sf__ddt">حسابي</span>')[1].split("</details>")[0]
    for path in ("/cart", "/wallet"):  # the payment steps stay clear
        assert '<footer class="sf">' not in (await site.get(path, me)).body.decode(), path
    r = await site.get("/privacy")
    body = r.body.decode()
    assert r.code == 200 and "سياسة الخصوصية" in body and "لا نبيع بياناتك" in body and "آخر تحديث" in body


async def test_the_policies_are_store_pages_with_the_stores_rules(env):  # noqa: F811
    """/terms, /refund and /privacy in the store's own look, saying what the store actually does."""
    site, _ = env
    for kind, title in (("terms", "الشروط والأحكام"), ("refund", "سياسة الاسترداد"), ("privacy", "سياسة الخصوصية")):
        r = await site.get(f"/{kind}")
        body = r.body.decode()
        assert r.code == 200 and f'<h1 class="page__title">{title}</h1>' in body, kind
        assert f'href="/{kind}" aria-current="page"' in body and '<footer class="sf">' in body, kind
        assert "باختصار" in body and 'datetime="2026-12-23"' in body, kind
    terms = (await site.get("/terms")).body.decode()
    assert "13 سنة" in terms and "خلال 24 ساعة" in terms and "وزارة التجارة" in terms and "لا يمكن إلغاؤه" in terms
    refund = (await site.get("/refund")).body.decode()
    assert "خلال 72 ساعة" in refund and "أكثر من 40 ر.س" in refund and "رسوم بوابة الدفع" in refund
    assert "14 يوماً" in refund and "مرة واحدة" in refund
    privacy = (await site.get("/privacy")).body.decode()
    assert "7 ساعات بدون استخدام" in privacy and "سدايا" in privacy and "خارج المملكة" in privacy
    assert "آخر 30 عملية" in privacy and "خلال 30 يوماً" in privacy
    me = await _signed_in(site)
    cart = (await site.get("/cart", me)).body.decode()
    assert "بالضغط على «إتمام الدفع» توافق على" in cart and "ما يُلغى" in cart


async def test_a_sign_in_ends_after_7_unused_hours(env):  # noqa: F811
    """Each use renews it; 7 hours without use, or 30 days from signing in, and it ends. A new sign-in
    in the same browser ends the one that browser had."""
    import json
    from datetime import timedelta

    from bot.repo import utcnow
    from bot.shop import SESSIONS, device_of

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    me = await _signed_in(site)
    sid = shop.session_id(me.split("=", 1)[1])

    await h.store.merge(SESSIONS, sid, {"seen_at": utcnow() - timedelta(hours=6, minutes=50)})
    assert (await site.get("/account", me)).code == 200
    assert utcnow() - (await h.store.get(SESSIONS, sid))["seen_at"] < timedelta(minutes=1)  # renewed by the use

    await h.store.merge(SESSIONS, sid, {"seen_at": utcnow() - timedelta(hours=7, minutes=1)})
    assert (await site.get("/account", me)).headers["Location"].startswith("/login")
    assert await h.store.get(SESSIONS, sid) is None

    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER, age=1)), "trs")  # each link signs in once
    sid = shop.session_id(me.split("=", 1)[1])
    await h.store.merge(SESSIONS, sid, {"expires_at": utcnow() - timedelta(minutes=1)})  # 30 days old, used today
    assert (await site.get("/account", me)).headers["Location"].startswith("/login")

    # one from before this change (no seen_at): counts from when it began
    old, _ = await shop.session_for(CUSTOMER, "", "Sara", notify=False, device="Firefox على Linux")
    old_id = shop.session_id(old)
    h.store.data[SESSIONS][old_id].pop("seen_at")
    h.store.data[SESSIONS][old_id]["created_at"] = utcnow() - timedelta(hours=8)
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER, age=2)), "trs")
    page = (await site.get("/security", me)).body.decode()
    assert f'data-id="{old_id}"' not in page and "1 جهاز داخل على حسابك" in page  # (its sign-in stays in «النشاط»)
    assert await shop.session_user(old) is None

    # signing in again in this browser (the code from the bot) ends the sign-in it had
    before = shop.session_id(me.split("=", 1)[1])
    assert (await _post(site, me, "/api/login/start", {"telegram_id": str(CUSTOMER)}))[0] == 200
    code = re.search(r"\b(\d{6})\b", h.tg.last_text(CUSTOMER)).group(1)
    r = await site.client.fetch(site.url + "/api/login/verify", method="POST", raise_error=False,
                                body=json.dumps({"telegram_id": str(CUSTOMER), "code": code}),
                                headers={"Cookie": me, "Content-Type": "application/json", "X-Requested-With": "tr",
                                         "Origin": site.url})
    assert r.code == 200 and await h.store.get(SESSIONS, before) is None
    fresh = cookie_of(r, "trs")
    page = (await site.get("/security", fresh)).body.decode()
    assert "1 جهاز داخل على حسابك" in page and "تستخدمه الحين" in page

    assert device_of("Mozilla/5.0 (Linux; Android 14; SM-S918B Build/UP1A; wv) AppleWebKit/537.36 (KHTML, like Gecko) "
                     "Version/4.0 Chrome/126.0 Mobile Safari/537.36") == "متصفح داخل تطبيق على Android"
