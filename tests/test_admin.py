"""Owner web panel: owner-only sign-in with a code from the bot, CSRF on every
form, money and ban actions confirmed in the bot, and every page renders."""
from __future__ import annotations

import re
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlencode

import pytest
from tornado.httpclient import AsyncHTTPClient
from tornado.httpserver import HTTPServer
from tornado.testing import bind_unused_port

from bot import web
from bot.admin import SESSIONS
from bot.repo import utcnow
from tests.test_bot_flow import CUSTOMER, OWNER, _pubg_key
from tests.test_payments import PayHarness

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx^c\xf8\xcf\xc0\xf0\x1f\x00\x05\x00\x01\xff5\x06{\x92\x00\x00\x00\x00IEND\xaeB`\x82")


class Site:
    def __init__(self, h: PayHarness):
        self.h = h
        sock, port = bind_unused_port()
        self.server = HTTPServer(web.make_web_app(h.app, h.pay, "tg/tgsecret", "tgsecret",
                                                  admin=h.app.bot_data["admin"]))
        self.server.add_sockets([sock])
        self.url = f"http://127.0.0.1:{port}"
        self.client = AsyncHTTPClient()
        self.cookie = ""

    async def get(self, path: str):
        headers = {"Cookie": self.cookie} if self.cookie else {}
        return await self.client.fetch(self.url + path, headers=headers, follow_redirects=False,
                                       raise_error=False)

    async def post(self, path: str, data: dict, origin: bool = True, body: bytes | None = None,
                   content_type: str = "application/x-www-form-urlencoded"):
        headers = {"Content-Type": content_type}
        if origin:
            headers["Origin"] = self.url
        if self.cookie:
            headers["Cookie"] = self.cookie
        return await self.client.fetch(self.url + path, method="POST", headers=headers,
                                       body=body if body is not None else urlencode(data),
                                       follow_redirects=False, raise_error=False)

    async def csrf(self, path: str = "/admin") -> str:
        html = (await self.get(path)).body.decode()
        return re.search(r'name="csrf" value="([^"]+)"', html).group(1)

    async def login(self) -> None:
        await self.post("/admin/login", {"tg": str(OWNER)})
        code = re.search(r"<code>(\d{6})</code>", self.h.tg.last_text(OWNER)).group(1)
        r = await self.post("/admin/login/verify", {"tg": str(OWNER), "code": code})
        assert r.code == 302 and r.headers["Location"] == "/admin"
        self.cookie = r.headers["Set-Cookie"].split(";")[0]

    def close(self) -> None:
        self.server.stop()


@pytest.fixture
async def site():
    h = PayHarness()
    await h.app.initialize()
    await h.svc.repo.set_products_visible([18, 365], True)
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, "/start")
    s = Site(h)
    yield s
    s.close()
    await h.app.shutdown()


async def test_only_an_owner_can_sign_in(site):
    h = site.h
    r = await site.get("/admin")
    assert r.code == 302 and r.headers["Location"] == "/admin/login"
    assert (await site.post("/admin/login", {"tg": str(OWNER)}, origin=False)).code == 403  # other sites

    before = len(h.tg.sent(CUSTOMER))
    r = await site.post("/admin/login", {"tg": str(CUSTOMER)})
    assert r.code == 200 and "الكود" in r.body.decode()  # same answer: owners stay unknown
    assert len(h.tg.sent(CUSTOMER)) == before  # ... but nothing is sent
    r = await site.post("/admin/login/verify", {"tg": str(CUSTOMER), "code": "123456"})
    assert "Set-Cookie" not in r.headers

    await site.post("/admin/login", {"tg": str(OWNER)})
    assert "كود الدخول للوحة المالك" in h.tg.last_text(OWNER)
    code = re.search(r"<code>(\d{6})</code>", h.tg.last_text(OWNER)).group(1)
    wrong = "000000" if code != "000000" else "111111"
    r = await site.post("/admin/login/verify", {"tg": str(OWNER), "code": wrong})
    assert "الكود غير صحيح" in r.body.decode()
    r = await site.post("/admin/login/verify", {"tg": str(OWNER), "code": code})
    assert r.code == 302
    cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=Strict" in cookie and "Path=/admin" in cookie
    site.cookie = cookie.split(";")[0]
    r = await site.post("/admin/login/verify", {"tg": str(OWNER), "code": code})  # used once only
    assert "Set-Cookie" not in r.headers
    page = (await site.get("/admin")).body.decode()
    assert "لوحة المالك" in page and 'href="/admin/credit"' in page and 'href="/admin/store"' in page

    # "End every session" from the bot.
    await h.press(OWNER, "a:wl")
    assert (await site.get("/admin")).headers["Location"] == "/admin/login"
    h.store.data.pop("admin_codes", None)  # skip the 60-second wait for a new code
    await site.login()
    # An expired session goes back to sign-in.
    for key in list(h.store.data.get(SESSIONS, {})):
        h.store.data[SESSIONS][key]["expires_at"] = utcnow() - timedelta(minutes=1)
    assert (await site.get("/admin")).headers["Location"] == "/admin/login"


async def test_every_page_renders(site):
    h = site.h
    await site.login()
    key = await _pubg_key(h)
    await h.text(OWNER, f"/credit {CUSTOMER} 10")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5123456789")
    confirm = next(b for b in h.tg.last_buttons(CUSTOMER) if b.get("callback_data", "").startswith("o:"))
    await h.press(CUSTOMER, confirm["callback_data"])
    order = (await h.svc.repo.orders_for_user(CUSTOMER, limit=1))[0]
    paths = ["/admin", "/admin/stats", "/admin/credit", "/admin/debit", "/admin/customers",
             f"/admin/customers/{CUSTOMER}", "/admin/find", "/admin/banned", "/admin/invoices",
             "/admin/transfers", "/admin/blocked", "/admin/payments", "/admin/products",
             f"/admin/products/{key}", "/admin/margin", "/admin/prices", f"/admin/prices/{key}",
             "/admin/name-check", "/admin/open-orders", "/admin/order", f"/admin/order?q={order.uuid}",
             "/admin/provider", "/admin/maintenance", "/admin/logs", "/admin/store", "/admin/pack-images", "/admin/logo", "/s/admin.css",
             "/s/app.css"]
    for path in paths:
        r = await site.get(path)
        assert r.code == 200, path
        if path.startswith("/admin"):
            body = r.body.decode()
            assert body.startswith("<!doctype html>") and "<script" not in body, path
            assert r.headers["X-Frame-Options"] == "DENY" and "script-src 'none'" in r.headers["Content-Security-Policy"]
    card = (await site.get(f"/admin/customers/{CUSTOMER}")).body.decode()
    assert "UC 60" in card and "8.79" in card
    assert "1.21" in (await site.get(f"/admin/prices/{key}")).body.decode()
    r = await site.get(f"/admin/find?id={CUSTOMER}")
    assert r.headers["Location"] == f"/admin/customers/{CUSTOMER}"


async def test_money_actions_wait_for_the_bot(site):
    h = site.h
    await site.login()
    r = await site.post("/admin/credit", {"tg": str(CUSTOMER), "amount": "25"})  # no CSRF token
    assert r.code == 302 and r.headers["Location"].endswith("?m=csrf")
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("0")

    token = await site.csrf("/admin/credit")
    r = await site.post("/admin/credit", {"csrf": token, "tg": str(CUSTOMER), "amount": "25", "note": "بنك"})
    action_url = r.headers["Location"]
    action_id = action_url.rsplit("/", 1)[1]
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("0")  # not yet
    assert "شحن رصيد" in h.tg.last_text(OWNER)
    data = [b.get("callback_data") for b in h.tg.last_buttons(OWNER)]
    assert f"a:wk:{action_id}" in data and f"a:wx:{action_id}" in data
    page = await site.get(action_url)
    assert "بانتظار تأكيدك" in page.body.decode() and 'http-equiv="refresh"' in page.body.decode()

    await h.press(CUSTOMER, f"a:wk:{action_id}")  # only an owner can confirm
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("0")
    await h.press(OWNER, f"a:wk:{action_id}")
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("25")
    assert "25.00" in h.tg.last_text(CUSTOMER)
    await h.press(OWNER, f"a:wk:{action_id}")  # a second tap does nothing
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("25")
    assert "تم التنفيذ" in (await site.get(action_url)).body.decode()

    # Cancel from the bot: nothing changes.
    token = await site.csrf("/admin/debit")
    r = await site.post("/admin/debit", {"csrf": token, "tg": str(CUSTOMER), "amount": "5"})
    other = r.headers["Location"].rsplit("/", 1)[1]
    await h.press(OWNER, f"a:wx:{other}")
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("25")
    assert "ما تنفذ" in (await site.get(f"/admin/act/{other}")).body.decode()

    # Ban, confirmed in the bot.
    token = await site.csrf(f"/admin/customers/{CUSTOMER}")
    r = await site.post(f"/admin/customers/{CUSTOMER}", {"csrf": token, "ban": "1"})
    ban_id = r.headers["Location"].rsplit("/", 1)[1]
    assert not (await h.svc.repo.get_user(CUSTOMER)).banned
    await h.press(OWNER, f"a:wk:{ban_id}")
    assert (await h.svc.repo.get_user(CUSTOMER)).banned
    assert "web_credit" in [a for _, _, a, _ in await h.svc.repo.owner_logs()]


async def test_settings_change_from_the_panel(site):
    h = site.h
    await site.login()
    key = await _pubg_key(h)
    token = await site.csrf()

    r = await site.post("/admin/margin", {"csrf": token, "value": "15"})
    assert r.headers["Location"] == "/admin/margin?m=saved"
    assert await h.svc.runtime.margin() == Decimal("15")
    await site.post("/admin/margin", {"csrf": token, "value": "900"})
    assert await h.svc.runtime.margin() == Decimal("15")

    await site.post("/admin/maintenance", {"csrf": token, "on": "1"})
    assert await h.svc.runtime.maintenance()
    await site.post("/admin/maintenance", {"csrf": token, "on": "0"})
    assert not await h.svc.runtime.maintenance()

    await site.post(f"/admin/prices/{key}", {"csrf": token, "product": "18", "price": "3"})
    assert await h.svc.runtime.fixed_prices() == {18: Decimal("3.00")}
    await site.post(f"/admin/prices/{key}", {"csrf": token, "product": "18", "clear": "1"})
    assert await h.svc.runtime.fixed_prices() == {}

    # the crossed-out "before the discount" price: display only, set and removed
    await site.post(f"/admin/prices/{key}", {"csrf": token, "product": "18", "what": "was", "was": "٥"})
    assert await h.svc.runtime.was_prices() == {18: Decimal("5.00")}
    assert await h.svc.runtime.fixed_prices() == {}  # the real price is untouched
    assert "−75%" in (await site.get(f"/admin/prices/{key}")).body.decode()  # sold at 1.26 (15%) instead of 5.00
    r = await site.post(f"/admin/prices/{key}", {"csrf": token, "product": "18", "what": "was", "was": "abc"})
    assert r.headers["Location"].endswith("m=bad") and await h.svc.runtime.was_prices() == {18: Decimal("5.00")}
    await site.post(f"/admin/prices/{key}", {"csrf": token, "product": "18", "what": "was", "clear": "1"})
    assert await h.svc.runtime.was_prices() == {}

    await site.post(f"/admin/products/{key}", {"csrf": token, "toggle": "18"})
    assert not await h.svc.runtime.is_visible(18)
    await site.post(f"/admin/products/{key}", {"csrf": token, "all": "1"})
    assert await h.svc.runtime.is_visible(18)
    await site.post(f"/admin/products/{key}", {"csrf": token, "product": "18", "name": "شدات 60"})
    assert "شدات 60" in (await site.get(f"/admin/products/{key}")).body.decode()

    await site.post("/admin/blocked", {"csrf": token, "player": "999888777"})
    assert await h.svc.repo.first_blocked(["999888777"]) is not None

    await site.post("/admin/store", {"csrf": token, "on": "0"})
    assert not await h.svc.runtime.store_open()

    boundary = "XyZ"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"csrf\"\r\n\r\n{token}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"key\"\r\n\r\n{key}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"a.png\"\r\n"
            "Content-Type: image/png\r\n\r\n").encode() + PNG + f"\r\n--{boundary}--\r\n".encode()
    r = await site.post("/admin/store/image", {}, body=body,
                        content_type=f"multipart/form-data; boundary={boundary}")
    assert r.headers["Location"] == "/admin/store?m=image"
    images = (await h.svc.repo.get_settings())["category_images"]
    assert images[key].startswith(f"/img/{key}?v=")
    r = await site.get(f"/img/{key}")
    # stored small, as WebP
    assert r.code == 200 and r.body[:4] == b"RIFF" and r.body[8:12] == b"WEBP"
    assert r.headers["Content-Type"] == "image/webp"

    bad = body.replace(PNG, b"<svg onload=alert(1)>")
    r = await site.post("/admin/store/image", {}, body=bad, content_type=f"multipart/form-data; boundary={boundary}")
    assert r.headers["Location"] == "/admin/store?m=image_bad"


async def test_a_picture_for_each_provider_pack(site):
    """«صور الباقات» lists the provider's packs the customers see, game by game: a picture
    uploaded for one fills its card's tile on the game page (with the whole name under
    it); deleting it brings the number back. The owner's own products are not listed."""
    h = site.h
    await site.login()
    token = await site.csrf()
    await h.svc.repo.set_display_name("product", "18", "60 شدة")
    h.svc.runtime.invalidate()
    page = (await site.get("/admin/pack-images")).body.decode()
    assert "صور الباقات" in page and "60 شدة" in page and 'name="product" value="18"' in page

    def form(product: str, data: bytes) -> bytes:
        return (f"--XyZ\r\nContent-Disposition: form-data; name=\"csrf\"\r\n\r\n{token}\r\n"
                f"--XyZ\r\nContent-Disposition: form-data; name=\"product\"\r\n\r\n{product}\r\n"
                "--XyZ\r\nContent-Disposition: form-data; name=\"image\"; filename=\"a.png\"\r\n"
                "Content-Type: image/png\r\n\r\n").encode() + data + b"\r\n--XyZ--\r\n"

    multipart = "multipart/form-data; boundary=XyZ"
    r = await site.post("/admin/pack-images", {}, body=form("18", PNG), content_type=multipart)
    assert r.headers["Location"] == "/admin/pack-images?m=image"
    url = (await h.svc.runtime.product_images())[18]
    assert url.startswith("/img/p18?v=")
    r = await site.get("/img/p18")
    assert r.code == 200 and r.body[8:12] == b"WEBP" and r.headers["Content-Type"] == "image/webp"
    game = await _card(h, 18)
    assert f'<img class="gcard__img" src="{url}"' in game and '<span class="gcard__name" dir="auto">60 شدة</span>' in game
    assert "gcard__num" not in game

    r = await site.post("/admin/pack-images", {}, body=form("18", b"<svg onload=alert(1)>"), content_type=multipart)
    assert r.headers["Location"] == "/admin/pack-images?m=image_bad"
    r = await site.post("/admin/pack-images", {}, body=form("999", PNG), content_type=multipart)
    assert r.headers["Location"] == "/admin/pack-images?m=bad"  # not a pack the customers see

    r = await site.post("/admin/pack-images", {"csrf": token, "product": "18", "delete": "1"})
    assert r.headers["Location"] == "/admin/pack-images?m=image_del"
    assert await h.svc.runtime.product_images() == {} and (await site.get("/img/p18")).code == 404
    game = await _card(h, 18)
    assert '<span class="gcard__num" dir="ltr">60</span>' in game and "gcard__img" not in game


async def test_the_store_logo_replaces_the_name_in_the_header(site):
    """«شعار المتجر»: the owner uploads a logo; it is stored small with its see-through margins
    cut, served at /img/logo and drawn top right of the site in place of the mark and the
    name. Deleting it brings them back. Anything but a picture is refused."""
    import io

    from PIL import Image as PILImage

    from bot.shop_pages import shell

    h = site.h
    await site.login()
    token = await site.csrf()
    page = (await site.get("/admin/logo")).body.decode()
    assert "شعار المتجر" in page and "ما فيه شعار الحين" in page and 'name="image"' in page
    assert "/admin/logo" in (await site.get("/admin")).body.decode()

    wide = PILImage.new("RGBA", (1200, 600), (0, 0, 0, 0))
    wide.paste((226, 150, 95, 255), (100, 200, 1100, 400))  # a 1000x200 logo in see-through margins
    buf = io.BytesIO()
    wide.save(buf, "PNG")

    def form(data: bytes) -> bytes:
        return (f"--XyZ\r\nContent-Disposition: form-data; name=\"csrf\"\r\n\r\n{token}\r\n"
                "--XyZ\r\nContent-Disposition: form-data; name=\"image\"; filename=\"logo.png\"\r\n"
                "Content-Type: image/png\r\n\r\n").encode() + data + b"\r\n--XyZ--\r\n"

    multipart = "multipart/form-data; boundary=XyZ"
    r = await site.post("/admin/logo", {}, body=form(buf.getvalue()), content_type=multipart)
    assert r.headers["Location"] == "/admin/logo?m=image"
    logo = await h.svc.runtime.store_logo()
    assert logo["url"].startswith("/img/logo?v=") and (logo["w"], logo["h"]) == (900, 180)  # trimmed, then fitted
    r = await site.get("/img/logo")
    assert r.code == 200 and r.body[8:12] == b"WEBP" and r.headers["Content-Type"] == "image/webp"
    assert "logo-preview" in (await site.get("/admin/logo")).body.decode()
    ctx = {"store": "TRPAY UC", "user": None, "logo": logo}
    top = shell(ctx, "", "")
    assert f'<img class="brand__logo" src="{logo["url"]}" alt="TRPAY UC" width="900" height="180">' in top
    assert "brand__mark" not in top

    r = await site.post("/admin/logo", {}, body=form(b"<svg onload=alert(1)>"), content_type=multipart)
    assert r.headers["Location"] == "/admin/logo?m=image_bad"
    assert (await h.svc.runtime.store_logo())["url"] == logo["url"]  # the old one stays

    r = await site.post("/admin/logo", {"csrf": token, "delete": "1"})
    assert r.headers["Location"] == "/admin/logo?m=image_del"
    assert await h.svc.runtime.store_logo() is None and (await site.get("/img/logo")).code == 404
    top = shell({"store": "TRPAY UC", "user": None, "logo": None}, "", "")
    assert '<span class="brand__mark" dir="ltr">TR</span><span dir="auto">TRPAY UC</span>' in top and "brand__logo" not in top


async def _card(h, product_id: int) -> str:
    """The pack's card as the game page draws it (this site serves the panel only)."""
    from bot.shop_pages import _gcard
    shop = h.app.bot_data["shop"]
    info = await shop.product_info(await h.svc.catalog.product(product_id))
    return _gcard(info, shop.money, False)


async def test_the_customer_card_shows_their_photo(site):
    h = site.h
    await site.login()
    card = (await site.get(f"/admin/customers/{CUSTOMER}")).body.decode()
    assert '<span class="cust-face cust-face--none">' in card  # no photo: a letter
    if h.app.bot_data.get("shop") is None:
        return
    h.tg.photos[CUSTOMER] = b"\xff\xd8\xff\xe0" + bytes(range(64))
    await h.text(CUSTOMER, "/start")
    card = (await site.get(f"/admin/customers/{CUSTOMER}")).body.decode()
    assert '<img class="cust-face" src="data:image/jpeg;base64,/9j/' in card
