"""HTTP side of the web store: pages, the small JSON API the pages call, and
the stylesheet / script. Mounted by web.make_web_app when WEB_STORE is on.

API calls must carry `X-Requested-With: tr` and a JSON body: a page on another
site cannot send that header without a CORS preflight this server never
answers, so the session cookie cannot be used from elsewhere (no CSRF)."""
from __future__ import annotations

import json
import logging
import re
import secrets
import time
from urllib.parse import quote, urlencode, urlparse

from tornado.web import RequestHandler

from . import shop_pages as P
from .banners import home_offers, page_notice
from .g4s import G4SError, G4SUnavailable
from .catalog import category_key
from .own import is_own_id
from .ratings import NOTE_UPTO, SHOW_FROM, RateError
from .redeem import NeedBalance, RedeemError
from .repo import utcnow
from .shop import PLAYER_ID, PLAYER_ID_LABEL, ShopError, ShopService, device_of, parse_code, parse_tg_id
from .shop_assets import APP_CSS, APP_JS, PHONE3D_JS
from .activity import client_ip
from .guard import PROOF_PATH, Limiter, steady, visitor_key
from .manualpay import ManualError
from .tglogin import safe_next

log = logging.getLogger(__name__)

COOKIE = "trs"
EVERYTHING = 300  # requests a minute from one visitor, counted before anything is read for them
CSP = ("default-src 'self'; img-src 'self' https: data:; "
       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
       "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
       "form-action 'self'; object-src 'none'")
SERVICE_DOWN = "الخدمة غير متاحة الحين، جرّب بعد شوي"


def _flatten(replay) -> str:
    out: list[str] = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
        elif x not in (None, ""):
            out.append(str(x))

    walk(replay)
    return " · ".join(out)


def _params_of(order) -> list[tuple[str, str]]:
    rows = []
    for i, (key, value) in enumerate(order.params.items()):
        if is_own_id(order.product_id) and i < len(order.labels) and order.labels[i].strip():
            label = order.labels[i].strip()
        elif i == 0:
            label = PLAYER_ID_LABEL
        elif i < len(order.labels) and order.labels[i].strip():
            label = order.labels[i].strip().rstrip(":：").strip()
        else:
            label = key
        rows.append((label, value))
    return rows


def whatsapp_url(number: str) -> str:
    """SUPPORT_WHATSAPP ("+966 5x xxx xxxx", "05xxxxxxxx", "9665xxxxxxxx" or a wa.me link) as a wa.me link; "" if not a number."""
    raw = str(number or "").strip()
    for prefix in ("https://", "http://", "wa.me/", "api.whatsapp.com/send?phone="):
        if raw.startswith(prefix):
            raw = raw[len(prefix):]
    digits = "".join(ch for ch in raw.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")) if ch.isdigit())
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 10 and digits.startswith("05"):  # a Saudi mobile written the local way
        digits = "966" + digits[1:]
    elif len(digits) == 9 and digits.startswith("5"):
        digits = "966" + digits
    return f"https://wa.me/{digits}" if 8 <= len(digits) <= 15 else ""


class _Shop(RequestHandler):
    def initialize(self, shop: ShopService, limits: dict) -> None:
        self.shop = shop
        self.limits = limits
        self.user = None
        self.logo = None
        self.nav: list[dict] = []
        self.xfer = False
        self.redeem_on = False
        self.banners: list[dict] = []  # the owner's offers and notices (banners.py)

    def set_default_headers(self) -> None:
        self.set_header("Cache-Control", "no-store")
        self.set_header("X-Content-Type-Options", "nosniff")
        self.set_header("Referrer-Policy", "same-origin")
        self.set_header("X-Frame-Options", "DENY")
        self.set_header("Content-Security-Policy", CSP)
        self.set_header("Strict-Transport-Security", "max-age=31536000")

    async def prepare(self) -> None:
        if self.limited("all", as_json=self.request.method == "POST"):
            return
        try:
            self.user = await self.shop.session_user(self.get_cookie(COOKIE))
        except Exception:
            log.exception("Session lookup failed")
            self.user = None
        self.photo = ""
        if self.user is not None:
            try:
                self.photo = await self.shop.avatar_ref(self.user.hash)
            except Exception:
                log.exception("Photo lookup failed")
        try:
            self.logo = await self.shop.runtime.store_logo()
        except Exception:
            log.exception("Logo lookup failed")
            self.logo = None
        if self.request.method == "GET":  # pages: the side menu's games, and whether transfers are on
            try:
                self.nav = await self.shop.nav_games()
                self.xfer = await self.shop.runtime.transfers_enabled()
                redeem = getattr(self.shop, "redeem", None)
                self.redeem_on = redeem is not None and await redeem.enabled()
            except Exception:
                log.exception("Side menu data failed")
            try:  # from the short settings cache: no extra reads
                self.banners = await self.shop.banners.all()
            except Exception:
                log.exception("Banners lookup failed")

    # -- helpers -------------------------------------------------------------------
    def ctx(self) -> dict:
        user = None
        if self.user is not None:
            user = {"name": self.user.first_name, "balance_text": self.shop.money(self.user.balance),
                    "id": self.user.telegram_id, "photo": f"/me/photo?v={quote(self.photo)}" if self.photo else ""}
        return {"store": self.shop.store_name, "bot_username": self.shop.bot_username, "user": user,
                "tg_login": getattr(self.shop, "tg_login", False), "logo": self.logo, "support": self._support(),
                "whatsapp": whatsapp_url(getattr(self.shop.settings, "support_whatsapp", "")), "nav": self.nav,
                "xfer": self.xfer, "redeem_on": self.redeem_on, "notice": page_notice(self.banners, utcnow())}

    def _support(self) -> str:
        """Where to talk to the store: SUPPORT_CONTACT if it is a Telegram account, else the bot."""
        from .handlers.common import support_url

        bot = self.shop.bot_username
        return support_url(getattr(self.shop.settings, "support_contact", "")) or (f"https://t.me/{bot}" if bot else "")

    def html(self, body: str, status: int = 200) -> None:
        self.set_status(status)
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.finish(body)

    def json(self, data: dict, status: int = 200) -> None:
        self.set_status(status)
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.finish(json.dumps(data, ensure_ascii=False, default=str))

    def limited(self, key: str, as_json: bool = False) -> bool:
        if self.limits[key].allow(visitor_key(self)):
            return False
        if as_json:
            self.json({"error": "طلبات كثيرة، انتظر دقيقة"}, 429)
        else:
            self.html(P.message(self.ctx(), "طلبات كثيرة", "انتظر دقيقة وحاول مرة ثانية"), 429)
        return True

    async def closed(self) -> bool:
        """Maintenance or closed-store page for everyone but the owner."""
        maintenance = await self.shop.runtime.maintenance()
        closed = not await self.shop.runtime.store_open()
        if not (maintenance or closed):
            return False
        if self.user is not None and self.shop.is_owner(self.user.telegram_id):
            return False
        bot = self.shop.bot_username
        link = (f"https://t.me/{bot}", "اطلب من البوت") if bot else None
        if maintenance:
            self.html(P.message(self.ctx(), "المتجر تحت الصيانة", "نرجع قريب إن شاء الله", "bolt", link), 503)
        else:
            self.html(P.message(self.ctx(), "المتجر مغلق حالياً", "تقدر تطلب من البوت مباشرة", "bag", link), 503)
        return True

    def _prefill(self) -> str:
        """?id=: a player ID to put in the purchase sheet (from «اشحن له» on a saved ID)."""
        value = self.get_query_argument("id", "")[:20]
        return value if PLAYER_ID.fullmatch(value) else ""

    def need_login(self) -> bool:
        if self.user is not None:
            return False
        self.redirect(f"/login?next={self.request.path}")
        return True

    def down(self) -> None:
        self.html(P.message(self.ctx(), "الخدمة غير متاحة", SERVICE_DOWN, "bolt"), 503)


# -- pages -----------------------------------------------------------------------------
class Home(_Shop):
    async def get(self) -> None:
        if self.limited("pages") or await self.closed():
            return
        try:
            cats = await self.shop.categories()
        except (G4SError, G4SUnavailable):
            return self.down()
        # ?preview=1, for an owner signed in to the store: every offer that hasn't ended, with its state
        preview = (self.get_query_argument("preview", "") == "1" and self.user is not None
                   and self.shop.is_owner(self.user.telegram_id))
        offers = home_offers(self.banners, utcnow(), preview)
        self.html(P.home(self.ctx(), cats, self.shop.money, offers, preview))

    def head(self) -> None:  # Render's health check
        self.set_status(200)


class BannerTap(_Shop):
    """A tap on one of the owner's banners: counted, then on to where it points (banners.click
    only ever gives a page of the store or an https address the owner set)."""

    async def get(self, bid: str) -> None:
        if self.limited("pages"):
            return
        try:
            link = await self.shop.banners.click(bid)
        except Exception:
            log.exception("Banner tap failed")
            link = None
        self.redirect(link or "/")


class Games(_Shop):
    async def get(self) -> None:
        if self.limited("pages") or await self.closed():
            return
        try:
            cats = await self.shop.categories()
        except (G4SError, G4SUnavailable):
            return self.down()
        self.html(P.games(self.ctx(), cats, self.shop.money))


class CategoryPage(_Shop):
    async def get(self, key: str) -> None:
        if self.limited("pages") or await self.closed():
            return
        try:
            cat = await self.shop.category(key)
        except (G4SError, G4SUnavailable):
            return self.down()
        if cat is None:
            return self.html(P.message(self.ctx(), "القسم غير موجود", "يمكن انشال أو تغيّر اسمه",
                                       "apps", ("/games", "كل الألعاب")), 404)
        self.html(P.category(self.ctx(), cat, self.shop.money, await self.shop.saved_for(self.user, cat["key"]),
                             self._prefill(), await _game_rating(self.shop, cat)))


class ProductPage(_Shop):
    async def get(self, pid: str) -> None:
        if self.limited("pages") or await self.closed():
            return
        try:
            found = await self.shop.product(int(pid))
        except (G4SError, G4SUnavailable):
            return self.down()
        if found is None:
            return self.html(P.message(self.ctx(), "المنتج غير متوفر", "اختر باقة ثانية", "box",
                                       ("/games", "كل الألعاب")), 404)
        info, cat = found
        self.html(P.product(self.ctx(), info, cat, self.shop.money, await self.shop.saved_for(self.user, cat["key"]),
                            self._prefill(), await _game_rating(self.shop, cat)))


class CartPage(_Shop):
    async def get(self) -> None:
        if self.limited("pages") or await self.closed():
            return
        enabled = await self.shop.payments.enabled()
        low = (await self.shop.payments.limits())[0] if enabled else 0
        failed = await self._failed()
        self.html(P.cart(self.ctx(), enabled, str(low), failed))

    async def _failed(self) -> dict | None:
        tid = self.get_query_argument("failed", "")[:40]
        if not tid or self.user is None:
            return None
        return await self.shop.failed_payment(tid, self.user)


class LoginPage(_Shop):
    async def get(self) -> None:
        if self.limited("pages"):
            return
        target = safe_next(self.get_argument("next", "/"), "/")  # no //other.site, no /\\other.site
        if self.user is not None:
            return self.redirect(target)
        self.html(P.login(self.ctx(), target))


async def _arts(shop: ShopService, items: list) -> tuple[dict, frozenset]:
    """Each order's game picture (product id -> icon data) and which are the owner's own."""
    images = (await shop.repo.get_settings()).get("category_images") or {}
    arts, own = {}, set()
    for pid in {o.product_id for o in items}:
        if is_own_id(pid):
            own.add(pid)
        try:
            p = await shop.catalog.product(pid)
        except Exception:
            p = None
        if p is not None:
            key = category_key(p.category_name)
            arts[pid] = {"key": key, "name": p.category_name, "image": images.get(key, "")}
    return arts, frozenset(own)


class OrdersPage(_Shop):
    async def get(self) -> None:
        if self.limited("pages") or self.need_login():
            return
        items, more = await self.shop.my_orders(self.user)
        arts, own = await _arts(self.shop, items)
        self.html(P.orders(self.ctx(), items, self.shop.money, _params_of, _flatten, arts, own, more))


async def _game_rating(shop, cat: dict) -> tuple[float, int] | None:
    """(average, count) of all the game's products' ratings, once there are enough to show."""
    try:
        got = await shop.orders.ratings.summary(p["id"] for p in cat["products"])
    except Exception:  # the page shows without it
        log.exception("Could not read the game's ratings")
        return None
    return got if got and got[1] >= SHOW_FROM else None


class OrderPage(_Shop):
    """One order, in the receipt's design; only its owner sees it."""
    async def get(self, order_uuid: str) -> None:
        if self.limited("pages") or self.need_login():
            return
        found = await self.shop.my_order(order_uuid, self.user)
        if found is None:
            return self.redirect("/orders")
        order, method = found
        arts, own = await _arts(self.shop, [order])
        rn = await self.shop.rn_info(order.receipt_no)
        mine = order.product_id in own
        self.html(P.order_page(self.ctx(), order, self.user.first_name or "", self.shop.money, _params_of,
                               _flatten, arts.get(order.product_id), mine, method, rn, await self._rate(order),
                               await self._again(order, mine), self._help(order, rn)))

    async def _again(self, order, own: bool) -> str | None:
        """«اشحن مرة ثانية»: the same pack, with the same player ID filled in, while the pack is still sold."""
        if order.status not in ("accept", "reject"):
            return None
        try:
            found = await self.shop.product(order.product_id)
        except (G4SError, G4SUnavailable):
            return None
        if found is None:
            return None
        params = _params_of(order)
        if not own and params and PLAYER_ID.fullmatch(str(params[0][1])):
            return f"/i/{order.product_id}?id={params[0][1]}"
        return f"/i/{order.product_id}"

    def _help(self, order, rn: dict | None) -> list[tuple[str, str]]:
        """«مشكلة في هذا الطلب؟»: support in Telegram and WhatsApp, with the order's number written in the message."""
        from .handlers.common import support_url

        text = quote(f"مرحبا، عندي استفسار عن طلبي رقم {rn['text'] if rn else order.uuid}")
        links = []
        tg = support_url(getattr(self.shop.settings, "support_contact", ""))
        wa = whatsapp_url(getattr(self.shop.settings, "support_whatsapp", ""))
        if tg:
            links.append((f"{tg}?text={text}", "tg"))
        if wa:
            links.append((f"{wa}?text={text}", "wa"))
        if not links and self.shop.bot_username:  # no support contact set: the bot itself
            links.append((f"https://t.me/{self.shop.bot_username}", "tg"))
        return links

    async def _rate(self, order) -> dict | None:
        """The «قيّم طلبك» box: None before the order is done."""
        if order.status != "accept":
            return None
        said = self.get_query_argument("r", "")[:12]
        if not order.rating:
            return {"stars": 0, "said": said}
        mine = None
        if order.rating <= NOTE_UPTO:
            mine = await self.shop.orders.ratings.mine(order.uuid, self.user.hash)
        return {"stars": order.rating, "noted": bool(mine and mine["noted"]),
                "can_note": bool(mine) and not mine["noted"], "said": said}


class RateOrder(_Shop):
    """The form under a completed order: its stars (once, final), or a note after 3 stars or less."""
    def _same_origin(self) -> bool:
        source = self.request.headers.get("Origin") or self.request.headers.get("Referer") or ""
        return bool(source) and urlparse(source).netloc == self.request.host

    async def post(self, order_uuid: str) -> None:
        if self.limited("rate"):
            return
        if not self._same_origin():
            return self.html(P.message(self.ctx(), "طلب غير مسموح", "ارجع لصفحة الطلب وحاول مرة ثانية", "alert",
                                       ("/orders", "طلباتي")), 403)
        if self.user is None:  # signed out meanwhile: sign in, then back to the order
            return self.redirect(f"/login?next=/order/{order_uuid}")
        ratings = self.shop.orders.ratings
        note = self.get_body_argument("note", "")[:2000]
        back = f"/order/{order_uuid}"
        if self.get_body_argument("do", "rate") == "note":
            ok = await ratings.add_note(order_uuid, self.user.hash, note)
            return self.redirect(f"{back}?r={'noted' if ok else 'note_bad'}#rate")
        raw = self.get_body_argument("stars", "")
        if raw not in {"1", "2", "3", "4", "5"}:
            return self.redirect(f"{back}?r=pick#rate")
        try:
            await ratings.rate(order_uuid, self.user.hash, int(raw), note)
        except RateError as exc:
            if exc.code in {"gone", "not_yours"}:
                return self.redirect("/orders")
            return self.redirect(f"{back}?r={exc.code}#rate")
        await self.shop.repo.log_user(self.user.telegram_id, "rated_order", raw)
        self.redirect(f"{back}?r=ok#rate")


class VerifyPage(_Shop):
    """/v: anyone checks that a receipt number is ours (receipts.py). Checking needs a
    sign-in with Telegram, so the owner's log knows who checked; a visitor who is not
    signed in is sent to sign in and comes back to the result."""
    async def _show(self, number: str, result: dict | None) -> None:
        hours = (await self.shop.receipts.settings())["hours"]
        who = (self.user.first_name or "", self.user.telegram_id) if self.user is not None else None
        self.html(P.verify_page(self.ctx(), number, who, result, self.shop.money, _params_of, hours))

    async def _check(self, number: str) -> None:
        if self.user is None:  # sign in first, then straight back to the result
            back = "/v?" + urlencode({"n": "".join(ch for ch in number if ch.isdigit())[:12], "check": "1"})
            return self.redirect("/login?" + urlencode({"next": back}))
        result = await self.shop.verify(number, self.user.telegram_id, client_ip(self))
        await self._show(number, result)

    async def get(self) -> None:
        if self.limited("pages"):
            return
        number = self.get_query_argument("n", "")[:24]
        if self.get_query_argument("check", "") == "1" and number and self.user is not None:
            if self.limited("check"):
                return
            return await self._check(number)
        await self._show(number, None)

    async def post(self) -> None:
        if self.limited("check"):
            return
        await self._check(self.get_body_argument("n", "")[:24])


class ReceiptPage(_Shop):
    async def get(self, checkout_id: str) -> None:
        if self.limited("pages") or self.need_login():
            return
        r = await self.shop.receipt(checkout_id, self.user)
        if r is None:
            return self.redirect("/orders")
        if r["failed"]:  # the card was declined: back to the cart, still full
            return self.redirect(f"/cart?failed={r['topup_id']}")
        orders = [i["order"] for i in r["items"] if i["order"] is not None]
        arts, own = await _arts(self.shop, orders)
        self.html(P.receipt(self.ctx(), r, self.user.first_name or "", self.shop.money, _params_of, _flatten,
                            arts, own))


class AccountPage(_Shop):
    async def get(self) -> None:
        if self.limited("pages") or self.need_login():
            return
        self.html(P.account(self.ctx(), self.user, self.shop.money, await self.shop.runtime.transfers_enabled()))


class StatementPage(_Shop):
    """«كشف الحساب»: the wallet's movements, filtered by kind, period or a search."""
    async def get(self) -> None:
        if self.limited("pages") or self.need_login():
            return
        arg = self.get_query_argument
        data = await self.shop.statement(self.user, arg("t", "")[:10], arg("p", "")[:10], arg("q", "")[:80],
                                         arg("n", "")[:6] or 0)
        self.html(P.statement(self.ctx(), data, self.shop.money))


class MovementPage(_Shop):
    """One movement of the wallet; only its owner sees it."""
    async def get(self, entry_id: str) -> None:
        if self.limited("pages") or self.need_login():
            return
        found = await self.shop.movement(self.user, entry_id)
        if found is None:
            return self.redirect("/statement")
        self.html(P.movement(self.ctx(), found, self.shop.money))


class SecurityPage(_Shop):
    """🛡️ «الأمان»: devices signed in, sign out of them, the account's recent activity."""
    async def get(self) -> None:
        if self.limited("pages") or self.need_login():
            return
        self.html(P.security_page(self.ctx(), await self.shop.security(self.user, self.get_cookie(COOKIE))))


class PolicyShop(_Shop):
    """/terms, /refund, /privacy in the store's own pages, with the store's own figures."""
    async def get(self, kind: str) -> None:
        if self.limited("pages"):
            return
        from .policies import Facts

        redeem = getattr(self.shop, "redeem", None)
        uc, fee = False, ""
        if redeem is not None:
            uc = await redeem.enabled()
            if uc:
                amount = (await redeem.settings())["fee"]
                fee = self.shop.money(amount) if amount > 0 else ""
        keep = 30
        receipts = getattr(self.shop, "receipts", None)
        if receipts is not None:
            keep = (await receipts.settings())["keep_days"]
        ctx = self.ctx()
        facts = Facts(store=self.shop.store_name, bot=self.shop.bot_username, support=ctx["support"],
                      whatsapp=ctx["whatsapp"], uc=uc, uc_fee=fee, keep_days=keep)
        self.html(P.policy(ctx, kind, facts))


class BattlePage(_Shop):
    """/battle: حاسبة معركة الشعبية, open to everyone. ?m=i|t|h&a=…&b=… opens it with a result."""
    async def get(self) -> None:
        if self.limited("pages"):
            return
        from . import battle as B

        mode = B.mode_of(self.get_query_argument("m", "i"))
        my, opp = B.clean(self.get_query_argument("a", "")), B.clean(self.get_query_argument("b", ""))
        self.html(P.battle(self.ctx(), mode, my, opp))


class MePhoto(_Shop):
    """/me/photo: the signed-in customer's own Telegram photo (no one else's), kept by the browser."""
    async def get(self) -> None:
        if self.limited("pages"):
            return
        got = await self.shop.avatar_file(self.user.hash) if self.user is not None else None
        if got is None:
            self.set_status(404)
            return self.finish()
        data, kind = got
        self.set_header("Content-Type", kind)
        self.set_header("Cache-Control", "private, max-age=604800")
        self.finish(data)


class SupportPage(_Shop):
    """«الدعم»: how to reach the store, and answers it already gives on its pages."""
    async def get(self) -> None:
        if self.limited("pages"):
            return
        self.html(P.support_page(self.ctx()))


class IdsPage(_Shop):
    """🎮 «آيدياتي المحفوظة»."""
    async def get(self) -> None:
        if self.limited("pages") or self.need_login():
            return
        self.html(P.ids_page(self.ctx(), await self.shop.saved_page(self.user)))


class TransferPage(_Shop):
    """🔄 Send part of the wallet to another customer."""
    async def get(self) -> None:
        if self.limited("pages") or self.need_login():
            return
        info = await self.shop.transfer_info(self.user)
        self.html(P.transfer_page(self.ctx(), self.user, info, self.shop.money,
                                  to=self.get_query_argument("to", "")[:15],
                                  amount=self.get_query_argument("amount", "")[:10]))


class TransferConfirmPage(_Shop):
    """The transfer checked (who and how much), with the button that sends it."""
    async def get(self) -> None:
        if self.limited("xfer") or self.need_login():
            return
        to, amount = self.get_query_argument("to", "")[:20], self.get_query_argument("amount", "")[:12]
        try:
            checked = await self.shop.transfer_check(self.user, to, amount)
        except ShopError as exc:
            info = await self.shop.transfer_info(self.user)
            return self.html(P.transfer_page(self.ctx(), self.user, info, self.shop.money, str(exc), to, amount))
        self.html(P.transfer_confirm(self.ctx(), checked, self.shop.money))


class TransfersPage(_Shop):
    """«سجل التحويلات»: sent and received."""
    async def get(self) -> None:
        if self.limited("pages") or self.need_login():
            return
        which = self.get_query_argument("f", "")
        which = which if which in ("in", "out") else ""
        rows = await self.shop.transfer_history(self.user, which)
        self.html(P.transfers_page(self.ctx(), rows, which, self.shop.money))


class WalletPage(_Shop):
    async def get(self) -> None:
        if self.limited("pages") or self.need_login():
            return
        payments = self.shop.payments
        enabled = await payments.enabled()
        low, high = await payments.limits()
        tid = self.get_query_argument("failed", "")[:40]
        failed = await self.shop.failed_payment(tid, self.user) if tid else None
        if failed is not None and failed["items"]:
            failed = None  # a cart's payment: shown on the cart
        manual = self.shop.manual
        self.html(P.wallet(self.ctx(), self.user, self.shop.money, low, high, enabled, await manual.open_ways(),
                           await manual.waiting(self.user.hash), failed))


class ManualPage(_Shop):
    """/wallet/barq and /wallet/stc: where to transfer, and the form that tells the owner."""
    async def get(self, key: str) -> None:
        if self.limited("pages") or self.need_login():
            return
        way = next((w for w in await self.shop.manual.open_ways() if w.key == key), None)
        if way is None:  # turned off meanwhile
            return self.redirect("/wallet")
        self.shop.manual.arm(self.get_cookie(COOKIE))  # from now this sign-in may send a picture
        self.html(P.manual_page(self.ctx(), way, secrets.token_hex(16)))


class ManualStatus(_Shop):
    """A transfer this customer sent, and what became of it."""
    async def get(self, rid: str) -> None:
        if self.limited("pages") or self.need_login():
            return
        request = await self.shop.manual.get(rid, self.user.hash)
        if request is None:
            return self.redirect("/wallet")
        if request.status == "pending":
            self.set_header("Refresh", "20")
        self.html(P.manual_status(self.ctx(), request, self.shop.money))


class TopupReceiptPage(_Shop):
    """Back from paying a wallet top-up: the receipt, or a wait while the payment is confirmed."""
    async def get(self, topup_id: str) -> None:
        if self.limited("pages") or self.need_login():
            return
        r = await self.shop.topup_receipt(topup_id, self.user)
        if r is None:
            return self.redirect("/wallet")
        if r["state"] == "failed":  # declined, or ran out
            return self.redirect(f"/wallet?failed={topup_id}")
        self.html(P.topup_receipt(self.ctx(), r, self.user.first_name or "", self.shop.money))


class WaitPage(_Shop):
    async def get(self, topup_id: str) -> None:
        if self.limited("pages") or self.need_login():
            return
        if await self.shop.checkout_state(topup_id, self.user) is None:
            return self.redirect("/orders")
        self.html(P.waiting(self.ctx(), topup_id))


class RedeemPage(_Shop):
    """🎟️ «شحن أكواد UC»: the customer's own code onto a player ID (redeem.py)."""
    async def get(self) -> None:
        if self.limited("pages") or await self.closed() or self.need_login():
            return
        redeem = getattr(self.shop, "redeem", None)
        if redeem is None:
            return self.html(P.message(self.ctx(), "الخدمة غير متاحة", "شحن الأكواد ما هو متاح الحين", "ticket"), 404)
        self.html(P.redeem(self.ctx(), await redeem.enabled(), await redeem.history(self.user.hash),
                           await redeem.settings(), self.shop.money, self.shop.is_owner(self.user.telegram_id)))


class RedeemProof(_Shop):
    """«صورة الإثبات»: Midasbuy's ORDER DETAILS of the customer's own successful code."""
    async def get(self, rid: str) -> None:
        if self.limited("redeem") or self.need_login():
            return
        redeem = getattr(self.shop, "redeem", None)
        picture = await redeem.proof(self.user, rid) if redeem is not None else None
        if picture is None:
            return self.html(P.message(self.ctx(), "الصورة غير متاحة", "جرّب بعد شوي", "receipt"), 404)
        self.set_header("Content-Type", "image/webp")
        self.set_header("Cache-Control", "private, no-store")
        self.finish(picture)


class Asset(RequestHandler):
    def initialize(self, body: str, content_type: str) -> None:
        self.body = body
        self.content_type = content_type

    def get(self) -> None:
        self.set_header("Content-Type", self.content_type)
        self.set_header("Cache-Control", "public, max-age=31536000, immutable")
        self.set_header("X-Content-Type-Options", "nosniff")
        self.finish(self.body)


class GiftShot(RequestHandler):
    """The owner's PUBG screenshots for «كذا يوصلك طلبك» (bot/static/gift)."""
    def get(self, n: str) -> None:
        self.set_header("Content-Type", "image/webp")
        self.set_header("Cache-Control", "public, max-age=31536000, immutable")
        self.set_header("X-Content-Type-Options", "nosniff")
        self.finish(P.GIFT_SHOTS_DATA[int(n)])


# -- JSON API ------------------------------------------------------------------------------
class _Api(_Shop):
    def check_xsrf_cookie(self) -> None:  # the custom header below does that job
        return None

    def body_json(self) -> dict | None:
        if self.request.headers.get("X-Requested-With") != "tr":
            self.json({"error": "طلب غير مسموح"}, 403)
            return None
        if not self.request.headers.get("Content-Type", "").startswith("application/json"):
            self.json({"error": "طلب غير مسموح"}, 415)
            return None
        if len(self.request.body or b"") > 64 * 1024:
            self.json({"error": "الطلب كبير"}, 413)
            return None
        try:
            data = json.loads(self.request.body or b"{}")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            self.json({"error": "بيانات غير صالحة"}, 400)
            return None
        return data


class QuoteApi(_Api):
    async def post(self) -> None:
        if self.limited("quote", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        try:
            # names only for a signed-in customer: a visitor must not look up who is behind an ID
            quote = await self.shop.quote(data.get("items"), with_names=bool(data.get("names")) and self.user is not None)
        except ShopError as exc:
            return self.json({"error": str(exc)}, 400)
        except (G4SError, G4SUnavailable):
            return self.json({"error": SERVICE_DOWN}, 503)
        self.json(self.shop.quote_json(quote, self.user))


class NameApi(_Api):
    """«تحقق من الاسم» in the order sheet (shop.check_player). The ID is never logged."""
    async def post(self) -> None:
        if self.limited("names", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        try:
            pid = int(data.get("pid"))
        except (TypeError, ValueError):
            return self.json({"state": "off"}, 400)
        try:
            self.json(await self.shop.check_player(self.user, pid, str(data.get("id") or "")[:30]))
        except (G4SError, G4SUnavailable):
            self.json({"state": "down"})


class LoginStartApi(_Api):
    async def post(self) -> None:
        if self.limited("login", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        tg_id = parse_tg_id(data.get("telegram_id"))
        if tg_id is None:
            return self.json({"error": "اكتب ايدي تيليجرام أرقام فقط"}, 400)
        began = time.monotonic()
        state, seconds = await self.shop.send_code(tg_id)
        await steady(began)
        # No account, a banned one or a bot it can't reach get the same answer as a code sent,
        # so the page never tells who is a customer; the code step says what to do if none came.
        errors = {
            "wait": f"انتظر {seconds} ثانية قبل طلب كود جديد",
            "limit": "طلبت أكواد كثيرة. حاول بعد ساعة",
            "day": "وصلت حد الأكواد اليوم. ادخل من زر الموقع في البوت، أو حاول بكرة",
        }
        if state in errors:
            return self.json({"error": errors[state]}, 400)
        self.json({"ok": True})


class LoginVerifyApi(_Api):
    async def post(self) -> None:
        if self.limited("verify", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        tg_id, code = parse_tg_id(data.get("telegram_id")), parse_code(data.get("code"))
        if tg_id is None or code is None:
            return self.json({"error": "الكود 6 أرقام"}, 400)
        token, error = await self.shop.verify_code(tg_id, code, device_of(self.request.headers.get("User-Agent", "")))
        if token is None:
            return self.json({"error": error}, 400)
        await self.shop.logout(self.get_cookie(COOKIE))  # the sign-in this browser had before ends
        self.set_cookie(COOKIE, token, path="/", httponly=True, secure=True, samesite="Lax",
                        expires_days=30)
        self.json({"ok": True})


class LogoutApi(_Api):
    async def post(self) -> None:
        if self.body_json() is None:
            return
        await self.shop.logout(self.get_cookie(COOKIE))
        self.clear_cookie(COOKIE, path="/")
        self.json({"ok": True})


class CheckoutApi(_Api):
    async def post(self) -> None:
        if self.limited("checkout", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        if self.user is None:
            return self.json({"error": "سجّل دخول أول"}, 401)
        try:
            result = await self.shop.checkout(self.user, data.get("items"),
                                              str(data.get("expected_total", "")),
                                              str(data.get("method", "")),
                                              str(data.get("checkout_id", "")))
        except ShopError as exc:
            return self.json({"error": str(exc)}, 400)
        except (G4SError, G4SUnavailable):
            return self.json({"error": SERVICE_DOWN}, 503)
        self.json(result)


class TopupApi(_Api):
    async def post(self) -> None:
        if self.limited("checkout", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        if self.user is None:
            return self.json({"error": "سجّل دخول أول"}, 401)
        try:
            self.json(await self.shop.wallet_topup(self.user, data.get("amount")))
        except ShopError as exc:
            self.json({"error": str(exc)}, 400)


class ManualApi(_Api):
    """A customer's transfer, with its picture (the one call that isn't JSON; its size: guard.PROOF_BODY)."""
    async def post(self) -> None:
        if self.limited("manual", as_json=True):
            return
        if self.request.headers.get("X-Requested-With") != "tr":
            return self.json({"error": "طلب غير مسموح"}, 403)
        if self.user is None:
            return self.json({"error": "سجّل دخول أول"}, 401)
        if await self.shop.runtime.maintenance() and not self.shop.is_owner(self.user.telegram_id):
            return self.json({"error": "المتجر تحت الصيانة حالياً، نرجع قريب"}, 400)
        files = self.request.files.get("proof") or []
        try:
            request = await self.shop.manual.submit(
                self.user, self.get_body_argument("rid", ""), self.get_body_argument("way", ""),
                self.get_body_argument("amount", ""), self.get_body_argument("sender", ""),
                files[0]["body"] if files else b"")
        except ManualError as exc:
            return self.json({"error": str(exc)}, 400)
        self.json({"url": f"/wallet/transfer/{request.id}"})


class SessionsApi(_Api):
    async def post(self) -> None:
        if self.limited("quote", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        if self.user is None:
            return self.json({"error": "سجّل دخول أول"}, 401)
        try:
            result = await self.shop.sign_out(self.user, self.get_cookie(COOKIE), str(data.get("which") or ""),
                                              str(data.get("id") or "")[:100])
        except ShopError as exc:
            return self.json({"error": str(exc)}, 400)
        if result.get("url"):
            self.clear_cookie(COOKIE, path="/")
        self.json(result)


class IdsApi(_Api):
    async def post(self) -> None:
        if self.limited("quote", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        if self.user is None:
            return self.json({"error": "سجّل دخول أول"}, 401)
        try:
            self.json(await self.shop.saved_op(self.user, data))
        except ShopError as exc:
            self.json({"error": str(exc)}, 400)


class TransferApi(_Api):
    async def post(self) -> None:
        if self.limited("xfer", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        if self.user is None:
            return self.json({"error": "سجّل دخول أول"}, 401)
        try:
            self.json(await self.shop.transfer(self.user, data.get("to"), data.get("amount"), data.get("tid")))
        except ShopError as exc:
            self.json({"error": str(exc)}, 400)


class OrdersApi(_Api):
    """«تحميل المزيد»: the next orders, as cards."""
    async def post(self) -> None:
        if self.limited("pages", as_json=True):
            return
        data = self.body_json()
        if data is None:
            return
        if self.user is None:
            return self.json({"error": "سجّل دخول أول"}, 401)
        try:
            offset = int(data.get("offset") or 0)
        except (TypeError, ValueError):
            offset = 0
        items, more = await self.shop.my_orders(self.user, offset)
        arts, own = await _arts(self.shop, items)
        self.json({"html": P.order_cards(items, self.shop.money, _params_of, _flatten, arts, own),
                   "count": len(items), "more": more})


class CheckoutStateApi(_Api):
    async def post(self, topup_id: str) -> None:
        if self.limited("pages", as_json=True):
            return
        if self.body_json() is None:
            return
        if self.user is None:
            return self.json({"error": "سجّل دخول أول"}, 401)
        state = await self.shop.checkout_state(topup_id, self.user)
        self.json({"state": state or "missing"})


def _redeem_json(r: dict, money) -> dict:
    tone = {"done": "is-ok", "failed": "is-bad", "review": "is-wait"}.get(r.get("state"), "")
    return {"id": r.get("id", ""), "state": r.get("state", ""), "tone": tone,
            "row": P.redeem_row(r), "card": P.redeem_result(r, money) if tone else ""}


class _RedeemApi(_Api):
    """The three steps of «شحن أكواد UC». Neither the ID nor the code is ever logged."""
    async def ready(self) -> dict | None:
        if self.limited("redeem", as_json=True):
            return None
        data = self.body_json()
        if data is None:
            return None
        if self.user is None:
            self.json({"error": "سجّل دخول أول", "login": True}, 401)
            return None
        if getattr(self.shop, "redeem", None) is None:
            self.json({"error": "الخدمة غير متاحة الحين"}, 503)
            return None
        return data

    async def _balance(self) -> str:
        """The wallet now (a fee taken or given back), for the header."""
        user = await self.shop.repo.get_user(self.user.telegram_id)
        return self.shop.money(user.balance) if user is not None else ""


class RedeemNameApi(_RedeemApi):
    async def post(self) -> None:
        data = await self.ready()
        if data is None:
            return
        out = await self.shop.redeem.name(self.user, str(data.get("player_id") or "")[:30])
        # the fee and the wallet after it, for the confirm step (the owner pays none)
        fee = (await self.shop.redeem.settings())["fee"]
        if out.get("state") in ("found", "down") and fee > 0:
            if self.shop.is_owner(self.user.telegram_id):
                out.update(owner=True)
            else:
                out.update(fee=self.shop.money(fee), after=self.shop.money(self.user.balance - fee),
                           short=self.user.balance < fee)
        self.json(out)


class RedeemStartApi(_RedeemApi):
    async def post(self) -> None:
        data = await self.ready()
        if data is None:
            return
        try:
            r = await self.shop.redeem.start(self.user, str(data.get("player_id") or "")[:30],
                                             str(data.get("code") or "")[:40], owner=self.shop.is_owner(self.user.telegram_id))
        except NeedBalance as exc:
            return self.json({"error": str(exc), "topup": True}, 400)
        except RedeemError as exc:
            return self.json({"error": str(exc)}, 400)
        self.json(dict(_redeem_json(r, self.shop.money), balance=await self._balance()))


class RedeemStateApi(_RedeemApi):
    async def post(self) -> None:
        data = await self.ready()
        if data is None:
            return
        rid = str(data.get("id") or "")
        if not re.fullmatch(r"[0-9a-f]{32}", rid):
            return self.json({"error": "طلب غير صالح"}, 400)
        r = await self.shop.redeem.state(self.user, rid)
        if r is None:
            return self.json({"error": "ما لقينا العملية"}, 404)
        self.json(dict(_redeem_json(r, self.shop.money), balance=await self._balance()))


def shop_routes(shop: ShopService) -> list:
    limits = {"all": Limiter(EVERYTHING), "pages": Limiter(120), "quote": Limiter(60), "login": Limiter(6),
              "verify": Limiter(12), "checkout": Limiter(10),
              "check": Limiter(20), "xfer": Limiter(20), "names": Limiter(20),
              "redeem": Limiter(40), "rate": Limiter(20), "manual": Limiter(6)}
    kw = {"shop": shop, "limits": limits}
    tid = r"([0-9a-f]{32})"
    return [
        (r"/", Home, kw),
        (r"/games/?", Games, kw),
        (r"/b/(b[0-9a-f]{8})", BannerTap, kw),
        (r"/c/([0-9a-f]{10})/?", CategoryPage, kw),
        (r"/i/(\d{1,9})/?", ProductPage, kw),
        (r"/cart/?", CartPage, kw),
        (r"/login/?", LoginPage, kw),
        (r"/orders/?", OrdersPage, kw),
        (r"/account/?", AccountPage, kw),
        (r"/statement/?", StatementPage, kw),
        (r"/security/?", SecurityPage, kw),
        (r"/support/?", SupportPage, kw),
        (r"/me/photo", MePhoto, kw),
        (r"/battle/?", BattlePage, kw),
        (r"/(terms|refund|privacy)/?", PolicyShop, kw),
        (r"/api/sessions", SessionsApi, kw),
        (r"/ids/?", IdsPage, kw),
        (r"/api/ids", IdsApi, kw),
        (r"/transfer/?", TransferPage, kw),
        (r"/transfer/confirm/?", TransferConfirmPage, kw),
        (r"/transfers/?", TransfersPage, kw),
        (r"/api/transfer", TransferApi, kw),
        (r"/redeem/?", RedeemPage, kw),
        (r"/redeem/([0-9a-f]{32})/proof\.webp", RedeemProof, kw),
        (r"/api/redeem/name", RedeemNameApi, kw),
        (r"/api/redeem/start", RedeemStartApi, kw),
        (r"/api/redeem/state", RedeemStateApi, kw),
        (r"/statement/([A-Za-z0-9_-]{1,80})", MovementPage, kw),
        (r"/wallet/?", WalletPage, kw),
        (r"/wallet/(barq|stc)/?", ManualPage, kw),
        (r"/wallet/transfer/([0-9a-f]{32})/?", ManualStatus, kw),
        (PROOF_PATH, ManualApi, kw),
        (r"/receipt/([0-9a-f-]{36})", ReceiptPage, kw),
        (r"/order/([0-9a-f-]{36})", OrderPage, kw),
        (r"/order/([0-9a-f-]{36})/rate", RateOrder, kw),
        (r"/v/?", VerifyPage, kw),
        (r"/api/orders", OrdersApi, kw),
        (r"/topup/([0-9a-f]{32})", TopupReceiptPage, kw),
        (rf"/checkout/{tid}/?", WaitPage, kw),
        (r"/api/quote", QuoteApi, kw),
        (r"/api/name", NameApi, kw),
        (r"/api/login/start", LoginStartApi, kw),
        (r"/api/login/verify", LoginVerifyApi, kw),
        (r"/api/logout", LogoutApi, kw),
        (r"/api/checkout", CheckoutApi, kw),
        (r"/api/topup", TopupApi, kw),
        (rf"/api/checkout/{tid}", CheckoutStateApi, kw),
        (r"/s/app\.css", Asset, {"body": APP_CSS, "content_type": "text/css; charset=utf-8"}),
        (r"/s/app\.js", Asset, {"body": APP_JS, "content_type": "application/javascript; charset=utf-8"}),
        (r"/s/phone3d\.js", Asset, {"body": PHONE3D_JS, "content_type": "application/javascript; charset=utf-8"}),
        (r"/s/g/([1-6])\.webp", GiftShot),
    ]
