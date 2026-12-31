"""Log In With Telegram: the id_token is only trusted after the signature,
issuer, audience, expiry and nonce check out, the state works once and only in
the browser that started, and the owner panel stays owners-only."""
from __future__ import annotations

import base64
import dataclasses
import hashlib
import hmac
import html
import json
import re
import time
from decimal import Decimal
from urllib.parse import parse_qs, urlencode, urlparse
from xml.etree import ElementTree

import httpx
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from tornado.httpclient import AsyncHTTPClient
from tornado.httpserver import HTTPServer
from tornado.testing import bind_unused_port

from bot import web
from bot.g4s import G4SClient
from bot.main import build_app
from bot.tglogin import ISSUER, TelegramLogin, safe_next
from tests.test_bot_flow import CUSTOMER, OWNER
from tests.test_payments import BASE, PayHarness


class StoreHarness(PayHarness):
    """PayHarness with the web store on."""

    def __init__(self):
        super().__init__()
        self.settings = dataclasses.replace(self.settings, web_store=True)
        self.app = build_app(self.settings, store=self.store,
                             api=G4SClient("test-token", transport=self.g4s.transport()),
                             request=self.tg, pay_transport=self.edfa.transport())

CLIENT_ID = "123"
SECRET = "client-secret-test"
NEWCOMER = 333333333


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


class FakeTelegram:
    def __init__(self):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.codes: dict[str, dict] = {}  # code -> claims to sign
        self.tamper: dict = {}  # override claims / {"key": other}
        self.token_calls = 0

    def jwk(self) -> dict:
        n = self.key.public_key().public_numbers()
        return {"kty": "RSA", "kid": "k1", "alg": "RS256", "use": "sig",
                "n": b64(n.n.to_bytes((n.n.bit_length() + 7) // 8, "big")),
                "e": b64(n.e.to_bytes(3, "big"))}

    def sign(self, claims: dict) -> str:
        head = b64(json.dumps({"alg": "RS256", "kid": "k1", "typ": "JWT"}).encode())
        body = b64(json.dumps(claims).encode())
        key = self.tamper.get("key", self.key)
        sig = key.sign(f"{head}.{body}".encode(), padding.PKCS1v15(), hashes.SHA256())
        return f"{head}.{body}.{b64(sig)}"

    def approve(self, auth_url: str, telegram_id: int, name="Sara", username="sara") -> str:
        """The user taps Accept on oauth.telegram.org: returns the callback query."""
        q = {k: v[0] for k, v in parse_qs(urlparse(auth_url).query).items()}
        assert q["client_id"] == CLIENT_ID and q["response_type"] == "code"
        assert q["redirect_uri"] == f"{BASE}/auth/telegram" and q["code_challenge_method"] == "S256"
        assert q["scope"].split()[0] == "openid"
        code = f"code{len(self.codes)}"
        self.codes[code] = {"challenge": q["code_challenge"], "claims": {
            "iss": ISSUER, "aud": CLIENT_ID, "sub": str(telegram_id), "id": telegram_id,
            "name": name, "preferred_username": username, "nonce": q["nonce"],
            "iat": int(time.time()), "exp": int(time.time()) + 300}}
        return urlencode({"code": code, "state": q["state"]})

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/.well-known/jwks.json":
            return httpx.Response(200, json={"keys": [self.jwk()]})
        assert request.url.path == "/token" and request.method == "POST"
        self.token_calls += 1
        expected = "Basic " + base64.b64encode(f"{CLIENT_ID}:{SECRET}".encode()).decode()
        if request.headers.get("authorization") != expected:
            return httpx.Response(401, json={"error": "invalid_client"})
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        issued = self.codes.pop(form.get("code", ""), None)
        if (issued is None or form.get("grant_type") != "authorization_code"
                or b64(hashlib.sha256(form["code_verifier"].encode()).digest()) != issued["challenge"]):
            return httpx.Response(400, json={"error": "invalid_grant"})
        claims = {**issued["claims"], **{k: v for k, v in self.tamper.items() if k != "key"}}
        return httpx.Response(200, json={"access_token": "at", "token_type": "Bearer",
                                         "id_token": self.sign(claims)})


class Site:
    def __init__(self, h: PayHarness, fake: FakeTelegram):
        self.h = h
        self.login = TelegramLogin(CLIENT_ID, SECRET, f"{BASE}/auth/telegram", h.svc.repo,
                                   bot_id="123", transport=httpx.MockTransport(fake.handler))
        shop, admin = h.app.bot_data["shop"], h.app.bot_data["admin"]
        shop.tg_login = admin.tg_login = True
        sock, port = bind_unused_port()
        self.server = HTTPServer(web.make_web_app(h.app, h.pay, "tg/tgsecret", "tgsecret",
                                                  shop=shop, admin=admin, tglogin=self.login))
        self.server.add_sockets([sock])
        self.url = f"http://127.0.0.1:{port}"
        self.client = AsyncHTTPClient()

    async def get(self, path: str, cookie: str = ""):
        return await self.client.fetch(self.url + path, headers={"Cookie": cookie} if cookie else {},
                                       follow_redirects=False, raise_error=False)

    async def start(self, query: str = "") -> tuple[str, str]:
        r = await self.get("/auth/telegram/start" + query)
        assert r.code == 302 and r.headers["Location"].startswith(f"{ISSUER}/auth?")
        cookie = r.headers["Set-Cookie"]
        assert "HttpOnly" in cookie and "Secure" in cookie and "Path=/auth/telegram" in cookie
        return r.headers["Location"], cookie.split(";")[0]


def cookie_of(r, name: str) -> str:
    for c in r.headers.get_list("Set-Cookie"):
        if c.startswith(name + "=") and not c.startswith(name + '=""'):
            return c.split(";")[0]
    return ""


@pytest.fixture
async def env():
    h = StoreHarness()
    await h.app.initialize()
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, "/start")
    fake = FakeTelegram()
    s = Site(h, fake)
    yield s, fake
    s.server.stop()
    await s.login.aclose()
    await h.app.shutdown()


async def test_store_login_with_telegram(env):
    site, fake = env
    page = (await site.get("/login")).body.decode()
    assert "دخول عبر تيليجرام" not in page and "/auth/telegram/start" not in page  # removed from the store
    assert 'data-step="id"' in page

    auth, state = await site.start("?next=/orders")
    r = await site.get("/auth/telegram?" + fake.approve(auth, CUSTOMER), state)
    assert r.code == 302 and r.headers["Location"] == "/orders"
    session = cookie_of(r, "trs")
    assert session
    assert (await site.get("/orders", session)).code == 200
    assert "عبر تيليجرام" in site.h.tg.last_text(CUSTOMER)

    # Someone new gets an account, same as /start in the bot.
    auth, state = await site.start()
    r = await site.get("/auth/telegram?" + fake.approve(auth, NEWCOMER, "Ali", "ali"), state)
    assert r.code == 302 and r.headers["Location"] == "/" and cookie_of(r, "trs")
    assert await site.h.svc.repo.get_user(NEWCOMER) is not None

    # Somewhere else after sign-in? Only this site.
    auth, state = await site.start("?next=//evil.example")
    r = await site.get("/auth/telegram?" + fake.approve(auth, CUSTOMER), state)
    assert r.headers["Location"] == "/"
    assert safe_next("/\\evil") == "/" and safe_next("https://evil") == "/" and safe_next("/cart") == "/cart"


async def test_login_cannot_be_replayed_or_planted(env):
    site, fake = env
    auth, state = await site.start()
    query = fake.approve(auth, CUSTOMER)
    # Another browser (no state cookie, or someone else's) can't finish it.
    assert (await site.get("/auth/telegram?" + query)).code == 400
    _, other = await site.start()
    assert (await site.get("/auth/telegram?" + query, other)).code == 400
    # The state was used up by those tries? No: only a matching browser claims it.
    r = await site.get("/auth/telegram?" + query, state)
    assert r.code == 302 and cookie_of(r, "trs")
    # Used once only.
    r = await site.get("/auth/telegram?" + query, state)
    assert r.code == 400 and not cookie_of(r, "trs")
    # Cancelled on Telegram.
    r = await site.get("/auth/telegram?error=access_denied&state=x", state)
    assert r.code == 400 and "ألغيت" in r.body.decode()


@pytest.mark.parametrize("tamper", [
    {"key": "other"}, {"iss": "https://evil.example"}, {"aud": "999"},
    {"exp": int(time.time()) - 3600}, {"nonce": "not-the-nonce"},
])
async def test_forged_tokens_are_refused(env, tamper):
    site, fake = env
    fake.tamper = {k: (fake.other if v == "other" else v) for k, v in tamper.items()}
    auth, state = await site.start()
    r = await site.get("/auth/telegram?" + fake.approve(auth, CUSTOMER), state)
    assert r.code == 400 and not cookie_of(r, "trs")
    assert "ما قدرنا نتأكد" in r.body.decode()


async def test_banned_account_stays_out(env):
    site, fake = env
    await site.h.svc.repo.set_banned(CUSTOMER, True)
    auth, state = await site.start()
    r = await site.get("/auth/telegram?" + fake.approve(auth, CUSTOMER), state)
    assert r.code == 403 and not cookie_of(r, "trs") and "موقوف" in r.body.decode()


async def test_owner_panel_with_telegram(env):
    site, fake = env
    page = (await site.get("/admin/login")).body.decode()
    assert 'href="/auth/telegram/start?to=admin"' in page

    auth, state = await site.start("?to=admin")
    r = await site.get("/auth/telegram?" + fake.approve(auth, CUSTOMER), state)
    assert r.code == 403 and not cookie_of(r, "tra")  # customers can't

    auth, state = await site.start("?to=admin")
    r = await site.get("/auth/telegram?" + fake.approve(auth, OWNER), state)
    assert r.code == 200 and 'url=/admin"' in r.body.decode()
    panel = cookie_of(r, "tra")
    assert "SameSite=Strict" in [c for c in r.headers.get_list("Set-Cookie") if c.startswith("tra=")][0]
    home = await site.get("/admin", panel)
    assert home.code == 200 and "لوحة المالك" in home.body.decode()
    assert "دخلت لوحة المالك" in site.h.tg.last_text(OWNER)


async def test_buttons_hidden_without_telegram_login():
    h = StoreHarness()
    await h.app.initialize()
    try:
        app = web.make_web_app(h.app, h.pay, "tg/tgsecret", "tgsecret",
                               shop=h.app.bot_data["shop"], admin=h.app.bot_data["admin"])
        paths = [rule.matcher.regex.pattern for rule in app.wildcard_router.rules]
        assert not any("auth/telegram" in p for p in paths)
        assert not getattr(h.app.bot_data["shop"], "tg_login", False)
    finally:
        await h.app.shutdown()


# --- sign-in buttons inside the bot (login_url) -----------------------------------------------
BOT_TOKEN = "123:TEST"


def tapped(telegram_id: int, age: int = 0, token: str = BOT_TOKEN, **extra) -> str:
    """The query Telegram adds to a login_url link when someone taps the button."""
    fields = {"id": str(telegram_id), "first_name": "Sara", "username": "sara",
              "auth_date": str(int(time.time()) - age), **extra}
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hashlib.sha256(token.encode()).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


@pytest.fixture(autouse=True)
def _login_buttons_on():
    from bot.handlers import common
    common._login_url["ok"] = True
    yield
    common._login_url["ok"] = True


async def test_store_button_in_the_bot_signs_in(env):
    site, _ = env
    h = site.h
    await h.text(CUSTOMER, "/start")
    [store] = [b for b in h.tg.last_buttons(CUSTOMER) if "المتجر" in b["text"]]
    assert store["login_url"]["url"] == f"{BASE}/auth/tg/shop" and "url" not in store

    before = len(h.tg.sent(CUSTOMER))
    query = tapped(CUSTOMER)
    r = await site.get("/auth/tg/shop?" + query)
    assert r.code == 302 and r.headers["Location"] == "/"
    session = cookie_of(r, "trs")
    assert session and (await site.get("/orders", session)).code == 200
    assert len(h.tg.sent(CUSTOMER)) == before  # no "was this you?" for the bot's own button

    # The same link again (copied, shared, from history): back to the normal sign-in.
    r = await site.get("/auth/tg/shop?" + query)
    assert r.code == 302 and r.headers["Location"] == "/login" and not cookie_of(r, "trs")
    # Forged, signed by another bot, or old.
    for bad in (query.replace("sara", "evil"), tapped(CUSTOMER, token="456:OTHER"),
                tapped(CUSTOMER, age=3600), "id=1"):
        r = await site.get("/auth/tg/shop?" + bad)
        assert r.headers["Location"] == "/login" and not cookie_of(r, "trs")
    # Tapping again while signed in keeps the same session.
    r = await site.get("/auth/tg/shop?" + tapped(CUSTOMER, last_name="A"), session)
    assert r.headers["Location"] == "/" and not cookie_of(r, "trs")


async def test_owner_panel_button_in_the_bot(env):
    site, _ = env
    h = site.h
    await h.text(OWNER, "/admin")
    [web_btn] = [b for b in h.tg.last_buttons(OWNER) if "على الموقع" in b["text"]]
    assert web_btn["login_url"]["url"] == f"{BASE}/auth/tg/admin"

    r = await site.get("/auth/tg/admin?" + tapped(CUSTOMER))
    assert r.code == 403 and not cookie_of(r, "tra")
    r = await site.get("/auth/tg/admin?" + tapped(OWNER))
    assert r.code == 200 and 'url=/admin"' in r.body.decode()
    panel = cookie_of(r, "tra")
    assert (await site.get("/admin", panel)).code == 200
    assert "دخلت لوحة المالك" in h.tg.last_text(OWNER)


async def test_buttons_become_links_if_telegram_refuses(env, monkeypatch):
    from telegram.error import BadRequest
    site, _ = env
    h = site.h
    real = h.tg.do_request

    async def no_domain(url, method, request_data=None, **kw):
        markup = (request_data.parameters if request_data else {}).get("reply_markup") or {}
        if any("login_url" in b for row in markup.get("inline_keyboard", []) for b in row):
            raise BadRequest("Bad Request: BOT_DOMAIN_INVALID")
        return await real(url, method, request_data, **kw)

    monkeypatch.setattr(h.tg, "do_request", no_domain)
    await h.text(CUSTOMER, "/start")
    [store] = [b for b in h.tg.last_buttons(CUSTOMER) if "المتجر" in b["text"]]
    assert store["url"] == f"{BASE}/auth/tg/shop"
    await h.text(OWNER, "/admin")  # later menus go straight to plain links
    [web_btn] = [b for b in h.tg.last_buttons(OWNER) if "على الموقع" in b["text"]]
    assert web_btn["url"] == f"{BASE}/auth/tg/admin"
    # A plain link (no Telegram details) lands on the normal sign-in.
    assert (await site.get("/auth/tg/shop")).headers["Location"] == "/login"


async def test_tab_icon(env, monkeypatch):
    site, _ = env
    r = await site.get("/favicon.ico")
    assert r.code == 200 and r.headers["Content-Type"] == "image/svg+xml"
    assert b"<svg" in r.body and b">BO<" in r.body  # the bot's name in tests is "Bot"
    assert 'rel="icon" href="/icon.svg"' in (await site.get("/login")).body.decode()

    monkeypatch.setattr(type(site.h.pay), "store_name", "TRPAY UC")  # the logo's coin, a valid drawing
    r = await site.get("/icon.svg")
    root = ElementTree.fromstring(r.body)
    assert r.headers["Content-Type"] == "image/svg+xml" and root.tag.endswith("svg") and b"<text" not in r.body
    ids = {e.get("id") for e in root.iter() if e.get("id")}
    assert set(re.findall(r'(?:url\(|href=")#(\w+)', r.body.decode())) <= ids  # every colour and shape it uses is there


async def test_receipt_orders_page_and_stock_limit(env):
    """The web store: no more in the cart than there are codes; after paying, a
    receipt with the customer, the time, each product, the code and the total."""
    site, _ = env
    h = site.h
    get = site.get
    shop = h.app.bot_data["shop"]
    await h.text(CUSTOMER, "/start")
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("100"), "owner_credit")
    pid = await h.svc.catalog.own.create("بطاقة آيتونز 10$", "بطاقات آيتونز", Decimal("40"), Decimal("0"), "instant", [])
    await h.svc.catalog.own.add_codes(pid, "ITUNES-AAA")
    user = await h.svc.repo.get_user(CUSTOMER)

    two = [{"pid": pid, "qty": 1, "values": []}, {"pid": pid, "qty": 1, "values": []}]
    quote = await shop.quote(two)
    assert [e["message"] for e in quote.errors] == ["الكمية المتوفرة 1 فقط"]
    [cat] = [c for c in await shop.categories() if c["name"] == "بطاقات آيتونز"]
    assert cat["products"][0]["stock"] == 1

    cid = "66666666-6666-4666-8666-666666666666"
    one = two[:1]
    result = await shop.checkout(user, one, str((await shop.quote(one)).total), "wallet", cid)
    assert result["state"] == "done" and result["receipt"] == f"/receipt/{cid}"

    r = await get("/auth/tg/shop?" + tapped(CUSTOMER))
    me = cookie_of(r, "trs")
    page = (await get(f"/receipt/{cid}", me)).body.decode()
    assert "شكراً لتسوّقك من" in page and "تم تنفيذ طلبك بنجاح" in page
    number = await h.svc.orders.receipts.number_of("checkout", cid)
    assert len(number) == 12 and number.isdigit()  # a receipt number of its own, not a piece of the ID
    spaced = " ".join(number[i:i + 4] for i in range(0, 12, 4))
    assert "Sara" in page and spaced in page and "#66666666" not in page and "المحفظة" in page
    assert f'href="/v?n={number}"' in page and "أي أحد تعطيه الرقم يقدر" in page and "يتأكد منه</a> لين" in page
    assert "بطاقة آيتونز 10$" in page and "ITUNES-AAA" in page and 'data-copy="ITUNES-AAA"' in page
    assert "40.00" in page
    orders = (await get("/orders", me)).body.decode()
    assert 'class="ocard ocard--link"' in orders and "ITUNES-AAA" in orders

    # Someone else's receipt: not shown.
    await h.text(OWNER, "/start")
    r = await get("/auth/tg/shop?" + tapped(OWNER))
    other = cookie_of(r, "trs")
    assert (await get(f"/receipt/{cid}", other)).headers.get("Location") == "/orders"


async def code_product(h, price: str, count: int = 30) -> int:
    """One of the owner's own products that hands over a code at once (a gift card)."""
    own = h.svc.catalog.own
    pid = await own.create(f"بطاقة {price}", "بطاقات", Decimal(price), Decimal("0"), "instant", [])
    await own.add_codes(pid, "\n".join(f"TR-{price}-{i:04d}" for i in range(count)))
    return pid


async def test_no_balance_codes_anywhere(env):
    """Balance codes are gone: nothing to buy, no box to type one in, no API for it."""
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    assert all(c["name"] != "أكواد الرصيد" for c in await shop.categories())
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    for path in ("/", "/account", "/wallet"):
        r = await site.get(path, me)
        page = r.body.decode()
        assert r.code == 200 and "data-redeem" not in page and "كود رصيد" not in page and "شحن بكود" not in page
    r = await site.client.fetch(site.url + "/api/redeem", method="POST", raise_error=False, body="{}",
                                headers={"Cookie": me, "Content-Type": "application/json",
                                         "X-Requested-With": "tr", "Origin": site.url})
    assert r.code == 404
    assert b'"/api/redeem"' not in (await site.get("/s/app.js")).body  # «شحن أكواد UC» uses /api/redeem/…


async def test_card_payment_for_a_cart_is_not_a_wallet_top_up(env):
    """Paying a cart by card: the card pays the cart, the code is delivered, and
    the customer is not told their wallet was topped up (it was not, in the end)."""
    from tests.test_payments import signed

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    user = await h.svc.repo.get_user(CUSTOMER)
    items = [{"pid": await code_product(h, "25"), "qty": 1, "values": []}]
    cid = "99999999-9999-4999-8999-999999999999"
    result = await shop.checkout(user, items, str((await shop.quote(items)).total), "card", cid)
    tid = result["url"].rsplit("/", 1)[1]
    assert (await h.svc.repo.get_topup(tid)).amount == Decimal("25")
    raw, sig = signed(f"{tid}-1", amount="25.00")
    assert (await h.pay.handle_notice(raw, sig))[1]["result"] == "paid"

    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("0")
    said = "\n".join(m["text"] for m in h.tg.sent(CUSTOMER))
    assert "تم شحن محفظتك" not in said and "تم الدفع بالبطاقة" in said and "طلبك من الموقع" in said
    assert "دفع بالبطاقة لطلب من الموقع" in h.tg.last_text(OWNER) or any(
        "دفع بالبطاقة لطلب من الموقع" in m["text"] for m in h.tg.sent(OWNER))
    [order] = await h.svc.repo.orders_for_user(CUSTOMER, limit=1)
    assert order.status == "accept" and order.replay[0].startswith("TR-")
    await h.press(CUSTOMER, "m:led")
    assert "💳 دفع بالبطاقة" in h.tg.last_text(CUSTOMER) and "شحن إلكتروني" not in h.tg.last_text(CUSTOMER)


async def test_back_from_paying_a_top_up_or_a_cart(env):
    """Back from the payment page: a wallet top-up gets its receipt (after a wait
    while the payment is confirmed); a failed payment goes back where it came
    from, saying nothing was taken, the cart still full, with a retry."""
    from bot import web
    from tests.test_payments import signed

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    user = await h.svc.repo.get_user(CUSTOMER)

    # A wallet top-up, paid.
    tid = (await shop.wallet_topup(user, "50"))["url"].rsplit("/", 1)[1]
    assert (await web.done(h.pay, tid, "ok")).location == f"/topup/{tid}"
    waiting = (await site.get(f"/topup/{tid}", me)).body.decode()
    assert "جاري تأكيد الدفع" in waiting and 'http-equiv="refresh"' in waiting
    raw, sig = signed(f"{tid}-1", amount="50.00")
    await h.pay.handle_notice(raw, sig)
    page = (await site.get(f"/topup/{tid}", me)).body.decode()
    number = await h.svc.orders.receipts.number_of("topup", tid)
    assert "تم شحن محفظتك" in page and "Sara" in page and " ".join(number[i:i + 4] for i in range(0, 12, 4)) in page
    assert "50.00" in page and "رصيدك الحين" in page and "الرجوع للبوت" in page and "refresh" not in page
    assert (await web.done(h.pay, tid, "fail")).location == f"/topup/{tid}"  # paid after all: the receipt
    other = cookie_of(await site.get("/auth/tg/shop?" + tapped(OWNER)), "trs")
    assert (await site.get(f"/topup/{tid}", other)).headers["Location"] == "/wallet"  # not theirs

    # A wallet top-up that failed: back to the top-up page.
    tid2 = (await shop.wallet_topup(user, "20"))["url"].rsplit("/", 1)[1]
    assert (await web.done(h.pay, tid2, "fail")).location == f"/wallet?failed={tid2}"
    wallet = (await site.get(f"/wallet?failed={tid2}", me)).body.decode()
    assert "ما تمت عملية الدفع" in wallet and "ما انخصم شي من بطاقتك" in wallet and f'href="/p/{tid2}"' in wallet
    assert "ما تمت عملية الدفع" not in (await site.get(f"/wallet?failed={tid2}", other)).body.decode()

    # A cart paid by card that failed: the cart again, with its items.
    pid = await h.svc.catalog.own.create("بطاقة 5$", "بطاقات", Decimal("20"), Decimal("0"), "instant", [])
    await h.svc.catalog.own.add_codes(pid, "C-1")
    items = [{"pid": pid, "qty": 1, "values": []}]
    user = await h.svc.repo.get_user(CUSTOMER)
    result = await shop.checkout(user, items, str((await shop.quote(items)).total), "card",
                                 "12121212-1212-4212-8212-121212121212")
    assert "url" in result, result
    tid3 = result["url"].rsplit("/", 1)[1]
    assert (await web.done(h.pay, tid3, "fail")).location == f"/cart?failed={tid3}"
    cart = (await site.get(f"/cart?failed={tid3}", me)).body.decode()
    assert "ما تمت عملية الدفع" in cart and "سلتك على حالها" in cart
    assert f'data-restore="[{{&quot;pid&quot;: {pid}, &quot;qty&quot;: 1, &quot;values&quot;: []}}]"' in cart
    assert (await web.done(h.pay, tid3, "ok")).location == "/receipt/12121212-1212-4212-8212-121212121212"


async def test_cart_paid_without_a_notice_is_placed_when_asked(env):
    """A cart paid by card whose notice is lost: back from the payment page the
    store asks EdfaPay, and the order is placed (once)."""
    from bot import web
    from tests.test_payments import VALID_FORM

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    user = await h.svc.repo.get_user(CUSTOMER)
    items = [{"pid": await code_product(h, "10"), "qty": 1, "values": []}]
    cid = "34343434-3434-4434-8434-343434343434"
    tid = (await shop.checkout(user, items, "10", "card", cid))["url"].rsplit("/", 1)[1]
    await web.pay(h.pay, tid, VALID_FORM)
    h.edfa.statuses[f"{tid}-1"] = {"status": "PAID", "amount": 10}
    assert (await web.done(h.pay, tid, "ok")).location == f"/receipt/{cid}"
    [order] = await h.svc.repo.orders_for_user(CUSTOMER, limit=5)
    assert order.status == "accept" and order.replay[0].startswith("TR-")
    assert await h.pay.confirm(tid, force=True)
    assert len(await h.svc.repo.orders_for_user(CUSTOMER, limit=5)) == 1
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("0")


async def test_a_declined_card_ends_the_wait(env):
    """A declined card (a frozen card, say) must not leave the customer on a page
    that waits forever, even when EdfaPay sends them back by the success link:
    the decline (the notice, or EdfaPay when asked) sends them back where they
    came from, saying nothing was taken."""
    from bot import web
    from tests.test_payments import VALID_FORM, signed

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    user = await h.svc.repo.get_user(CUSTOMER)

    # A top-up: EdfaPay answers FAILED when asked; back by the success link.
    tid = (await shop.wallet_topup(user, "50"))["url"].rsplit("/", 1)[1]
    await web.pay(h.pay, tid, VALID_FORM)
    h.edfa.statuses[f"{tid}-1"] = {"status": "FAILED", "amount": 50, "reason": "Card frozen"}
    assert (await web.done(h.pay, tid, "ok")).location == f"/wallet?failed={tid}"
    page = await site.get(f"/topup/{tid}", me)  # the page itself also stops waiting
    assert page.headers["Location"] == f"/wallet?failed={tid}"

    # The notice says declined, EdfaPay not reachable: the page stops waiting all the same.
    tid2 = (await shop.wallet_topup(user, "20"))["url"].rsplit("/", 1)[1]
    await web.pay(h.pay, tid2, VALID_FORM)
    raw, sig = signed(f"{tid2}-1", amount="20.00", status="DECLINED", txn="d-1")
    await h.pay.handle_notice(raw, sig)
    assert (await site.get(f"/topup/{tid2}", me)).headers["Location"] == f"/wallet?failed={tid2}"
    # A new try on the same invoice: the old decline no longer counts.
    await web.pay(h.pay, tid2, VALID_FORM)
    h.pay._asked.clear()
    assert "جاري تأكيد الدفع" in (await site.get(f"/topup/{tid2}", me)).body.decode()

    # A cart: the receipt page sends them back to the cart.
    pid = await h.svc.catalog.own.create("بطاقة", "بطاقات", Decimal("15"), Decimal("0"), "instant", [])
    await h.svc.catalog.own.add_codes(pid, "Z-1")
    items = [{"pid": pid, "qty": 1, "values": []}]
    cid = "56565656-5656-4656-8656-565656565656"
    tid3 = (await shop.checkout(user, items, "15", "card", cid))["url"].rsplit("/", 1)[1]
    await web.pay(h.pay, tid3, VALID_FORM)
    raw, sig = signed(f"{tid3}-1", amount="15.00", status="DECLINED", txn="d-3")
    await h.pay.handle_notice(raw, sig)
    assert (await site.get(f"/receipt/{cid}", me)).headers["Location"] == f"/cart?failed={tid3}"
    assert "سلتك على حالها" in (await site.get(f"/cart?failed={tid3}", me)).body.decode()
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("0")


async def test_the_activity_log(env, caplog):
    """Everything shows in the server log, one line each, without secrets: no
    query strings (login tokens), no typed text (player IDs, codes)."""
    import logging

    site, _ = env
    h = site.h
    caplog.set_level(logging.INFO, logger="activity")
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    await site.get("/games?q=secret-token", me)
    await site.get("/s/app.css")
    lines = [r.getMessage() for r in caplog.records if r.name == "activity"]
    assert any(line.startswith("web 200 GET /games ") and f"user={CUSTOMER}" in line for line in lines)
    assert not any("secret-token" in line or "hash=" in line for line in lines)
    assert not any("/s/app.css" in line for line in lines)  # assets only when they fail
    assert any(line.startswith(f"act user={CUSTOMER} web_login") for line in lines)

    caplog.clear()
    await h.press(CUSTOMER, "m:bal")
    await h.text(CUSTOMER, "TR-ABCD-EFGH-JKLM")
    await h.text(CUSTOMER, "💰 رصيدي")
    lines = [r.getMessage() for r in caplog.records if r.name == "activity"]
    assert f"bot user={CUSTOMER} button m:bal" in lines
    assert f"bot user={CUSTOMER} text (17 chars)" in lines and not any("TR-ABCD" in line for line in lines)
    assert f"bot user={CUSTOMER} menu 💰 رصيدي" in lines


async def test_back_button_onto_the_pay_address_shows_the_invoice(env):
    site, _ = env
    r = await site.get("/p/008b48ba953b95c30965b07e031d2a77/pay")
    assert r.code == 303 and r.headers["Location"] == "/p/008b48ba953b95c30965b07e031d2a77"


async def test_my_orders_ten_at_a_time_and_each_order_page(env):
    """«طلباتي»: the newest 10, then «تحميل المزيد» adds 10 at a time (the newest
    first, even with many orders); each card opens its order's page, which only
    its owner can see; «حسابي» no longer lists the recent movements."""
    import json as _json
    import re


    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    await h.svc.repo.adjust_balance(OWNER, Decimal("600"), "owner_credit")
    items = [{"pid": await code_product(h, "10"), "qty": 1, "values": []}]
    for i in range(25):
        user = await h.svc.repo.get_user(OWNER)
        result = await shop.checkout(user, items, "10", "wallet", f"{i:08d}-0000-4000-8000-000000000000")
        assert result["state"] == "done"
    everything = await h.svc.repo.latest_orders_by_hash(h.svc.repo.user_hash(OWNER), limit=100)
    assert len(everything) == 25
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(OWNER)), "trs")

    page = (await site.get("/orders", me)).body.decode()
    shown = re.findall(r'data-href="/order/([0-9a-f-]{36})"', page)
    assert shown == [o.uuid for o in everything[:10]]  # the newest 10, newest first
    assert 'data-more-orders="10"' in page and "تحميل المزيد" in page

    async def more(offset, cookie=me):
        r = await site.client.fetch(site.url + "/api/orders", method="POST", raise_error=False,
                                    body=_json.dumps({"offset": offset}),
                                    headers={"Cookie": cookie, "Content-Type": "application/json",
                                             "X-Requested-With": "tr", "Origin": site.url})
        return r.code, _json.loads(r.body)

    code, d = await more(10)
    assert code == 200 and d["count"] == 10 and d["more"] is True
    assert re.findall(r'data-href="/order/([0-9a-f-]{36})"', d["html"]) == [o.uuid for o in everything[10:20]]
    code, d = await more(20)
    assert d["count"] == 5 and d["more"] is False  # the button goes away
    assert (await more(0, ""))[0] == 401

    # Each order's own page, in the receipt's design.
    newest = everything[0]
    page = (await site.get(f"/order/{newest.uuid}", me)).body.decode()
    assert "شكراً لتسوّقك من" in page and newest.replay[0] in page and "المحفظة" in page
    number = (await h.svc.repo.get_order(newest.uuid)).receipt_no  # an order of its own: its own number
    assert len(number) == 12 and " ".join(number[i:i + 4] for i in range(0, 12, 4)) in page
    other = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    assert (await site.get(f"/order/{newest.uuid}", other)).headers["Location"] == "/orders"

    account = (await site.get("/account", me)).body.decode()
    assert "آخر الحركات" not in account and 'href="/orders"' in account
    listing = (await site.get("/orders", me)).body.decode()
    assert 'class="btn btn--sm page__act" href="/v"' in listing  # check a receipt, beside the title


async def test_an_order_paid_by_card_says_so_on_its_page(env):
    from bot import web
    from tests.test_payments import VALID_FORM, signed

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    user = await h.svc.repo.get_user(CUSTOMER)
    items = [{"pid": await code_product(h, "10"), "qty": 1, "values": []}]
    tid = (await shop.checkout(user, items, "10", "card", "78787878-7878-4878-8878-787878787878"))["url"].rsplit("/", 1)[1]
    await web.pay(h.pay, tid, VALID_FORM)
    raw, sig = signed(f"{tid}-1", amount="10.00")
    await h.pay.handle_notice(raw, sig)
    [order] = await h.svc.repo.orders_for_user(CUSTOMER, limit=1)
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    page = (await site.get(f"/order/{order.uuid}", me)).body.decode()
    assert "بطاقة" in page and "<h1>تم تنفيذ طلبك</h1>" in page and "شكراً لتسوّقك" in page


async def test_an_older_card_order_still_shows_card(env):
    """An order paid by card before orders kept their checkout: its page still
    finds how it was paid (from the receipts)."""
    from bot import web
    from bot.repo import ORDERS
    from tests.test_payments import VALID_FORM, signed

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    user = await h.svc.repo.get_user(CUSTOMER)
    items = [{"pid": await code_product(h, "10"), "qty": 1, "values": []}]
    tid = (await shop.checkout(user, items, "10", "card", "89898989-8989-4989-8989-898989898989"))["url"].rsplit("/", 1)[1]
    await web.pay(h.pay, tid, VALID_FORM)
    raw, sig = signed(f"{tid}-1", amount="10.00")
    await h.pay.handle_notice(raw, sig)
    [order] = await h.svc.repo.orders_for_user(CUSTOMER, limit=1)
    doc = await h.svc.repo.store.get(ORDERS, order.uuid)
    doc.pop("checkout_id")
    await h.svc.repo.store.set(ORDERS, order.uuid, doc)  # as it was before
    assert (await shop.my_order(order.uuid, user))[1] == "card"
    assert (await h.svc.repo.store.get(ORDERS, order.uuid))["checkout_id"] == "89898989-8989-4989-8989-898989898989"


async def test_game_page_wording_follows_the_kind_of_product(env):
    """A top-up asks for the player ID; a code asks for nothing and says where it shows;
    a service keeps the owner's own field names and says it starts after paying."""
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    code = await h.svc.catalog.own.create("بطاقة 10", "خدمات", Decimal("40"), Decimal("0"), "instant", [])
    await h.svc.catalog.own.add_codes(code, "CODE-AAA")
    service = await h.svc.catalog.own.create("تنين ماكس", "خدمات", Decimal("99"), Decimal("0"), "manual", ["يوزرك في اللعبة"])
    [cat] = [c for c in await shop.categories() if c["name"] == "خدمات"]
    assert {p["id"]: p["delivery"] for p in cat["products"]} == {code: "code", service: "service"}
    provider = [p for p in await h.svc.catalog.all_products() if p.id < code]
    assert {await shop.delivery_of(p) for p in provider if p.params} == {"id"}

    page = (await site.get(f"/i/{code}")).body.decode()
    assert '<p class="hint" data-show-for="code">' in page and "الكود يطلع لك مباشرة بعد الدفع" in page
    assert '<span class="tag" data-show-for="code">' in page and 'data-show-for="service" hidden' in page
    assert "تأكد من الآيدي" not in page and 'class="card is-bare"' in page

    page = (await site.get(f"/i/{service}")).body.decode()
    assert '<p class="hint" data-show-for="service">' in page and "نبدأ طلبك بعد الدفع" in page
    assert 'placeholder="يوزرك في اللعبة"' in page and "5123456789" not in page and "is-bare" not in page


async def test_quantity_and_details_on_the_game_page(env):
    """An own product sold by quantity: the page offers 1 up to the codes left, the cart
    cannot ask for more, and each pack has its details sheet."""
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    pid = await h.svc.catalog.own.create("كود هدية", "هدايا", Decimal("25"), Decimal("0"), "instant", [], max_qty=5)
    await h.svc.catalog.own.add_codes(pid, "G1\nG2\nG3")
    [cat] = [c for c in await shop.categories() if c["name"] == "هدايا"]
    info = cat["products"][0]
    assert info["qty_kind"] == "range" and info["qty_max"] == 3  # 5 allowed, 3 left
    quote = await shop.quote([{"pid": pid, "qty": 4, "values": []}])
    assert quote.errors and not quote.lines
    quote = await shop.quote([{"pid": pid, "qty": 3, "values": []}])
    assert not quote.errors and quote.total == Decimal("75")

    page = (await site.get(f"/i/{pid}")).body.decode()
    assert f'data-sheet-open="{pid}"' in page and f'<template data-sheet-for="{pid}">' in page
    assert "للوحدة" in page and "المتوفر الحين" in page and "كل كود يطلع في مربع لحاله" in page
    assert 'data-sheet hidden' in page and 'role="dialog"' in page

    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("100"), "owner_credit")
    user = await h.svc.repo.get_user(CUSTOMER)
    cid = "77777777-7777-4777-8777-777777777777"
    items = [{"pid": pid, "qty": 3, "values": []}]
    result = await shop.checkout(user, items, "75.00", "wallet", cid)
    assert result["state"] == "done"
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    receipt = (await site.get(f"/receipt/{cid}", me)).body.decode()
    assert all(f'data-copy="{c}"' in receipt for c in ("G1", "G2", "G3")) and "75.00" in receipt
    assert await h.svc.catalog.own.stock(pid) == 0


async def test_the_login_page_sends_back_to_this_site_only(env):
    """/login?next=…: after signing in, back to a page of this site. //other.site and
    /\\other.site (which browsers read as //other.site) go home instead."""
    site, _ = env
    for bad in ("//evil.example", "/%5Cevil.example", "/%5C%5Cevil.example", "https://evil.example",
                "/%09/evil.example", "/%0A/evil.example"):  # a tab or a newline: browsers drop them
        page = (await site.get(f"/login?next={bad}")).body.decode()
        assert 'data-next="/"' in page, bad
    assert 'data-next="/orders"' in (await site.get("/login?next=/orders")).body.decode()
    js = (await site.get("/s/app.js")).body.decode()
    assert r'location.href = /^\/(?![\/\\])[!-~]*$/.test(n) && n.indexOf("\\") < 0 ? n : "/";' in js
    # a pack put in the cart: the next one starts with empty fields (it may be for someone else)
    assert 'else { clearForm(); closeI(); toast("انضاف للسلة ✓"); }' in js
    # and so does shutting the sheet without adding
    assert 'var cancelI = function () { clearForm(); err.textContent = ""; closeI(); };' in js


def test_limits_and_logs_use_cloudflare_s_ip_not_the_visitor_s_headers():
    """X-Forwarded-For and X-Real-Ip come from the visitor through Render; Cloudflare's
    CF-Connecting-IP can't be set by them. The limits key on it."""
    from types import SimpleNamespace

    from bot.activity import client_ip

    def h(headers, remote="10.0.0.9"):
        return SimpleNamespace(request=SimpleNamespace(headers=headers, remote_ip=remote))

    assert client_ip(h({"CF-Connecting-IP": "203.0.113.7", "X-Real-Ip": "1.2.3.4"})) == "203.0.113.7"
    assert client_ip(h({"X-Real-Ip": "1.2.3.4", "X-Forwarded-For": "5.6.7.8"})) == "10.0.0.9"
    assert client_ip(h({"CF-Connecting-IP": "not an ip"})) == "10.0.0.9"


async def test_the_pubg_page_walks_through_an_order_with_its_real_packs(env):
    """«كذا يوصلك الشحن» sits on the PUBG page only: the 3D phone's script and data, fed with
    the game's real packs and prices (the second pack picked). Never on the home page."""
    site, _ = env
    h = site.h
    own = h.svc.catalog.own
    for amount, price in [(60, "4.50"), (325, "21.00"), (660, "42.00")]:
        await own.create(f"{amount} شدة", "شدات ببجي", Decimal(price), Decimal("0"), "manual", ["ايدي اللاعب"])
    await h.svc.repo.set_products_visible([18], True)
    h.svc.runtime.invalidate()
    page = (await site.get("/")).body.decode()
    assert "data-h3d" not in page and "كذا يوصلك الشحن" not in page and "phone3d.js" not in page
    # the home page: only the games, as the games page's big cards
    games = page.split('<h1 class="page__title">الألعاب</h1>', 1)[1].split("</ul>", 1)[0]
    assert '<ul class="tiles tiles--home"' in games and 'class="tile"' in games and "gicon" not in page
    assert 'class="shelves"' not in page and 'class="tape"' not in page and 'class="bento' not in page
    # what a shared link shows
    assert '<meta name="description" content="اشحن ألعابك من' in page and '<meta property="og:title"' in page
    from bot.catalog import category_key
    pubg = (await site.get(f"/c/{category_key('PUBG Global ID UC')}")).body.decode()
    assert "data-h3d data-search-hide" in pubg and pubg.index("data-h3d") > pubg.index('class="buybar"')
    assert "/s/phone3d.js?v=" in pubg and pubg.count("data-h3d ") == 1 and "كذا يوصلك الشحن" in pubg
    assert "الشحن يتم على نفس الآيدي، لا تخطئ فيه" in pubg  # the plain list, for no WebGL
    cfg = json.loads(html.unescape(pubg.split('data-cfg="', 1)[1].split('"', 1)[0]))
    assert cfg["packs"][cfg["pick"]]["name"] == "UC 60" and cfg["count"] == "60" and cfg["unit"] == "شدة"
    assert cfg["field"] == "ايدي الشحن" and cfg["packs"][0]["price"]
    assert [s[0] for s in cfg["steps"]] == ["اختر الباقة", "اكتب آيديك", "ادفع", "الشحن فوري"]
    mine = (await site.get(f"/c/{category_key('شدات ببجي')}")).body.decode()
    assert "data-h3d" not in mine  # the owner's own packs: no player ID top-up to walk through
    js = await site.get("/s/phone3d.js")
    assert js.code == 200 and b"webgl2" in js.body and b"canSpin" in js.body  # the spin: a mouse only
    game = (await site.get(f"/c/{category_key('شدات ببجي')}")).body.decode()
    assert "3 باقات" in game and 'content="باقات شدات ببجي وأسعارها' in game


def test_dates_and_counts_in_plain_arabic():
    from datetime import datetime, timezone

    from bot.shop_pages import more_word, nice_when, packs_word

    now = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)  # 1:00 PM in Riyadh
    assert nice_when(datetime(2026, 12, 12, 22, 13, tzinfo=timezone.utc), now) == "اليوم، 1:13 ص"
    assert nice_when(datetime(2026, 12, 12, 20, 40, tzinfo=timezone.utc), now) == "أمس، 11:40 م"
    assert nice_when(datetime(2026, 12, 13, 21, 5, tzinfo=timezone.utc), now) == "بكرة، 12:05 ص"
    assert nice_when(datetime(2026, 11, 2, 9, 30, tzinfo=timezone.utc), now) == "2 نوفمبر، 12:30 م"
    assert nice_when(datetime(2025, 3, 1, 6, 0, tzinfo=timezone.utc), now) == "1 مارس 2025، 9:00 ص"
    assert nice_when(None) == ""
    assert [packs_word(n) for n in (1, 2, 3, 10, 11, 25)] == [
        "باقة وحدة", "باقتين", "3 باقات", "10 باقات", "11 باقة", "25 باقة"]
    assert [more_word(n) for n in (1, 2, 5, 12)] == ["باقة ثانية", "باقتين ثانيتين", "باقات ثانية", "باقة ثانية"]


async def test_the_providers_packs_are_cards_with_the_owners_discount(env):
    """On a game page the provider's packs are cards (the number in a tile, how it is
    delivered, the price); the owner's crossed-out price shows with its discount only
    while it is above the real price, and what the customer pays does not change."""
    site, _ = env
    h = site.h
    repo = h.svc.repo
    await repo.set_products_visible([18], True)
    await repo.set_display_name("product", "18", "60 شدة")
    h.svc.runtime.invalidate()
    from bot.catalog import category_key
    key = category_key("PUBG Global ID UC")
    page = (await site.get(f"/c/{key}")).body.decode()
    assert 'class="packs packs--cards"' in page and '<label class="gcard gcard--m gcard--face">' in page
    assert ('<span class="gcard__num" dir="ltr">60</span><span class="gcard__unit" dir="auto">شدة</span>' in page
            and "فوري" in page)  # the unit under the number, in the tile
    assert '<span class="gcard__name"' not in page.split('class="packs packs--cards"', 1)[1].split("</section>", 1)[0]
    assert "gcard__off" not in page and "gcard__was" not in page

    await repo.set_product_was(18, Decimal("2.42"))
    h.svc.runtime.invalidate()
    page = (await site.get(f"/c/{key}")).body.decode()
    assert '<span class="gcard__off" dir="ltr">−50%</span>' in page and "2.42" in page
    quote = await h.app.bot_data["shop"].quote([{"pid": 18, "qty": 1, "values": ["5123456789"]}])
    assert str(quote.total) == "1.21"  # the customer pays the price, not the crossed-out one

    await repo.set_product_was(18, Decimal("1.00"))  # below the price: nothing to show
    h.svc.runtime.invalidate()
    assert "gcard__off" not in (await site.get(f"/c/{key}")).body.decode()

    # the owner's own products keep their tickets, and never take a crossed-out price
    own = await h.svc.catalog.own.create("325 شدة", "شدات ببجي", Decimal("21"), Decimal("0"), "manual", ["ايدي اللاعب"])
    await repo.set_product_was(own, Decimal("40"))
    h.svc.runtime.invalidate()
    mine = (await site.get(f"/c/{category_key('شدات ببجي')}")).body.decode()
    assert '<label class="pack pack--m">' in mine and "gcard" not in mine and "packs--cards" not in mine


async def test_the_providers_games_ask_for_the_id_in_a_sheet(env):
    """On the provider's games the ID is no step on the page: «اشحن الآن» (the bar's only
    button) opens a sheet with the field, the warning and two ways on: «متابعة للدفع» and
    «أكمل التسوق». The ID field takes English digits only, up to 15. The owner's own games
    keep the step, the cart button and free text."""
    site, _ = env
    h = site.h
    await h.svc.repo.set_products_visible([18], True)
    h.svc.runtime.invalidate()
    from bot.catalog import category_key
    game = (await site.get(f"/c/{category_key('PUBG Global ID UC')}")).body.decode()
    assert "data-isheet hidden" in game and "step--data" not in game and 'class="wrap page rise"' not in game
    assert "تأكد من الآيدي قبل لا تكمل" in game and 'name="f0"' in game and "data-isheet-go" in game
    assert game.index("data-isheet-go") < game.index('class="buybar"')  # Enter in the field presses the sheet's button
    assert 'value="add">' in game and "أكمل التسوق" in game and game.index("أكمل التسوق") < game.index('class="buybar"')
    bar = game.split('class="buybar"', 1)[1].split("</form>", 1)[0]
    assert "اشحن الآن" in bar and 'value="add"' not in bar and "iconbtn" not in bar  # no cart button
    f0 = game.split('name="f0"', 1)[1].split(">", 1)[0]
    assert 'maxlength="15"' in f0 and 'inputmode="numeric"' in f0 and 'pattern="[0-9]*"' in f0 and "data-id" in f0
    import json as _json
    import re

    words = re.sub(r"<[^>]+>", " ", game.split("data-isheet hidden", 1)[1].split("</section>", 1)[0])
    assert "15" not in words and " 7 " not in words  # no word on 7 to 15

    own = await h.svc.catalog.own.create("325 شدة", "شدات ببجي", Decimal("21"), Decimal("0"), "manual", ["ايدي اللاعب"])
    h.svc.runtime.invalidate()
    mine = (await site.get(f"/c/{category_key('شدات ببجي')}")).body.decode()
    assert "step--data" in mine and "data-isheet" not in mine and 'class="wrap page rise"' in mine
    assert "iconbtn" in mine and "data-id" not in mine and 'maxlength="120"' in mine

    async def quote(pid, value):
        r = await site.client.fetch(site.url + "/api/quote", method="POST", raise_error=False,
                                    body=_json.dumps({"items": [{"pid": pid, "qty": 1, "values": [value]}]}),
                                    headers={"Content-Type": "application/json", "X-Requested-With": "tr", "Origin": site.url})
        return _json.loads(r.body)

    assert (await quote(18, "51234 56789"))["errors"][0]["message"] == "ادخل الايدي بشكل صحيح"
    assert not (await quote(18, "5123456789"))["errors"]
    assert not (await quote(own, "اسم اللاعب 12"))["errors"]  # the owner's own fields: free text

    cart = (await site.get("/cart")).body.decode()
    assert "data-esheet hidden" in cart and "تعديل البيانات" in cart


async def test_the_cart_lines_carry_their_game_picture_and_quantity(env):
    """What the cart draws beside each line: the game's name as the owner calls it, the
    pack's picture (else the game's), how it is delivered and the quantity's limits."""
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    from bot.catalog import category_key
    await h.svc.repo.set_products_visible([18], True)
    await h.svc.repo.set_display_name("category", category_key("PUBG Global ID UC"), "شدات ببجي")
    gift = await h.svc.catalog.own.create("كود هدية", "هدايا", Decimal("25"), Decimal("0"), "instant", [], max_qty=5)
    await h.svc.catalog.own.add_codes(gift, "G-1\nG-2\nG-3")
    await h.svc.repo.set_products_visible([gift], True)
    h.svc.runtime.invalidate()
    items = [{"pid": 18, "qty": 1, "values": ["5123456789"]}, {"pid": gift, "qty": 2, "values": []}]
    data = shop.quote_json(await shop.quote(items, with_names=False), None)
    pack, code = data["lines"]
    assert pack["game"] == "شدات ببجي" and pack["delivery"] == "id" and pack["qty_kind"] == "one" and pack["image"] == ""
    assert code["game"] == "هدايا" and code["delivery"] == "code"
    assert (code["qty_kind"], code["qty_min"], code["qty_max"]) == ("range", 1, 5)


async def test_an_old_balance_code_order_still_shows(env):
    """Orders from when balance codes were sold keep their page, in «طلباتي» and in the bot."""
    from bot.repo import ORDERS

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("10"), "owner_credit")
    items = [{"pid": await code_product(h, "10"), "qty": 1, "values": []}]
    user = await h.svc.repo.get_user(CUSTOMER)
    assert (await shop.checkout(user, items, "10", "wallet", "12121212-1212-4212-8212-121212121212"))["state"] == "done"
    [order] = await h.svc.repo.orders_for_user(CUSTOMER, limit=1)
    doc = await h.svc.repo.store.get(ORDERS, order.uuid)
    doc.update(product_id=990_000_010, product_name="كود رصيد 10")  # as the old code orders were
    await h.svc.repo.store.set(ORDERS, order.uuid, doc)
    me = cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    assert "كود رصيد 10" in (await site.get("/orders", me)).body.decode()
    page = await site.get(f"/order/{order.uuid}", me)
    assert page.code == 200 and order.replay[0] in page.body.decode()
    await h.press(CUSTOMER, "m:ord")
    [button] = [b for b in h.tg.last_buttons(CUSTOMER) if "كود رصيد 10" in b["text"]]
    await h.press(CUSTOMER, button["callback_data"])
    assert "كود رصيد 10" in h.tg.last_text(CUSTOMER) and order.replay[0] in h.tg.last_text(CUSTOMER)
