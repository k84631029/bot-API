"""HTTP side of the owner web panel (/admin): one page per button of the bot's
owner panel. Classic forms (no script): every POST must come from this site
(Origin / Referer) and carry the session's CSRF token. Money and ban actions
are only requested here; they run after the owner confirms in the bot."""
from __future__ import annotations

import hmac
import logging
import re
import time
from collections import Counter
from decimal import Decimal
from urllib.parse import urlparse

from tornado.web import RequestHandler

from . import admin_pages as A
from .admin import AdminService, image_type, parse_tg_id
from .g4s import G4SError, G4SUnavailable
from .own import is_own_id
from .money import ZERO, InvalidAmount, parse_user_amount, to_decimal
from .repo import normalize_player_id, utcnow
from .shop_assets import APP_CSS
from .shop_pages import esc, person_initials, when
from .stats import ROWS, collect, periods
from .guard import Limiter, steady, visitor_key

log = logging.getLogger(__name__)

COOKIE = "tra"
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; script-src 'none'; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
CAT = r"([0-9a-f]{10})"
PAGE_SIZE = 25
MAX_FIXED_PRICE = Decimal("100000")
LIMIT_MAX = Decimal("10000")
STATUS = {"processing": "⏳ قيد التنفيذ", "wait": "⏳ قيد التنفيذ", "manual": "✋ يدوي، بانتظارك", "unknown": "⏳ قيد التحقق",
          "accept": "✅ مكتمل", "reject": "❌ مرفوض"}
LEDGER = {"order": "طلب", "refund": "استرجاع", "owner_credit": "شحن", "owner_debit": "خصم",
          "transfer_out": "تحويل لـ", "transfer_in": "تحويل من", "transfer_refund": "استرجاع تحويل",
          "topup": "شحن إلكتروني", "code_redeem": "شحن بكود", "card_pay": "دفع بالبطاقة",
          "uc_fee": "رسوم شحن كود UC", "uc_fee_back": "استرجاع رسوم كود UC"}


def _n(amount) -> str:
    return f"{Decimal(amount).quantize(Decimal('0.01'))}"


def _who(user) -> str:
    if user is None:
        return "—"
    return (f'<a href="/admin/customers/{user.telegram_id}">{esc(user.first_name or user.telegram_id)}</a> '
            f'<span class="muted n">{user.telegram_id}</span>')


class _Admin(RequestHandler):
    public = False  # sign-in pages

    def initialize(self, admin: AdminService, limits: dict) -> None:
        self.admin = admin
        self.limits = limits
        self.session = None

    @property
    def tg_login(self) -> bool:
        return bool(getattr(self.admin, "tg_login", False))

    def set_default_headers(self) -> None:
        self.set_header("Cache-Control", "no-store")
        self.set_header("X-Content-Type-Options", "nosniff")
        self.set_header("Referrer-Policy", "same-origin")
        self.set_header("X-Frame-Options", "DENY")
        self.set_header("Content-Security-Policy", CSP)
        self.set_header("Strict-Transport-Security", "max-age=31536000")
        self.set_header("X-Robots-Tag", "noindex, nofollow")

    def check_xsrf_cookie(self) -> None:  # our own token below
        return None

    def _same_origin(self) -> bool:
        source = self.request.headers.get("Origin") or self.request.headers.get("Referer") or ""
        return bool(source) and urlparse(source).netloc == self.request.host

    async def prepare(self) -> None:
        if not self.limits["pages"].allow(visitor_key(self)):
            self.set_status(429)
            self.finish("طلبات كثيرة، انتظر دقيقة.")
            return
        if self.request.method == "POST" and not self._same_origin():
            self.set_status(403)
            self.finish("طلب غير مسموح.")
            return
        try:
            self.session = await self.admin.session(self.get_cookie(COOKIE))
        except Exception:
            log.exception("Admin session lookup failed")
            self.session = None
        if self.public:
            return
        if self.session is None:
            if self.request.method == "GET":
                self.redirect("/admin/login")
            else:
                self.set_status(403)
                self.finish("سجّل دخول مرة ثانية.")
            return
        if self.request.method == "POST":
            given = self.get_body_argument("csrf", "")
            if not given or not hmac.compare_digest(given, self.session.csrf):
                self.redirect(self.request.path + "?m=csrf")

    # -- helpers ----------------------------------------------------------------------------
    @property
    def owner_id(self) -> int:
        return self.session.owner_id

    @property
    def csrf(self) -> str:
        return self.session.csrf if self.session else ""

    def flash(self) -> str:
        return self.get_query_argument("m", "")

    def page(self, title: str, body: str, refresh: int | None = None, status: int = 200,
             back: tuple[str, str] = ("/admin", "لوحة المالك")) -> None:
        self.set_status(status)
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.finish(A.shell(title, body, csrf=self.csrf, refresh=refresh, flash=self.flash(), back=back))

    def back(self, url: str, flash: str = "saved") -> None:
        self.redirect(f"{url}{'&' if '?' in url else '?'}m={flash}")

    def arg(self, name: str, limit: int = 200) -> str:
        return (self.get_body_argument(name, "") or "").strip()[:limit]

    async def log(self, action: str, details: str, shown: str | None = None) -> None:
        await self.admin.log(self.owner_id, action, details, shown)

    async def ask(self, kind: str, params: dict, summary: str, private: str = "") -> None:
        """Send the action to the bot for confirmation and show its status page."""
        action_id = await self.admin.request(self.owner_id, kind, params, summary, private)
        self.redirect(f"/admin/act/{action_id}")

    @property
    def s(self):
        return self.admin


# -- sign in -------------------------------------------------------------------------------
class Login(_Admin):
    public = True

    def get(self) -> None:
        if self.session is not None:
            return self.redirect("/admin")
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.finish(A.login("id", tg_login=self.tg_login))

    async def post(self) -> None:
        if not self.limits["login"].allow(visitor_key(self)):
            return self._login("id", "", "طلبات كثيرة، انتظر دقيقة.")
        raw = self.get_body_argument("tg", "")
        tg_id = parse_tg_id(raw)
        if tg_id is None:
            return self._login("id", "", "اكتب الآيدي أرقام بس.")
        began = time.monotonic()
        state, seconds = await self.admin.send_code(tg_id)
        await steady(began)
        if state == "wait":
            return self._login("code", str(tg_id), f"انتظر {seconds} ثانية قبل كود جديد. استخدم الكود اللي وصلك.")
        if state == "limit":
            return self._login("id", "", "طلبت أكواد كثيرة. حاول بعد ساعة.")
        if state == "day":
            return self._login("id", "", "وصلت حد الأكواد اليوم. ادخل من زر اللوحة في البوت، أو حاول بكرة.")
        if state == "unreachable":
            return self._login("id", "", "ما قدرنا نرسل لك. افتح البوت واضغط /start.")
        self._login("code", str(tg_id))

    def _login(self, step: str, tg: str, error: str = "") -> None:
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.finish(A.login(step, tg, error, self.tg_login))


class LoginVerify(_Admin):
    public = True

    async def post(self) -> None:
        if not self.limits["verify"].allow(visitor_key(self)):
            self.set_header("Content-Type", "text/html; charset=utf-8")
            return self.finish(A.login("id", "", "محاولات كثيرة، انتظر دقيقة.", self.tg_login))
        tg_id = parse_tg_id(self.get_body_argument("tg", ""))
        code = "".join(self.get_body_argument("code", "").split()).translate(
            str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
        if tg_id is None or not re.fullmatch(r"\d{6}", code):
            self.set_header("Content-Type", "text/html; charset=utf-8")
            return self.finish(A.login("code", str(tg_id or ""), "الكود 6 أرقام."))
        began = time.monotonic()
        token, error = await self.admin.verify_code(tg_id, code)
        if token is None:
            await steady(began)
            self.set_header("Content-Type", "text/html; charset=utf-8")
            return self.finish(A.login("code", str(tg_id), error))
        self.set_cookie(COOKIE, token, path="/admin", httponly=True, secure=True, samesite="Strict",
                        expires_days=0.5)
        self.redirect("/admin")


class Logout(_Admin):
    async def post(self) -> None:
        await self.admin.logout(self.get_cookie(COOKIE))
        self.clear_cookie(COOKIE, path="/admin")
        self.redirect("/admin/login")


# -- home & action status ------------------------------------------------------------------
class Home(_Admin):
    async def get(self) -> None:
        now = utcnow()
        day = (await collect(self.s.repo, {"day": periods(now)["day"]}))["day"]
        kpis = [("المبيعات", _n(day.sales)), ("الربح الصافي", _n(day.profit)),
                ("طلبات ناجحة", str(day.ok)), ("عملاء جدد", str(day.new_users))]
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.finish(A.home(kpis, await self.s.runtime.maintenance(), self.csrf, self.flash()))


class ActionPage(_Admin):
    async def get(self, action_id: str) -> None:
        doc = await self.s.action(action_id, self.owner_id)
        if doc is None:
            return self.page("الطلب غير موجود", A.panel("", '<p class="muted">الطلب غير موجود.</p>'), status=404)
        status = doc.get("status")
        summary = esc(doc.get("summary", "")).replace("\n", "<br>")
        if status in ("pending", "running"):
            note = ('<div class="flash flash--wait">افتح البوت واضغط «✅ تنفيذ» على الرسالة اللي وصلتك. '
                    'هذي الصفحة تتحدث لحالها.</div>')
            return self.page("بانتظار تأكيدك في البوت", note + A.panel("", f"<p>{summary}</p>"), refresh=3)
        tone = "ok" if status == "done" else "bad"
        result = esc(doc.get("result", ""))
        body = (f'<div class="flash flash--{tone}">{result}</div>' + A.panel("", f"<p>{summary}</p>")
                + '<a class="btn" href="/admin">لوحة المالك</a>')
        self.page("تم التنفيذ" if status == "done" else "ما تنفذ", body)


# -- statistics -----------------------------------------------------------------------------
class Stats(_Admin):
    async def get(self) -> None:
        now = utcnow()
        totals = await collect(self.s.repo, periods(now))
        heads = ["", "آخر 24 ساعة", "آخر 7 أيام", "آخر 30 يوم"]
        rows = [[esc(label)] + [f'<span class="n">{fn(totals[k])}</span>' for k in ("day", "week", "month")]
                for label, fn in ROWS]
        top = []
        month = totals["month"]
        for name, count in month.products.most_common(10):
            top.append([esc(name), f'<span class="n">{count}</span>',
                        f'<span class="n">{_n(month.product_sales[name])}</span>'])
        report = await self.s.runtime.daily_report()
        body = (A.panel("المبيعات والربح", A.table(heads, rows))
                + A.panel("أكثر المنتجات مبيعاً (آخر 30 يوم)", A.table(["المنتج", "الطلبات", "المبيعات"], top))
                + A.panel("التقرير اليومي", A.switch("/admin/stats", self.csrf, report, "التقرير اليومي")
                          + '<p class="hint-box" style="margin-top:8px">يوصلك في البوت كل يوم الساعة 12 بالليل.</p>'))
        self.page("الإحصائيات", body)

    async def post(self) -> None:
        on = self.arg("on") == "1"
        await self.s.repo.update_settings(daily_report=on)
        self.s.runtime.invalidate()
        await self.log("daily_report", "on" if on else "off")
        self.back("/admin/stats", "on" if on else "off")


# -- credit / debit -------------------------------------------------------------------------
class Adjust(_Admin):
    def initialize(self, admin, limits, sign: int) -> None:
        super().initialize(admin, limits)
        self.sign = sign

    @property
    def title(self) -> str:
        return "شحن رصيد عميل" if self.sign > 0 else "خصم من عميل"

    def get(self) -> None:
        inner = (A.field("tg", "آيدي العميل", value=self.get_query_argument("id", ""), inputmode="numeric", ltr=True)
                 + A.field("amount", "المبلغ", placeholder="مثال: 50", inputmode="decimal", ltr=True)
                 + A.field("note", "ملاحظة (اختياري)", required=False, placeholder="مثل: تحويل بنكي"))
        hint = '<p class="hint-box">بعد الضغط يوصلك زر تأكيد في البوت، وما ينفذ شي قبله.</p>'
        style = "btn--primary" if self.sign > 0 else "btn--danger"
        self.page(self.title, A.panel("", A.form(self.request.path, self.csrf, inner + hint,
                                                 "اطلب التأكيد من البوت", style=style)))

    async def post(self) -> None:
        tg_id = parse_tg_id(self.arg("tg"))
        try:
            amount = parse_user_amount(self.arg("amount"))
        except InvalidAmount:
            amount = None
        if tg_id is None or amount is None:
            return self.back(self.request.path, "bad")
        user = await self.s.repo.get_user(tg_id)
        if user is None:
            return self.back(self.request.path, "notfound")
        note = self.arg("note", 200)
        kind = "credit" if self.sign > 0 else "debit"
        summary = (f"العميل: {user.first_name or '—'} ({tg_id})\n"
                   f"المبلغ: {self.s.money(amount)}\nرصيده الحالي: {self.s.money(user.balance)}"
                   + (f"\nملاحظة: {note}" if note else ""))
        await self.ask(kind, {"tg_id": tg_id, "amount": str(amount), "note": note}, summary)


# -- customers ------------------------------------------------------------------------------
class Customers(_Admin):
    async def get(self) -> None:
        raw = self.get_query_argument("page", "0")
        page = int(raw) if raw.isdigit() else 0
        owners = self.s.settings.owner_ids
        everyone = [(u, d) for u, d in await self.s.repo.all_users() if not u.banned and u.telegram_id not in owners]
        everyone.sort(key=lambda ud: ud[0].created_at or utcnow(), reverse=True)
        pages = max(1, -(-len(everyone) // PAGE_SIZE))
        page = min(page, pages - 1)
        rows = []
        for i, (u, d) in enumerate(everyone[page * PAGE_SIZE:(page + 1) * PAGE_SIZE], page * PAGE_SIZE + 1):
            rows.append([f'<span class="n">{i}</span>', _who(u),
                         f'<span dir="ltr">{esc("@" + u.username) if u.username else "—"}</span>',
                         f'<span class="n">{_n(u.balance)}</span>', esc(when(u.created_at)),
                         esc(when(d.get("last_seen")))])
        body = A.panel(f"{len(everyone)} عميل", A.table(["#", "العميل", "اليوزر", "الرصيد", "التسجيل", "آخر نشاط"], rows)
                       + A.pager("/admin/customers", page, pages))
        self.page("العملاء", body)


class CustomerCard(_Admin):
    async def get(self, raw_id: str) -> None:
        user = await self.s.repo.get_user(int(raw_id))
        if user is None:
            return self.page("العميل غير موجود", A.panel("", '<p class="muted">العميل غير مسجّل.</p>'), status=404)
        repo = self.s.repo
        orders = await repo.orders_by_hash(user.hash)
        ledger = await repo.ledger_by_hash(user.hash, limit=10)
        sent, received = await repo.transfers_of(user.hash)
        done = [o for o in orders if o.status == "accept"]
        spent = sum((o.amount for o in done), ZERO)
        profit = sum((o.amount - o.cost for o in done), ZERO)
        favourite = Counter(o.product_name for o in done).most_common(1)
        players = Counter(normalize_player_id(next(iter(o.params.values()), "")) for o in orders if o.params)
        players.pop("", None)
        kpis = "".join(f'<div class="kpi"><small>{a}</small><b>{b}</b></div>' for a, b in [
            ("الرصيد", _n(user.balance)), ("مجموع الشراء", _n(spent)), ("ربحك منه", _n(profit)),
            ("ناجحة / مرفوضة", f"{len(done)} / {sum(1 for o in orders if o.status == 'reject')}")])
        info = A.table(["", ""], [
            ["الاسم", esc(user.first_name or "—")],
            ["اليوزر", f'<span dir="ltr">{esc("@" + user.username) if user.username else "—"}</span>'],
            ["الآيدي", f'<span class="n">{user.telegram_id}</span>'],
            ["التسجيل", esc(when(user.created_at))],
            ["الحالة", "⛔ محظور" if user.banned else "✅ نشط"],
            ["المنتج المفضل", f"{esc(favourite[0][0])} × {favourite[0][1]}" if favourite else "—"],
            ["آيديات الشحن", f"{len(players)}{' ⚠️ كثيرة' if len(players) > 3 else ''}"],
            ["حوّل لغيره / وصله", f"{len(sent)} / {len(received)}"],
        ])
        uid = user.telegram_id
        chat = f"https://t.me/{user.username}" if user.username else f"tg://user?id={uid}"
        actions = ('<div class="row-actions">'
                   f'<a class="btn btn--sm btn--ok" href="/admin/credit?id={uid}">شحن</a>'
                   f'<a class="btn btn--sm" href="/admin/debit?id={uid}">خصم</a>'
                   + A.post(f"/admin/customers/{uid}", self.csrf, "فك الحظر" if user.banned else "حظر",
                            fields={"ban": "0" if user.banned else "1"},
                            style="btn--ok" if user.banned else "btn--danger", size="btn--sm")
                   + f'<a class="btn btn--sm" href="{esc(chat)}" rel="noopener">مراسلة</a></div>')
        order_rows = [[esc(when(o.created_at)), esc(o.product_name), f'<span class="n">{_n(o.amount)}</span>',
                       esc(STATUS.get(o.status, o.status)), f'<a href="/admin/order?q={o.uuid}">التفاصيل</a>']
                      for o in orders[:10]]
        ledger_rows = [[esc(when(e.created_at)), esc(LEDGER.get(e.type, e.type)),
                        f'<span class="n" dir="ltr">{"+" if e.amount > 0 else ""}{_n(e.amount)}</span>'] for e in ledger]
        ids = " · ".join(f'<span class="mono">{esc(k)}</span> × {c}' for k, c in players.most_common(20)) or "—"
        face = ""
        shop = self.s.app.bot_data.get("shop")
        if shop is not None:
            try:
                face = await shop.avatar(user.hash)  # the customer's Telegram photo, if they have one
            except Exception:
                log.exception("Customer photo lookup failed")
        pic = (f'<img class="cust-face" src="{esc(face)}" alt="">' if face
               else f'<span class="cust-face cust-face--none">{esc(person_initials(user.first_name or str(uid)))}</span>')
        handle = f'<small dir="ltr">@{esc(user.username)}</small>' if user.username else ""
        head = (f'<div class="cust-head">{pic}<div><b dir="auto">{esc(user.first_name or "—")}</b>{handle}'
                f'<small class="n">{uid}</small></div></div>')
        body = (head + f'<div class="kpis">{kpis}</div>' + A.panel("", info + f'<div style="margin-top:12px">{actions}</div>')
                + A.panel("آخر 10 طلبات", A.table(["التاريخ", "المنتج", "المبلغ", "الحالة", ""], order_rows))
                + A.panel("آخر حركات المحفظة", A.table(["التاريخ", "العملية", "المبلغ"], ledger_rows))
                + A.panel("آيديات الشحن", f"<p>{ids}</p>"))
        self.page(user.first_name or str(uid), body)

    async def post(self, raw_id: str) -> None:
        tg_id = int(raw_id)
        user = await self.s.repo.get_user(tg_id)
        if user is None:
            return self.back(self.request.path, "notfound")
        ban = self.arg("ban") == "1"
        if ban and self.s.is_owner(tg_id):
            return self.back(self.request.path, "bad")
        await self.ask("ban" if ban else "unban", {"tg_id": tg_id},
                       f"العميل: {user.first_name or '—'} ({tg_id})\nالرصيد: {self.s.money(user.balance)}")


class Find(_Admin):
    async def get(self) -> None:
        raw = self.get_query_argument("id", "")
        if raw:
            tg_id = parse_tg_id(raw)
            if tg_id is not None and await self.s.repo.get_user(tg_id) is not None:
                return self.redirect(f"/admin/customers/{tg_id}")
            return self.redirect("/admin/find?m=notfound")
        inner = A.field("id", "آيدي العميل", inputmode="numeric", ltr=True)
        box = (f'<form method="get" action="/admin/find" class="form">{inner}'
               '<button class="btn btn--primary" type="submit">افتح البطاقة</button></form>')
        self.page("إدارة عميل", A.panel("", box))


class Banned(_Admin):
    async def get(self) -> None:
        users = [(u, d) for u, d in await self.s.repo.all_users() if u.banned]
        rows = []
        for u, d in users:
            rows.append([_who(u), f'<span class="n">{_n(u.balance)}</span>', esc(when(d.get("banned_at"))) or "—",
                         A.post(f"/admin/customers/{u.telegram_id}", self.csrf, "فك الحظر", fields={"ban": "0"},
                                style="btn--ok")])
        self.page("العملاء المحظورين", A.panel(f"{len(users)} محظور",
                                               A.table(["العميل", "الرصيد", "تاريخ الحظر", ""], rows, "ما فيه محظورين.")))


class Invoices(_Admin):
    async def get(self) -> None:
        now = utcnow()
        users = {u.hash: u for u, _ in await self.s.repo.all_users()}
        owners = {self.s.repo.user_hash(i) for i in self.s.settings.owner_ids}
        by_user: dict[str, list] = {}
        for t in await self.s.repo.all_topups():
            if t.user_hash not in owners:
                by_user.setdefault(t.user_hash, []).append(t)

        def total(items):
            return sum((t.amount for t in items), ZERO)

        ranked = sorted(by_user.items(), key=lambda kv: (len(kv[1]), total(kv[1])), reverse=True)[:10]
        blocks = ""
        for i, (h, items) in enumerate(ranked, 1):
            items.sort(key=lambda t: t.created_at or now, reverse=True)
            paid = [t for t in items if t.status == "paid"]
            rows = [[esc(when(t.created_at)), f'<span class="n">{_n(t.amount)}</span>',
                     "✅ مدفوعة" if t.status == "paid" else ("⌛ منتهية" if t.expired(now) else "⏳ بانتظار الدفع")]
                    for t in items[:10]]
            blocks += A.panel("", f"<p><b>{i}.</b> {_who(users.get(h))} — {len(items)} فاتورة · "
                                  f'<span class="n">{_n(total(items))}</span> · المدفوع {len(paid)} · '
                                  f'<span class="n">{_n(total(paid))}</span> '
                                  f'({round(100 * len(paid) / len(items))}%)</p>'
                                  f'<details class="more-box"><summary>آخر 10 فواتير</summary>'
                                  f'{A.table(["التاريخ", "المبلغ", "الحالة"], rows)}</details>')
        self.page("فواتير العملاء", blocks or A.panel("", '<p class="muted">ما فيه فواتير للحين.</p>'))


# -- transfers ------------------------------------------------------------------------------
class Transfers(_Admin):
    async def get(self) -> None:
        repo = self.s.repo
        on = await self.s.runtime.transfers_enabled()
        cfg = self.s.settings
        pending = await repo.pending_transfers(limit=50)

        async def rows(items, with_actions: bool):
            out = []
            for t in items:
                sender = await repo.get_user_by_hash(t.from_hash)
                receiver = await repo.get_user_by_hash(t.to_hash)
                row = [esc(when(t.created_at if with_actions else t.decided_at)), _who(sender), _who(receiver),
                       f'<span class="n">{_n(t.amount)}</span>']
                if with_actions:
                    row.append('<div class="row-actions">'
                               + A.post("/admin/transfers/decide", self.csrf, "موافقة",
                                        fields={"id": t.id, "ok": "1"}, style="btn--ok")
                               + A.post("/admin/transfers/decide", self.csrf, "رفض",
                                        fields={"id": t.id, "ok": "0"}, style="btn--danger") + "</div>")
                out.append(row)
            return out

        heads = ["التاريخ", "من", "إلى", "المبلغ"]
        body = (A.panel("", A.switch("/admin/transfers", self.csrf, on, "التحويل بين العملاء")
                        + f'<p class="hint-box" style="margin-top:8px">الحدود: من {self.s.money(cfg.transfer_min)} '
                          f'إلى {self.s.money(cfg.transfer_max)}، و{cfg.transfers_per_day} تحويلات في اليوم لكل عميل.</p>')
                + A.panel(f"المعلّقة ({len(pending)})", A.table(heads + [""], await rows(pending, True),
                                                                "ما فيه تحويلات معلّقة."))
                + A.panel("آخر المقبولة", A.table(heads, await rows(await repo.recent_transfers("approved", 15), False)))
                + A.panel("آخر المرفوضة", A.table(heads, await rows(await repo.recent_transfers("rejected", 15), False))))
        self.page("التحويل بين العملاء", body)

    async def post(self) -> None:
        on = self.arg("on") == "1"
        await self.s.repo.update_settings(transfers_enabled=on)
        self.s.runtime.invalidate()
        await self.log("transfers", "on" if on else "off")
        self.back("/admin/transfers", "on" if on else "off")


class TransferDecide(_Admin):
    async def post(self) -> None:
        transfer_id = self.arg("id")
        if not re.fullmatch(r"[0-9a-f]{32}", transfer_id):
            return self.back("/admin/transfers", "bad")
        transfer = next((t for t in await self.s.repo.pending_transfers(limit=100) if t.id == transfer_id), None)
        if transfer is None:
            return self.back("/admin/transfers", "notfound")
        sender = await self.s.repo.get_user_by_hash(transfer.from_hash)
        receiver = await self.s.repo.get_user_by_hash(transfer.to_hash)
        approve = self.arg("ok") == "1"
        summary = (f"من: {sender.first_name if sender else '?'} ({sender.telegram_id if sender else '?'})\n"
                   f"إلى: {receiver.first_name if receiver else '?'} ({receiver.telegram_id if receiver else '?'})\n"
                   f"المبلغ: {self.s.money(transfer.amount)}")
        await self.ask("transfer_approve" if approve else "transfer_reject", {"id": transfer_id}, summary)


class Blocked(_Admin):
    async def get(self) -> None:
        entries = await self.s.repo.blocked_players(limit=100)
        rows = [[f'<span class="mono">{esc(value)}</span>', esc(when(at)),
                 A.post("/admin/blocked", self.csrf, "فك الحظر", fields={"remove": tag}, style="btn--ok")]
                for tag, value, at in entries]
        add = A.form("/admin/blocked", self.csrf, A.field("player", "آيدي اللاعب", ltr=True), "حظر الآيدي",
                     style="btn--danger")
        body = (A.panel("حظر آيدي جديد", '<p class="hint-box" style="margin-bottom:12px">أي طلب على هذا الآيدي '
                                       'ينرفض قبل الخصم، ويوصلك تنبيه.</p>' + add)
                + A.panel(f"الآيديات المحظورة ({len(entries)})", A.table(["الآيدي", "من", ""], rows, "ما فيه آيديات محظورة.")))
        self.page("آيديات محظورة", body)

    async def post(self) -> None:
        tag = self.arg("remove", 64)
        if tag:
            if not re.fullmatch(r"[0-9a-f]{32}", tag):
                return self.back("/admin/blocked", "bad")
            value = await self.s.repo.unblock_player(tag)
            if value is not None:
                await self.log("player_unblock", value, shown="")
            return self.back("/admin/blocked", "unblocked")
        player = self.arg("player", 121)
        if not player or len(player) > 120 or "\n" in player:
            return self.back("/admin/blocked", "bad")
        created = await self.s.repo.block_player(player, self.owner_id)
        if created:
            await self.log("player_block", player, shown="")
        self.back("/admin/blocked", "blocked" if created else "exists")


# -- online payments ------------------------------------------------------------------------
class Payments(_Admin):
    async def get(self) -> None:
        cfg = self.s.settings
        on = await self.s.runtime.payments_enabled()
        low, high = await self.s.runtime.topup_limits(cfg.topup_min, cfg.topup_max)
        now = utcnow()
        rows = []
        for t in await self.s.repo.recent_topups(limit=25):
            user = await self.s.repo.get_user_by_hash(t.user_hash)
            state = "✅ مدفوعة" if t.status == "paid" else ("⌛ منتهية" if t.expired(now) else "⏳ بانتظار الدفع")
            rows.append([esc(when(t.created_at)), _who(user), f'<span class="n">{_n(t.amount)}</span>', state])
        limits = A.form("/admin/payments/limits", self.csrf,
                        A.field("low", "أقل مبلغ للفاتورة", value=_n(low), inputmode="decimal", ltr=True)
                        + A.field("high", "أعلى مبلغ للفاتورة", value=_n(high), inputmode="decimal", ltr=True),
                        "حفظ الحدود")
        body = (A.panel("", A.switch("/admin/payments", self.csrf, on, "الدفع الإلكتروني"))
                + await self._manual(now)
                + A.panel("حدود الفاتورة (ر.س)", limits)
                + A.panel("آخر الفواتير", A.table(["التاريخ", "العميل", "المبلغ", "الحالة"], rows, "ما فيه فواتير.")))
        self.page("الدفع الإلكتروني", body)

    async def post(self) -> None:
        on = self.arg("on") == "1"
        await self.s.repo.update_settings(payments_enabled=on)
        self.s.runtime.invalidate()
        await self.log("payments", "on" if on else "off")
        self.back("/admin/payments", "on" if on else "off")


    async def _manual(self, now) -> str:
        """برق and STC Bank: the owner's account for each, and the transfers waiting for an answer."""
        shop = self.admin.app.bot_data.get("shop")
        if shop is None:
            return ""
        out = ""
        for way in (await shop.manual.ways()).values():
            state = ('<span class="state state--on">🟢 شغّال</span>' if way.on
                     else '<span class="state state--off">🔴 متوقف</span>')
            fields = (f'<input type="hidden" name="way" value="{way.key}">'
                      + A.field("number", "رقم الجوال أو الآيبان", value=way.number, placeholder="05xxxxxxxx", ltr=True)
                      + A.field("holder", f"اسم صاحب الحساب في {way.title}", value=way.holder)
                      + f'<label style="display:flex;align-items:center;gap:8px;margin:4px 0 14px"><input type="checkbox" name="on" value="1"{" checked" if way.on else ""}> '
                        'يظهر للعملاء في صفحة شحن الرصيد</label>'
                        '<p class="hint-box">بعد الحفظ يوصلك زر تأكيد في البوت، وما يتغيّر الحساب ولا يظهر قبله. الإيقاف يصير على طول.</p>')
            out += A.panel(f"التحويل عن طريق {way.title}", f"<p>{state}</p>"
                           + A.form("/admin/payments/ways", self.csrf, fields, "حفظ"))
        rows = []
        for r in await shop.manual.waiting():
            user = await self.s.repo.get_user_by_hash(r.user_hash)
            rows.append([esc(when(r.created_at)), _who(user), f'<span class="n">{_n(r.amount)}</span>', esc(r.title), esc(r.sender),
                         A.post("/admin/payments/resend", self.csrf, "أرسلها لي في البوت", fields={"id": r.id})])
        return out + A.panel(f"تحويلات تنتظر قرارك ({len(rows)})",
                             '<p class="hint-box">القبول والرفض من رسالة البوت. اقبل بعد ما تشوف المبلغ في حسابك.</p>'
                             + A.table(["التاريخ", "العميل", "المبلغ", "الطريقة", "اسم المحوّل", ""], rows, "ما فيه تحويلات معلّقة."))


class ManualWays(_Admin):
    """Where customers send their money: a new number or name, or showing it, counts only after
    «تنفيذ» in the bot. Hiding one is at once."""

    async def post(self) -> None:
        shop = self.admin.app.bot_data.get("shop")
        key, on = self.arg("way"), self.arg("on") == "1"
        new = shop.manual.typed(key, on, self.arg("number"), self.arg("holder")) if shop else None
        if new is None:
            return self.back("/admin/payments", "way_bad")
        now = (await shop.manual.ways())[key]
        same = (new.number, new.holder) == (now.number, now.holder)
        if same and on == now.on:
            return self.back("/admin/payments")
        params = shop.manual.sealed(new)
        if same and not on:
            await shop.manual.apply_way(params)
            await self.log("way", f"{key} off")
            return self.back("/admin/payments", "off")
        summary = f"{new.title}: {'يظهر للعملاء' if on else 'ما يظهر للعملاء'}" + ("" if same else "\nالحساب: جديد")
        private = f"الرقم: {new.shown}\nالاسم: {new.holder}"  # in the bot only: never kept in clear or logged
        if now.number and not same:
            private += f"\n\nبدل: {now.shown}\n{now.holder}"
        await self.ask("way", params, summary, private)


class ManualResend(_Admin):
    async def post(self) -> None:
        shop = self.admin.app.bot_data.get("shop")
        sent = shop is not None and await shop.manual.send_again(self.arg("id"), self.owner_id)
        self.back("/admin/payments", "resent" if sent else "notfound")


class PaymentLimits(_Admin):
    async def post(self) -> None:
        try:
            low, high = parse_user_amount(self.arg("low")), parse_user_amount(self.arg("high"))
        except InvalidAmount:
            return self.back("/admin/payments", "bad")
        if low > high or high > LIMIT_MAX:
            return self.back("/admin/payments", "bad")
        await self.s.repo.update_settings(topup_min=str(low), topup_max=str(high))
        self.s.runtime.invalidate()
        await self.log("topup_limits", f"{low} - {high}")
        self.back("/admin/payments")


# -- products: shown, names -----------------------------------------------------------------
async def _categories(s):
    return await s.catalog.categories()  # every category, shown or not


class Products(_Admin):
    async def get(self) -> None:
        try:
            cats = await _categories(self.s)
        except (G4SError, G4SUnavailable):
            return self.page("المنتجات المعروضة", A.panel("", '<p class="muted">تعذّر تحميل المنتجات من المزود.</p>'))
        visible = await self.s.runtime.visible_products()
        rows = []
        for c in sorted(cats, key=lambda c: c.name):
            shown = sum(1 for p in c.products if p.id in visible)
            name = await self.s.runtime.category_name(c)
            rows.append([f'<a href="/admin/products/{c.key}">{esc(name)}</a>',
                         f'<span class="n">{shown} / {len(c.products)}</span>',
                         "🟢" if shown else "⚪"])
        self.page("المنتجات المعروضة", A.panel(f"{len(cats)} قسم", A.table(["القسم", "المعروض", ""], rows)))


class ProductsCategory(_Admin):
    async def get(self, key: str) -> None:
        cat = await self.s.catalog.category(key)
        if cat is None:
            return self.redirect("/admin/products?m=notfound")
        visible = await self.s.runtime.visible_products()
        path = f"/admin/products/{key}"
        rows = []
        for p in cat.products:
            on = p.id in visible
            name = await self.s.runtime.product_name(p)
            rename = (f'<form method="post" action="{path}" class="inline"><input type="hidden" name="csrf" '
                      f'value="{esc(self.csrf)}"><input type="hidden" name="product" value="{p.id}">'
                      f'<input name="name" value="{esc(name if name != p.name else "")}" placeholder="{esc(p.name)}" '
                      f'maxlength="60" dir="auto"><button class="btn btn--xs" type="submit">حفظ الاسم</button></form>')
            rows.append([f"{esc(name)}<br><small class=\"muted\">{esc(p.name)} · #{p.id}"
                         f"{'' if p.available else ' · غير متوفر عند المزود'}</small>",
                         f'<span class="n">{p.price}</span>',
                         A.post(path, self.csrf, "إخفاء" if on else "إظهار", fields={"toggle": str(p.id)},
                                style="btn--danger" if on else "btn--ok"),
                         rename])
        cname = await self.s.runtime.category_name(cat)
        cat_form = A.form(path, self.csrf, A.field("category_name", "اسم القسم للعملاء", value=cname if cname != cat.name else "",
                                                   placeholder=cat.name, required=False)
                          + '<p class="hint-box">اتركه فاضي عشان يرجع اسم المزود.</p>', "حفظ اسم القسم")
        bulk = ('<div class="row-actions">' + A.post(path, self.csrf, "إظهار الكل", fields={"all": "1"}, style="btn--ok",
                                                      size="btn--sm")
                + A.post(path, self.csrf, "إخفاء الكل", fields={"all": "0"}, style="btn--danger", size="btn--sm") + "</div>")
        body = (A.panel("", bulk) + A.panel("المنتجات", A.table(["المنتج", "تكلفة المزود", "", "اسم للعملاء"], rows))
                + A.panel("اسم القسم", cat_form))
        self.page(cname, body)

    async def post(self, key: str) -> None:
        s = self.s
        cat = await s.catalog.category(key)
        if cat is None:
            return self.redirect("/admin/products?m=notfound")
        path = f"/admin/products/{key}"
        if self.arg("all") in {"0", "1"}:
            show = self.arg("all") == "1"
            await s.repo.set_products_visible([p.id for p in cat.products], show)
            s.runtime.invalidate()
            await self.log("category_show" if show else "category_hide", cat.name)
            return self.back(path)
        if self.arg("toggle").isdigit():
            product = next((p for p in cat.products if p.id == int(self.arg("toggle"))), None)
            if product is None:
                return self.back(path, "notfound")
            s.runtime.invalidate()
            show = not await s.runtime.is_visible(product.id)
            await s.repo.set_products_visible([product.id], show)
            s.runtime.invalidate()
            await self.log("product_show" if show else "product_hide", f"{product.id} {product.name}")
            return self.back(path)
        if self.arg("product").isdigit():
            product = next((p for p in cat.products if p.id == int(self.arg("product"))), None)
            name = self.arg("name", 61)
            if product is None or len(name) > 60 or "\n" in name:
                return self.back(path, "bad")
            await s.repo.set_display_name("product", str(product.id), name or None)
            s.runtime.invalidate()
            await self.log("rename_product", f"{product.name} -> {name or '(الاسم الأصلي)'}")
            return self.back(path)
        name = self.arg("category_name", 61)
        if len(name) > 60 or "\n" in name:
            return self.back(path, "bad")
        await s.repo.set_display_name("category", key, name or None)
        s.runtime.invalidate()
        await self.log("rename_category", f"{cat.name} -> {name or '(الاسم الأصلي)'}")
        self.back(path)


# -- margin and fixed prices ----------------------------------------------------------------
class Margin(_Admin):
    async def get(self) -> None:
        current = await self.s.runtime.margin()
        fixed = len(await self.s.runtime.fixed_prices())
        note = (f'<p class="hint-box">ما تشمل {fixed} منتج لها سعر ثابت، تعدّلها من «أسعار المنتجات».</p>'
                if fixed else "")
        box = A.form("/admin/margin", self.csrf, A.field("value", "نسبة الربح %", value=str(current),
                                                         inputmode="decimal", ltr=True) + note, "حفظ النسبة")
        self.page("نسبة الربح", A.panel(f"الحالية: {current}%", box))

    async def post(self) -> None:
        try:
            value = to_decimal(self.arg("value").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")).rstrip("%"))
        except Exception:
            return self.back("/admin/margin", "bad")
        if value < 0 or value > 500:
            return self.back("/admin/margin", "bad")
        await self.s.repo.update_settings(margin_percent=str(value))
        self.s.runtime.invalidate()
        await self.log("margin", str(value))
        self.back("/admin/margin")


class Prices(_Admin):
    async def get(self) -> None:
        try:
            cats = await _categories(self.s)
            losing = await self.s.runtime.losing_ids(await self.s.catalog.all_products())
        except (G4SError, G4SUnavailable):
            return self.page("أسعار المنتجات", A.panel("", '<p class="muted">تعذّر تحميل المنتجات من المزود.</p>'))
        prices = await self.s.runtime.fixed_prices()
        rows = []
        for c in sorted(cats, key=lambda c: c.name):
            fixed = sum(1 for p in c.products if p.id in prices and p.qty.kind == "one")
            stopped = sum(1 for p in c.products if p.id in losing)
            rows.append([f'<a href="/admin/prices/{c.key}">{esc(await self.s.runtime.category_name(c))}</a>',
                         f'<span class="n">{len(c.products)}</span>', f'<span class="n">{fixed}</span>',
                         f"⛔ {stopped}" if stopped else "—"])
        margin = await self.s.runtime.margin()
        self.page("أسعار المنتجات", A.panel(f"النسبة الدائمة {margin}% · بسعر ثابت {len(prices)}",
                                            A.table(["القسم", "المنتجات", "سعر ثابت", "متوقف"], rows)))


class PricesCategory(_Admin):
    async def get(self, key: str) -> None:
        s = self.s
        cat = await s.catalog.category(key)
        if cat is None:
            return self.redirect("/admin/prices?m=notfound")
        path = f"/admin/prices/{key}"
        margin = await s.runtime.margin()
        was_prices = await s.runtime.was_prices()
        rows = []
        for p in cat.products:
            qty = p.qty.choices[0] if p.qty.kind == "choices" else p.qty.min
            cost, sell = p.price * qty, await s.runtime.price(p, qty)
            fixed = await s.runtime.fixed_price(p)
            if await s.runtime.losing(p):
                kind = "⛔ متوقف (خسارة)"
            elif fixed is not None:
                kind = "🎯 ثابت"
            else:
                kind = f"٪ {margin}%" + ("" if p.qty.kind == "one" else " (كمية)")
            edit = "—"
            if p.qty.kind == "one":
                edit = (f'<form method="post" action="{path}" class="inline"><input type="hidden" name="csrf" '
                        f'value="{esc(self.csrf)}"><input type="hidden" name="product" value="{p.id}">'
                        f'<input name="price" inputmode="decimal" dir="ltr" placeholder="{_n(sell)}" '
                        f'value="{_n(fixed) if fixed is not None else ""}">'
                        f'<button class="btn btn--xs btn--primary" type="submit">حفظ</button></form>')
                if fixed is not None:
                    edit += " " + A.post(path, self.csrf, "رجوع للنسبة", fields={"product": str(p.id), "clear": "1"})
            sale = "—"
            if p.qty.kind == "one":  # crossed out beside the price on the game's page
                was = was_prices.get(p.id)
                sale = (f'<form method="post" action="{path}" class="inline"><input type="hidden" name="csrf" '
                        f'value="{esc(self.csrf)}"><input type="hidden" name="product" value="{p.id}">'
                        f'<input type="hidden" name="what" value="was">'
                        f'<input name="was" inputmode="decimal" dir="ltr" placeholder="مثال {_n(sell * 2)}" '
                        f'value="{_n(was) if was is not None else ""}">'
                        f'<button class="btn btn--xs btn--primary" type="submit">حفظ</button></form>')
                if was is not None:
                    off = f" −{round((was - sell) / was * 100)}%" if was > sell else " (ما يطلع: أقل من السعر)"
                    sale += (f' <span class="n">{off}</span> '
                             + A.post(path, self.csrf, "شيله", fields={"product": str(p.id), "what": "was", "clear": "1"}))
            rows.append([esc(await s.runtime.product_name(p)), f'<span class="n">{cost.quantize(Decimal("0.001"))}</span>',
                         f'<span class="n">{_n(sell)}</span>', f'<span class="n">{_n(sell - cost)}</span>', kind, edit, sale])
        hint = ('<p class="hint-box" style="margin-bottom:12px">السعر الثابت للمنتجات اللي ما فيها كمية بس. لو صارت '
                'تكلفة المزود أعلى من سعرك، المنتج يتوقف للعملاء ويوصلك تنبيه.<br>«قبل الخصم» سعر يطلع مشطوب جنب '
                'السعر مع نسبة الخصم، للعرض بس: العميل يدفع سعر البيع. ما يطلع إذا كان أقل من سعر البيع أو يساويه.</p>')
        self.page(await s.runtime.category_name(cat), A.panel("", hint + A.table(
            ["المنتج", "التكلفة", "سعر البيع", "ربحك", "النوع", "سعر ثابت", "قبل الخصم"], rows)))

    async def post(self, key: str) -> None:
        s = self.s
        cat = await s.catalog.category(key)
        path = f"/admin/prices/{key}"
        product = next((p for p in (cat.products if cat else []) if str(p.id) == self.arg("product")), None)
        if product is None or product.qty.kind != "one":
            return self.back(path, "bad")
        if self.arg("what") == "was":  # the crossed-out price: display only
            if self.arg("clear") == "1":
                was = None
            else:
                try:
                    was = parse_user_amount(self.arg("was"))
                except InvalidAmount:
                    return self.back(path, "bad")
                if was > MAX_FIXED_PRICE:
                    return self.back(path, "bad")
            await s.repo.set_product_was(product.id, was)
            s.runtime.invalidate()
            await self.log("was_price", f"{product.id} {product.name} -> {was if was is not None else '(بدون)'}")
            return self.back(path)
        if self.arg("clear") == "1":
            value = None
        else:
            try:
                value = parse_user_amount(self.arg("price"))
            except InvalidAmount:
                return self.back(path, "bad")
            if value > MAX_FIXED_PRICE:
                return self.back(path, "bad")
        await s.repo.set_product_price(product.id, value)
        s.runtime.invalidate()
        s.runtime.losing_reported.pop(product.id, None)
        if value is not None and product.price > value:
            s.runtime.losing_reported[product.id] = product.price  # he sees it here: no bot alert
        await self.log("fixed_price", f"{product.id} {product.name} -> {value if value is not None else 'النسبة الدائمة'}")
        self.back(path)


class NameCheck(_Admin):
    async def get(self) -> None:
        try:
            cats = [c for c in await self.s.catalog.categories(await self.s.runtime.visible_products())
                    if not all(is_own_id(p.id) for p in c.products)]  # the provider's games only
        except (G4SError, G4SUnavailable):
            return self.page("تحقق اسم اللاعب", A.panel("", '<p class="muted">تعذّر تحميل الأقسام.</p>'))
        rows = []
        for c in cats:
            on = await self.s.runtime.name_check(c.key)
            rows.append([esc(await self.s.runtime.category_name(c)),
                         '<span class="state state--on">شغّال</span>' if on else '<span class="state state--off">متوقف</span>',
                         A.post("/admin/name-check", self.csrf, "إيقاف" if on else "تشغيل", fields={"key": c.key},
                                style="btn--danger" if on else "btn--ok")])
        hint = ('<p class="hint-box" style="margin-bottom:12px">في الأقسام الشغّالة: تحت خانة الآيدي في الموقع زر '
                '«تحقق من الاسم» للعميل المسجّل دخول، وهو الوحيد اللي يسأل المزود في الموقع؛ اللي تحقق يشوف الاسم في '
                'السلة وصفحة الدفع وينحفظ مع طلبه. وفي البوت يطلع الاسم في تأكيد الطلب. '
                'الحماية: نحفظ الاسم 24 ساعة ونفس الآيدي ما نسأل عنه المزود مرة ثانية؛ كل عميل 10 أسئلة للمزود بالساعة '
                '(الزر والبوت مع بعض)، ولو طلع له 5 آيديات بدون لاعب يوقف له ساعة وتوصلك رسالة؛ اللي مو مسجّل دخول ما نسأل '
                'المزود عشانه؛ والموقع كله ما يتعدى 30 سؤال بالدقيقة و300 بالساعة. فعّله لأقسام ببجي بس. إذا ما لقينا '
                'الاسم يكمل الطلب بدونه.</p>')
        self.page("تحقق اسم اللاعب", A.panel("", hint + A.table(["القسم", "الحالة", ""], rows, "ما فيه أقسام معروضة.")))

    async def post(self) -> None:
        key = self.arg("key", 10)
        if not re.fullmatch(r"[0-9a-f]{10}", key):
            return self.back("/admin/name-check", "bad")
        on = await self.s.repo.toggle_name_check(key)
        self.s.runtime.invalidate()
        await self.log("name_check", f"{key} {'on' if on else 'off'}")
        self.back("/admin/name-check", "on" if on else "off")


# -- orders ---------------------------------------------------------------------------------
class OpenOrders(_Admin):
    async def get(self) -> None:
        rows = []
        for o in await self.s.repo.open_orders(limit=50):
            user = await self.s.repo.get_user_by_hash(o.user_hash)
            rows.append([esc(when(o.created_at)), esc(o.product_name), _who(user), f'<span class="n">{_n(o.amount)}</span>',
                         esc(STATUS.get(o.status, o.status)), f'<a href="/admin/order?q={o.uuid}">التفاصيل</a>'])
        self.page("الطلبات المعلّقة", A.panel(f"{len(rows)} طلب", A.table(
            ["التاريخ", "المنتج", "العميل", "المبلغ", "الحالة", ""], rows, "ما فيه طلبات معلّقة ✅")))


class OrderPage(_Admin):
    async def get(self) -> None:
        q = self.get_query_argument("q", "").strip().lower()
        from .receipts import clean_number

        if clean_number(q):  # a receipt number: its page in 🧾 التحقق من الإيصالات
            return self.redirect(f"/admin/verify?n={clean_number(q)}")
        search = ('<form method="get" action="/admin/order" class="form">'
                  + A.field("q", "رقم الطلب أو رقم الإيصال", value=q, ltr=True, placeholder="xxxxxxxx-xxxx-...")
                  + '<button class="btn btn--primary" type="submit">بحث</button></form>')
        body = A.panel("", search)
        if q:
            order = await self.s.repo.get_order(q) if UUID_RE.match(q) else None
            if order is None:
                body += '<div class="flash flash--bad">الطلب غير موجود.</div>'
            else:
                user = await self.s.repo.get_user_by_hash(order.user_hash)
                params = "<br>".join(f"{esc(k)}: <span class=\"mono\">{esc(v)}</span>" for k, v in order.params.items())
                info = A.table(["", ""], [
                    ["المنتج", f"{esc(order.product_name)} × {order.qty}"],
                    ["الحالة", esc(STATUS.get(order.status, order.status))],
                    ["العميل", _who(user)],
                    ["المبلغ / التكلفة", f'<span class="n">{_n(order.amount)} / {order.cost}</span>'],
                    ["سعر المزود", esc(order.provider_price or "—")],
                    ["رقم المزود", f'<span class="mono">{esc(order.provider_order_id or "—")}</span>'],
                    ["البيانات", params or "—"],
                    ["اسم اللاعب", esc(order.player_name or "—")],
                    ["محاولات / آخر خطأ", f"{order.attempts} / {esc(order.last_error or '—')}"],
                    ["التاريخ", esc(when(order.created_at))],
                    ["رقم الطلب", f'<span class="mono">{esc(order.uuid)}</span>'],
                ])
                actions = []
                if not order.is_final:
                    actions.append(A.post("/admin/order", self.csrf, "استرجاع المبلغ للعميل",
                                          fields={"uuid": order.uuid, "do": "refund"}, style="btn--danger", size="btn--sm"))
                if order.params:
                    actions.append(A.post("/admin/order", self.csrf, "حظر آيدي اللاعب",
                                          fields={"uuid": order.uuid, "do": "block"}, size="btn--sm"))
                warn = ('<p class="hint-box" style="margin-top:8px">قبل الاسترجاع تأكد من لوحة المزود إن الطلب ما تنفذ.</p>'
                        if not order.is_final else "")
                body += A.panel("تفاصيل الطلب", info + f'<div class="row-actions" style="margin-top:12px">{"".join(actions)}</div>' + warn)
        self.page("بحث عن طلب", body)

    async def post(self) -> None:
        uuid = self.arg("uuid", 36)
        order = await self.s.repo.get_order(uuid) if UUID_RE.match(uuid) else None
        if order is None:
            return self.back("/admin/order", "notfound")
        if self.arg("do") == "block":
            player = order.params.get("playerId") or next(iter(order.params.values()), "")
            if not player:
                return self.back(f"/admin/order?q={uuid}", "bad")
            created = await self.s.repo.block_player(player, self.owner_id)
            if created:
                await self.log("player_block", player, shown=uuid)
            return self.back(f"/admin/order?q={uuid}", "blocked" if created else "exists")
        if order.is_final:
            return self.back(f"/admin/order?q={uuid}", "bad")
        user = await self.s.repo.get_user_by_hash(order.user_hash)
        await self.ask("refund", {"uuid": uuid},
                       f"الطلب: {order.product_name} × {order.qty}\nالمبلغ: {self.s.money(order.amount)}\n"
                       f"العميل: {user.first_name if user else '?'} ({user.telegram_id if user else '?'})")


class Provider(_Admin):
    async def get(self) -> None:
        try:
            balance, _ = await self.s.api.profile()
            text = f'<div class="kpi"><small>رصيدك عند game4station</small><b>{esc(balance)}</b></div>'
        except (G4SError, G4SUnavailable) as exc:
            text = f'<div class="flash flash--bad">تعذّر جلب الرصيد: {esc(exc)}</div>'
        recheck = A.post("/admin/provider", self.csrf, "تحقق من الطلبات المعلّقة الحين", style="btn--primary",
                         size="btn--sm")
        self.page("رصيدي عند المزود", f'<div class="kpis" style="grid-template-columns:1fr">{text}</div>'
                  + A.panel("", recheck))

    async def post(self) -> None:
        try:
            await self.s.orders.reconcile()
        except (G4SError, G4SUnavailable):
            return self.back("/admin/provider", "provider")
        self.back("/admin/provider", "recheck")


class Maintenance(_Admin):
    async def get(self) -> None:
        on = await self.s.runtime.maintenance()
        hint = '<p class="hint-box" style="margin-top:8px">وقت الصيانة يتوقف البيع في البوت والموقع، وانت بس تقدر تطلب.</p>'
        self.page("الصيانة", A.panel("", A.switch("/admin/maintenance", self.csrf, on, "الصيانة") + hint))

    async def post(self) -> None:
        on = self.arg("on") == "1"
        await self.s.repo.update_settings(maintenance=on)
        self.s.runtime.invalidate()
        await self.log("maintenance", "on" if on else "off")
        self.back("/admin/maintenance", "on" if on else "off")


class Logs(_Admin):
    async def get(self) -> None:
        rows = [[esc(when(at)), f'<span class="n">{owner}</span>', esc(action), esc(details)]
                for at, owner, action, details in await self.s.repo.owner_logs(limit=100)]
        self.page("سجل المالك", A.panel("آخر 100", A.table(["الوقت", "المالك", "العملية", "التفاصيل"], rows, "السجل فاضي.")))


# -- web store: open / closed and game images ------------------------------------------------
class Store(_Admin):
    async def get(self) -> None:
        s = self.s
        on = await s.runtime.store_open()
        try:
            cats = await s.catalog.categories(await s.runtime.visible_products())
        except (G4SError, G4SUnavailable):
            cats = []
        images = (await s.repo.get_settings()).get("category_images") or {}
        rows = []
        for c in cats:
            url = images.get(c.key, "")
            thumb = f'<img class="thumb" src="{esc(url)}" alt="">' if url.startswith("/img/") else "—"
            upload = (f'<form method="post" action="/admin/store/image" class="inline" enctype="multipart/form-data">'
                      f'<input type="hidden" name="csrf" value="{esc(self.csrf)}"><input type="hidden" name="key" value="{c.key}">'
                      f'<input type="file" name="image" accept="image/png,image/jpeg,image/webp" required style="width:180px">'
                      f'<button class="btn btn--xs btn--primary" type="submit">رفع</button></form>')
            remove = (A.post("/admin/store/image", self.csrf, "حذف", fields={"key": c.key, "delete": "1"},
                             style="btn--danger") if url else "")
            rows.append([thumb, esc(await s.runtime.category_name(c)), upload + " " + remove])
        hint = ('<p class="hint-box" style="margin-bottom:12px">صورة طولية لكل لعبة (3:4 أفضل)، PNG أو JPG أو WebP '
                'لين 8 ميجا. تنضغط تلقائياً وتنشال منها البيانات المخفية. استخدم صور عندك حق استخدامها.</p>')
        body = (A.panel("", A.switch("/admin/store", self.csrf, on, "المتجر على الموقع")
                        + '<p class="hint-box" style="margin-top:8px">لما يكون متوقف، يشوف العملاء رسالة '
                          'إن المتجر مغلق، والبوت يشتغل عادي.</p>')
                + A.panel("صور الألعاب", hint + A.table(["الصورة", "اللعبة", ""], rows, "ما فيه أقسام معروضة.")))
        self.page("المتجر على الموقع", body)

    async def post(self) -> None:
        on = self.arg("on") == "1"
        await self.s.repo.update_settings(store_open=on)
        self.s.runtime.invalidate()
        await self.log("store", "on" if on else "off")
        self.back("/admin/store", "on" if on else "off")


class StoreImage(_Admin):
    async def post(self) -> None:
        key = self.arg("key", 10)
        if not re.fullmatch(r"[0-9a-f]{10}", key):
            return self.back("/admin/store", "bad")
        if self.arg("delete") == "1":
            await self.s.delete_image(key)
            await self.log("image_delete", key)
            return self.back("/admin/store", "image_del")
        files = self.request.files.get("image") or []
        if not files:
            return self.back("/admin/store", "image_bad")
        try:
            await self.s.save_image(key, files[0]["body"])
        except ValueError:
            return self.back("/admin/store", "image_bad")
        await self.log("image_upload", key)
        self.back("/admin/store", "image")


class PackImages(_Admin):
    """A picture for each pack of the provider's games the customers see: it fills the
    pack's card on the game's page instead of its number."""
    PATH = "/admin/pack-images"

    async def _packs(self) -> list:
        s = self.s
        cats = await s.catalog.categories(await s.runtime.visible_products())
        return [c for c in cats if any(not is_own_id(p.id) for p in c.products)]

    async def get(self) -> None:
        s = self.s
        try:
            cats = await self._packs()
        except (G4SError, G4SUnavailable):
            return self.page("صور الباقات", A.panel("", '<p class="muted">تعذّر تحميل المنتجات من المزود.</p>'))
        images = await s.runtime.product_images()
        hint = ('<p class="hint-box">صورة لكل باقة تطلع في بطاقتها في صفحة اللعبة بدل الرقم، واسم الباقة كامل تحتها. '
                'المربع في البطاقة مربع: صورة 600×600 تعبّيه كله، والصورة الطولية أو العرضية ينقص من أطرافها. '
                'PNG أو JPG أو WebP لين 8 ميجا، وتنضغط لحالها. الباقة اللي ما لها صورة يطلع فيها الرقم.</p>')
        panels = [A.panel("", hint)]
        for c in cats:
            rows = []
            for p in c.products:
                if is_own_id(p.id):
                    continue
                url = images.get(p.id, "")
                thumb = f'<img class="thumb" src="{esc(url)}" alt="">' if url else "—"
                upload = (f'<form method="post" action="{self.PATH}" class="inline" enctype="multipart/form-data">'
                          f'<input type="hidden" name="csrf" value="{esc(self.csrf)}">'
                          f'<input type="hidden" name="product" value="{p.id}">'
                          f'<input type="file" name="image" accept="image/png,image/jpeg,image/webp" required style="width:180px">'
                          f'<button class="btn btn--xs btn--primary" type="submit">رفع</button></form>')
                remove = (A.post(self.PATH, self.csrf, "حذف", fields={"product": str(p.id), "delete": "1"},
                                 style="btn--danger") if url else "")
                rows.append([thumb, esc(await s.runtime.product_name(p)), upload + " " + remove])
            panels.append(A.panel(esc(await s.runtime.category_name(c)), A.table(["الصورة", "الباقة", ""], rows)))
        if len(panels) == 1:
            panels.append(A.panel("", '<p class="muted">ما فيه باقات من المزود معروضة للعملاء.</p>'))
        self.page("صور الباقات", "".join(panels))

    async def post(self) -> None:
        s = self.s
        raw = self.arg("product", 12)
        if not raw.isdigit() or is_own_id(int(raw)):
            return self.back(self.PATH, "bad")
        pid = int(raw)
        if self.arg("delete") == "1":
            await s.delete_pack_image(pid)
            await self.log("pack_image_delete", raw)
            return self.back(self.PATH, "image_del")
        try:
            known = {p.id for c in await self._packs() for p in c.products}
        except (G4SError, G4SUnavailable):
            return self.back(self.PATH, "bad")
        files = self.request.files.get("image") or []
        if pid not in known or not files:
            return self.back(self.PATH, "image_bad" if pid in known else "bad")
        try:
            await s.save_pack_image(pid, files[0]["body"])
        except ValueError:
            return self.back(self.PATH, "image_bad")
        await self.log("pack_image", raw)
        self.back(self.PATH, "image")


class Logo(_Admin):
    """The store's logo: top right of every page of the site, in place of the mark and the
    name. Without one, the site shows them as before."""
    PATH = "/admin/logo"

    async def get(self) -> None:
        logo = await self.s.runtime.store_logo()
        hint = ('<p class="hint-box">يطلع الشعار فوق يمين كل صفحات الموقع بدل الحرفين واسم المتجر. '
                'الأفضل صورة عرضية بخلفية شفافة (PNG أو WebP)، لين 8 ميجا. الأطراف الفاضية تنقص '
                'لحالها والصورة تنضغط وتنشال منها البيانات المخفية. لو حذفته يرجع الاسم مثل قبل.</p>')
        now = (f'<div class="logo-preview"><img src="{esc(logo["url"])}" alt="الشعار الحالي"></div>'
               if logo else '<p class="muted">ما فيه شعار الحين: الموقع يعرض الحرفين واسم المتجر.</p>')
        upload = (f'<form method="post" action="{self.PATH}" class="inline" enctype="multipart/form-data">'
                  f'<input type="hidden" name="csrf" value="{esc(self.csrf)}">'
                  f'<input type="file" name="image" accept="image/png,image/jpeg,image/webp" required style="width:220px">'
                  f'<button class="btn btn--primary" type="submit">{"تغيير الشعار" if logo else "رفع الشعار"}</button></form>')
        remove = A.post(self.PATH, self.csrf, "حذف الشعار", fields={"delete": "1"}, style="btn--danger") if logo else ""
        self.page("شعار المتجر", A.panel("", hint) + A.panel("الشعار", now + '<div style="margin-top:14px">' + upload + " " + remove + "</div>"))

    async def post(self) -> None:
        if self.arg("delete") == "1":
            await self.s.delete_logo()
            await self.log("logo_delete", "")
            return self.back(self.PATH, "image_del")
        files = self.request.files.get("image") or []
        if not files:
            return self.back(self.PATH, "image_bad")
        try:
            await self.s.save_logo(files[0]["body"])
        except ValueError:
            return self.back(self.PATH, "image_bad")
        await self.log("logo", "")
        self.back(self.PATH, "image")


class Image(RequestHandler):
    """Public: the game images the store pages show."""

    def initialize(self, admin: AdminService, limit: Limiter) -> None:
        self.admin, self.limit = admin, limit

    async def get(self, key: str) -> None:
        if not self.limit.allow(visitor_key(self)):
            self.set_status(429)
            return self.finish()
        found = await self.admin.image(key)
        if found is None:
            self.set_status(404)
            return self.finish()
        kind, data, _ = found
        if image_type(data) != kind:
            self.set_status(404)
            return self.finish()
        self.set_header("Content-Type", kind)
        self.set_header("Cache-Control", "public, max-age=86400")
        self.set_header("X-Content-Type-Options", "nosniff")
        self.set_header("Content-Security-Policy", "default-src 'none'")
        self.finish(data)


class Css(RequestHandler):
    def initialize(self, body: str) -> None:
        self.body = body

    def get(self) -> None:
        self.set_header("Content-Type", "text/css; charset=utf-8")
        self.set_header("Cache-Control", "public, max-age=86400")
        self.finish(self.body)


def admin_routes(admin: AdminService, with_app_css: bool = False) -> list:
    """with_app_css: also serve /s/app.css (when the store is off, it doesn't)."""
    limits = {"pages": Limiter(240), "login": Limiter(6), "verify": Limiter(12)}
    kw = {"admin": admin, "limits": limits}
    pictures = {"admin": admin, "limit": Limiter(600)}  # a page shows dozens, and a phone network shares addresses
    routes = [
        (r"/admin/?", Home, kw),
        (r"/admin/login/?", Login, kw),
        (r"/admin/login/verify", LoginVerify, kw),
        (r"/admin/logout", Logout, kw),
        (r"/admin/act/([0-9a-f]{32})", ActionPage, kw),
        (r"/admin/stats", Stats, kw),
        (r"/admin/credit", Adjust, {**kw, "sign": 1}),
        (r"/admin/debit", Adjust, {**kw, "sign": -1}),
        (r"/admin/customers/?", Customers, kw),
        (r"/admin/customers/(\d{1,15})", CustomerCard, kw),
        (r"/admin/find", Find, kw),
        (r"/admin/banned", Banned, kw),
        (r"/admin/invoices", Invoices, kw),
        (r"/admin/transfers", Transfers, kw),
        (r"/admin/transfers/decide", TransferDecide, kw),
        (r"/admin/blocked", Blocked, kw),
        (r"/admin/payments", Payments, kw),
        (r"/admin/payments/ways", ManualWays, kw),
        (r"/admin/payments/resend", ManualResend, kw),
        (r"/admin/payments/limits", PaymentLimits, kw),
        (r"/admin/products/?", Products, kw),
        (rf"/admin/products/{CAT}", ProductsCategory, kw),
        (r"/admin/margin", Margin, kw),
        (r"/admin/prices/?", Prices, kw),
        (rf"/admin/prices/{CAT}", PricesCategory, kw),
        (r"/admin/name-check", NameCheck, kw),
        (r"/admin/open-orders", OpenOrders, kw),
        (r"/admin/order", OrderPage, kw),
        (r"/admin/provider", Provider, kw),
        (r"/admin/maintenance", Maintenance, kw),
        (r"/admin/logs", Logs, kw),
        (r"/admin/store", Store, kw),
        (r"/admin/store/image", StoreImage, kw),
        (r"/admin/pack-images", PackImages, kw),
        (r"/admin/logo", Logo, kw),
        (rf"/img/{CAT}", Image, pictures),
        (r"/img/(p\d{1,12})", Image, pictures),
        (r"/img/(logo)", Image, pictures),
        (r"/img/(b[0-9a-f]{8})", Image, pictures),  # the home page's offers (admin_banners)
        (r"/s/admin\.css", Css, {"body": A.ADMIN_CSS}),
    ]
    from .admin_showcase import showcase_routes

    routes += showcase_routes(kw)
    from .admin_verify import verify_routes

    routes += verify_routes(kw)
    from .admin_redeem import redeem_routes

    routes += redeem_routes(kw)
    from .admin_banners import banner_routes

    routes += banner_routes(kw)
    from .admin_ratings import rating_routes

    routes += rating_routes(kw)
    if admin.catalog.own is not None:
        from .admin_own import own_routes

        routes += own_routes(kw)
    if with_app_css:
        routes.append((r"/s/app\.css", Css, {"body": APP_CSS}))
    return routes
