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
    for href in ('href="/statement"', 'href="/orders"', 'href="/v"', 'href="/wallet"'):
        assert href in page
    assert "كشف الحساب" in page and "شحن رصيد" in page and "data-logout" in page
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
