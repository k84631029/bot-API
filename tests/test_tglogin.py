"""Log In With Telegram: the id_token is only trusted after the signature,
issuer, audience, expiry and nonce check out, the state works once and only in
the browser that started, and the owner panel stays owners-only."""
from __future__ import annotations

import base64
import dataclasses
import hashlib
import json
import time
from urllib.parse import parse_qs, urlencode, urlparse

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
    assert "دخول عبر تيليجرام" in page and 'href="/auth/telegram/start?next=/"' in page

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
