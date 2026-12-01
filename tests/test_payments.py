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

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["X-API-KEY"] == "key-test"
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
            edfapay_api_key="key-test", edfapay_webhook_secret=WH_SECRET)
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


async def open_invoice(h, amount="50") -> str:
    await h.text(CUSTOMER, "/start")
    await h.press(CUSTOMER, f"y:a:{amount}")
    button = next(b for b in h.tg.last_buttons(CUSTOMER) if b.get("url"))
    assert button["text"] == "💳 ادفع الآن"
    assert button["url"].startswith(f"{BASE}/p/")
    return button["url"].rsplit("/", 1)[-1]


VALID_FORM = {"name": "محمد الرشيد", "phone": "0501234567", "agree_terms": "1", "agree_refund": "1"}


async def test_topup_menu_offers_online_payment(p):
    await p.text(CUSTOMER, "/start")
    await p.press(CUSTOMER, "m:top")
    text = p.tg.last_text(CUSTOMER)
    assert "ادفع أونلاين" in text and "Apple Pay" in text
    data = [b["callback_data"] for b in p.tg.last_buttons(CUSTOMER)]
    assert data[:5] == ["y:a:20", "y:a:50", "y:a:100", "y:o", "y:m"]
    await p.press(CUSTOMER, "y:m")
    assert "طرق دفع أخرى" in p.tg.last_text(CUSTOMER) and "USDT" in p.tg.last_text(CUSTOMER)


async def test_invoice_page_payment_and_notice_credit_once(p):
    tid = await open_invoice(p)
    msg = p.tg.last_text(CUSTOMER)
    assert "فاتورة شحن رصيد" in msg and "بطاقة رصيد 50" in msg and "30 دقيقة" in msg

    page = await web.invoice(p.pay, tid)
    assert page.status == 200
    assert "بطاقة رصيد 50" in page.body and "إتمام الدفع" in page.body and "/terms" in page.body

    bad = await web.pay(p.pay, tid, {**VALID_FORM, "phone": "123"})
    assert bad.status == 400 and "رقم جوال صحيح" in bad.body
    unagreed = await web.pay(p.pay, tid, {**VALID_FORM, "agree_refund": ""})
    assert unagreed.status == 400 and "وافق على الشروط" in unagreed.body
    assert p.edfa.bodies == []

    go = await web.pay(p.pay, tid, VALID_FORM)
    assert go.status == 303 and go.location == PAY_URL
    sent = p.edfa.bodies[-1]
    assert sent["orderId"] == f"{tid}-1"
    assert sent["amount"] == 50.0 and sent["currency"] == "SAR"
    assert sent["customerDetails"] == {"name": "محمد الرشيد", "phone": "+966501234567",
                                       "email": f"tg{CUSTOMER}@bot.example.com"}
    assert sent["successUrl"] == f"{BASE}/p/{tid}/done?r=ok"
    item = sent["invoice"]["lineItems"][0]
    assert item["sku"] == "بطاقة رصيد 50" and item["quantity"] == 1 and item["total"] == 50.0

    waiting = await web.done(p.pay, tid, "ok")
    assert "جاري التأكيد" in waiting.body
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

    assert "تم شحن محفظتك" in (await web.done(p.pay, tid, "ok")).body
    assert json.loads((await web.state(p.pay, tid)).body) == {"status": "paid", "amount": "50.00"}
    assert "تم شحن محفظتك" in (await web.pay(p.pay, tid, VALID_FORM)).body
    assert len(p.edfa.bodies) == 1

    # The next invoice page already knows the name and phone.
    tid2 = await open_invoice(p, "20")
    page2 = await web.invoice(p.pay, tid2)
    assert 'value="محمد الرشيد"' in page2.body and 'value="0501234567"' in page2.body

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
    failed = await web.done(p.pay, tid, "fail")
    assert "لم تكتمل" in failed.body and f"/p/{tid}" in failed.body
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
    tid = await open_invoice(p)  # the menu message (id 1) became the invoice
    await web.pay(p.pay, tid, VALID_FORM)
    raw, sig = signed(f"{tid}-1")
    assert (await p.pay.handle_notice(raw, sig))[1]["result"] == "paid"
    edit = _edits(p, CUSTOMER, 1)[-1]
    assert "✅ <b>مدفوعة</b>" in edit["text"] and "بطاقة رصيد 50" in edit["text"]
    assert not any(b.get("url") for b in _buttons(edit))
    assert "تم شحن محفظتك" in p.tg.last_text(CUSTOMER)  # the news comes below it
    assert await p.pay.close_expired(utcnow() + timedelta(hours=1)) == 0  # paid stays paid


async def test_invoice_message_says_expired_and_paid_if_money_comes_late(p):
    tid = await open_invoice(p)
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

    # A typed amount sends a new invoice message; that one is remembered too.
    await p.press(CUSTOMER, "y:o")
    await p.text(CUSTOMER, "75")
    typed = next(t for t in await p.svc.repo.recent_topups(5) if t.amount == Decimal("75"))
    assert typed.message is not None and typed.message[0] == CUSTOMER and typed.message[1] != 1


async def test_owner_invoices_list(p):
    tid = await open_invoice(p)  # 50, paid
    await web.pay(p.pay, tid, VALID_FORM)
    raw, sig = signed(f"{tid}-1")
    await p.pay.handle_notice(raw, sig)
    await open_invoice(p, "20")  # left open
    await p.text(OWNER, "/start")
    await p.press(OWNER, "y:a:100")  # the owner's own invoice is not counted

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


async def test_typed_amount_and_limits(p):
    await p.text(CUSTOMER, "/start")
    await p.press(CUSTOMER, "y:o")
    assert "من 10 ر.س إلى 150 ر.س" in p.tg.last_text(CUSTOMER)
    for typed, expected in (("abc", "مبلغ غير صالح"), ("5", "أقل مبلغ"), ("151", "أعلى مبلغ للفاتورة 150")):
        await p.text(CUSTOMER, typed)
        assert expected in p.tg.last_text(CUSTOMER)
    await p.text(CUSTOMER, "75")
    assert "بطاقة رصيد 75" in p.tg.last_text(CUSTOMER)
    await p.press(CUSTOMER, "y:a:500")  # not offered, typed into the button data
    assert "من 10 ر.س إلى 150 ر.س" in p.tg.last_text(CUSTOMER)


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

    await p.text(CUSTOMER, "/start")
    await p.press(CUSTOMER, "m:top")
    data = [b["callback_data"] for b in p.tg.last_buttons(CUSTOMER)]
    assert "y:a:20" in data and "y:a:100" in data

    tid = await open_invoice(p, "100")
    await p.press(OWNER, "a:yl")
    assert "بانتظار الدفع" in p.tg.last_text(OWNER) and "100 ر.س" in p.tg.last_text(OWNER)
    assert tid

    await p.press(OWNER, "a:yt")
    assert "🔴 متوقف" in p.tg.last_text(OWNER)
    await p.press(CUSTOMER, "m:top")
    assert "يدوي" in p.tg.last_text(CUSTOMER)
    await p.press(CUSTOMER, "y:a:50")
    assert any("متوقف" in a["text"] for a in p.tg.alerts())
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
