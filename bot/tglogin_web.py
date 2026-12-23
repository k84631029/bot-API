"""/auth/telegram: Log In With Telegram for the store and the owner panel."""
from __future__ import annotations

import json
import logging
import time

from tornado.web import RequestHandler

from . import admin_pages as A
from . import shop_pages as P
from .activity import client_ip
from .admin_web import COOKIE as ADMIN_COOKIE
from .shop import device_of
from .shop_web import COOKIE as SHOP_COOKIE
from .tglogin import TelegramLogin, TelegramLoginError, claim_button, read_button, safe_next
from .web import _Limiter

log = logging.getLogger(__name__)

STATE_COOKIE = "trl"
STATE_PATH = "/auth/telegram"
SWITCH_SECONDS = 300  # how long «ادخل باسم …» works after the question


class _Auth(RequestHandler):
    def initialize(self, login: TelegramLogin | None, shop, admin, limits: dict,
                   bot_token: str = "", repo=None) -> None:
        self.login = login
        self.bot_token = bot_token
        self.repo = repo
        self.shop = shop
        self.admin = admin
        self.limits = limits

    def set_default_headers(self) -> None:
        self.set_header("Cache-Control", "no-store")
        self.set_header("X-Content-Type-Options", "nosniff")
        self.set_header("Referrer-Policy", "no-referrer")
        self.set_header("X-Frame-Options", "DENY")
        self.set_header("Content-Security-Policy",
                        "default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                        "font-src https://fonts.gstatic.com; img-src 'self' data:; script-src 'none'; "
                        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")

    def _hop(self, target: str) -> None:
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.finish(f'<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
                    f'<meta http-equiv="refresh" content="0;url={A.esc(target)}"><title>…</title></head>'
                    f'<body><a href="{A.esc(target)}">متابعة</a></body></html>')

    def fail(self, purpose: str, message: str, status: int = 400) -> None:
        self.set_status(status)
        self.set_header("Content-Type", "text/html; charset=utf-8")
        if purpose == "admin" or self.shop is None:
            body = A.panel("", f'<p class="muted" style="margin-bottom:16px">{A.esc(message)}</p>'
                               '<a class="btn btn--primary" href="/admin/login">رجوع لتسجيل الدخول</a>')
            return self.finish(A.shell("ما تم الدخول", body, signed_in=False))
        ctx = {"store": self.shop.store_name, "bot_username": self.shop.bot_username, "user": None}
        self.finish(P.message(ctx, "ما تم الدخول", message, "user", ("/login", "رجوع لتسجيل الدخول")))


class Start(_Auth):
    async def get(self) -> None:
        purpose = "admin" if self.get_query_argument("to", "") == "admin" else "shop"
        if not self.limits["start"].allow(client_ip(self)):
            return self.fail(purpose, "طلبات كثيرة، انتظر دقيقة", 429)
        if (purpose == "admin" and self.admin is None) or (purpose == "shop" and self.shop is None):
            return self.fail(purpose, "الدخول غير متاح", 404)
        url, state = await self.login.start(purpose, self.get_query_argument("next", ""))
        self.set_cookie(STATE_COOKIE, state, path=STATE_PATH, httponly=True, secure=True,
                        samesite="Lax", expires_days=1 / 144)
        self.redirect(url)


class Callback(_Auth):
    async def get(self) -> None:
        if not self.limits["finish"].allow(client_ip(self)):
            return self.fail("shop", "طلبات كثيرة، انتظر دقيقة", 429)
        cookie_state = self.get_cookie(STATE_COOKIE, "")
        self.clear_cookie(STATE_COOKIE, path=STATE_PATH)
        if self.get_query_argument("error", ""):
            return self.fail("shop" if self.shop else "admin", "ألغيت الدخول من تيليجرام")
        try:
            who = await self.login.finish(self.get_query_argument("code", ""),
                                          self.get_query_argument("state", ""), cookie_state)
        except TelegramLoginError as exc:
            return self.fail("shop" if self.shop else "admin", str(exc))
        except Exception:
            log.exception("Telegram login failed")
            return self.fail("shop" if self.shop else "admin", "صار خطأ، حاول مرة ثانية", 500)
        if who.purpose == "admin":
            if self.admin is None:
                return self.fail("admin", "الدخول غير متاح", 404)
            token, error = await self.admin.session_for(who.telegram_id)
            if token is None:
                return self.fail("admin", error, 403)
            self.set_cookie(ADMIN_COOKIE, token, path="/admin", httponly=True, secure=True,
                            samesite="Strict", expires_days=0.5)
            # SameSite=Strict cookies aren't sent on a redirect that began on telegram.org,
            # so land on a same-site page first.
            return self._hop(safe_next(who.next_url, "/admin") if who.next_url.startswith("/admin") else "/admin")
        if self.shop is None:
            return self.fail("shop", "الدخول غير متاح", 404)
        token, error = await self.shop.session_for(who.telegram_id, who.username, who.name,
                                                   device=device_of(self.request.headers.get("User-Agent", "")))
        if token is None:
            return self.fail("shop", error, 403)
        await self.shop.logout(self.get_cookie(SHOP_COOKIE))  # the sign-in this browser had before ends
        self.set_cookie(SHOP_COOKIE, token, path="/", httponly=True, secure=True, samesite="Lax",
                        expires_days=30)
        self.redirect(safe_next(who.next_url, "/"))


class Button(_Auth):
    """/auth/tg/<shop|admin>: a login_url button in the bot. Telegram adds the
    person's signed details to the link, so they arrive already signed in."""

    async def get(self, where: str) -> None:
        purpose = "admin" if where == "admin" else "shop"
        landing = "/wallet" if where == "wallet" else "/"
        if not self.limits["finish"].allow(client_ip(self)):
            return self.fail(purpose, "طلبات كثيرة، انتظر دقيقة", 429)
        service = self.admin if purpose == "admin" else self.shop
        if service is None:
            return self.fail(purpose, "الدخول غير متاح", 404)
        params = {k: self.get_query_argument(k, "") for k in self.request.query_arguments}
        who, why = read_button(params, self.bot_token)
        if who is not None and not await claim_button(self.repo, who["hash"]):
            who, why = None, "used_before"  # each link signs in once
        if who is None:
            # the reason only, never the link: it signs someone in. The normal sign-in page still works.
            log.info("Bot sign-in link refused (%s): %s", where, why)
            return self.redirect("/admin/login" if purpose == "admin" else "/login")
        if purpose == "admin":
            token, error = await self.admin.session_for(who["telegram_id"])
            if token is None:
                return self.fail("admin", error, 403)
            self.set_cookie(ADMIN_COOKIE, token, path="/admin", httponly=True, secure=True,
                            samesite="Strict", expires_days=0.5)
            return self._hop("/admin")
        cookie = self.get_cookie(SHOP_COOKIE)
        current = await self.shop.session_user(cookie)
        if current is not None and current.telegram_id != who["telegram_id"]:
            return await self._ask_switch(current, who, cookie, landing)  # never switch accounts without asking
        if current is None:
            token, error = await self.shop.session_for(who["telegram_id"], who["username"], who["name"],
                                                       notify=False,
                                                       device=device_of(self.request.headers.get("User-Agent", "")))
            if token is None:
                return self.fail("shop", error, 403)
            await self.shop.logout(cookie)  # an ended sign-in this browser still had
            self.set_cookie(SHOP_COOKIE, token, path="/", httponly=True, secure=True, samesite="Lax",
                            expires_days=30)
        self.redirect(landing)

    async def _ask_switch(self, current, who: dict, cookie: str, landing: str) -> None:
        """The question page. Its answer carries the new account sealed (encrypted, for 5 minutes)
        and tied to this browser's session, so it can't be used from another page or browser."""
        sealed = self.repo.crypto.encrypt(json.dumps({
            "id": who["telegram_id"], "name": who["name"], "username": who["username"], "to": landing,
            "sid": self.shop.session_id(cookie), "exp": int(time.time()) + SWITCH_SECONDS}), "tgswitch")
        ctx = {"store": self.shop.store_name, "bot_username": self.shop.bot_username,
               "user": {"name": current.first_name, "balance_text": self.shop.money(current.balance)}}
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.finish(P.switch_account(ctx, (current.first_name or "", current.telegram_id),
                                     (who["name"], who["telegram_id"]), sealed))


class Switch(_Auth):
    """«ادخل باسم …» on the question page: sign out of the account here, into the link's."""

    async def post(self) -> None:
        if not self.limits["finish"].allow(client_ip(self)):
            return self.fail("shop", "طلبات كثيرة، انتظر دقيقة", 429)
        if self.shop is None:
            return self.fail("shop", "الدخول غير متاح", 404)
        cookie = self.get_cookie(SHOP_COOKIE)
        try:
            ask = json.loads(self.repo.crypto.decrypt(self.get_body_argument("t", "")[:2000], "tgswitch"))
        except Exception:
            ask = None
        if (not isinstance(ask, dict) or int(ask.get("exp", 0)) < time.time() or not cookie
                or ask.get("sid") != self.shop.session_id(cookie)):  # another browser, or too late
            return self.fail("shop", "انتهت صلاحية الرابط. افتح الموقع من البوت مرة ثانية")
        token, error = await self.shop.session_for(int(ask["id"]), str(ask.get("username") or ""),
                                                   str(ask.get("name") or ""), notify=False,
                                                   device=device_of(self.request.headers.get("User-Agent", "")))
        if token is None:
            return self.fail("shop", error, 403)
        await self.shop.logout(cookie)  # the account that was here is signed out of this browser
        self.set_cookie(SHOP_COOKIE, token, path="/", httponly=True, secure=True, samesite="Lax",
                        expires_days=30)
        self.redirect(safe_next(str(ask.get("to") or "/"), "/"))


def tglogin_routes(login: TelegramLogin | None, shop=None, admin=None, bot_token: str = "",
                   repo=None) -> list:
    """login: the OpenID Connect sign-in (needs TG_LOGIN_* settings);
    bot_token + repo: the sign-in buttons inside the bot (always on)."""
    kw = {"login": login, "shop": shop, "admin": admin, "bot_token": bot_token, "repo": repo,
          "limits": {"start": _Limiter(20), "finish": _Limiter(20)}}
    routes = []
    if bot_token and repo is not None:
        routes.append((r"/auth/tg/(shop|wallet|admin)/?", Button, kw))
        routes.append((r"/auth/tg/switch", Switch, kw))
    if login is not None:
        routes += [(r"/auth/telegram/start", Start, kw), (r"/auth/telegram/?", Callback, kw)]
    return routes
