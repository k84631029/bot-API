"""Banning someone before they open the bot, and owner commands by @username."""
from __future__ import annotations

import pytest

from bot.tgresolve import ResolveError, clean_username
from tests.test_bot_flow import CUSTOMER, OWNER, STRANGER, Harness, _rich_pages


@pytest.fixture
async def h():
    harness = Harness()
    await harness.app.initialize()
    yield harness
    await harness.app.shutdown()


class FakeResolver:
    def __init__(self, known: dict[str, int]):
        self.known = known
        self.asked: list[str] = []
        self.down = False

    async def resolve(self, username: str) -> int | None:
        self.asked.append(username)
        if self.down:
            raise ResolveError("ما قدرت أسأل تيليجرام الحين.")
        return self.known.get(username.lower())

    async def aclose(self) -> None:
        pass


async def test_ban_before_they_open_the_bot(h):
    await h.text(OWNER, f"/ban {STRANGER}")
    assert "مسبقاً" in h.tg.last_text(OWNER)
    assert await h.svc.repo.get_user(STRANGER) is None

    # The banned list shows them, with a button to lift it.
    await h.press(OWNER, "a:cb:0")
    sent = _rich_pages(h, OWNER)[-1]
    assert f"<td>{STRANGER}</td>" in sent["rich_message"]["html"] and "حظر مسبق" in sent["rich_message"]["html"]
    buttons = [b["callback_data"] for row in sent["reply_markup"]["inline_keyboard"] for b in row]
    assert f"a:ub:{STRANGER}" in buttons

    # They open the bot: the account starts banned, and the bot says nothing.
    await h.text(STRANGER, "/start")
    assert h.tg.sent(STRANGER) == []
    user = await h.svc.repo.get_user(STRANGER)
    assert user.banned

    # From here it is an ordinary ban.
    await h.text(OWNER, f"/unban {STRANGER}")
    assert "فك حظر" in h.tg.last_text(OWNER)
    await h.text(STRANGER, "/start")
    assert h.tg.sent(STRANGER)
    assert not await h.svc.repo.is_prebanned(STRANGER)


async def test_lift_a_ban_in_advance(h):
    await h.text(OWNER, f"/unban {STRANGER}")
    assert "مو محظور ولا دخل البوت" in h.tg.last_text(OWNER)
    await h.text(OWNER, f"/ban {STRANGER}")
    await h.text(OWNER, f"/unban {STRANGER}")
    assert "الحظر المسبق" in h.tg.last_text(OWNER)
    await h.text(STRANGER, "/start")
    assert h.tg.sent(STRANGER) and not (await h.svc.repo.get_user(STRANGER)).banned

    # From /user: a card with a button for someone who never came.
    await h.text(OWNER, "/user 444444444")
    assert "ما دخل البوت" in h.tg.last_text(OWNER)
    await h.press(OWNER, "a:ub:444444444")
    assert await h.svc.repo.is_prebanned(444444444)
    await h.press(OWNER, "a:ub:444444444")
    assert not await h.svc.repo.is_prebanned(444444444)


async def test_commands_take_a_username(h):
    await h.text(CUSTOMER, "/start")  # the harness gives everyone "u<ID>" as username
    await h.text(OWNER, f"/user @u{CUSTOMER}")
    assert f"<code>{CUSTOMER}</code>" in h.tg.last_text(OWNER)
    await h.text(OWNER, f"/credit @U{CUSTOMER} 15 هدية")
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == 15
    await h.text(OWNER, f"/ban t.me/u{CUSTOMER}")
    assert (await h.svc.repo.get_user(CUSTOMER)).banned

    # Someone who never opened the bot: no lookup set up yet.
    await h.text(OWNER, "/ban @ghost_user")
    assert "TG_API_ID" in h.tg.last_text(OWNER)
    await h.text(OWNER, "/ban @x")
    assert "يوزر مثل" in h.tg.last_text(OWNER)


async def test_username_of_someone_new_asks_telegram(h):
    resolver = FakeResolver({"ghost_user": 555555555})
    h.app.bot_data["resolver"] = resolver
    await h.text(OWNER, "/ban @ghost_user")
    assert "مسبقاً" in h.tg.last_text(OWNER) and "555555555" in h.tg.last_text(OWNER)
    assert await h.svc.repo.is_prebanned(555555555)

    await h.text(OWNER, "/ban @nobody_here")
    assert "ما فيه حساب" in h.tg.last_text(OWNER)
    resolver.down = True
    await h.text(OWNER, "/user @someone_else")
    assert "ما قدرت أسأل تيليجرام" in h.tg.last_text(OWNER)

    # Customers are found without asking Telegram.
    resolver.asked.clear()
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/user @u{CUSTOMER}")
    assert resolver.asked == []


def test_clean_username():
    for raw in ("@Ahmed_1", "ahmed_1", "https://t.me/ahmed_1", "t.me/ahmed_1/"):
        assert clean_username(raw).lower() == "ahmed_1"
    for raw in ("", "@", "@1abc", "ab", "@a b", "123456"):
        assert clean_username(raw) is None
