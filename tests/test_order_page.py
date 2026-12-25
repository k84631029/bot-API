"""The order's own page (/order/<uuid>, opened from «طلباتي»): one receipt whose title is the order's
state, its product, payment and receipt number once each; the code on a line of its own; then the
rating, ordering it again with the same player ID, and help with the order's number already written."""
from __future__ import annotations

from decimal import Decimal
from urllib.parse import quote

from tests.test_ratings import _bought
from tests.test_tglogin import CUSTOMER, cookie_of, env, tapped  # noqa: F401


def _box(page: str) -> str:
    return page.split('class="rcpt rcpt--order"', 1)[1].split("</section>", 1)[0]


async def test_one_receipt_titled_by_the_orders_state(env):  # noqa: F811
    site, _ = env
    h = site.h
    done, wait, rejected = await _bought(h), await _bought(h, result="wait"), await _bought(h, result="reject")
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")

    page = (await site.get(f"/order/{done}", me)).body.decode()
    box = _box(page)
    order = await h.svc.repo.get_order(done)
    spaced = " ".join(order.receipt_no[i:i + 4] for i in range(0, 12, 4))
    assert "<h1>تم تنفيذ طلبك</h1>" in box and "شكراً لتسوّقك من" in box
    assert "UC 60" in box and "التسليم إلى" in box and "5123456789" in box and "الإجمالي" in box
    assert "تفاصيل التسليم" in box and 'data-copy="CODE-123"' in box and "رد المزود" not in page
    assert spaced in box and "أي أحد تعطيه الرقم يقدر" in box
    assert 'class="ocard' not in page and "badge" not in box  # the state once, the time and amount once
    assert box.count(">المبلغ<") == 0 and page.count(order.uuid) == page.count(f"/order/{done}/rate")  # no long number
    assert page.index('class="rcpt rcpt--order"') < page.index('id="rate"')  # the rating comes after the receipt
    assert 'href="/i/18?id=5123456789"' in page and "اشحن مرة ثانية" in page
    help_text = quote(f"مرحبا، عندي استفسار عن طلبي رقم {spaced}")
    assert "مشكلة في هذا الطلب؟" in page and f'href="https://t.me/support?text={help_text}"' in page

    page = (await site.get(f"/order/{rejected}", me)).body.decode()
    box = _box(page)
    assert "<h1>ما تنفذ طلبك</h1>" in box and "رجع المبلغ لمحفظتك" in box and "شكراً لتسوّقك" not in box
    assert "جرّب مرة ثانية" in page and 'href="/i/18?id=5123456789"' in page and 'id="rate"' not in page
    assert page.count("رجع المبلغ") == 1

    page = (await site.get(f"/order/{wait}", me)).body.decode()
    box = _box(page)
    assert "<h1>طلبك قيد التنفيذ</h1>" in box and 'http-equiv="refresh"' in page
    assert "/i/18" not in page and 'href="/orders"' in page  # nothing to order again yet

    listed = (await site.get("/orders", me)).body.decode()
    assert "<summary>رقم الإيصال</summary>" in listed and spaced in listed and "تفاصيل التسليم" in listed


async def test_codes_sit_on_their_own_line(env):  # noqa: F811
    site, _ = env
    h = site.h
    own = h.svc.catalog.own
    pid = await own.create("بطاقة آيتونز 50$", "بطاقات آيتونز", Decimal("190"), Decimal("180"), "instant", [])
    await own.add_codes(pid, "X7KQ-93PL-ZZ41-8WQE")
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("300"), "owner_credit")
    await h.press(CUSTOMER, f"p:{pid}")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b.get("callback_data", "").startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    page = (await site.get(f"/order/{confirm['callback_data'][2:]}", me)).body.decode()
    assert "اطلب مرة ثانية" not in page and f'href="/i/{pid}"' not in page  # the last code went: nothing to order again
    await own.add_codes(pid, "NEXT-0001")
    page = (await site.get(f"/order/{confirm['callback_data'][2:]}", me)).body.decode()
    box = _box(page)
    assert 'data-copy="X7KQ-93PL-ZZ41-8WQE"' in box and "X7KQ-<wbr>93PL-<wbr>ZZ41-<wbr>8WQE" in box
    assert ">الكود<" in box and "التسليم إلى" not in box
    assert f'href="/i/{pid}"' in page and "اطلب مرة ثانية" in page


async def test_older_orders_keep_their_long_number_and_help_goes_to_the_bot_without_support(env):  # noqa: F811
    from dataclasses import replace

    from bot.repo import ORDERS

    site, _ = env
    h = site.h
    order = await _bought(h)
    await h.svc.repo.store.merge(ORDERS, order, {"receipt_no": ""})  # from before receipt numbers
    shop = h.app.bot_data["shop"]
    shop.settings = replace(shop.settings, support_contact="", support_whatsapp="+966 55 123 4567")
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    page = (await site.get(f"/order/{order}", me)).body.decode()
    assert "رقم الطلب كامل" in page and f'data-copy="{order}"' in page
    assert f"#{order.replace('-', '')[:8].upper()}" in page
    text = quote(f"مرحبا، عندي استفسار عن طلبي رقم {order}")
    assert f'href="https://wa.me/966551234567?text={text}"' in page and "t.me/support" not in page
    shop.settings = replace(shop.settings, support_whatsapp="")
    page = (await site.get(f"/order/{order}", me)).body.decode()
    assert f'href="https://t.me/{shop.bot_username}"' in page.split("مشكلة في هذا الطلب؟", 1)[1]
