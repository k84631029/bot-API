"""/pu quick charge from the owner's own account: no confirmation, the chat
sees "⏳ جاري الشحن…" and then a new "✅" message only when the provider is done."""
from __future__ import annotations

from decimal import Decimal

import pytest

from bot.quick import WORKING, QuickCharge, done_text, parse
from tests.test_bot_flow import CUSTOMER, OWNER, Harness

CHAT = -1001234567890
PLAYER = "5123456789"


class FakeChat:
    def __init__(self):
        self.edits: list[tuple] = []
        self.sends: list[tuple] = []
        self.deletes: list[tuple] = []

    async def edit(self, chat_id, message_id, text):
        self.edits.append((chat_id, message_id, text))

    async def send(self, chat_id, text):
        self.sends.append((chat_id, text))

    async def delete(self, chat_id, message_id):
        self.deletes.append((chat_id, message_id))


@pytest.fixture
async def q():
    h = Harness()
    await h.app.initialize()
    await h.svc.repo.set_products_visible([18, 365], True)
    await h.text(OWNER, "/start")
    await h.svc.repo.adjust_balance(OWNER, Decimal("10"), "owner_credit")
    chat = FakeChat()
    quick = QuickCharge(h.svc, h.app.bot, chat, OWNER)
    h.app.bot_data["quick"] = quick
    yield h, quick, chat
    await h.app.shutdown()


async def balance(h, uid=OWNER):
    return (await h.svc.repo.get_user(uid)).balance


async def test_charged_at_once_and_the_chat_gets_a_new_message(q):
    h, quick, chat = q
    await quick.handle(CHAT, 5, f"/pu {PLAYER} 60", "محمد (@mo)")
    assert chat.edits == [(CHAT, 5, WORKING)]
    assert chat.sends == [(CHAT, done_text(60, PLAYER))]
    assert chat.sends[0][1] == f"✅ تم الشحن بنجاح\n🎮 PUBG Mobile — 60 UC\n🆔 {PLAYER}"
    assert chat.deletes == []  # both messages stay
    assert await balance(h) < Decimal("10")
    details = h.tg.last_text(OWNER)
    assert "شحن سريع" in details and "رقم الطلب" in details and "رصيدك الحين" in details
    assert "محمد (@mo)" in details
    [order] = await h.svc.repo.orders_for_user(OWNER, limit=5)
    assert PLAYER in str(order.params) and order.status == "accept"

    await quick.finished(order)  # a repeated notice sends nothing more
    assert len(chat.sends) == 1


async def test_waiting_sends_nothing_until_done(q):
    h, quick, chat = q
    h.g4s.behaviours.append("wait")
    await quick.handle(CHAT, 6, f"/pu {PLAYER} 60")
    assert chat.edits == [(CHAT, 6, WORKING)] and chat.sends == [] and chat.deletes == []
    assert "بانتظار المزود" in h.tg.last_text(OWNER)

    for order in h.g4s.orders.values():
        order["status"] = "accept"
    assert await h.svc.orders.reconcile() == 1
    assert chat.sends == [(CHAT, done_text(60, PLAYER))]
    assert "اكتمل طلبك" in h.tg.last_text(OWNER)


async def test_waiting_then_rejected_deletes_the_message(q):
    h, quick, chat = q
    h.g4s.behaviours.append("wait")
    await quick.handle(CHAT, 7, f"/pu {PLAYER} 60")
    paid = await balance(h)
    for order in h.g4s.orders.values():
        order["status"] = "reject"
    await h.svc.orders.reconcile()
    assert chat.deletes == [(CHAT, 7)] and chat.sends == []
    assert await balance(h) == Decimal("10") and paid < Decimal("10")


async def test_provider_refuses_at_once(q):
    h, quick, chat = q
    h.g4s.behaviours.append(("error", 106))
    await quick.handle(CHAT, 8, f"/pu {PLAYER} 60")
    assert chat.deletes == [(CHAT, 8)] and chat.sends == []
    assert await balance(h) == Decimal("10")
    assert "رفض" in h.tg.last_text(OWNER)


async def test_nothing_charged_when_it_cannot_start(q):
    h, quick, chat = q
    for text, why in ((f"/pu {PLAYER} 999", "ما لقيت باقة 999"),
                      (f"/pu {PLAYER}60", "الأمر غير صحيح"),
                      ("/pu", "الأمر غير صحيح")):
        chat.deletes.clear()
        await quick.handle(CHAT, 9, text)
        assert chat.deletes == [(CHAT, 9)] and chat.sends == []
        assert why in h.tg.last_text(OWNER)
    await h.svc.repo.adjust_balance(OWNER, Decimal("-10"), "owner_debit")
    await quick.handle(CHAT, 10, f"/pu {PLAYER} 60")
    assert chat.deletes[-1] == (CHAT, 10) and "رصيدك ما يكفي" in h.tg.last_text(OWNER)
    assert await h.svc.repo.orders_for_user(OWNER, limit=5) == []


async def test_other_orders_are_not_touched(q):
    h, quick, chat = q
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5398770941")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    [order] = await h.svc.repo.orders_for_user(CUSTOMER, limit=5)
    await quick.finished(order)
    assert chat.sends == [] and chat.deletes == []


def test_parse():
    assert parse(f"/pu {PLAYER} 60") == (PLAYER, 60)
    assert parse("/PU ٥١٢٣٤٥٦٧٨٩ ٦٦٠") == (PLAYER, 660)
    assert parse(f"/pu@me {PLAYER}  325 ") == (PLAYER, 325)
    for bad in ("/pu", f"/pu {PLAYER}", f"/pu {PLAYER}60", f"/pu {PLAYER} 60 x", "/pub 1 2",
                "/pu abc 60", "/pu 123 60"):
        assert parse(bad) is None


async def test_owner_account_start_never_stops_the_bot(monkeypatch):
    import dataclasses

    from bot import main, userbot

    class FakeUserBot:
        why = ""

        def __init__(self, *args):
            self.started = False

        async def start(self, make_quick, make_lookup=None):
            make_quick(FakeChat(), OWNER)
            assert make_lookup(None, FakeChat(), OWNER).owner_id == OWNER
            return FakeUserBot.why

        async def stop(self):
            pass

    monkeypatch.setattr(userbot, "UserBot", FakeUserBot)
    h = Harness()
    h.settings = dataclasses.replace(h.settings, tg_api_id=1, tg_api_hash="x", tg_user_session="s")
    await h.app.initialize()
    try:
        await main.start_userbot(h.app, h.settings)
        assert "userbot" in h.app.bot_data and "quick" in h.app.bot_data
        FakeUserBot.why = "الجلسة منتهية"
        del h.app.bot_data["userbot"]
        await main.start_userbot(h.app, h.settings)
        assert "userbot" not in h.app.bot_data
        assert "الشحن السريع (/pu) والبحث (/بحث) متوقفة: الجلسة منتهية" in h.tg.last_text(OWNER)
    finally:
        await h.app.shutdown()


async def test_a_waiting_order_is_followed_closely(q):
    """The provider finishes 9 seconds later: the chat hears within seconds,
    not at the next minute check."""
    import asyncio
    h, quick, chat = q
    h.svc.orders.FOLLOW_EVERY = 0.01
    h.svc.orders.FOLLOW_FOR = 5
    h.g4s.behaviours.append("wait")
    await quick.handle(CHAT, 11, f"/pu {PLAYER} 60")
    assert chat.sends == [] and len(h.svc.orders._following) == 1
    await asyncio.sleep(0.05)
    assert chat.sends == []  # still waiting at the provider
    for order in h.g4s.orders.values():
        order["status"] = "accept"
    for _ in range(100):
        if chat.sends:
            break
        await asyncio.sleep(0.01)
    assert chat.sends == [(CHAT, done_text(60, PLAYER))]
    assert "اكتمل طلبك" in h.tg.last_text(OWNER)
    assert await h.svc.orders.reconcile() == 0  # nothing left for the minute check
    await asyncio.sleep(0.02)
    assert not h.svc.orders._following


async def test_following_stops_and_leaves_it_to_the_minute_check(q):
    import asyncio
    h, quick, chat = q
    h.svc.orders.FOLLOW_EVERY = 0.01
    h.svc.orders.FOLLOW_FOR = 0.03
    h.svc.orders.FOLLOW_SLOW_EVERY = 0.02
    h.svc.orders.FOLLOW_SLOW_UNTIL = 0.08
    h.g4s.behaviours.append("wait")
    await quick.handle(CHAT, 12, f"/pu {PLAYER} 60")
    await asyncio.sleep(0.2)
    assert not h.svc.orders._following and chat.sends == []
    for order in h.g4s.orders.values():
        order["status"] = "accept"
    assert await h.svc.orders.reconcile() == 1
    assert chat.sends == [(CHAT, done_text(60, PLAYER))]


async def test_a_slow_provider_is_still_followed(q):
    """The provider takes minutes: after the first fast checks, it keeps checking
    every few seconds instead of waiting for the minute check."""
    import asyncio
    h, quick, chat = q
    orders = h.svc.orders
    orders.FOLLOW_EVERY, orders.FOLLOW_FOR = 0.01, 0.03
    orders.FOLLOW_SLOW_EVERY, orders.FOLLOW_SLOW_UNTIL = 0.02, 5
    h.g4s.behaviours.append("wait")
    await quick.handle(CHAT, 13, f"/pu {PLAYER} 60")
    await asyncio.sleep(0.1)  # past the fast checks, still waiting at the provider
    assert chat.sends == [] and orders._following
    for order in h.g4s.orders.values():
        order["status"] = "accept"
    for _ in range(100):
        if chat.sends:
            break
        await asyncio.sleep(0.01)
    assert chat.sends == [(CHAT, done_text(60, PLAYER))]
