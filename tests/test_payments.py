"""Online top-up: bot invoice -> invoice page -> EdfaPay -> signed notice -> wallet."""
from __future__ import annotations

import dataclasses
import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlencode

import httpx
import pytest

from bot import pages, web
from bot.edfapay import parse_notice
from bot.g4s import G4SClient
from bot.main import build_app
from bot.repo import utcnow
from tests.test_bot_flow import CUSTOMER, OWNER, Harness

BASE = "https://bot.example.com"
WH_SECRET = "whsec-test"
PAY_URL = "https://pay.edfapay.com/checkout/abc"


class FakeEdfaPay:
    def __init__(self):
        self.bodies: list[dict] = []
        self.paths: list[str] = []
        self.first_path_missing = False
        self.refuse_items = False
        self.statuses: dict[str, dict] = {}  # orderId -> the status EdfaPay reports (default: ACTIVE)
        self.asked: list[str] = []

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["X-API-KEY"] == "key-test"
        if request.method == "GET" and request.url.path == "/api/v1/payment/status":
            order_id = request.url.params["orderId"]
            self.asked.append(order_id)
            info = self.statuses.get(order_id)
            if info == "unknown":
                return httpx.Response(400, json={"code": 400, "message": "Order not found"})
            if info is None:
                return httpx.Response(200, json={"code": 200, "message": "Success", "data": {
                    "status": "ACTIVE", "order": {"number": order_id, "amount": 50, "currency": "SAR"}}})
            return httpx.Response(200, json={"code": 200, "message": "Success", "data": {
                "date": "2026-12-07T02:00:00", "status": info["status"], "brand": "MADA",
                "order": {"number": order_id, "amount": info["amount"], "currency": "SAR", "description": ""},
                "customer": {"name": "x", "email": "x@x.x"}, "rrn": "1", "transactionId": info.get("txn", "s-1"),
                **({"reason": info["reason"]} if info.get("reason") else {})}})
        body = json.loads(request.content)
        self.paths.append(request.url.path)
        if self.first_path_missing and request.url.path == "/api/v1/payment/initiate":
            return httpx.Response(404, json={"code": 404, "message": "Not Found"})
        if self.refuse_items and "invoice" in body:
            return httpx.Response(400, json={"code": 400, "message": "bad invoice"})
        self.bodies.append(body)
        return httpx.Response(200, json={"code": 200, "message": "Success", "errorCode": None,
                                         "data": {"redirectUrl": PAY_URL}})


class PayHarness(Harness):
    def __init__(self):
        super().__init__()
        self.edfa = FakeEdfaPay()
        self.settings = dataclasses.replace(
            self.settings, webhook_base_url=BASE, webhook_secret="tgsecret",
            edfapay_api_key="key-test", edfapay_webhook_secret=WH_SECRET, web_store=True)
        self.app = build_app(self.settings, store=self.store,
                             api=G4SClient("test-token", transport=self.g4s.transport()),
                             request=self.tg, pay_transport=self.edfa.transport())

    @property
    def pay(self):
        return self.svc.payments


@pytest.fixture
async def p():
    harness = PayHarness()
    await harness.app.initialize()
    yield harness
    await harness.app.shutdown()


def signed(order_id: str, amount="50.00", status="APPROVED", kind="PURCHASE", txn="txn-1",
           secret=WH_SECRET) -> tuple[bytes, str]:
    raw = json.dumps({"orderId": order_id, "transactionId": txn, "amount": float(amount),
                      "currencyCode": "682", "status": status, "type": kind,
                      "pgDetails": {"reason": "Insufficient funds" if status == "DECLINED" else ""}}).encode()
    return raw, hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


async def balance(h, uid):
    return (await h.svc.repo.get_user(uid)).balance


async def open_invoice(h, amount="50", uid=CUSTOMER, message: bool = False) -> str:
    """A wallet top-up invoice, opened on the website. message=True: an invoice
    from before the move, whose message in the bot (id 1) is updated later."""
    await h.text(uid, "/start")
    user = await h.svc.repo.get_user(uid)
    result = await h.app.bot_data["shop"].wallet_topup(user, amount)
    assert result["url"].startswith(f"{BASE}/p/")
    tid = result["url"].rsplit("/", 1)[-1]
    if message:
        await h.pay.remember_message(tid, uid, 1)
    return tid


VALID_FORM = {"name": "محمد الرشيد", "cc": "SA", "phone": "0501234567", "email": "Mohammed.R@Gmail.com",
              "agree_terms": "1", "agree_refund": "1"}


async def test_topup_moved_to_the_website(p):
    await p.text(CUSTOMER, "/start")
    await p.press(CUSTOMER, "m:top")
    text = p.tg.last_text(CUSTOMER)
    assert "من الموقع" in text and "Apple Pay" in text
    buttons = p.tg.last_buttons(CUSTOMER)
    assert buttons[0]["login_url"]["url"] == f"{BASE}/auth/tg/wallet"
    assert [b.get("callback_data") for b in buttons[1:]][:1] == ["y:m"]
    assert all(b.get("callback_data") != "m:code" for b in buttons)  # no «شحن بكود» any more
    await p.press(CUSTOMER, "m:code")  # an old «شحن بكود» button still in the chat
    assert "من الموقع" in p.tg.last_text(CUSTOMER)
    await p.press(CUSTOMER, "m:bal")
    assert all(b.get("callback_data") != "m:code" for b in p.tg.last_buttons(CUSTOMER))
    before = len(await p.svc.repo.recent_topups(5))
    for old in ("y:a:50", "y:o"):  # buttons from before the move
        await p.press(CUSTOMER, old)
        assert "من الموقع" in p.tg.last_text(CUSTOMER)
    await p.text(CUSTOMER, "75")
    assert len(await p.svc.repo.recent_topups(5)) == before  # the bot makes no invoices
    await p.press(CUSTOMER, "y:m")
    assert "طرق دفع أخرى" in p.tg.last_text(CUSTOMER) and "USDT" in p.tg.last_text(CUSTOMER)


async def test_invoice_page_payment_and_notice_credit_once(p):
    tid = await open_invoice(p)
    page = await web.invoice(p.pay, tid)
    assert page.status == 200
    assert "بطاقة رصيد 50" in page.body and "إتمام الدفع" in page.body and "/terms" in page.body
    assert 'name="email"' in page.body and '<option value="SA" selected' in page.body
    assert "التسليم إلى" not in page.body  # a wallet top-up lists no products

    bad = await web.pay(p.pay, tid, {**VALID_FORM, "phone": "123"})
    assert bad.status == 400 and "رقم جوال صحيح من السعودية" in bad.body
    assert 'value="Mohammed.R@Gmail.com"' in bad.body  # what was typed stays
    wrong_country = await web.pay(p.pay, tid, {**VALID_FORM, "cc": "AE", "phone": "+966501234567"})
    assert wrong_country.status == 400 and "+971" in wrong_country.body
    no_email = await web.pay(p.pay, tid, {**VALID_FORM, "email": "mohammed"})
    assert no_email.status == 400 and "إيميل صحيح" in no_email.body
    unagreed = await web.pay(p.pay, tid, {**VALID_FORM, "agree_refund": ""})
    assert unagreed.status == 400 and "وافق على الشروط" in unagreed.body
    assert p.edfa.bodies == []

    go = await web.pay(p.pay, tid, VALID_FORM)
    assert go.status == 303 and go.location == PAY_URL
    sent = p.edfa.bodies[-1]
    assert sent["orderId"] == f"{tid}-1"
    assert sent["amount"] == 50.0 and sent["currency"] == "SAR"
    assert sent["customerDetails"] == {"name": "محمد الرشيد", "phone": "+966501234567",
                                       "email": "Mohammed.R@gmail.com"}
    assert sent["invoice"]["lineItems"][0]["sku"] == "بطاقة رصيد 50"
    assert sent["successUrl"] == f"{BASE}/p/{tid}/done?r=ok"
    item = sent["invoice"]["lineItems"][0]
    assert item["sku"] == "بطاقة رصيد 50" and item["quantity"] == 1 and item["total"] == 50.0

    waiting = await web.done(p.pay, tid, "ok")  # the store's page for it (tests/test_tglogin.py)
    assert waiting.location == f"/topup/{tid}"
    assert json.loads((await web.state(p.pay, tid)).body)["status"] == "pending"
    assert await balance(p, CUSTOMER) == Decimal("0")  # coming back proves nothing

    raw, sig = signed(f"{tid}-1")
    assert await p.pay.handle_notice(raw, sig) == (200, {"ok": True, "result": "paid"})
    assert await balance(p, CUSTOMER) == Decimal("50.00")
    assert "تم شحن محفظتك" in p.tg.last_text(CUSTOMER)
    assert "رصيدك الحالي: <b>50.00" in p.tg.last_text(CUSTOMER)
    assert "شحن إلكتروني ناجح" in p.tg.last_text(OWNER)

    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "duplicate"
    raw2, sig2 = signed(f"{tid}-1", txn="txn-2")  # another approval for a paid invoice
    assert (await p.pay.handle_notice(raw2, sig2))[1]["result"] == "already_paid"
    assert await balance(p, CUSTOMER) == Decimal("50.00")

    assert (await web.done(p.pay, tid, "ok")).location == f"/topup/{tid}"
    assert json.loads((await web.state(p.pay, tid)).body) == {"status": "paid", "amount": "50.00"}
    assert "تم شحن محفظتك" in (await web.pay(p.pay, tid, VALID_FORM)).body
    assert len(p.edfa.bodies) == 1

    # The next invoice page already knows the name, phone and email.
    tid2 = await open_invoice(p, "20")
    page2 = await web.invoice(p.pay, tid2)
    assert 'value="محمد الرشيد"' in page2.body and 'value="0501234567"' in page2.body
    assert 'value="Mohammed.R@gmail.com"' in page2.body

    # Other countries: their own code and length; the 0 written at home is dropped.
    await web.pay(p.pay, tid2, {**VALID_FORM, "cc": "EG", "phone": "01012345678"})
    assert p.edfa.bodies[-1]["customerDetails"]["phone"] == "+201012345678"
    tid3 = await open_invoice(p, "20")
    page3 = await web.invoice(p.pay, tid3)
    assert '<option value="EG" selected' in page3.body and 'value="1012345678"' in page3.body

    await p.text(CUSTOMER, "🧾 سجل المحفظة")
    assert "💳 شحن إلكتروني" in p.tg.last_text(CUSTOMER)


async def test_notices_that_must_not_credit(p):
    tid = await open_invoice(p)
    await web.pay(p.pay, tid, VALID_FORM)

    raw, _ = signed(f"{tid}-1")
    assert (await p.pay.handle_notice(raw, "deadbeef"))[0] == 401
    assert (await p.pay.handle_notice(raw, None))[0] == 401
    raw_x, sig_x = signed(f"{tid}-1", secret="someone-else")
    assert (await p.pay.handle_notice(raw_x, sig_x))[0] == 401

    raw, sig = signed(f"{tid}-1", amount="5.00", txn="small")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "amount_mismatch"
    assert "مبلغ مختلف" in p.tg.last_text(OWNER)

    raw, sig = signed(f"{tid}-1", status="DECLINED", txn="dec")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "declined"
    assert "ما تمت عملية الدفع" in p.tg.last_text(CUSTOMER)

    raw, sig = signed(f"{tid}-1", kind="REFUND", txn="ref")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "refund"
    assert "رصيد العميل ما تغيّر" in p.tg.last_text(OWNER)

    raw, sig = signed("f" * 32 + "-1", txn="other")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "unknown_order"
    raw, sig = signed("SHOP-ORDER-77", txn="shop")  # a payment from another site on the account
    assert (await p.pay.handle_notice(raw, sig)) == (200, {"ok": True, "result": "unknown_order"})
    assert await p.pay.handle_notice(b"", None) == (200, {"ok": True, "result": "ping"})
    assert (await p.pay.handle_notice(b"not json", hmac.new(
        WH_SECRET.encode(), b"not json", hashlib.sha256).hexdigest()))[0] == 400

    assert await balance(p, CUSTOMER) == Decimal("0")


async def test_retry_after_decline_uses_a_new_order_id(p):
    tid = await open_invoice(p)
    await web.pay(p.pay, tid, VALID_FORM)
    raw, sig = signed(f"{tid}-1", status="DECLINED", txn="d1")
    await p.pay.handle_notice(raw, sig)
    failed = await web.done(p.pay, tid, "fail")  # back to the top-up page, which says so
    assert failed.location == f"/wallet?failed={tid}"
    await web.pay(p.pay, tid, VALID_FORM)
    assert p.edfa.bodies[-1]["orderId"] == f"{tid}-2"
    raw, sig = signed(f"{tid}-2", txn="ok2")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "paid"
    assert await balance(p, CUSTOMER) == Decimal("50.00")


async def test_expired_invoice_but_late_payment_still_credits(p):
    tid = await open_invoice(p)
    await web.pay(p.pay, tid, VALID_FORM)
    p.store.data["topups"][tid]["expires_at"] = utcnow() - timedelta(minutes=1)
    assert "انتهت صلاحية" in (await web.invoice(p.pay, tid)).body
    assert "انتهت صلاحية" in (await web.pay(p.pay, tid, VALID_FORM)).body
    assert len(p.edfa.bodies) == 1
    raw, sig = signed(f"{tid}-1")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "paid"
    assert await balance(p, CUSTOMER) == Decimal("50.00")


def _edits(h, chat_id, message_id=None):
    return [prm for n, prm in h.tg.calls
            if n == "editMessageText" and "text" in prm and prm.get("chat_id") == chat_id
            and (message_id is None or prm.get("message_id") == message_id)]


def _buttons(params):
    return [b for row in params["reply_markup"]["inline_keyboard"] for b in row]


async def test_invoice_message_says_paid_and_loses_its_pay_button(p):
    tid = await open_invoice(p, message=True)  # an invoice the bot sent before the move
    await web.pay(p.pay, tid, VALID_FORM)
    raw, sig = signed(f"{tid}-1")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "paid"
    edit = _edits(p, CUSTOMER, 1)[-1]
    assert "✅ <b>مدفوعة</b>" in edit["text"] and "بطاقة رصيد 50" in edit["text"]
    assert not any(b.get("url") for b in _buttons(edit))
    assert "تم شحن محفظتك" in p.tg.last_text(CUSTOMER)  # the news comes below it
    assert await p.pay.close_expired(utcnow() + timedelta(hours=1)) == 0  # paid stays paid


async def test_invoice_message_says_expired_and_paid_if_money_comes_late(p):
    tid = await open_invoice(p, message=True)
    await web.pay(p.pay, tid, VALID_FORM)
    assert await p.pay.close_expired() == 0  # still running
    p.store.data["topups"][tid]["expires_at"] = utcnow() - timedelta(minutes=1)
    assert await p.pay.close_expired() == 1
    edit = _edits(p, CUSTOMER, 1)[-1]
    assert "انتهت صلاحية الفاتورة" in edit["text"]
    assert not any(b.get("url") for b in _buttons(edit))
    assert "m:top" in [b.get("callback_data") for b in _buttons(edit)]
    assert await p.pay.close_expired() == 0  # changed once
    raw, sig = signed(f"{tid}-1")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "paid"
    assert "✅ <b>مدفوعة</b>" in _edits(p, CUSTOMER, 1)[-1]["text"]


async def test_owner_invoices_list(p):
    tid = await open_invoice(p)  # 50, paid
    await web.pay(p.pay, tid, VALID_FORM)
    raw, sig = signed(f"{tid}-1")
    await p.pay.handle_notice(raw, sig)
    await open_invoice(p, "20")  # left open
    await open_invoice(p, "100", uid=OWNER)  # the owner's own invoice is not counted

    await p.press(OWNER, "a:ci")
    page = [prm for n, prm in p.tg.calls if "rich_message" in prm
            and prm.get("chat_id") == OWNER][-1]["rich_message"]["html"]
    assert "<h2>🧾 فواتير العملاء</h2>" in page
    assert "<td>🧾 كل الفواتير</td><td>2</td><td>70.00</td>" in page
    assert "<td>✅ المدفوعة</td><td>1</td><td><b>50.00</b></td>" in page
    assert "🧾 2 · 70.00</summary>" in page and "<td>50%</td>" in page
    assert "✅ مدفوعة" in page and "⏳ بانتظار الدفع" in page
    assert f'data="a:cc:{CUSTOMER}"' in page
    data = [b.get("callback_data") for b in p.tg.last_buttons(OWNER)]
    assert "a:ci" in data and "a:home" in data


async def test_website_topup_amounts_and_limits(p):
    from bot.shop import ShopError
    shop = p.app.bot_data["shop"]
    await p.text(CUSTOMER, "/start")
    user = await p.svc.repo.get_user(CUSTOMER)
    for typed, expected in (("abc", "مبلغ صحيح"), ("5", "من 10"), ("151", "إلى 150"), ("-3", "مبلغ صحيح")):
        with pytest.raises(ShopError, match=expected):
            await shop.wallet_topup(user, typed)
    tid = (await shop.wallet_topup(user, "٧٥"))["url"].rsplit("/", 1)[-1]
    assert (await p.svc.repo.get_topup(tid)).amount == Decimal("75")
    await p.svc.repo.set_banned(CUSTOMER, True)
    with pytest.raises(ShopError, match="موقوف"):
        await shop.wallet_topup(user, "50")


async def test_owner_payments_menu_limits_and_switch(p):
    await p.text(OWNER, "/start")
    await p.press(OWNER, "a:py")
    assert "🟢 شغّال" in p.tg.last_text(OWNER) and "من 10 ر.س إلى 150 ر.س" in p.tg.last_text(OWNER)

    await p.press(OWNER, "a:ys:x200")
    assert await p.pay.limits() == (Decimal("10"), Decimal("200"))
    await p.press(OWNER, "a:yc:x")
    await p.text(OWNER, "5")
    assert "لازم يكون 10 ر.س أو أكثر" in p.tg.last_text(OWNER)
    await p.text(OWNER, "300")
    assert "إلى 300 ر.س" in p.tg.last_text(OWNER)
    await p.press(OWNER, "a:ys:n20")
    assert await p.pay.limits() == (Decimal("20"), Decimal("300"))

    tid = await open_invoice(p, "100")
    await p.press(OWNER, "a:yl")
    assert "بانتظار الدفع" in p.tg.last_text(OWNER) and "100 ر.س" in p.tg.last_text(OWNER)
    assert tid

    await p.press(OWNER, "a:yt")
    assert "🔴 متوقف" in p.tg.last_text(OWNER)
    await p.press(CUSTOMER, "m:top")
    assert "يدوي" in p.tg.last_text(CUSTOMER)
    assert not any(b.get("login_url") for b in p.tg.last_buttons(CUSTOMER))
    logs = [a for _, _, a, _ in await p.svc.repo.owner_logs()]
    assert {"topup_max", "topup_min", "payments"} <= set(logs)


async def test_customer_cannot_use_payment_owner_buttons(p):
    await p.text(CUSTOMER, "/start")
    for data in ("a:py", "a:yt", "a:ys:x500", "a:yc:x", "a:ci"):
        await p.press(CUSTOMER, data)
    assert not any("rich_message" in prm for _, prm in p.tg.calls if prm.get("chat_id") == CUSTOMER)
    assert await p.pay.limits() == (Decimal("10"), Decimal("150"))
    assert await p.svc.runtime.payments_enabled()


async def test_edfapay_path_fallback_and_item_refusal(p):
    p.edfa.first_path_missing = True
    p.edfa.refuse_items = True
    tid = await open_invoice(p)
    go = await web.pay(p.pay, tid, VALID_FORM)
    assert go.status == 303
    assert "/api/v1/payment-gateway/initiate" in p.edfa.paths
    assert "invoice" not in p.edfa.bodies[-1]


def test_parse_notice_and_page_helpers():
    raw = json.dumps({"data": {"orderId": "abc-1", "transactionId": "t", "amount": "12.5",
                               "status": "approved", "type": "purchase"}}).encode()
    event = parse_notice(raw)
    assert event["order_id"] == "abc-1" and event["status"] == "Approved"
    assert event["amount"] == Decimal("12.50")
    assert parse_notice(b"[]") is None
    assert pages.clean_phone("٠٥٠١٢٣٤٥٦٧") == ("+966501234567", "")
    assert pages.clean_phone("+201001234567")[0] == "+201001234567"
    assert pages.clean_phone("12345")[0] == ""
    assert pages.clean_name("  عبد   الله ")[0] == "عبد الله"
    assert pages.clean_name("🔥🔥")[0] == ""
    assert pages.item_name(Decimal("12.50")) == "بطاقة رصيد 12.5"
    assert "&lt;script&gt;" in pages.invoice_page(topup_id="a" * 32, amount=Decimal("5"), seconds_left=60,
                                                    store="s", name="<script>")


async def test_http_server_routes(p):
    """The real tornado app: Telegram webhook, invoice form, EdfaPay notice."""
    from tornado.httpclient import AsyncHTTPClient
    from tornado.httpserver import HTTPServer
    from tornado.testing import bind_unused_port

    tid = await open_invoice(p)
    sock, port = bind_unused_port()
    server = HTTPServer(web.make_web_app(p.app, p.pay, "tg/tgsecret", "tgsecret"))
    server.add_sockets([sock])
    client = AsyncHTTPClient()
    url = f"http://127.0.0.1:{port}"
    try:
        r = await client.fetch(f"{url}/", raise_error=False)
        assert r.code == 200
        r = await client.fetch(f"{url}/", method="HEAD", raise_error=False)
        assert r.code == 200
        r = await client.fetch(f"{url}/p/{tid}", raise_error=False)
        assert r.code == 200 and "إتمام الدفع" in r.body.decode()
        r = await client.fetch(f"{url}/p/{'0' * 32}", raise_error=False)
        assert r.code == 404
        r = await client.fetch(f"{url}/robots.txt", raise_error=False)
        assert r.code == 200 and r.body == b"User-agent: *\nDisallow: /\n"
        r = await client.fetch(f"{url}/terms", raise_error=False)
        assert r.code == 200 and "الشروط والأحكام" in r.body.decode()
        r = await client.fetch(f"{url}/p/{tid}/pay", method="POST", body=urlencode(VALID_FORM),
                               headers={"Content-Type": "application/x-www-form-urlencoded"},
                               follow_redirects=False, raise_error=False)
        assert r.code == 303 and r.headers["Location"] == PAY_URL

        raw, sig = signed(f"{tid}-1")
        r = await client.fetch(f"{url}/webhook/edfapay", method="POST", body=raw,
                               headers={"X-EdfaPay-Signature": "bad", "Content-Type": "application/json"}, raise_error=False)
        assert r.code == 401
        r = await client.fetch(f"{url}/webhook/edfapay", method="POST", body=raw,
                               headers={"X-EdfaPay-Signature": sig, "Content-Type": "application/json"}, raise_error=False)
        assert r.code == 200 and json.loads(r.body)["result"] == "paid"
        r = await client.fetch(f"{url}/p/{tid}/state", raise_error=False)
        assert json.loads(r.body)["status"] == "paid"

        update = json.dumps({"update_id": 1, "message": {
            "message_id": 1, "date": 0, "text": "/start", "chat": {"id": CUSTOMER, "type": "private"},
            "from": {"id": CUSTOMER, "is_bot": False, "first_name": "U"}}})
        r = await client.fetch(f"{url}/tg/tgsecret", method="POST", body=update,
                               headers={"X-Telegram-Bot-Api-Secret-Token": "wrong", "Content-Type": "application/json"}, raise_error=False)
        assert r.code == 403
        before = p.app.update_queue.qsize()
        r = await client.fetch(f"{url}/tg/tgsecret", method="POST", body=update,
                               headers={"X-Telegram-Bot-Api-Secret-Token": "tgsecret", "Content-Type": "application/json"}, raise_error=False)
        assert r.code == 200 and p.app.update_queue.qsize() == before + 1
    finally:
        server.stop()
    assert await balance(p, CUSTOMER) == Decimal("50.00")


async def test_order_invoice_lists_products_and_who_gets_them(p):
    """A website order paid by card: the payment page and EdfaPay show each
    product with the ID it goes to; the wallet's share is a discount."""
    shop = p.app.bot_data["shop"]
    await p.text(CUSTOMER, "/start")
    await p.svc.repo.set_products_visible([365], True)
    p.svc.runtime.invalidate()
    await p.svc.repo.adjust_balance(CUSTOMER, Decimal("5"), "owner_credit")
    user = await p.svc.repo.get_user(CUSTOMER)
    items = [{"pid": 365, "qty": 100, "values": ["5398770941"]}]
    quote = await shop.quote(items)
    assert not quote.errors
    result = await shop.checkout(user, items, str(quote.total), "card", "44444444-4444-4444-8444-444444444444")
    tid = result["url"].rsplit("/", 1)[-1]
    amount = (await p.svc.repo.get_topup(tid)).amount

    page = (await web.invoice(p.pay, tid)).body
    assert "طلب من المتجر" in page and "بطاقة رصيد" not in page
    assert 'الآيدي: <bdi dir="ltr">5398770941</bdi>' in page  # the ID on its own line

    assert (await web.pay(p.pay, tid, VALID_FORM)).status == 303
    sent = p.edfa.bodies[-1]
    [item] = sent["invoice"]["lineItems"]
    assert "رصيد" not in item["sku"] and item["description"].endswith("5398770941")
    assert item["total"] == float(quote.total)
    assert sent["invoice"]["extraDiscount"] == float(quote.total - amount)  # from the wallet
    assert sent["invoice"]["total"] == sent["amount"] == float(amount)

    # If EdfaPay refuses the list, the payment still opens.
    p.edfa.refuse_items = True
    assert (await web.pay(p.pay, tid, VALID_FORM)).status == 303
    assert "invoice" not in p.edfa.bodies[-1]


async def test_wallet_page_and_bot_button_sign_in(p):
    from tornado.httpclient import AsyncHTTPClient
    from tornado.httpserver import HTTPServer
    from tornado.testing import bind_unused_port
    from tests.test_tglogin import cookie_of, tapped
    await p.text(CUSTOMER, "/start")
    sock, port = bind_unused_port()
    server = HTTPServer(web.make_web_app(p.app, p.pay, "tg/tgsecret", "tgsecret",
                                         shop=p.app.bot_data["shop"], admin=p.app.bot_data.get("admin")))
    server.add_sockets([sock])
    client, url = AsyncHTTPClient(), f"http://127.0.0.1:{port}"

    async def get(path, cookie=""):
        return await client.fetch(url + path, headers={"Cookie": cookie} if cookie else {},
                                  follow_redirects=False, raise_error=False)
    try:
        assert (await get("/wallet")).headers["Location"] == "/login?next=/wallet"
        r = await get("/auth/tg/wallet?" + tapped(CUSTOMER, token=p.settings.bot_token))
        assert r.code == 302 and r.headers["Location"] == "/wallet"
        session = cookie_of(r, "trs")
        page = (await get("/wallet", session)).body.decode()
        assert "شحن الرصيد" in page and 'value="20"' in page and "data-topup" in page
        r = await client.fetch(url + "/api/topup", method="POST", body=json.dumps({"amount": "30"}),
                               headers={"Cookie": session, "Content-Type": "application/json",
                                        "X-Requested-With": "tr"}, raise_error=False)
        assert r.code == 200 and json.loads(r.body)["url"].startswith(f"{BASE}/p/")
        r = await client.fetch(url + "/api/topup", method="POST", body=json.dumps({"amount": "30"}),
                               headers={"Content-Type": "application/json", "X-Requested-With": "tr"},
                               raise_error=False)
        assert r.code == 401
    finally:
        server.stop()



async def test_paid_but_the_notice_is_late_edfapay_is_asked(p):
    """The customer paid but EdfaPay's notice has not come: back from the payment
    page, EdfaPay is asked and the wallet is credited at once, exactly once; the
    notice arriving later changes nothing."""
    tid = await open_invoice(p)
    await web.pay(p.pay, tid, VALID_FORM)
    body = p.edfa.bodies[-1]
    assert body["backButtonUrl"] == f"{BASE}/p/{tid}/done?r=fail"

    # Not paid yet (ACTIVE): nothing happens.
    await web.done(p.pay, tid, "ok")
    assert p.edfa.asked == [f"{tid}-1"] and await balance(p, CUSTOMER) == Decimal("0")

    p.edfa.statuses[f"{tid}-1"] = {"status": "PAID", "amount": 50, "txn": "t-77"}
    assert (await web.done(p.pay, tid, "ok")).location == f"/topup/{tid}"
    assert await balance(p, CUSTOMER) == Decimal("50.00")
    assert "تم شحن محفظتك" in p.tg.last_text(CUSTOMER)
    sent = len(p.tg.sent(CUSTOMER))

    raw, sig = signed(f"{tid}-1", txn="t-77")  # the notice, late
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "already_paid"
    assert await p.pay.confirm(tid, force=True)  # asked again: still once
    assert await balance(p, CUSTOMER) == Decimal("50.00") and len(p.tg.sent(CUSTOMER)) == sent


async def test_status_answers_that_credit_nothing(p):
    tid = await open_invoice(p)
    await web.pay(p.pay, tid, VALID_FORM)
    p.edfa.statuses[f"{tid}-1"] = {"status": "FAILED", "amount": 50, "reason": "Insufficient balance"}
    assert not await p.pay.confirm(tid, force=True)
    p.edfa.statuses[f"{tid}-1"] = {"status": "PAID", "amount": 5}  # not the invoiced amount
    assert not await p.pay.confirm(tid, force=True)
    assert await balance(p, CUSTOMER) == Decimal("0")
    assert any("بمبلغ مختلف" in m["text"] for m in p.tg.sent(OWNER))
    # Not asked again within a few seconds (pages that refresh, the job), unless forced.
    asked = len(p.edfa.asked)
    await p.pay.confirm(tid)
    assert len(p.edfa.asked) == asked
    # An invoice whose payment page was never opened: EdfaPay is not asked.
    other = await open_invoice(p, amount="20")
    assert not await p.pay.confirm(other, force=True) and len(p.edfa.asked) == asked


async def test_the_minute_job_finds_a_paid_invoice(p):
    tid = await open_invoice(p)
    await web.pay(p.pay, tid, VALID_FORM)
    await web.pay(p.pay, tid, VALID_FORM)  # a second try: tid-2
    p.edfa.statuses[f"{tid}-1"] = {"status": "PAID", "amount": 50}  # paid on the first page after all
    p.edfa.statuses[f"{tid}-2"] = "unknown"  # EdfaPay never heard of the second try
    assert await p.pay.confirm_open() == 1
    assert await balance(p, CUSTOMER) == Decimal("50.00")
    assert await p.pay.confirm_open() == 0  # paid: not asked again


async def test_a_payment_made_while_the_service_was_down_is_found_after_a_start(p):
    """The customer paid, the notice never came (the service was down), and the invoice
    ran out hours ago: the minute job no longer looks that far back; the job that runs
    right after a start (and every few hours) does, and applies it once."""
    from bot.jobs import CATCH_UP, missed_payments_job

    tid = await open_invoice(p)
    await web.pay(p.pay, tid, VALID_FORM)
    p.edfa.statuses[f"{tid}-1"] = {"status": "PAID", "amount": 50}
    later = utcnow() + timedelta(hours=3)
    assert await p.pay.confirm_open(now=later) == 0
    assert await balance(p, CUSTOMER) == Decimal("0")
    assert await p.pay.confirm_open(now=later, back=CATCH_UP) == 1
    assert await balance(p, CUSTOMER) == Decimal("50.00")
    assert await p.pay.confirm_open(now=later, back=CATCH_UP) == 0  # paid: once

    other = await open_invoice(p, amount="20")
    await web.pay(p.pay, other, VALID_FORM)
    p.edfa.statuses[f"{other}-1"] = {"status": "PAID", "amount": 20}

    class Ctx:
        application = p.app

    await missed_payments_job(Ctx())  # the job itself, as the scheduler runs it
    assert await balance(p, CUSTOMER) == Decimal("70.00")


async def test_status_answers_in_either_shape():
    """EdfaPay documents two ways to ask: the checkout status (PAID / FAILED /
    ACTIVE, the order's amount) and the transaction search (paymentStatus and
    transactionStatus per transaction). Both are understood."""
    from bot.edfapay import EdfaPay

    answers = {}

    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": 200, "message": "Success",
                                         "data": answers[request.url.params["orderId"]]})

    g = EdfaPay("k", "s", transport=httpx.MockTransport(handle))
    answers["a-1"] = {"status": "PAID", "order": {"number": "a-1", "amount": 50}, "transactionId": "t1"}
    answers["b-1"] = {"content": [{"orderId": "b-1", "amount": "25.00", "transactionId": "t2",
                                   "paymentStatus": "APPROVED", "transactionStatus": "SUCCESS"}]}
    answers["c-1"] = {"content": [{"orderId": "c-1", "amount": "25.00", "paymentStatus": "DECLINED",
                                   "transactionStatus": "FAILED", "declineReason": "Card frozen"}]}
    answers["d-1"] = {"content": [{"orderId": "zzz", "amount": "25.00", "paymentStatus": "APPROVED"}]}
    answers["e-1"] = {"status": "ACTIVE", "order": {"number": "e-1", "amount": 50}}
    assert await g.status("a-1") == {"status": "PAID", "amount": Decimal("50.00"), "txn": "t1", "reason": ""}
    assert await g.status("b-1") == {"status": "PAID", "amount": Decimal("25.00"), "txn": "t2", "reason": ""}
    assert (await g.status("c-1"))["status"] == "FAILED" and (await g.status("c-1"))["reason"] == "Card frozen"
    assert await g.status("d-1") is None  # someone else's order: never counted as ours
    assert (await g.status("e-1"))["status"] == "ACTIVE"
    await g.aclose()


async def test_a_capture_never_credits(p):
    tid = await open_invoice(p)
    await web.pay(p.pay, tid, VALID_FORM)
    raw, sig = signed(f"{tid}-1", kind="CAPTURE", txn="cap-1")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "refund"
    assert await balance(p, CUSTOMER) == Decimal("0")



async def test_a_declined_try_is_not_asked_about_every_minute(p):
    tid = await open_invoice(p)
    await web.pay(p.pay, tid, VALID_FORM)
    p.edfa.statuses[f"{tid}-1"] = {"status": "FAILED", "amount": 50, "reason": "Declined"}
    await p.pay.confirm_open()
    asked = len(p.edfa.asked)
    p.pay._asked.clear()
    await p.pay.confirm_open()  # a minute later: known declined, not asked again
    assert len(p.edfa.asked) == asked
    await web.pay(p.pay, tid, VALID_FORM)  # a new try: asked about again
    p.pay._asked.clear()
    await p.pay.confirm_open()
    assert f"{tid}-2" in p.edfa.asked[asked:]
