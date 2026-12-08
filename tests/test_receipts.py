"""Receipt numbers (12 random digits for every new payment) and the public check
page (/v): the Telegram ID asked of whoever checks, the time limit, the limits on
wrong numbers, the log, and the owner's section in the panel."""
from __future__ import annotations

import re
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlencode

from bot.receipts import RNUMS, Receipts, clean_number, clean_tg, fmt
from bot.repo import utcnow
from tests.test_bot_flow import CUSTOMER, OWNER
from tests.test_tglogin import cookie_of, env, tapped  # noqa: F401  (env is the fixture)

PLAYER = "5123456789"


async def post(site, path: str, data: dict, cookie: str = ""):
    headers = {"Content-Type": "application/x-www-form-urlencoded", "Origin": site.url}
    if cookie:
        headers["Cookie"] = cookie
    return await site.client.fetch(site.url + path, method="POST", body=urlencode(data), headers=headers,
                                   follow_redirects=False, raise_error=False)


def test_numbers_and_input():
    assert fmt("483122079512") == "4831 2207 9512"
    assert clean_number("4831 2207 9512") == "483122079512"
    assert clean_number("٤٨٣١-٢٢٠٧-٩٥١٢") == "483122079512"
    assert clean_number("12345") is None and clean_number("4831 2207 951x") is None
    assert clean_tg(" 1652300694 ") == 1652300694 and clean_tg("abc") is None and clean_tg("123") is None


async def _paid_cart(site) -> tuple[str, str, object]:
    """A customer pays a cart of one top-up from the wallet; (checkout id, number, shop)."""
    h = site.h
    shop = h.app.bot_data["shop"]
    pid = await h.svc.catalog.own.create("60 شدة", "شدات", Decimal("5"), Decimal("0"), "manual", ["ايدي اللاعب"])
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("500"), "owner_credit")
    user = await h.svc.repo.get_user(CUSTOMER)
    cid = "12121212-1212-4212-8212-121212121212"
    items = [{"pid": pid, "qty": 1, "values": [PLAYER]}]
    result = await shop.checkout(user, items, str((await shop.quote(items)).total), "wallet", cid)
    assert result["state"] == "done"
    return cid, await h.svc.orders.receipts.number_of("checkout", cid), shop


async def test_every_new_payment_gets_a_number(env):  # noqa: F811
    site, _ = env
    h = site.h
    receipts: Receipts = h.svc.orders.receipts
    cid, number, shop = await _paid_cart(site)
    assert len(number) == 12 and number.isdigit() and number[0] != "0"
    assert await receipts.number_for("checkout", cid, "x") == number  # asked again: the same one
    order = await h.svc.repo.get_order(__import__("bot.shop", fromlist=["line_uuid"]).line_uuid(cid, 0))
    assert order.receipt_no == number  # the cart's orders share its number

    # an order in the bot has its own, shown in its message
    pid = await h.svc.catalog.own.create("بطاقة", "بطاقات", Decimal("10"), Decimal("0"), "instant", [])
    await h.svc.catalog.own.add_codes(pid, "C1")
    await h.press(CUSTOMER, f"p:{pid}")
    buttons = h.tg.last_buttons(CUSTOMER)
    await h.press(CUSTOMER, next(b["callback_data"] for b in buttons if b["callback_data"].startswith("o:")))
    orders = await h.svc.repo.orders_for_user(CUSTOMER, limit=5)
    own = next(o for o in orders if o.product_id == pid)
    assert len(own.receipt_no) == 12 and own.receipt_no != number
    assert any(own.receipt_no in m["text"] for m in h.tg.sent(CUSTOMER))

    # a wallet top-up too
    user = await h.svc.repo.get_user(CUSTOMER)
    tid = (await shop.wallet_topup(user, "50"))["url"].rsplit("/", 1)[1]
    assert len(await receipts.number_of("topup", tid)) == 12

    # the owner finds any of them in the bot by its number
    await h.text(OWNER, f"/order {fmt(own.receipt_no)}")
    assert own.uuid in h.tg.last_text(OWNER)
    await h.text(OWNER, f"/order {number}")
    assert any(f"إيصال <code>{number}</code> من الموقع" in m["text"] for m in h.tg.sent(OWNER))


async def signed_in(site, uid: int) -> str:
    """A visitor signed in on the website with Telegram (cookie)."""
    await site.h.text(uid, "/start")
    return cookie_of(await site.get("/auth/tg/shop?" + tapped(uid)), "trs")


async def test_the_check_page(env):  # noqa: F811
    site, _ = env
    h = site.h
    receipts: Receipts = h.svc.orders.receipts
    _, number, _ = await _paid_cart(site)

    # not signed in: the page asks for a sign-in, and the button goes there and back
    page = (await site.get(f"/v?n={number}")).body.decode()
    assert "تحقق من إيصال" in page and f'value="{number}"' in page and "سجّل دخول وتحقق" in page
    assert 'name="tg"' not in page and "آيدي تيليجرام حقك" not in page
    r = await post(site, "/v", {"n": fmt(number)})
    assert r.code == 302 and r.headers["Location"] == "/login?" + urlencode({"next": f"/v?n={number}&check=1"})
    assert not await receipts.recent()  # nothing checked, nothing logged

    # signed in: back from the sign-in, the result is there; never who paid
    me = await signed_in(site, 777777777)
    form = (await site.get("/v", me)).body.decode()
    assert "تتحقق بحسابك" in form and "#777777777" in form and "سجّل دخول" not in form
    ok = (await site.get(f"/v?n={number}&check=1", me)).body.decode()
    assert "إيصال حقيقي من" in ok and PLAYER in ok and fmt(number) in ok and "المحفظة" in ok
    assert str(CUSTOMER) not in ok
    assert "رقم الإيصال 12 رقم" in (await post(site, "/v", {"n": "123"}, me)).body.decode()

    # wrong numbers: 5 in a minute, then even a real one is refused
    other = await signed_in(site, 888888888)
    for i in range(5):
        r = (await post(site, "/v", {"n": f"99999999999{i}"}, other)).body.decode()
        assert "ما فيه إيصال بهذا الرقم" in r
    blocked = (await post(site, "/v", {"n": number}, other)).body.decode()
    assert "محاولات كثيرة" in blocked and "إيصال حقيقي" not in blocked
    st = await receipts.settings(fresh=True)
    assert await receipts.blocked_for("x", 888888888, st) > 0  # the account is held too, from any device

    # the log has every try, with the account that checked
    log = await receipts.recent()
    assert [d["result"] for d in log[:7]] == ["blocked", "missing", "missing", "missing", "missing", "missing", "ok"]
    assert log[-1]["tg_id"] == log[-1]["signed_in"] == 777777777 and log[-1]["number"] == number

    # after the hours set by the owner: the number is real, the details are gone
    for key, _doc in await h.svc.repo.store.query("verify_limits", []):
        await receipts.unblock(key)
    await h.svc.repo.store.merge(RNUMS, number, {"created_at": utcnow() - timedelta(hours=11)})
    expired = (await post(site, "/v", {"n": number}, me)).body.decode()
    assert "انتهت مدة التحقق" in expired and PLAYER not in expired and "10 ساعات" in expired

    # switched off
    await receipts.save_settings(False, 10, 5, 20)
    assert "موقوف" in (await post(site, "/v", {"n": number}, me)).body.decode()


async def test_the_owner_section(env):  # noqa: F811
    site, _ = env
    h = site.h
    receipts: Receipts = h.svc.orders.receipts
    _, number, _ = await _paid_cart(site)
    bad, good = await signed_in(site, 555555555), await signed_in(site, 666666666)
    for i in range(5):
        await post(site, "/v", {"n": f"11111111111{i}"}, bad)
    await post(site, "/v", {"n": number}, good)

    panel = cookie_of(await site.get("/auth/tg/admin?" + tapped(OWNER)), "tra")
    home = (await site.get("/admin", panel)).body.decode()
    assert 'href="/admin/verify"' in home and 'href="/admin/verify/log"' in home

    page = (await site.get(f"/admin/verify?n={number}", panel)).body.decode()
    assert "الإعدادات" in page and "المحظورين الحين (2)" in page  # the device and the ID
    assert "الدافع" in page and f"/admin/customers/{CUSTOMER}" in page and PLAYER in page
    assert "مين تحقق منه (1)" in page and "666666666" in page
    csrf = re.search(r'name="csrf" value="([^"]+)"', page).group(1)

    assert 'name="keep_days"' in page and 'value="30"' in page
    r = await post(site, "/admin/verify", {"csrf": csrf, "do": "limits", "hours": "24", "per_min": "3",
                                           "per_hour": "999", "keep_days": "90"}, panel)
    assert r.code == 302
    st = await receipts.settings(fresh=True)
    assert (st["hours"], st["per_min"], st["per_hour"], st["keep_days"], st["on"]) == (24, 3, 200, 90, True)
    await post(site, "/admin/verify", {"csrf": csrf, "on": "0"}, panel)
    assert (await receipts.settings(fresh=True))["on"] is False

    key = next(b["key"] for b in await receipts.blocks(st) if b["kind"] == "tg")
    r = await post(site, "/admin/verify", {"csrf": csrf, "do": "unblock", "key": key}, panel)
    assert r.headers["Location"].endswith("m=visitor_unblocked")
    assert all(b["key"] != key for b in await receipts.blocks(st))

    log = (await site.get("/admin/verify/log", panel)).body.decode()
    assert "سجل التحقق" in log and "555555555" in log and "666666666" in log and fmt(number) in log
    only = (await site.get("/admin/verify/log?tg=666666666", panel)).body.decode()
    assert "666666666" in only and "555555555" not in only
    assert (await site.get(f"/admin/order?q={number}", panel)).headers["Location"] == f"/admin/verify?n={number}"


async def test_old_log_lines_go_receipts_stay(env):  # noqa: F811
    """Only the check log (and idle wrong-number counters) is cleaned; receipts stay."""
    from bot.jobs import verify_log_job
    from bot.receipts import VLIMITS, VLOG

    site, _ = env
    h = site.h
    receipts: Receipts = h.svc.orders.receipts
    _, number, _ = await _paid_cart(site)
    store = h.svc.repo.store
    now = utcnow()
    for i, days in enumerate((45, 31, 29, 1)):
        await store.set(VLOG, f"line{i}", {"at": now - timedelta(days=days), "number": number, "tg_id": 1,
                                           "signed_in": 0, "ip": "x", "result": "ok"})
    await store.set(VLIMITS, "tg_1", {"fails": [now - timedelta(days=2)], "last": now - timedelta(days=2)})
    await store.set(VLIMITS, "tg_2", {"fails": [now], "last": now})

    class Ctx:
        application = h.app

    await verify_log_job(Ctx())
    assert sorted(doc_id for doc_id, _ in await store.query(VLOG, [])) == ["line2", "line3"]  # 30 days kept
    assert [doc_id for doc_id, _ in await store.query(VLIMITS, [])] == ["tg_2"]
    assert await receipts.find(number) is not None  # the receipt and its number stay

    await receipts.save_settings(True, 10, 5, 20, keep_days=7)
    assert await receipts.prune() == (1, 0)  # 29 days old: past 7
