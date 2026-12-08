"""/بحث from the owner's own account: who is this ID or username, with the store's
side and the links that open the chat. The answer only ever goes to Saved Messages."""
from __future__ import annotations

from decimal import Decimal

import pytest

from bot.lookup import Lookup, Profile, Query, parse, render
from tests.test_bot_flow import CUSTOMER, OWNER, Harness


def test_parse():
    assert parse("/بحث 1652300694") == Query("id", "1652300694")
    assert parse("/بحث ١٦٥٢٣٠٠٦٩٤") == Query("id", "1652300694")
    assert parse("/بحث @Sbras_1") == Query("username", "Sbras_1")
    assert parse("/بحث https://t.me/Sbras_1") == Query("username", "Sbras_1")
    assert parse("/بحث t.me/Sbras_1/") == Query("username", "Sbras_1")
    assert parse("/بحث") == Query("here")
    assert parse("/بحث -1001234567890") == Query("id", "-1001234567890")
    assert parse("/بحث @a") is None and parse("/بحث كلام") is None and parse("بحث 123456") is None


def test_links_and_profile():
    p = Profile(id=5555555555, kind="user", name="Sara <Ali>", usernames=["sara", "sara_store"], bio="بيع شدات",
                seen="مؤخراً", premium=True, photo=True, dc=4, common=2, scam=True)
    text = render(Query("id", "5555555555"), p, ["عميل من 2026-11-02 10:00"])
    assert "tg://openmessage?user_id=5555555555" in text and "tg://user?id=5555555555" in text
    assert "https://t.me/sara" in text and "@sara، @sara_store" in text
    assert "Sara &lt;Ali&gt;" in text and "بيع شدات" in text and "مؤخراً" in text and "DC4" in text
    assert "⭐ بريميوم: نعم" in text and "قروبات مشتركة معك: 2" in text and "Scam" in text
    assert "عميل من 2026-11-02" in text
    channel = render(Query("username", "news"), Profile(id=-1001, kind="channel", name="أخبار", usernames=["news"],
                                                       members=1200), [])
    assert "tg://openmessage" not in channel and "الأعضاء: 1200" in channel and "https://t.me/news" in channel
    assert "في متجرك" not in channel


class FakeFinder:
    def __init__(self, result):
        self.result = result
        self.asked = []

    async def find(self, query, here=None):
        self.asked.append((query, here))
        return self.result


class FakeChat:
    def __init__(self):
        self.sent, self.edited, self.deleted = [], [], []

    async def send_html(self, chat_id, text):
        self.sent.append((chat_id, text))

    async def edit_html(self, chat_id, message_id, text):
        self.edited.append((chat_id, message_id, text))

    async def delete(self, chat_id, message_id):
        self.deleted.append((chat_id, message_id))


@pytest.fixture
async def h():
    harness = Harness()
    await harness.app.initialize()
    await harness.text(CUSTOMER, "/start")
    yield harness
    await harness.app.shutdown()


async def test_in_saved_messages_the_command_becomes_the_answer(h):
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("50"), "owner_credit")
    finder = FakeFinder(Profile(id=CUSTOMER, kind="user", name="عميل", usernames=["buyer"]))
    chat = FakeChat()
    look = Lookup(h.svc, finder, chat, OWNER)
    await look.handle(OWNER, 7, f"/بحث {CUSTOMER}")
    assert not chat.deleted and not chat.sent
    [(to, mid, text)] = chat.edited
    assert to == OWNER and mid == 7
    assert f"tg://openmessage?user_id={CUSTOMER}" in text and "الرصيد" in text and "50.00" in text
    assert "ما طلب شي للحين" in text


async def test_in_another_chat_it_is_deleted_and_answered_privately(h):
    finder = FakeFinder(Profile(id=CUSTOMER, kind="user", name="عميل"))
    chat = FakeChat()
    look = Lookup(h.svc, finder, chat, OWNER)
    here = object()
    await look.handle(CUSTOMER, 9, "/بحث", here)
    assert chat.deleted == [(CUSTOMER, 9)] and not chat.edited
    assert finder.asked == [(Query("here"), here)]
    [(to, text)] = chat.sent
    assert to == OWNER and "نتيجة البحث" in text


async def test_unknown_id_still_gives_the_store_side_and_links(h):
    chat = FakeChat()
    look = Lookup(h.svc, FakeFinder("ما أقدر أجيبه برقمه"), chat, OWNER)
    await look.handle(OWNER, 3, f"/بحث {CUSTOMER}")
    text = chat.edited[0][2]
    assert "ما أقدر أجيبه برقمه" in text and "في متجرك" in text and f"tg://user?id={CUSTOMER}" in text

    await look.handle(OWNER, 4, "/بحث كلام")
    assert "اكتب الآيدي أو المعرّف" in chat.edited[-1][2]
    await look.handle(-100123, 5, "/بحث")  # alone in a group: nobody to look up
    assert chat.deleted == [(-100123, 5)] and "اكتب الآيدي أو المعرّف" in chat.sent[-1][1]


async def test_an_unseen_customer_is_found_by_the_username_he_left(h):
    """The account never saw this ID, but the store knows his username: look him up by it."""
    user = await h.svc.repo.get_user(CUSTOMER)
    assert user.username

    class ByName:
        async def find(self, query, here=None):
            if query.kind == "id":
                return "ما أقدر أجيبه برقمه"
            return Profile(id=CUSTOMER, kind="user", name="عميل", usernames=[query.value])

    chat = FakeChat()
    await Lookup(h.svc, ByName(), chat, OWNER).handle(OWNER, 1, f"/بحث {CUSTOMER}")
    text = chat.edited[0][2]
    assert "ما أقدر" not in text and f"@{user.username}" in text and "📂 النوع: حساب" in text
