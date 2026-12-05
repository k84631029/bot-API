"""🎟️ Balance codes: bought in the bot or the store like an own product, used
once from the bot or the website, the buyer told when it is used, five wrong
codes lock for 15 minutes, and the owner's page (values, making codes, the list,
stopping a code)."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from bot.balance import BAL_BASE, CATEGORY, CODE_TRIES, clean_values, masked, new_code, normalize
from bot.own import is_balance_id, is_own_id
from bot.repo import utcnow
from tests.test_admin import Site
from tests.test_bot_flow import CUSTOMER, OWNER, STRANGER, Harness
from tests.test_own import buy
from tests.test_payments import PayHarness


@pytest.fixture
async def h():
    harness = Harness()
    await harness.app.initialize()
    await harness.svc.repo.set_products_visible([18, 365], True)
    for uid in (CUSTOMER, OWNER, STRANGER):
        await harness.text(uid, "/start")
    await harness.svc.repo.adjust_balance(CUSTOMER, Decimal("100"), "owner_credit")
    yield harness
    await harness.app.shutdown()


def codes(h):
    return h.svc.catalog.own.balance


async def balance_of(h, uid) -> Decimal:
    return (await h.svc.repo.get_user(uid)).balance


def test_code_shape_and_typing():
    code = new_code()
    assert len(code) == 17 and code.startswith("TR-") and code.count("-") == 3
    assert normalize(code.lower().replace("-", " ")) == code.replace("-", "")
    assert normalize(code[3:]) == code.replace("-", "")       # without the TR
    assert normalize("TR-1234") == "" and normalize("") == ""
    assert masked("TR-ABCD-EFGH-JKLM") == "TR-AB••-••••-JKLM"
    assert clean_values("50, 10 ، 10 0 -5 abc 20000") == [10, 50]
    assert clean_values("", (10, 25)) == [10, 25]
    assert is_balance_id(BAL_BASE + 50) and is_own_id(BAL_BASE + 50) and not is_balance_id(900_000_001)


async def test_bought_in_the_bot_used_by_a_friend_buyer_told(h):
    cats = await h.svc.catalog.categories(await h.svc.runtime.visible_products())
    [cat] = [c for c in cats if c.name == CATEGORY]
    assert [p.id for p in cat.products] == [BAL_BASE + v for v in (10, 25, 50, 100)]

    order = await buy(h, BAL_BASE + 25)
    assert order.status == "accept" and order.amount == Decimal("25") and len(order.replay) == 1
    code = order.replay[0]
    assert await balance_of(h, CUSTOMER) == Decimal("75")
    assert await codes(h).issue(order) == code  # a retry gives the same code, never a second one

    # The friend tops up from the bot.
    await h.press(STRANGER, "m:code")
    assert "أرسل كود الرصيد" in h.tg.last_text(STRANGER)
    await h.text(STRANGER, code.lower())
    assert "انشحن رصيدك" in h.tg.last_text(STRANGER)
    assert await balance_of(h, STRANGER) == Decimal("25")
    assert "انستخدم" in h.tg.last_text(CUSTOMER)  # the buyer is told
    [entry] = [e for e in await h.svc.repo.ledger_for_user(STRANGER, limit=5) if e.type == "code_redeem"]
    assert entry.amount == Decimal("25")

    # Once only.
    await h.press(STRANGER, "m:code")
    await h.text(STRANGER, code)
    assert "مستخدم من قبل" in h.tg.last_text(STRANGER)
    assert await balance_of(h, STRANGER) == Decimal("25")
    # Leaving the prompt: the next text is not taken as a code.
    await h.press(STRANGER, "m:home")
    await h.text(STRANGER, "hello")
    assert await balance_of(h, STRANGER) == Decimal("25")


async def test_five_wrong_codes_lock_for_15_minutes(h):
    _, [good] = await codes(h).generate(10, 1, "", OWNER)
    await h.press(STRANGER, "m:code")
    for i in range(4):
        await h.text(STRANGER, f"TR-AAAA-BBBB-CCC{'DEFG'[i]}")
        assert f"باقي لك {4 - i} محاولات" in h.tg.last_text(STRANGER)
    await h.text(STRANGER, "nonsense")
    assert "جرّب بعد 15 دقيقة" in h.tg.last_text(STRANGER)
    await h.press(STRANGER, "m:code")
    assert "كثرت المحاولات" in h.tg.last_text(STRANGER)
    with pytest.raises(Exception, match="كثرت المحاولات"):
        await codes(h).redeem(STRANGER, good)  # even the right code waits
    assert await balance_of(h, STRANGER) == Decimal("0")

    # 15 minutes later it works, and the count starts again.
    uhash = h.svc.repo.user_hash(STRANGER)
    await h.svc.repo.store.merge(CODE_TRIES, uhash, {"until": utcnow() - timedelta(seconds=1)})
    assert await codes(h).redeem(STRANGER, good) == (Decimal("10"), Decimal("10"))
    assert await h.svc.repo.store.get(CODE_TRIES, uhash) is None


async def test_stopped_code_and_switching_sales_off(h):
    _, [code] = await codes(h).generate(50, 1, "جائزة", OWNER)
    [row] = await codes(h).all()
    assert row["source"] == "owner" and row["note"] == "جائزة" and row["code"] == code
    assert await codes(h).set_disabled(row["id"], True)
    with pytest.raises(Exception, match="الكود موقوف"):
        await codes(h).redeem(STRANGER, code)
    assert await codes(h).set_disabled(row["id"], False)
    await codes(h).redeem(STRANGER, code)
    assert not await codes(h).set_disabled(row["id"], True)  # used: stays used

    await codes(h).set_enabled(False)
    h.svc.catalog.own.invalidate()
    cats = await h.svc.catalog.categories(await h.svc.runtime.visible_products())
    assert CATEGORY not in [c.name for c in cats]
    assert not await h.svc.runtime.is_visible(BAL_BASE + 10)
    await h.press(STRANGER, "m:code")  # codes already out there still work
    _, [other] = await codes(h).generate(10, 1, "", OWNER)
    await h.text(STRANGER, other)
    assert await balance_of(h, STRANGER) == Decimal("60")


@pytest.fixture
async def site():
    harness = PayHarness()
    await harness.app.initialize()
    await harness.text(OWNER, "/start")
    s = Site(harness)
    yield s
    s.close()
    await harness.app.shutdown()


async def test_owner_page(site):
    h = site.h
    await site.login()
    assert 'href="/admin/balance"' in (await site.get("/admin")).body.decode()
    page = (await site.get("/admin/balance")).body.decode()
    assert "أكواد الرصيد" in page and "10, 25, 50, 100" in page

    token = await site.csrf("/admin/balance")
    r = await site.post("/admin/balance", {"csrf": token, "do": "values", "values": "5, 20"})
    assert r.headers["Location"].endswith("?m=saved")
    assert await h.svc.catalog.own.balance.values() == [5, 20]

    r = await site.post("/admin/balance", {"csrf": token, "do": "make", "value": "20", "count": "3", "note": "مسابقة"})
    assert "?batch=" in r.headers["Location"] and r.headers["Location"].endswith("m=codes_made")
    fresh = (await site.get(r.headers["Location"].split("&m=")[0])).body.decode()
    made = await h.svc.catalog.own.balance.all()
    assert len(made) == 3 and all(c["code"] in fresh for c in made) and "الأكواد الجديدة" in fresh

    found = (await site.get("/admin/balance?q=" + made[0]["code"][-4:])).body.decode()
    assert masked(made[0]["code"]) in found
    r = await site.post("/admin/balance", {"csrf": token, "do": "stop", "code": made[0]["id"]})
    assert r.headers["Location"].endswith("m=code_stopped")
    stopped = (await site.get("/admin/balance?s=disabled")).body.decode()
    assert "⛔ موقوف" in stopped and "تفعيل" in stopped

    r = await site.post("/admin/balance?do=on", {"csrf": token, "on": "0"})
    assert not await h.svc.catalog.own.balance.enabled()
    r = await site.post("/admin/balance", {"csrf": token, "do": "make", "value": "0", "count": "3"})
    assert r.headers["Location"].endswith("m=bad")
