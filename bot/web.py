"""The bot's HTTP server when online payments are on.

One port serves Telegram's webhook, the invoice pages and EdfaPay's payment
notices (python-telegram-bot's own webhook server only knows the Telegram
path). Tornado comes with python-telegram-bot[webhooks], so nothing new is
installed. The page logic lives in plain functions (`invoice`, `pay`, ...) that
return a Response, so tests can call them without a server.
"""
from __future__ import annotations

import html

import asyncio
import hmac
import json
import logging
import signal
import time
from dataclasses import dataclass, field

from telegram import Update
from telegram.ext import Application
from tornado.httpserver import HTTPServer
from tornado.web import Application as WebApp, RequestHandler

from . import activity, pages
from .icon import TAB_ICON
from .payments import NOTICE_PATH, PaymentService
from .repo import TOPUP_ID_RE, utcnow
from .security import webhook_path

log = logging.getLogger(__name__)
MAX_BODY = 9 * 1024 * 1024  # the owner's picture uploads (8 MB); other endpoints check their own size
HTML = "text/html; charset=utf-8"


@dataclass
class Response:
    status: int = 200
    body: str = ""
    content_type: str = HTML
    location: str | None = None  # redirect target
    headers: dict = field(default_factory=dict)


def _not_found() -> Response:
    return Response(404, pages.message_page(icon="search", title="الفاتورة غير موجودة",
                                            text="تأكد من الرابط، أو سوّ فاتورة جديدة من البوت.",
                                            bot_username=""))


# -- page logic -------------------------------------------------------------------
async def invoice(payments: PaymentService, topup_id: str, error: str = "", form: dict | None = None,
                  status: int = 200, viewer: str = "") -> Response:
    """viewer: the user hash of the customer signed in to the website in this browser. Only the
    invoice's own customer sees their saved name, mobile and email filled in; anyone else
    with the link (a link sent to a friend to pay) sees empty fields."""
    topup = await payments.repo.get_topup(topup_id) if TOPUP_ID_RE.match(topup_id) else None
    if topup is None:
        return _not_found()
    store, bot = payments.store_name, payments.bot_username
    now = utcnow()
    if topup.status == "paid":
        return Response(200, pages.paid_page(topup.amount, bot, store))
    if topup.expired(now):
        return Response(200, pages.expired_page(bot, store))
    if form is None:
        user = await payments.repo.get_user_by_hash(topup.user_hash) if viewer and viewer == topup.user_hash else None
        name, phone, email = await payments.repo.get_payer(user.telegram_id) if user else ("", "", "")
        country, national = pages.split_mobile(phone)
        form = {"name": name, "cc": country, "phone": national, "email": email}
    lines = await payments.lines_for(topup.id)
    shown = [{"title": li["title"], "subtitle": li.get("subtitle", ""), "id": li.get("id", ""),
              "player": li.get("player", ""),
              "amount": f"{li['total']} ر.س" + (f" × {li['qty']}" if int(li["qty"]) > 1 else "")}
             for li in lines] if lines else None
    return Response(status, pages.invoice_page(
        topup_id=topup.id, amount=topup.amount, seconds_left=pages.seconds_left(topup.expires_at, now),
        store=store, name=form.get("name", ""), phone=form.get("phone", ""),
        country=form.get("cc", "SA"), email=form.get("email", ""), error=error,
        agreed=bool(form.get("agreed")), lines=shown))


async def pay(payments: PaymentService, topup_id: str, form: dict) -> Response:
    if not TOPUP_ID_RE.match(topup_id):
        return _not_found()
    agreed = form.get("agree_terms") == "1" and form.get("agree_refund") == "1"
    typed = {k: form.get(k, "")[:200] for k in ("name", "cc", "phone", "email")}
    state, detail = await payments.checkout(topup_id, typed["name"], typed["phone"], agreed,
                                            country=typed["cc"], email_raw=typed["email"])
    if state == "redirect":
        return Response(303, location=detail)
    if state == "error":
        return await invoice(payments, topup_id, error=detail, status=400,
                             form={**typed, "agreed": agreed})
    return await invoice(payments, topup_id)  # paid / expired / missing: show that state


async def done(payments: PaymentService, topup_id: str, result: str) -> Response:
    """Where EdfaPay sends the customer back. Shows only what the signed notice
    decided; until it arrives the page waits and checks again."""
    topup = await payments.repo.get_topup(topup_id) if TOPUP_ID_RE.match(topup_id) else None
    if topup is None:
        return _not_found()
    if topup.status != "paid" and topup.attempts > 0:  # don't wait for the notice: ask EdfaPay
        state = await payments.check(topup.id, force=True)
        if state == "paid":
            topup = await payments.repo.get_topup(topup.id) or topup
        elif state == "failed":
            result = "fail"  # declined (some cards come back by the success link)
    store, bot = payments.store_name, payments.bot_username
    web_return = getattr(payments, "web_return", None)
    if web_return is not None:  # the web store: its own receipt, or back where they came from
        target = await web_return(topup.id, result)
        if target:
            return Response(303, location=target)
    if topup.status == "paid":
        return Response(200, pages.paid_page(topup.amount, bot, store))
    if result == "fail":
        return Response(200, pages.failed_page(topup.id, not topup.expired(utcnow()), bot, store))
    return Response(200, pages.waiting_page(topup.id, bot, store))


async def state(payments: PaymentService, topup_id: str) -> Response:
    topup = await payments.repo.get_topup(topup_id) if TOPUP_ID_RE.match(topup_id) else None
    if topup is None:
        return Response(404, json.dumps({"status": "missing"}), "application/json")
    if topup.status != "paid" and topup.attempts > 0 and await payments.confirm(topup.id):
        topup = await payments.repo.get_topup(topup.id) or topup
    status = "expired" if topup.expired(utcnow()) else topup.status
    return Response(200, json.dumps({"status": status, "amount": str(topup.amount)}),
                    "application/json")


# -- a small per-address limit for the public pages ------------------------------------
class _Limiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, list[float]] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        recent = [t for t in self.hits.get(key, []) if now - t < 60]
        if len(self.hits) > 5000:
            self.hits.clear()
        if len(recent) >= self.per_minute:
            self.hits[key] = recent
            return False
        recent.append(now)
        self.hits[key] = recent
        return True


# -- tornado handlers -------------------------------------------------------------------
class _Base(RequestHandler):
    def initialize(self, ctx: dict) -> None:
        self.ctx = ctx

    def set_default_headers(self) -> None:
        self.set_header("Cache-Control", "no-store")
        self.set_header("X-Content-Type-Options", "nosniff")
        self.set_header("Referrer-Policy", "no-referrer")
        self.set_header("X-Frame-Options", "DENY")
        self.set_header("Content-Security-Policy", pages.PAGE_CSP)
        self.set_header("Strict-Transport-Security", "max-age=31536000")

    def send(self, resp: Response) -> None:
        self.set_status(resp.status)
        for key, value in resp.headers.items():
            self.set_header(key, value)
        if resp.location:
            self.redirect(resp.location, status=resp.status)
            return
        self.set_header("Content-Type", resp.content_type)
        self.write(resp.body)

    def limited(self, per_minute_key: str = "pages") -> bool:
        if self.ctx["limits"][per_minute_key].allow(activity.client_ip(self)):
            return False
        self.send(Response(429, pages.message_page(icon="time", title="طلبات كثيرة",
                                                    text="انتظر دقيقة وحاول مرة ثانية.",
                                                    bot_username="")))
        return True


class TelegramHook(_Base):
    async def post(self) -> None:
        sent = self.request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(sent.encode(), self.ctx["secret"].encode()):
            self.set_status(403)
            return
        try:
            update = Update.de_json(json.loads(self.request.body), self.ctx["app"].bot)
        except (ValueError, TypeError, KeyError):
            self.set_status(400)
            return
        if update is not None:
            await self.ctx["app"].update_queue.put(update)
        self.set_status(200)


class PaymentNotice(_Base):
    async def post(self) -> None:
        status, body = await self.ctx["payments"].handle_notice(
            self.request.body, self.request.headers.get("X-EdfaPay-Signature"))
        self.set_status(status)
        self.write(body)


class InvoicePage(_Base):
    async def get(self, topup_id: str) -> None:
        if not self.limited():
            self.send(await invoice(self.ctx["payments"], topup_id, viewer=await self.viewer()))

    async def viewer(self) -> str:
        """Who is signed in to the website in this browser (their user hash), or ""."""
        shop = self.ctx.get("shop")
        if shop is None:
            return ""
        try:
            user = await shop.session_user(self.get_cookie("trs"))
        except Exception:
            log.exception("Session lookup failed on the invoice page")
            return ""
        return user.hash if user is not None else ""


class PayJs(_Base):
    """The payment pages' script (pages.PAY_JS)."""
    def get(self) -> None:
        self.set_header("Content-Type", "application/javascript; charset=utf-8")
        self.set_header("Cache-Control", "public, max-age=31536000, immutable")
        self.write(pages.PAY_JS)


class PayForm(_Base):
    def get(self, topup_id: str) -> None:
        """The browser's back button or a reload lands here: show the invoice again."""
        self.redirect(f"/p/{topup_id}", status=303)

    async def post(self, topup_id: str) -> None:
        if self.limited("pay"):
            return
        form = {k: self.get_body_argument(k, "")
                for k in ("name", "cc", "phone", "email", "agree_terms", "agree_refund")}
        self.send(await pay(self.ctx["payments"], topup_id, form))


class DonePage(_Base):
    async def get(self, topup_id: str) -> None:
        if not self.limited():
            self.send(await done(self.ctx["payments"], topup_id, self.get_argument("r", "")))


class StateJson(_Base):
    async def get(self, topup_id: str) -> None:
        if not self.limited():
            self.send(await state(self.ctx["payments"], topup_id))


class PolicyPage(_Base):
    def get(self, kind: str) -> None:
        self.send(Response(200, pages.policy_page(kind, self.ctx["payments"].store_name)))


class Health(_Base):
    def get(self) -> None:
        self.write("ok")

    def head(self) -> None:  # Render's health check
        self.set_status(200)


class Robots(_Base):
    """Search engines ask for this; without it every visit logs a 404. Nothing here is for indexing."""

    def get(self) -> None:
        self.set_header("Content-Type", "text/plain; charset=utf-8")
        self.write("User-agent: *\nDisallow: /\n")


class Favicon(_Base):
    """The tab icon browsers ask for (/favicon.ico): the logo's coin while the store's name begins
    with TR, else its two letters. Without it every visit logs a 404."""

    def get(self) -> None:
        store = (self.ctx["payments"].store_name or "TR").split()
        first = store[0] if store else "TR"
        mark = html.escape(first[:2].upper() if first.isascii() else first[0])
        self.set_header("Content-Type", "image/svg+xml")
        self.set_header("Cache-Control", "public, max-age=86400")
        self.set_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
        if mark == "TR":
            return self.write(TAB_ICON)
        self.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'  # a copper coin
                   '<defs><radialGradient id="c" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#C9743F"/>'
                   '<stop offset=".55" stop-color="#A5522A"/><stop offset="1" stop-color="#7A3A1A"/></radialGradient></defs>'
                   '<circle cx="32" cy="32" r="31" fill="url(#c)"/>'
                   '<circle cx="32" cy="32" r="26.5" fill="none" stroke="#FFECD6" stroke-opacity=".55" stroke-width="1.5"/>'
                   '<text x="32" y="34" text-anchor="middle" dominant-baseline="middle" fill="#FFF6EC" '
                   'font-family="IBM Plex Sans Arabic,Segoe UI,Arial,sans-serif" font-weight="700" font-size="22">'
                   f'{mark}</text></svg>')


def make_web_app(app: Application, payments: PaymentService, telegram_path: str,
                 secret: str, shop=None, admin=None, tglogin=None) -> WebApp:
    """shop: the web store (bot.shop.ShopService) when WEB_STORE is on; admin:
    the owner web panel (bot.admin.AdminService). If either cannot load, the bot
    and the payment pages keep working without it."""
    ctx = {"app": app, "payments": payments, "secret": secret,
           "limits": {"pages": _Limiter(60), "pay": _Limiter(10)}}
    tid = r"([0-9a-f]{32})"
    routes = [
        (rf"/{telegram_path}/?", TelegramHook, {"ctx": ctx}),
        (rf"{NOTICE_PATH}/?", PaymentNotice, {"ctx": ctx}),
        (rf"/p/{tid}/?", InvoicePage, {"ctx": ctx}),
        (rf"/p/{tid}/pay", PayForm, {"ctx": ctx}),
        (rf"/p/{tid}/done/?", DonePage, {"ctx": ctx}),
        (rf"/p/{tid}/state", StateJson, {"ctx": ctx}),
        (r"/(terms|refund|privacy)/?", PolicyPage, {"ctx": ctx}),
        (r"/s/pay\.js", PayJs, {"ctx": ctx}),
        (r"/robots\.txt", Robots, {"ctx": ctx}),
        (r"/(?:favicon\.ico|icon\.svg)", Favicon, {"ctx": ctx}),
        (r"/healthz", Health, {"ctx": ctx}),
    ]
    store_routes = []
    if shop is not None:
        try:
            from .shop_web import shop_routes

            store_routes = shop_routes(shop)
            ctx["shop"] = shop  # the invoice page knows who is signed in (see InvoicePage.viewer)
        except Exception:
            log.exception("Web store could not load; serving the bot without it")
            payments.web_return = None
            payments.after_paid = None
    panel_routes = []
    if admin is not None:
        try:
            from .admin_web import admin_routes

            panel_routes = admin_routes(admin, with_app_css=not store_routes)
        except Exception:
            log.exception("Owner web panel could not load; serving the bot without it")
    login_routes = []
    if store_routes or panel_routes:
        try:
            from .tglogin_web import tglogin_routes

            site_shop = shop if store_routes else None
            site_admin = admin if panel_routes else None
            login_routes = tglogin_routes(tglogin, site_shop, site_admin, bot_token=app.bot.token,
                                          repo=(site_shop or site_admin).repo)
        except Exception:
            log.exception("Telegram login could not load; the code login still works")
    if not any("/auth/telegram" in r[0] for r in login_routes):  # no dead "دخول عبر تيليجرام" buttons
        for service in (shop, admin):
            if service is not None:
                service.tg_login = False
    if store_routes:  # the store shows the policies in its own pages
        routes = [r for r in routes if r[1] is not PolicyPage]
    else:
        routes.append((r"/", Health, {"ctx": ctx}))
    return WebApp(panel_routes + login_routes + routes + store_routes, log_function=activity.web)


async def serve(app: Application, payments: PaymentService, *, port: int, base_url: str,
                secret: str, allowed_updates: list[str], shop=None, admin=None,
                tglogin=None) -> None:
    """Run the bot with this server until SIGTERM / SIGINT (what run_webhook does,
    plus the payment paths)."""
    path = webhook_path(secret)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, RuntimeError):
            pass
    await app.initialize()
    if app.post_init:
        await app.post_init(app)
    server = HTTPServer(make_web_app(app, payments, path, secret, shop, admin, tglogin), xheaders=True,
                        max_body_size=MAX_BODY)
    server.listen(port, "0.0.0.0")
    log.info("Web server (Telegram + payment pages) on port %s", port)
    try:
        await app.bot.set_webhook(url=f"{base_url}/{path}", secret_token=secret,
                                  allowed_updates=allowed_updates, drop_pending_updates=False)
        await app.start()
        await stop.wait()
    finally:
        server.stop()
        if app.running:
            await app.stop()
        if app.post_shutdown:
            await app.post_shutdown(app)
        await app.shutdown()
