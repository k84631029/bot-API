"""End-to-end: real handlers, fake Telegram (BaseRequest) and fake game4station."""
from __future__ import annotations

import json
from decimal import Decimal
from itertools import count

import pytest
from telegram import Update
from telegram.request import BaseRequest

from bot.config import Settings
from bot.g4s import G4SClient
from bot.main import build_app
from bot.security import generate_key
from bot.store import MemoryStore
from tests.fakes import FakeG4S

OWNER = 111111111
CUSTOMER = 222222222
STRANGER = 333333333


class FakeTelegram(BaseRequest):
    def __init__(self):
        self.calls: list[tuple[str, dict]] = []
        self._ids = count(1000)
        self.photos: dict[int, bytes] = {}  # Telegram ID -> their profile photo

    async def initialize(self):
        pass

    async def shutdown(self):
        pass

    @property
    def read_timeout(self):
        return 5.0

    async def do_request(self, url, method, request_data=None, read_timeout=None,
                         write_timeout=None, connect_timeout=None, pool_timeout=None):
        name = url.rsplit("/", 1)[-1]
        params = request_data.parameters if request_data else {}
        if "/file/" in url:  # a file's bytes (photos/p<ID>.jpg)
            return 200, self.photos.get(int(name.split(".")[0][1:]), b"")
        self.calls.append((name, params))
        if name == "getUserProfilePhotos":
            uid = int(params.get("user_id"))
            data = self.photos.get(uid)
            sizes = [{"file_id": f"p{uid}", "file_unique_id": f"u{uid}-{len(data or b'')}", "width": 160, "height": 160},
                     {"file_id": f"p{uid}", "file_unique_id": f"U{uid}", "width": 640, "height": 640}]
            result = {"total_count": 1, "photos": [sizes]} if data else {"total_count": 0, "photos": []}
        elif name == "getFile":
            result = {"file_id": params.get("file_id"), "file_unique_id": "x",
                      "file_path": f"photos/{params.get('file_id')}.jpg"}
        elif name == "getMe":
            result = {"id": 999, "is_bot": True, "first_name": "Bot", "username": "test_bot"}
        elif name in {"sendMessage", "editMessageText", "editMessageReplyMarkup"}:
            result = {"message_id": next(self._ids), "date": 0, "text": params.get("text", ""),
                      "chat": {"id": params.get("chat_id", 0), "type": "private"}}
        elif name == "sendPhoto":
            result = {"message_id": next(self._ids), "date": 0, "caption": params.get("caption", ""),
                      "chat": {"id": params.get("chat_id", 0), "type": "private"},
                      "photo": [{"file_id": "proof-1", "file_unique_id": "q", "width": 90, "height": 160}]}
        else:
            result = True
        return 200, json.dumps({"ok": True, "result": result}).encode()

    def sent(self, chat_id=None):
        return [p for n, p in self.calls
                if n in {"sendMessage", "editMessageText"}
                and (chat_id is None or p.get("chat_id") == chat_id)]

    def last_text(self, chat_id):
        return self.sent(chat_id)[-1]["text"]

    def last_buttons(self, chat_id):
        for p in reversed(self.sent(chat_id)):
            markup = p.get("reply_markup")
            if markup and "inline_keyboard" in markup:
                return [b for row in markup["inline_keyboard"] for b in row]
        return []

    def alerts(self):
        return [p for n, p in self.calls if n == "answerCallbackQuery" and p.get("show_alert")]


class Harness:
    def __init__(self):
        self.tg = FakeTelegram()
        self.g4s = FakeG4S()
        self.store = MemoryStore()
        self.settings = Settings(
            bot_token="123:TEST", g4s_api_token="test-token", owner_ids=frozenset({OWNER}),
            encryption_keys=f"v1:{generate_key()}", hmac_key=generate_key(),
            support_contact="@support")
        self.app = build_app(self.settings, store=self.store,
                             api=G4SClient("test-token", transport=self.g4s.transport()),
                             request=self.tg)
        self._uid = count(1)

    @property
    def svc(self):
        return self.app.bot_data["svc"]

    def _user(self, uid):
        return {"id": uid, "is_bot": False, "first_name": f"U{uid}", "username": f"u{uid}"}

    async def text(self, uid, text):
        msg = {"message_id": next(self._uid), "date": 0, "text": text,
               "chat": {"id": uid, "type": "private"}, "from": self._user(uid)}
        if text.startswith("/"):
            msg["entities"] = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
        await self.app.process_update(Update.de_json(
            {"update_id": next(self._uid), "message": msg}, self.app.bot))

    async def press(self, uid, data):
        cq = {"id": str(next(self._uid)), "from": self._user(uid), "chat_instance": "c", "data": data,
              "message": {"message_id": 1, "date": 0, "text": "x",
                          "chat": {"id": uid, "type": "private"},
                          "from": {"id": 999, "is_bot": True, "first_name": "Bot"}}}
        await self.app.process_update(Update.de_json(
            {"update_id": next(self._uid), "callback_query": cq}, self.app.bot))


@pytest.fixture
async def h():
    harness = Harness()
    await harness.app.initialize()
    await harness.svc.repo.set_products_visible([18, 365], True)
    yield harness
    await harness.app.shutdown()


async def test_full_purchase_flow(h):
    await h.text(CUSTOMER, "/start")
    helper, menu = h.tg.sent(CUSTOMER)[-2:]
    assert helper["reply_markup"] == {"remove_keyboard": True}  # old keyboard gone
    assert ("deleteMessage", CUSTOMER) in [(n, p.get("chat_id")) for n, p in h.tg.calls]
    assert menu["text"] == (f"أهلاً U{CUSTOMER} 👋\n🆔: <code>{CUSTOMER}</code>\n\n"
                            "اختر من القائمة:")
    assert menu["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "m:shop"

    await h.text(OWNER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10 تحويل بنكي")
    assert "10.00" in h.tg.last_text(OWNER)
    assert "10.00" in h.tg.last_text(CUSTOMER)  # customer notified

    await h.text(CUSTOMER, "🛒 المنتجات")
    cats = h.tg.last_buttons(CUSTOMER)
    pubg = next(b for b in cats if b["text"] == "PUBG Global ID UC")
    await h.press(CUSTOMER, pubg["callback_data"])
    product_btn = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"] == "p:18")
    assert "1.21" in product_btn["text"]

    await h.press(CUSTOMER, "p:18")
    assert "✍️ ايدي الشحن:" in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, "5123456789")
    assert "تأكيد الطلب" in h.tg.last_text(CUSTOMER)
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))

    await h.press(CUSTOMER, confirm["callback_data"])
    assert "تم تنفيذ طلبك بنجاح" in h.tg.last_text(CUSTOMER)
    assert "CODE-123" in h.tg.last_text(CUSTOMER)
    newest = h.g4s.requests[-1]
    assert newest.url.params["playerId"] == "5123456789"

    # Double tap on the same confirm button: no second charge.
    await h.press(CUSTOMER, confirm["callback_data"])
    assert len(h.g4s.orders) == 1
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("8.79")

    await h.text(CUSTOMER, "💰 رصيدي")
    assert "8.79" in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, "🧾 سجل المحفظة")
    assert "طلب" in h.tg.last_text(CUSTOMER) and "شحن" in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, "📦 طلباتي")
    assert h.tg.last_buttons(CUSTOMER)[0]["callback_data"].startswith("od:")


async def test_range_quantity_flow(h):
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 200")
    await h.press(CUSTOMER, "p:365")
    await h.text(CUSTOMER, "PLAYER1")
    assert "اكتب الكمية" in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, "999999")
    assert "أعلى كمية" in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, "١٠٠٠")  # Arabic digits
    assert "114.40" in h.tg.last_text(CUSTOMER)


async def test_owner_commands_are_ignored_for_customers(h):
    await h.text(CUSTOMER, "/start")
    before = len(h.tg.sent(CUSTOMER))
    await h.text(CUSTOMER, f"/credit {CUSTOMER} 1000")
    await h.text(CUSTOMER, "🛠 لوحة المالك")  # typing the hidden button text
    await h.press(CUSTOMER, "a:mt")
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("0")
    assert not await h.svc.runtime.maintenance()
    # the typed button falls through to the generic menu reply only
    assert all("لوحة المالك" not in p["text"] for p in h.tg.sent(CUSTOMER)[before:])


async def test_maintenance_blocks_customers_not_owner(h):
    await h.text(OWNER, "/maintenance on")
    await h.text(CUSTOMER, "🛒 المنتجات")
    assert "الصيانة" in h.tg.last_text(CUSTOMER)
    await h.text(OWNER, "/maintenance off")
    await h.text(CUSTOMER, "🛒 المنتجات")
    assert "اختر القسم" in h.tg.last_text(CUSTOMER)
    logs = await h.svc.repo.owner_logs()
    assert [a for _, _, a, _ in logs] == ["maintenance", "maintenance"]


async def test_ban_and_rate_limit(h):
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/ban {CUSTOMER}")
    before = len(h.tg.sent(CUSTOMER))
    await h.text(CUSTOMER, "💰 رصيدي")
    assert len(h.tg.sent(CUSTOMER)) == before  # banned users get no reply
    await h.text(OWNER, f"/unban {CUSTOMER}")

    for _ in range(h.settings.actions_per_minute + 5):
        await h.text(STRANGER, "💰 رصيدي")
    assert len(h.tg.sent(STRANGER)) == h.settings.actions_per_minute


async def test_insufficient_balance_message(h):
    # Balance drops after the order was started: the confirm step still refuses.
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "PLAYER1")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.text(OWNER, f"/debit {CUSTOMER} 10")
    await h.press(CUSTOMER, confirm["callback_data"])
    assert "رصيدك ما يكفي" in h.tg.last_text(CUSTOMER)
    assert h.g4s.orders == {}


async def test_customers_see_only_visible_products(h):
    await h.svc.repo.set_products_visible([365], False)
    h.svc.runtime.invalidate()
    await h.text(CUSTOMER, "🛒 المنتجات")
    names = [b["text"] for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("k:")]
    assert names == ["PUBG Global ID UC"]  # category "UC 60" (only product 365) is gone

    await h.press(CUSTOMER, "p:365")  # old or crafted button
    assert "غير متوفر" in h.tg.last_text(CUSTOMER)

    await h.svc.repo.set_products_visible([18], False)
    h.svc.runtime.invalidate()
    await h.text(CUSTOMER, "🛒 المنتجات")
    assert "ما فيه منتجات" in h.tg.last_text(CUSTOMER)


async def test_owner_toggles_product_visibility(h):
    await h.svc.repo.set_products_visible([18, 365], False)
    h.svc.runtime.invalidate()
    await h.text(OWNER, "/products")
    cats = h.tg.last_buttons(OWNER)
    pubg = next(b for b in cats if "PUBG Global ID UC" in b["text"])
    assert pubg["text"].startswith("⬜")

    await h.press(OWNER, pubg["callback_data"])
    toggle = next(b for b in h.tg.last_buttons(OWNER) if b["callback_data"].endswith(":18"))
    assert toggle["text"].startswith("⬜")
    await h.press(OWNER, toggle["callback_data"])
    assert await h.svc.runtime.visible_products() == frozenset({18})
    toggle = next(b for b in h.tg.last_buttons(OWNER) if b["callback_data"].endswith(":18"))
    assert toggle["text"].startswith("✅")

    await h.text(CUSTOMER, "🛒 المنتجات")
    assert [b["text"] for b in h.tg.last_buttons(CUSTOMER)
            if b["callback_data"].startswith("k:")] == ["PUBG Global ID UC"]

    hide_all = next(b for b in h.tg.last_buttons(OWNER) if b["callback_data"].endswith(":0")
                    and b["callback_data"].startswith("a:pa:"))
    await h.press(OWNER, hide_all["callback_data"])
    assert await h.svc.runtime.visible_products() == frozenset()
    logs = [a for _, _, a, _ in await h.svc.repo.owner_logs()]
    assert "product_show" in logs and "category_hide" in logs


async def test_customer_cannot_toggle_visibility(h):
    await h.text(CUSTOMER, "/start")
    key = next(iter(await h.svc.catalog.categories())).key
    await h.press(CUSTOMER, f"a:pa:{key}:0:0")
    await h.press(CUSTOMER, f"a:pt:{key}:0:365")
    h.svc.runtime.invalidate()
    assert await h.svc.runtime.visible_products() == frozenset({18, 365})  # unchanged


async def test_strangers_cant_see_a_customer_with_user(h):
    """/user shows a customer's card (name, balance, orders): the owner's only. Before,
    anyone who sent /user with an ID or a @username got it."""
    await h.text(CUSTOMER, "/start")
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("140.10"), "owner_credit")
    await h.text(STRANGER, "/start")
    before = len(h.tg.sent(STRANGER))
    await h.text(STRANGER, f"/user {CUSTOMER}")
    await h.text(STRANGER, "/user @u222222222")
    assert h.tg.sent(STRANGER)[before:] == []  # not a word back
    await h.text(OWNER, f"/user {CUSTOMER}")
    assert "140.10" in h.tg.last_text(OWNER)  # the owner still has it


async def test_owner_credit_with_buttons(h):
    await h.text(CUSTOMER, "/start")
    await h.press(OWNER, "a:cr")
    assert "آيدي العميل" in h.tg.last_text(OWNER)
    await h.text(OWNER, "abc")
    assert "أرقام" in h.tg.last_text(OWNER)
    await h.text(OWNER, str(STRANGER))  # never pressed /start
    assert "غير مسجّل" in h.tg.last_text(OWNER)
    await h.text(OWNER, str(CUSTOMER))
    assert "أرسل المبلغ" in h.tg.last_text(OWNER)
    await h.text(OWNER, "-5")
    assert "مبلغ غير صالح" in h.tg.last_text(OWNER)
    await h.text(OWNER, "٢٥ تحويل بنكي")  # Arabic digits + note
    assert "تأكيد الشحن" in h.tg.last_text(OWNER)
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("0")  # not before confirm

    confirm = next(b for b in h.tg.last_buttons(OWNER) if b["callback_data"].startswith("a:cf:"))
    await h.press(OWNER, confirm["callback_data"])
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("25")
    assert "25.00" in h.tg.last_text(CUSTOMER)  # customer notified

    await h.press(OWNER, confirm["callback_data"])  # double tap
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("25")
    assert "انتهت صلاحية" in h.tg.last_text(OWNER)
    ledger = await h.svc.repo.ledger_for_user(CUSTOMER)
    assert [(e.type, e.note) for e in ledger] == [("owner_credit", "تحويل بنكي")]


async def test_owner_debit_cancel_and_insufficient(h):
    await h.text(CUSTOMER, "/start")
    await h.press(OWNER, "a:db")
    await h.text(OWNER, str(CUSTOMER))
    await h.press(OWNER, "a:cx")
    assert "تم الإلغاء" in h.tg.last_text(OWNER)
    await h.text(OWNER, "5")  # prompt is gone: plain text no longer means an amount
    assert "اختر من القائمة" in h.tg.last_text(OWNER)

    await h.press(OWNER, "a:db")
    await h.text(OWNER, str(CUSTOMER))
    await h.text(OWNER, "5")
    assert "ما يكفي" in h.tg.last_text(OWNER)  # no confirm button offered
    assert not any(b["callback_data"].startswith("a:cf:") for b in h.tg.last_buttons(OWNER))
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("0")


async def test_owner_manage_user_card(h):
    await h.text(CUSTOMER, "/start")
    await h.press(OWNER, "a:us")
    await h.text(OWNER, str(CUSTOMER))
    assert str(CUSTOMER) in h.tg.last_text(OWNER)
    data = [b["callback_data"] for b in h.tg.last_buttons(OWNER)]
    assert f"a:ub:{CUSTOMER}" in data and f"a:uc:{CUSTOMER}" in data

    await h.press(OWNER, f"a:ub:{CUSTOMER}")
    assert (await h.svc.repo.get_user(CUSTOMER)).banned
    assert any(b["text"] == "✅ فك الحظر" for b in h.tg.last_buttons(OWNER))
    await h.press(OWNER, f"a:ub:{CUSTOMER}")
    assert not (await h.svc.repo.get_user(CUSTOMER)).banned

    await h.press(OWNER, f"a:uc:{CUSTOMER}")  # credit straight from the card
    await h.text(OWNER, "3")
    confirm = next(b for b in h.tg.last_buttons(OWNER) if b["callback_data"].startswith("a:cf:"))
    await h.press(OWNER, confirm["callback_data"])
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("3")


async def test_owner_margin_buttons(h):
    await h.press(OWNER, "a:mg")
    assert "نسبة الربح الحالية: 10%" in h.tg.last_text(OWNER)
    await h.press(OWNER, "a:ms:15")
    assert await h.svc.runtime.margin() == Decimal("15")
    await h.press(OWNER, "a:ms:999")  # not a preset: ignored
    assert await h.svc.runtime.margin() == Decimal("15")
    await h.press(OWNER, "a:mx")
    await h.text(OWNER, "١٢٫٥")
    assert await h.svc.runtime.margin() == Decimal("12.5")


async def test_owner_order_search_and_pending_buttons(h):
    await h.press(OWNER, "a:od")
    await h.text(OWNER, "not-a-uuid")
    assert "غير صالح" in h.tg.last_text(OWNER)
    await h.text(OWNER, "11111111-1111-4111-8111-111111111111")
    assert "غير موجود" in h.tg.last_text(OWNER)
    await h.press(OWNER, "a:open")
    assert "ما فيه طلبات معلّقة" in h.tg.last_text(OWNER)


async def test_customer_cannot_use_owner_buttons(h):
    await h.text(CUSTOMER, "/start")
    before = len(h.tg.sent(CUSTOMER))
    for data in ("a:cr", "a:us", "a:mg", "a:ms:50", f"a:ub:{CUSTOMER}", "a:cf:deadbeef"):
        await h.press(CUSTOMER, data)
    await h.text(CUSTOMER, str(CUSTOMER))  # would be an ID answer for an owner prompt
    sent = [p["text"] for p in h.tg.sent(CUSTOMER)[before:]]
    assert all("آيدي العميل" not in t and "تأكيد" not in t for t in sent)
    assert await h.svc.runtime.margin() == Decimal("10")
    assert not (await h.svc.repo.get_user(CUSTOMER)).banned


async def test_owner_blocks_player_and_customer_is_refused(h):
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(OWNER, "a:bl")
    assert "ما فيه آيديات محظورة" in h.tg.last_text(OWNER)
    await h.press(OWNER, "a:ba")
    await h.text(OWNER, "5123456789")
    assert any("تم حظر الآيدي" in p["text"] for p in h.tg.sent(OWNER)[-2:])
    assert "5123456789" in h.tg.last_text(OWNER)  # shown in the list

    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    assert h.tg.last_text(CUSTOMER) == "🚫 هذا الآيدي محظور أو نصاب، وتم إلغاء طلبك."
    assert "آيدي محظور" in h.tg.last_text(OWNER)  # owner alerted
    await h.text(CUSTOMER, "1")  # draft is gone: nothing continues
    assert "اختر من القائمة" in h.tg.last_text(CUSTOMER)
    assert h.g4s.orders == {}
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("10.00")

    await h.press(OWNER, "a:bl")
    unblock = next(b for b in h.tg.last_buttons(OWNER) if b["callback_data"].startswith("a:bu:"))
    await h.press(OWNER, unblock["callback_data"])
    assert not await h.svc.repo.is_player_blocked("5123456789")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    assert "تأكيد الطلب" in h.tg.last_text(CUSTOMER)
    logs = [a for _, _, a, _ in await h.svc.repo.owner_logs()]
    assert "player_block" in logs and "player_unblock" in logs


async def test_block_between_entering_id_and_confirming(h):
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "777")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.svc.repo.block_player("777", OWNER)
    await h.press(CUSTOMER, confirm["callback_data"])
    assert h.tg.last_text(CUSTOMER) == "🚫 هذا الآيدي محظور أو نصاب، وتم إلغاء طلبك."
    assert h.g4s.orders == {}
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("10.00")


async def test_block_player_from_order_card(h):
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "999888")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    order_uuid = next(iter(h.g4s.orders))

    await h.press(OWNER, f"a:oi:{order_uuid}")
    assert any(b["callback_data"] == f"a:bo:{order_uuid}" for b in h.tg.last_buttons(OWNER))
    await h.press(OWNER, f"a:bo:{order_uuid}")
    assert "تم حظر الآيدي" in h.tg.last_text(OWNER)
    assert await h.svc.repo.is_player_blocked("999888")


async def test_customer_cannot_manage_blocklist(h):
    await h.svc.repo.block_player("555", OWNER)
    [(tag, _, _)] = await h.svc.repo.blocked_players()
    await h.text(CUSTOMER, "/start")
    await h.press(CUSTOMER, "a:ba")
    await h.text(CUSTOMER, "123")
    await h.press(CUSTOMER, f"a:bu:{tag}")
    assert await h.svc.repo.is_player_blocked("555")
    assert not await h.svc.repo.is_player_blocked("123")



async def test_order_messages_show_the_label_the_customer_saw(h):
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    text = h.tg.last_text(CUSTOMER)
    assert "تم تنفيذ طلبك بنجاح" in text
    assert "ايدي الشحن: <code>5123456789</code>" in text
    assert "ادخل الايدي الاعب" not in text
    assert "playerId" not in text


async def test_topup_and_confirm_texts(h):
    await h.text(CUSTOMER, "➕ شحن الرصيد")
    text = h.tg.last_text(CUSTOMER)
    assert "طرق الدفع" in text and "USDT" in text
    assert f"ايديك تيليجرام: <code>{CUSTOMER}</code>" in text
    assert "طلب شحن محفظة: @support" in text

    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    confirm = h.tg.last_text(CUSTOMER)
    assert "تأكيد الطلب" in confirm and "ايدي الشحن: <code>5123456789</code>" in confirm


async def _pubg_key(h):
    return next(c.key for c in await h.svc.catalog.categories() if c.name == "PUBG Global ID UC")


async def test_owner_renames_category_and_product(h):
    key = await _pubg_key(h)
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")

    await h.press(OWNER, f"a:cn:{key}:0")
    assert "تغيير اسم القسم" in h.tg.last_text(OWNER)
    await h.text(OWNER, "شدات ببجي فوري ID")
    assert "(اسمه عند المزود: PUBG Global ID UC)" in h.tg.last_text(OWNER)

    await h.press(OWNER, f"a:pn:{key}:0:18")
    await h.text(OWNER, "60 شده")
    assert any(b["text"].startswith("✅ 60 شده") for b in h.tg.last_buttons(OWNER))

    await h.text(CUSTOMER, "🛒 المنتجات")
    names = [b["text"] for b in h.tg.last_buttons(CUSTOMER)]
    assert "شدات ببجي فوري ID" in names and "PUBG Global ID UC" not in names
    await h.press(CUSTOMER, f"k:{key}:0")
    assert "<b>شدات ببجي فوري ID</b>" in h.tg.last_text(CUSTOMER)
    assert any(b["text"].startswith("60 شده — ") for b in h.tg.last_buttons(CUSTOMER))

    await h.press(CUSTOMER, "p:18")
    assert "<b>60 شده</b>" in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, "5123456789")
    assert "المنتج: 60 شده" in h.tg.last_text(CUSTOMER)
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    assert "<b>60 شده</b> × 1" in h.tg.last_text(CUSTOMER)
    [order] = await h.svc.repo.orders_for_user(CUSTOMER)
    assert order.product_name == "60 شده"

    # "-" goes back to the provider's names
    await h.press(OWNER, f"a:cn:{key}:0")
    await h.text(OWNER, "-")
    await h.press(OWNER, f"a:pn:{key}:0:18")
    await h.text(OWNER, "-")
    await h.text(CUSTOMER, "🛒 المنتجات")
    assert "PUBG Global ID UC" in [b["text"] for b in h.tg.last_buttons(CUSTOMER)]
    assert await h.svc.repo.get_settings() and \
        (await h.svc.repo.get_settings()).get("category_names") == {}
    logs = [a for _, _, a, _ in await h.svc.repo.owner_logs()]
    assert "rename_category" in logs and "rename_product" in logs


async def test_rename_rejects_bad_names_and_customers(h):
    key = await _pubg_key(h)
    await h.press(OWNER, f"a:cn:{key}:0")
    await h.text(OWNER, "x" * 61)
    assert "اسم غير صالح" in h.tg.last_text(OWNER)
    await h.press(OWNER, "a:cx")

    await h.text(CUSTOMER, "/start")
    await h.press(CUSTOMER, f"a:cn:{key}:0")
    await h.text(CUSTOMER, "hacked")
    await h.press(CUSTOMER, f"a:pn:{key}:0:18")
    await h.text(CUSTOMER, "hacked")
    settings = await h.svc.repo.get_settings()
    assert not settings.get("category_names") and not settings.get("product_names")



async def test_products_locked_when_balance_is_too_low(h):
    key = await _pubg_key(h)
    await h.text(CUSTOMER, "/start")  # balance 0
    await h.press(CUSTOMER, f"k:{key}:0")
    assert "رصيدك ما يكفي" in h.tg.last_text(CUSTOMER)
    [locked] = [b for b in h.tg.last_buttons(CUSTOMER) if b["text"].startswith("🔒")]
    assert locked["disabled"] == {} and "callback_data" not in locked

    # An old app (or a crafted tap) still can't start the order.
    await h.press(CUSTOMER, "p:18")
    assert "رصيدك ما يكفي" in h.tg.alerts()[-1]["text"]
    await h.text(CUSTOMER, "5123456789")
    assert "اختر من القائمة" in h.tg.last_text(CUSTOMER)

    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, f"k:{key}:0")
    buttons = h.tg.last_buttons(CUSTOMER)
    assert not any(b["text"].startswith("🔒") or "disabled" in b for b in buttons)
    assert any(b.get("callback_data") == "p:18" for b in buttons)
    assert "رصيدك: 10.00" in h.tg.last_text(CUSTOMER)


async def test_disabled_buttons_fall_back_if_telegram_refuses(h, monkeypatch):
    from telegram.error import BadRequest
    key = await _pubg_key(h)
    await h.text(CUSTOMER, "/start")
    real = h.tg.do_request

    async def picky(url, method, request_data=None, **kw):
        markup = (request_data.parameters if request_data else {}).get("reply_markup") or {}
        if any("disabled" in b for row in markup.get("inline_keyboard", []) for b in row):
            raise BadRequest("Bad Request: unsupported button")
        return await real(url, method, request_data, **kw)

    monkeypatch.setattr(h.tg, "do_request", picky)
    await h.press(CUSTOMER, f"k:{key}:0")
    [locked] = [b for b in h.tg.last_buttons(CUSTOMER) if b["text"].startswith("🔒")]
    assert locked["callback_data"] == "p:18" and "disabled" not in locked



async def test_inline_main_menu(h):
    await h.text(CUSTOMER, "/start")
    menu = [b.get("callback_data") or b.get("url") for b in h.tg.last_buttons(CUSTOMER)]
    assert menu == ["m:shop", "m:bal", "m:top", "m:acc", "https://t.me/support"]

    def home_in_last():
        return any(b["callback_data"] == "m:home" for b in h.tg.last_buttons(CUSTOMER))

    await h.press(CUSTOMER, "m:bal")
    assert "رصيدك" in h.tg.last_text(CUSTOMER) and home_in_last()
    assert any(b["callback_data"] == "m:top" for b in h.tg.last_buttons(CUSTOMER))
    await h.press(CUSTOMER, "m:top")
    assert "طرق الدفع" in h.tg.last_text(CUSTOMER) and home_in_last()
    await h.press(CUSTOMER, "m:ord")
    assert "ما عندك طلبات" in h.tg.last_text(CUSTOMER) and home_in_last()
    await h.press(CUSTOMER, "m:led")
    assert "ما فيه عمليات" in h.tg.last_text(CUSTOMER) and home_in_last()
    await h.press(CUSTOMER, "m:shop")
    assert "اختر القسم" in h.tg.last_text(CUSTOMER) and home_in_last()
    await h.press(CUSTOMER, "m:home")
    assert h.tg.last_text(CUSTOMER).startswith(f"أهلاً بعودتك U{CUSTOMER} 👋\n🆔: <code>{CUSTOMER}</code>")
    assert [b.get("callback_data") for b in h.tg.last_buttons(CUSTOMER)][0] == "m:shop"

    # Menu taps edit the same message instead of sending new ones.
    names = [n for n, p in h.tg.calls if p.get("chat_id") == CUSTOMER]
    assert names.count("editMessageText") >= 6


async def test_owner_keeps_only_the_panel_button_below(h):
    await h.text(OWNER, "/start")
    helper = h.tg.sent(OWNER)[-2]
    assert helper["reply_markup"]["keyboard"] == [[{"text": "🛠 لوحة المالك"}]]
    assert h.tg.last_text(OWNER).startswith("أهلاً U")
    await h.text(OWNER, "🛠 لوحة المالك")
    assert "لوحة المالك" in h.tg.last_text(OWNER)


async def test_locked_products_offer_topup_and_order_screens_go_home(h):
    key = await _pubg_key(h)
    await h.text(CUSTOMER, "/start")
    await h.press(CUSTOMER, f"k:{key}:0")
    data = [b.get("callback_data") for b in h.tg.last_buttons(CUSTOMER)]
    assert "m:top" in data and "m:home" in data and "c:0" in data

    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    assert "تم تنفيذ طلبك بنجاح" in h.tg.last_text(CUSTOMER)
    order_uuid = next(iter(h.g4s.orders))
    stars = [f"rt:{order_uuid}:{n}" for n in range(1, 6)]  # rate it (handlers/rate.py), then home
    assert [b["callback_data"] for b in h.tg.last_buttons(CUSTOMER)] == [*stars, "m:home"]

    await h.press(CUSTOMER, f"od:{order_uuid}")
    data = [b["callback_data"] for b in h.tg.last_buttons(CUSTOMER)]
    assert data == [*stars, "m:ord", "m:home"]



async def test_account_screen(h):
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 5")
    await h.press(CUSTOMER, "m:acc")
    text = h.tg.last_text(CUSTOMER)
    assert "حسابي" in text and f"🆔: <code>{CUSTOMER}</code>" in text and "5.00" in text
    data = [b["callback_data"] for b in h.tg.last_buttons(CUSTOMER)]
    assert data == ["m:ord", "m:led", "m:xfer", "m:home"]

    await h.press(CUSTOMER, "m:xfer")
    assert "متوقف" in h.tg.alerts()[-1]["text"]  # transfers start switched off

    await h.press(CUSTOMER, "m:led")
    assert "آخر العمليات" in h.tg.last_text(CUSTOMER)
    assert [b["callback_data"] for b in h.tg.last_buttons(CUSTOMER)] == ["m:acc", "m:home"]
    await h.press(CUSTOMER, "m:ord")
    assert [b["callback_data"] for b in h.tg.last_buttons(CUSTOMER)][-2:] == ["m:acc", "m:home"]



async def _enable_transfers(h):
    await h.press(OWNER, "a:tf")
    assert "🔴 متوقف" in h.tg.last_text(OWNER)
    await h.press(OWNER, "a:tt")
    assert "🟢 شغّال" in h.tg.last_text(OWNER)
    assert await h.svc.runtime.transfers_enabled()


async def _start_transfer(h, amount: str):
    await h.press(CUSTOMER, "m:xfer")
    await h.text(CUSTOMER, str(STRANGER))
    await h.text(CUSTOMER, amount)
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("t:ok:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    return confirm["callback_data"]


async def _balance_of(h, uid):
    return (await h.svc.repo.get_user(uid)).balance


async def test_transfer_approved_by_owner(h):
    await _enable_transfers(h)
    await h.text(STRANGER, "/start")
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 50")

    await h.press(CUSTOMER, "m:xfer")
    assert "أرسل آيدي صديقك" in h.tg.last_text(CUSTOMER)
    for typed, expected in (("abc", "أرقام"), (str(CUSTOMER), "لنفسك"), ("999", "غير مسجّل")):
        await h.text(CUSTOMER, typed)
        assert expected in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, str(STRANGER))
    assert f"U{STRANGER}" in h.tg.last_text(CUSTOMER) and "أرسل المبلغ" in h.tg.last_text(CUSTOMER)
    for typed, expected in (("3", "أقل مبلغ"), ("201", "أعلى مبلغ"), ("60", "رصيدك ما يكفي")):
        await h.text(CUSTOMER, typed)
        assert expected in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, "20")
    assert "تأكيد التحويل" in h.tg.last_text(CUSTOMER) and "30.00" in h.tg.last_text(CUSTOMER)
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("t:ok:"))
    await h.press(CUSTOMER, confirm["callback_data"])

    assert h.tg.last_text(CUSTOMER).startswith("⏳ تم خصم المبلغ وهو محجوز لدى البوت\n"
                                                "بانتظار موافقة المالك")
    assert "رصيدك الحالي: 30.00" in h.tg.last_text(CUSTOMER)
    assert "وصلك تحويل" in h.tg.last_text(STRANGER)
    assert "المبلغ محجوز لدى البوت" in h.tg.last_text(STRANGER)
    assert await _balance_of(h, CUSTOMER) == Decimal("30.00")
    assert await _balance_of(h, STRANGER) == Decimal("0")

    await h.press(CUSTOMER, confirm["callback_data"])  # double tap
    assert len(await h.svc.repo.pending_transfers()) == 1

    assert "طلب تحويل جديد" in h.tg.last_text(OWNER)
    approve = next(b for b in h.tg.last_buttons(OWNER) if b["callback_data"].startswith("a:ta:"))
    await h.press(OWNER, approve["callback_data"])
    assert await _balance_of(h, STRANGER) == Decimal("20.00")
    assert "تمت الموافقة" in h.tg.last_text(STRANGER)
    assert f"🆔: <code>{CUSTOMER}</code>" in h.tg.last_text(STRANGER)
    assert "وصل تحويلك" in h.tg.last_text(CUSTOMER)
    assert "شكراً لاستخدامك خدمة التحويل" in h.tg.last_text(CUSTOMER)
    assert "وافقت على تحويل" in h.tg.last_text(OWNER)

    await h.press(OWNER, approve["callback_data"])  # second tap: nothing more
    assert "تقرر مسبقاً" in h.tg.last_text(OWNER)
    assert await _balance_of(h, STRANGER) == Decimal("20.00")

    await h.press(OWNER, "a:tl:a")
    assert "20.00" in h.tg.last_text(OWNER)
    await h.text(CUSTOMER, "🧾 سجل المحفظة")
    assert f"🔄 تحويل لـ U{STRANGER}" in h.tg.last_text(CUSTOMER)
    await h.text(STRANGER, "🧾 سجل المحفظة")
    assert f"🔄 تحويل من U{CUSTOMER}" in h.tg.last_text(STRANGER)
    logs = [a for _, _, a, _ in await h.svc.repo.owner_logs()]
    assert "transfers" in logs and "transfer_approve" in logs


async def test_transfer_rejected_from_list_refunds(h):
    await _enable_transfers(h)
    await h.text(STRANGER, "/start")
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 50")
    await _start_transfer(h, "15")
    assert await _balance_of(h, CUSTOMER) == Decimal("35.00")

    await h.press(OWNER, "a:tf")
    assert "معلّقة تنتظر قرارك: 1" in h.tg.last_text(OWNER)
    await h.press(OWNER, "a:tl:p")
    assert "15.00" in h.tg.last_text(OWNER)
    reject = next(b for b in h.tg.last_buttons(OWNER) if b["callback_data"].startswith("a:lr:"))
    await h.press(OWNER, reject["callback_data"])

    assert await _balance_of(h, CUSTOMER) == Decimal("50.00")
    assert await _balance_of(h, STRANGER) == Decimal("0")
    assert "رفض التحويل" in h.tg.last_text(CUSTOMER)
    assert "إلغاء التحويل" in h.tg.last_text(STRANGER)
    assert "ما فيه تحويلات" in h.tg.last_text(OWNER)
    await h.press(OWNER, "a:tl:r")
    assert "15.00" in h.tg.last_text(OWNER)


async def test_transfer_daily_limit_and_cancel(h):
    import dataclasses
    h.svc.settings = dataclasses.replace(h.svc.settings, transfers_per_day=1)
    await _enable_transfers(h)
    await h.text(STRANGER, "/start")
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 50")

    await h.press(CUSTOMER, "m:xfer")
    await h.press(CUSTOMER, "t:x")
    assert "تم إلغاء التحويل" in h.tg.last_text(CUSTOMER)
    await h.text(CUSTOMER, str(STRANGER))  # the prompt is gone
    assert "اختر من القائمة" in h.tg.last_text(CUSTOMER)

    await _start_transfer(h, "5")
    await h.press(CUSTOMER, "m:xfer")
    assert "وصلت حد التحويلات اليومي (1)" in h.tg.last_text(CUSTOMER)


async def test_transfer_needs_minimum_balance(h):
    await _enable_transfers(h)
    await h.text(CUSTOMER, "/start")
    await h.press(CUSTOMER, "m:xfer")
    assert "ورصيدك ما يكفي" in h.tg.last_text(CUSTOMER)
    assert any(b["callback_data"] == "m:top" for b in h.tg.last_buttons(CUSTOMER))


async def test_customer_cannot_decide_or_toggle_transfers(h):
    await h.text(CUSTOMER, "/start")
    await h.text(STRANGER, "/start")
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("10"), "owner_credit")
    tid = "e" * 32
    await h.svc.repo.create_transfer(tid, CUSTOMER, STRANGER, Decimal("5"), "2026-11-28", 10)
    for data in (f"a:ta:{tid}", f"a:la:{tid}", f"a:tr:{tid}", "a:tt", "a:tl:p"):
        await h.press(CUSTOMER, data)
        await h.press(STRANGER, data)
    assert [t.id for t in await h.svc.repo.pending_transfers()] == [tid]
    assert not await h.svc.runtime.transfers_enabled()
    assert await _balance_of(h, STRANGER) == Decimal("0")


def _name_checks(h):
    return [r for r in h.g4s.requests if r.url.path == "/client/api/checkName"]


async def test_player_name_shown_once_and_kept_on_the_order(h):
    await h.text(CUSTOMER, "/start")  # registered before the owner can credit them
    await h.text(OWNER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")

    # Off by default: no lookup at all.
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5398770941")
    assert "اسم اللاعب" not in h.tg.last_text(CUSTOMER) and not _name_checks(h)
    assert "الطلب ما يتلغى بعد التأكيد" in h.tg.last_text(CUSTOMER)

    key = await _pubg_key(h)
    await h.press(OWNER, "a:nc")
    assert "❌ PUBG Global ID UC" in [b["text"] for b in h.tg.last_buttons(OWNER)]
    await h.press(OWNER, f"a:nt:{key}")
    assert "✅ PUBG Global ID UC" in [b["text"] for b in h.tg.last_buttons(OWNER)]

    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5398770941")
    confirm_text = h.tg.last_text(CUSTOMER)
    assert "ايدي الشحن: <code>5398770941</code>\nاسم اللاعب: بو゜خالد" in confirm_text
    assert len(_name_checks(h)) == 1
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    done = h.tg.last_text(CUSTOMER)
    assert "تم تنفيذ طلبك بنجاح" in done and "اسم اللاعب: بو゜خالد" in done
    assert len(_name_checks(h)) == 1  # reused, not asked again
    order = (await h.svc.repo.orders_for_user(CUSTOMER))[0]
    assert order.player_name == "بو゜خالد"
    await h.press(CUSTOMER, f"od:{order.uuid}")
    assert "اسم اللاعب: بو゜خالد" in h.tg.last_text(CUSTOMER)

    # Unknown ID: no name line, the order can still go ahead.
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "1")
    assert "اسم اللاعب" not in h.tg.last_text(CUSTOMER)
    assert any(b["callback_data"].startswith("o:") for b in h.tg.last_buttons(CUSTOMER))

    await h.press(OWNER, f"a:nt:{key}")
    assert not await h.svc.runtime.name_check(key)
    assert "name_check" in [a for _, _, a, _ in await h.svc.repo.owner_logs()]


async def test_customer_cannot_toggle_name_check(h):
    key = await _pubg_key(h)
    await h.text(CUSTOMER, "/start")
    await h.press(CUSTOMER, f"a:nt:{key}")
    assert not await h.svc.runtime.name_check(key)


async def test_support_button_opens_the_owner_account(h):
    from bot.handlers.common import support_url
    await h.text(CUSTOMER, "/start")
    support = [b for b in h.tg.last_buttons(CUSTOMER) if b["text"] == "🆘 الدعم الفني"]
    assert support and support[0]["url"] == "https://t.me/support"
    await h.press(CUSTOMER, "m:home")
    assert any(b.get("url") == "https://t.me/support" for b in h.tg.last_buttons(CUSTOMER))
    for raw, url in (("@Abc_12", "https://t.me/Abc_12"), ("https://t.me/abcd", "https://t.me/abcd"),
                     ("t.me/abcde/", "https://t.me/abcde"), ("", None), ("0501234567", None),
                     ("@ab", None)):
        assert support_url(raw) == url


async def _customer_price_of_18(h):
    key = await _pubg_key(h)
    await h.press(CUSTOMER, f"k:{key}:0")
    # The customer has no balance, so the button is locked (no callback data).
    return next(b["text"] for b in h.tg.last_buttons(CUSTOMER) if "UC 60 —" in b["text"])


def _rich_html(h, chat_id):
    return [p for n, p in h.tg.calls
            if "rich_message" in p and p.get("chat_id") == chat_id][-1]["rich_message"]["html"]


async def _set_fixed(h, key, typed):
    await h.press(OWNER, f"a:fe:{key}:0:18")
    assert "اكتب سعر البيع الثابت" in h.tg.last_text(OWNER)
    await h.text(OWNER, typed)


async def test_fixed_price_replaces_the_margin_for_one_product(h):
    key = await _pubg_key(h)
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, "/start")
    assert "1.21" in await _customer_price_of_18(h)  # 1.094 + 10%

    await h.press(OWNER, "a:fp:0")
    assert "<h2>🎯 أسعار المنتجات</h2>" in _rich_html(h, OWNER)
    await h.press(OWNER, f"a:fk:{key}:0")
    page = _rich_html(h, OWNER)
    assert "<h2>🎯 أسعار: PUBG Global ID UC</h2>" in page and "٪ 10%" in page
    assert f"a:fe:{key}:0:18" in [b.get("callback_data") for b in h.tg.last_buttons(OWNER)]

    await _set_fixed(h, key, "abc")
    assert "سعر غير صالح" in h.tg.last_text(OWNER)
    await h.text(OWNER, "٢")  # Arabic digits
    assert "صار 2.00" in h.tg.last_text(OWNER)
    assert await h.svc.runtime.fixed_prices() == {18: Decimal("2.00")}
    assert "🎯 ثابت" in _rich_html(h, OWNER)
    assert "2.00" in await _customer_price_of_18(h)

    await h.press(OWNER, "a:ms:15")  # the general margin no longer moves this product
    assert "2.00" in await _customer_price_of_18(h)
    await h.press(OWNER, "a:mg")
    assert "ما تشمل 1 منتج لها سعر ثابت" in h.tg.last_text(OWNER)

    # The customer pays the fixed price; the cost stays the provider's.
    await h.text(OWNER, f"/credit {CUSTOMER} 5")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    assert "2.00" in h.tg.last_text(CUSTOMER)
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    assert "تم تنفيذ طلبك بنجاح" in h.tg.last_text(CUSTOMER)
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("3.00")

    await h.press(OWNER, f"a:fe:{key}:0:18")
    await h.press(OWNER, f"a:fr:{key}:0:18")
    assert "رجع للنسبة الدائمة" in h.tg.last_text(OWNER)
    assert await h.svc.runtime.fixed_prices() == {}
    await h.text(OWNER, f"/debit {CUSTOMER} 3")
    assert "1.26" in await _customer_price_of_18(h)  # back on the general 15%
    assert "fixed_price" in [a for _, _, a, _ in await h.svc.repo.owner_logs()]


async def test_fixed_price_below_cost_stops_the_product(h):
    key = await _pubg_key(h)
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, "/start")
    await _set_fixed(h, key, "1")  # the provider's cost is 1.094
    assert "أقل من تكلفة المزود" in h.tg.last_text(OWNER)
    assert "⛔ متوقف" in _rich_html(h, OWNER)

    await h.text(CUSTOMER, "🛒 المنتجات")
    names = [b["text"] for b in h.tg.last_buttons(CUSTOMER)]
    assert "PUBG Global ID UC" not in names  # its only product is stopped
    await h.press(CUSTOMER, "p:18")
    assert "غير متوفر" in h.tg.last_text(CUSTOMER)

    before = len(h.tg.sent(OWNER))
    await h.svc.orders.check_prices()  # the owner already knows: no alert
    assert len(h.tg.sent(OWNER)) == before

    h.g4s.products[0]["price"] = 1.5  # the cost moves again: one alert
    h.svc.catalog._loaded_at = float("-inf")
    await h.svc.orders.check_prices()
    assert "توقف عن البيع" in h.tg.last_text(OWNER) and "1.5" in h.tg.last_text(OWNER)
    count = len(h.tg.sent(OWNER))
    await h.svc.orders.check_prices()
    assert len(h.tg.sent(OWNER)) == count

    h.g4s.products[0]["price"] = 0.9  # cheaper than the fixed price again
    h.svc.catalog._loaded_at = float("-inf")
    await h.svc.orders.check_prices()
    assert "رجع للبيع" in h.tg.last_text(OWNER)
    assert "1.00" in await _customer_price_of_18(h)

    # The cost rises between the product screen and the confirmation: no sale.
    await h.text(OWNER, f"/credit {CUSTOMER} 5")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    h.g4s.products[0]["price"] = 1.5
    await h.press(CUSTOMER, confirm["callback_data"])
    assert "غير متوفر" in h.tg.last_text(CUSTOMER)
    assert h.g4s.orders == {}
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("5.00")
    assert "توقف عن البيع" in h.tg.last_text(OWNER)


async def test_fixed_price_only_for_products_without_quantity(h):
    await h.text(OWNER, "/start")
    key = next(c.key for c in await h.svc.catalog.categories() if c.name == "UC 60")
    await h.press(OWNER, f"a:fk:{key}:0")
    assert "(كمية)" in _rich_html(h, OWNER)
    assert not any((b.get("callback_data") or "").startswith("a:fe:") for b in h.tg.last_buttons(OWNER))
    await h.press(OWNER, f"a:fe:{key}:0:365")
    assert "يمشي على النسبة الدائمة" in h.tg.last_text(OWNER)
    await h.text(OWNER, "1")
    assert await h.svc.runtime.fixed_prices() == {}


async def test_customer_cannot_set_fixed_prices(h):
    key = await _pubg_key(h)
    await h.text(CUSTOMER, "/start")
    await h.press(CUSTOMER, "a:fp:0")
    await h.press(CUSTOMER, f"a:fe:{key}:0:18")
    await h.text(CUSTOMER, "1")
    await h.press(CUSTOMER, f"a:fr:{key}:0:18")
    assert await h.svc.runtime.fixed_prices() == {}
    assert not any("rich_message" in p for _, p in h.tg.calls if p.get("chat_id") == CUSTOMER)


def _rich_to(h, chat_id):
    return [p for n, p in h.tg.calls if n == "sendRichMessage" and p.get("chat_id") == chat_id]


async def test_owner_stats_rich_message(h):
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    h.g4s.behaviours.append("reject")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])

    await h.press(OWNER, "a:st")
    [sent] = _rich_to(h, OWNER)
    rich = sent["rich_message"]
    assert rich["is_rtl"] is True
    page = rich["html"]
    assert "<h2>📊 الإحصائيات</h2>" in page and "<table" in page
    # one completed order: sold 1.21, provider 1.094 -> profit 0.12; one rejected
    assert "<td>💰 المبيعات</td><td>1.21</td>" in page
    assert "<td>🏭 للمزود</td><td>1.09</td>" in page
    assert "<td>📈 الربح الصافي</td><td><b>0.12</b></td>" in page
    assert "<td>❌ طلبات مرفوضة</td><td>1</td>" in page
    assert "<td>🏦 شحن يدوي</td><td>10.00 (1)</td>" in page
    assert "<td>👥 عملاء جدد</td><td>2</td>" in page
    assert "UC 60" in page and "<details>" in page
    buttons = [b["callback_data"] for row in sent["reply_markup"]["inline_keyboard"] for b in row]
    assert buttons == ["a:st", "a:dr", "a:home"]

    await h.press(OWNER, "a:dr")
    assert not await h.svc.runtime.daily_report()
    assert "التقرير اليومي 🔴 متوقف" in h.tg.last_text(OWNER)
    assert "daily_report" in [a for _, _, a, _ in await h.svc.repo.owner_logs()]

    await h.text(CUSTOMER, "/stats")  # owners only
    assert not _rich_to(h, CUSTOMER)


async def test_stats_fall_back_to_plain_text(h, monkeypatch):
    from telegram.error import BadRequest
    real = h.tg.do_request

    async def old_api(url, method, request_data=None, **kw):
        if url.endswith("/sendRichMessage"):
            raise BadRequest("Bad Request: method not found")
        return await real(url, method, request_data, **kw)

    monkeypatch.setattr(h.tg, "do_request", old_api)
    await h.text(OWNER, "/stats")
    text = h.tg.last_text(OWNER)
    assert "📊 <b>الإحصائيات</b>" in text and "📈 الربح الصافي" in text


async def test_daily_report_job(h):
    from types import SimpleNamespace
    from bot.jobs import daily_report_job
    context = SimpleNamespace(application=h.app, bot=h.app.bot)
    await daily_report_job(context)
    [sent] = _rich_to(h, OWNER)
    assert "📩 تقرير يوم" in sent["rich_message"]["html"]
    await h.svc.repo.update_settings(daily_report=False)
    h.svc.runtime.invalidate()
    await daily_report_job(context)
    assert len(_rich_to(h, OWNER)) == 1  # switched off: nothing more


def _rich_pages(h, chat_id):
    return [p for n, p in h.tg.calls
            if n in ("sendRichMessage", "editMessageText") and "rich_message" in p
            and p.get("chat_id") == chat_id]


async def test_owner_customer_list_and_banned_list(h):
    await h.text(CUSTOMER, "/start")
    await h.text(STRANGER, "/start")
    await h.text(OWNER, "/start")
    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b["callback_data"].startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])

    await h.press(OWNER, "a:cl:0")
    page = _rich_pages(h, OWNER)[-1]["rich_message"]["html"]
    assert "<h2>👥 العملاء</h2>" in page and "2 عميل" in page  # the owner is not listed
    assert "مجموع أرصدتهم" not in page and "متوسط الشراء" not in page
    assert "<td>8.79</td>" in page  # balance after the order: 10 - 1.21
    assert f"<td>{CUSTOMER}</td>" in page and f"<td>{STRANGER}</td>" in page
    assert f'data="a:bq:{CUSTOMER}"' in page and f'data="a:uc:{CUSTOMER}"' in page
    assert "🛒 مجموع الشراء</td><td>1.21" in page and "UC 60 × 1" in page
    assert f"tg://user?id={CUSTOMER}" not in page  # has a username: t.me link instead
    assert f"https://t.me/u{CUSTOMER}" in page

    await h.press(OWNER, f"a:bq:{CUSTOMER}")
    assert "تأكيد الحظر" in h.tg.last_text(OWNER)
    assert not (await h.svc.repo.get_user(CUSTOMER)).banned  # nothing happens before confirming
    await h.press(OWNER, f"a:ub:{CUSTOMER}")
    assert (await h.svc.repo.get_user(CUSTOMER)).banned

    await h.press(OWNER, "a:cl:0")
    page = _rich_pages(h, OWNER)[-1]["rich_message"]["html"]
    assert "1 عميل" in page and f"<td>{CUSTOMER}</td>" not in page

    await h.press(OWNER, "a:cb:0")
    sent = _rich_pages(h, OWNER)[-1]
    assert f"<td>{CUSTOMER}</td>" in sent["rich_message"]["html"]
    assert "تاريخ الحظر" in sent["rich_message"]["html"]
    unban = [b["callback_data"] for row in sent["reply_markup"]["inline_keyboard"] for b in row]
    assert f"a:ub:{CUSTOMER}" in unban
    await h.press(OWNER, f"a:ub:{CUSTOMER}")
    assert not (await h.svc.repo.get_user(CUSTOMER)).banned

    await h.press(OWNER, f"a:cc:{CUSTOMER}")
    assert f"ID: <code>{CUSTOMER}</code>" in h.tg.last_text(OWNER)


async def test_customer_list_falls_back_to_plain_text(h, monkeypatch):
    from telegram.error import BadRequest
    await h.text(CUSTOMER, "/start")
    real = h.tg.do_request

    async def old_api(url, method, request_data=None, **kw):
        rich = "rich_message" in (request_data.parameters if request_data else {})
        if url.endswith("/sendRichMessage") or (rich and url.endswith("/editMessageText")):
            raise BadRequest("Bad Request: method not found")
        return await real(url, method, request_data, **kw)

    monkeypatch.setattr(h.tg, "do_request", old_api)
    await h.press(OWNER, "a:cl:0")
    assert "👥 <b>العملاء</b>" in h.tg.last_text(OWNER)
    assert f"a:cc:{CUSTOMER}" in [b.get("callback_data") for b in h.tg.last_buttons(OWNER)]


async def test_customer_cannot_open_customer_lists(h):
    await h.text(CUSTOMER, "/start")
    for data in ("a:cl:0", "a:cb:0", f"a:bq:{STRANGER}", f"a:cc:{STRANGER}"):
        await h.press(CUSTOMER, data)
    assert not _rich_pages(h, CUSTOMER)
