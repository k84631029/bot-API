"""HTML for the web store: mobile first, right to left, app-store style.
Everything that comes from the catalog, the owner or the customer is escaped.
Styles and script come from /s/app.css and /s/app.js (see shop_assets), so the
pages run under a strict Content-Security-Policy without inline scripts."""
from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import timedelta, timezone
from urllib.parse import quote

from .shop_assets import APP_CSS, APP_JS

ASSET_VERSION = hashlib.sha1((APP_CSS + APP_JS).encode()).hexdigest()[:10]
RIYADH = timezone(timedelta(hours=3))

STATUS = {
    "processing": ("قيد التنفيذ", "wait"),
    "wait": ("قيد التنفيذ", "wait"),
    "unknown": ("قيد التحقق", "wait"),
    "accept": ("مكتمل", "ok"),
    "reject": ("مرفوض، ورجع المبلغ", "bad"),
}
LEDGER = {
    "order": "طلب", "refund": "استرجاع", "owner_credit": "شحن", "owner_debit": "خصم",
    "transfer_out": "تحويل", "transfer_in": "تحويل وارد", "transfer_refund": "استرجاع تحويل",
    "topup": "شحن إلكتروني",
}
# Steady colors for games without an image (white text on each: contrast 4.5:1 or more).
_COLORS = ["#1F2937", "#7A2E0E", "#0B4A6F", "#155E3B", "#5B2B82", "#8A1C3A", "#3F4A12", "#0F5257", "#6B3A00"]
_STOP = {"of", "the", "and", "for", "id", "uc", "cp", "global"}
_AMOUNT = re.compile(r"\d[\d,]*(?:\.\d+)?")

_ICONS = {
    "home": '<path d="M5 12H3l9-9 9 9h-2"/><path d="M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/><path d="M9 21v-6a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v6"/>',
    "apps": '<rect x="4" y="4" width="6" height="6" rx="1.5"/><rect x="14" y="4" width="6" height="6" rx="1.5"/><rect x="4" y="14" width="6" height="6" rx="1.5"/><rect x="14" y="14" width="6" height="6" rx="1.5"/>',
    "search": '<circle cx="10" cy="10" r="7"/><path d="M21 21l-6-6"/>',
    "bag": '<path d="M6.33 8h11.34a2 2 0 0 1 1.98 2.3l-1.26 8.16A3 3 0 0 1 15.43 21H8.57a3 3 0 0 1-2.96-2.54L4.35 10.3A2 2 0 0 1 6.33 8z"/><path d="M9 11V6a3 3 0 0 1 6 0v5"/>',
    "user": '<circle cx="12" cy="7" r="4"/><path d="M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/>',
    "box": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>',
    "wallet": '<path d="M17 8V5a1 1 0 0 0-1-1H6a2 2 0 0 0 0 4h12a1 1 0 0 1 1 1v3m0 4v3a1 1 0 0 1-1 1H6a2 2 0 0 1-2-2V6"/><path d="M20 12v4h-4a2 2 0 0 1 0-4h4"/>',
    "bolt": '<path d="M13 3v7h6l-8 11v-7H5l8-11"/>',
    "shield": '<path d="M12 3a12 12 0 0 0 8.5 3A12 12 0 0 1 12 21 12 12 0 0 1 3.5 6 12 12 0 0 0 12 3"/><path d="M9 12l2 2 4-4"/>',
    "headset": '<path d="M4 14v-3a8 8 0 1 1 16 0v3"/><path d="M18 19c0 1.66-2.69 3-6 3"/><path d="M4 14a2 2 0 0 1 2-2h1a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/><path d="M15 14a2 2 0 0 1 2-2h1a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2z"/>',
    "coin": '<circle cx="12" cy="12" r="9"/><path d="M14.8 9a2 2 0 0 0-1.8-1h-2a2 2 0 1 0 0 4h2a2 2 0 1 1 0 4h-2a2 2 0 0 1-1.8-1"/><path d="M12 6v2m0 8v2"/>',
    "gem": '<path d="M6 5h12l3 5-8.5 9.5a.7.7 0 0 1-1 0L3 10l3-5"/><path d="M10 12L8 9.8l.6-1"/>',
    "card": '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M3 10h18M7 15h.01M11 15h2"/>',
    "gamepad": '<path d="M2 10a4 4 0 0 1 4-4h12a4 4 0 0 1 4 4v4a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4z"/><path d="M6 12h4M8 10v4M15 11v.01M18 13v.01"/>',
    "flame": '<path d="M12 10.94c2.33-3.31.17-7.82-1-8.94 0 3.4-2.24 5.3-3.67 6.71C5.9 10.11 5 12.32 5 14.29 5 17.99 8.13 21 12 21s7-3 7-6.71c0-1.71-1.23-4.4-2.33-5.59-2.08 3.35-3.26 3.35-4.67 2.24"/>',
    "trophy": '<path d="M8 21h8M12 17v4M7 4h10M17 4v8a5 5 0 0 1-10 0V4"/><circle cx="5" cy="9" r="2"/><circle cx="19" cy="9" r="2"/>',
    "ticket": '<path d="M15 5v2M15 11v2M15 17v2"/><path d="M5 5h14a2 2 0 0 1 2 2v3a2 2 0 0 0 0 4v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-3a2 2 0 0 0 0-4V7a2 2 0 0 1 2-2"/>',
    "chevron": '<path d="M9 6l6 6-6 6"/>',
    "trash": '<path d="M4 7h16M10 11v6M14 11v6M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 1 1 8 0v4"/>',
    "send": '<path d="M10 14L21 3M21 3l-6.5 18a.55.55 0 0 1-1 0L10 14l-7-3.5a.55.55 0 0 1 0-1L21 3"/>',
    "logout": '<path d="M14 8V6a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h7a2 2 0 0 0 2-2v-2"/><path d="M9 12h12l-3-3m0 6l3-3"/>',
    "check": '<path d="M5 12l5 5L20 7"/>',
}


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def icon(name: str, cls: str = "") -> str:
    return (f'<svg class="ic {cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
            f'focusable="false">{_ICONS.get(name, _ICONS["gamepad"])}</svg>')


def when(dt) -> str:
    return dt.astimezone(RIYADH).strftime("%Y-%m-%d %H:%M") if dt else ""


def color_of(key: str) -> str:
    """A steady color per game, for games without an image."""
    return _COLORS[int(key[:6] or "0", 16) % len(_COLORS)]


def initials(name: str) -> str:
    """Two Latin letters when the name has Latin words ("Call of Duty" -> "CD",
    "بطاقات iTunes" -> "IT"), else the first Arabic letter."""
    words = [w for w in re.split(r"[\s\-_:]+", name) if w and not w.isdigit()]
    latin = [w for w in words if w.isascii() and w.lower() not in _STOP]
    if len(latin) >= 2:
        return (latin[0][0] + latin[1][0]).upper()
    if latin:
        return latin[0][:2].upper()
    return words[0][0] if words else "•"


def app_icon(cat: dict, size: str = "") -> str:
    """Game icon in app-store shape: the owner's image, or two letters."""
    inner = (f'<img src="{esc(cat["image"])}" alt="" loading="lazy">' if cat.get("image")
             else f'<span dir="ltr">{esc(initials(cat["name"]))}</span>')
    return f'<span class="app-ic {size}" style="--c:{color_of(cat["key"])}">{inner}</span>'


def split_amount(name: str) -> tuple[str, str]:
    """("660", "UC") from "660 UC"; the whole name when there is no number."""
    m = _AMOUNT.search(name)
    if not m:
        return "", name
    rest = (name[:m.start()] + " " + name[m.end():]).strip(" -–·:")
    return m.group(0).replace(",", ""), re.sub(r"\s+", " ", rest)


# -- layout -------------------------------------------------------------------------------
def shell(ctx: dict, title: str, body: str, tab: str = "", extra_class: str = "") -> str:
    store = ctx["store"]
    user = ctx.get("user")
    if user:
        account = (f'<a class="pill" href="/account" aria-label="رصيد المحفظة">{icon("wallet")}'
                   f'<span class="num">{esc(user["balance_text"])}</span></a>')
    else:
        account = f'<a class="pill" href="/login">{icon("user")}<span>دخول</span></a>'

    def tab_link(name: str, href: str, ic: str, label: str, extra: str = "") -> str:
        current = ' aria-current="page"' if tab == name else ""
        return f'<a class="tab" href="{href}"{current}>{icon(ic)}<span>{label}</span>{extra}</a>'

    tabs = "".join([
        tab_link("home", "/", "home", "الرئيسية"),
        tab_link("games", "/games", "apps", "الألعاب"),
        tab_link("cart", "/cart", "bag", "السلة", '<b class="count" data-cart-count hidden></b>'),
        tab_link("orders", "/orders", "box", "طلباتي"),
        tab_link("account", "/account" if user else "/login", "user", "حسابي"),
    ])
    first = store.split()[0] if store.split() else "TR"
    mark = first[:2].upper() if first.isascii() else first[0]
    full_title = f"{title} | {store}" if title else store
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#FFFFFF">
<meta name="robots" content="noindex">
<title>{esc(full_title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=Readex+Pro:wght@500;600;700&display=swap">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/s/app.css?v={ASSET_VERSION}">
</head>
<body class="{extra_class}">
<header class="bar">
  <div class="wrap bar__in">
    <a class="brand" href="/"><span class="brand__mark" dir="ltr">{esc(mark[:2])}</span><span dir="auto">{esc(store)}</span></a>
    <div class="bar__end">
      {account}
      <a class="iconbtn" href="/cart" aria-label="السلة">{icon("bag")}<b class="count" data-cart-count hidden></b></a>
    </div>
  </div>
</header>
<main id="main">{body}</main>
<nav class="tabbar" aria-label="التنقل">{tabs}</nav>
<div class="toast" role="status" aria-live="polite" data-toast></div>
<script src="/s/app.js?v={ASSET_VERSION}" defer></script>
</body>
</html>"""


def _head(title: str, more: str = "") -> str:
    link = (f'<a class="more" href="{esc(more)}">الكل{icon("chevron", "flip")}</a>' if more else "")
    return f'<div class="head"><h2>{esc(title)}</h2>{link}</div>'


def _app(cat: dict, money, show_from: bool = False) -> str:
    sub = (f'<span class="app__from">من {esc(money(cat["from_price"]))}</span>' if show_from else "")
    return (f'<li><a class="app" href="/c/{cat["key"]}" data-search="{esc(cat["name"])}">'
            f'{app_icon(cat)}<span class="app__name" dir="auto">{esc(cat["name"])}</span>{sub}</a></li>')


# -- pages ----------------------------------------------------------------------------------
def home(ctx: dict, cats: list[dict], money) -> str:
    name = ctx["user"]["name"] if ctx.get("user") else ""
    greet = f"أهلاً {esc(name)}" if name else f"أهلاً بك في {esc(ctx['store'])}"
    if not cats:
        body = (f'<div class="wrap rise"><div class="hello"><p class="muted">{greet}</p>'
                f'<h1 class="display">وش تبي تشحن اليوم؟</h1></div>'
                f'<div class="empty">{icon("box")}<p>ما فيه منتجات معروضة حالياً. ارجع قريب.</p></div></div>')
        return shell(ctx, "", body, "home")
    top = cats[0]
    feature = (f'<a class="feature" href="/c/{top["key"]}" style="--c:{color_of(top["key"])}">'
               f'{app_icon(top)}<div class="feature__body">'
               f'<span class="badge badge--gold">{icon("flame")}الأكثر طلباً</span>'
               f'<h2 dir="auto">{esc(top["name"])}</h2>'
               f'<p>{len(top["products"])} باقة · يبدأ من <span class="num">{esc(money(top["from_price"]))}</span></p>'
               f'<span class="btn btn--primary btn--sm">اشحن الحين</span></div></a>')
    apps = "".join(_app(c, money) for c in cats)
    quick = ""
    for c in cats[:6]:
        p = min(c["products"], key=lambda x: x["price"])
        quick += (f'<li><a class="row" href="/i/{p["id"]}" data-search="{esc(p["name"])} {esc(c["name"])}">'
                  f'{app_icon(c, "app-ic--sm")}<span class="row__t"><b dir="auto">{esc(p["name"])}</b>'
                  f'<small dir="auto">{esc(c["name"])}</small></span>'
                  f'<span class="price-pill">{esc(money(p["price"]))}</span></a></li>')
    body = f"""
<div class="wrap rise">
  <div class="hello"><p class="muted">{greet}</p><h1 class="display">وش تبي تشحن اليوم؟</h1></div>
  <label class="search">{icon("search")}<span class="sr">بحث</span>
    <input type="search" placeholder="ابحث عن لعبة أو باقة" data-search-input autocomplete="off" enterkeyhint="search"></label>
  {feature}
  <section class="sec">{_head("الألعاب", "/games")}<ul class="apps" role="list" data-searchable>{apps}</ul></section>
  <section class="sec">{_head("باقات تبدأ بأقل سعر")}<ul class="rows" role="list" data-searchable>{quick}</ul></section>
  <ul class="trust" role="list">
    <li>{icon("bolt")}<span>شحن فوري</span><small>ينفذ مباشرة</small></li>
    <li>{icon("shield")}<span>دفع آمن</span><small>مدى و Apple Pay</small></li>
    <li>{icon("headset")}<span>دعم سريع</span><small>عبر تيليجرام</small></li>
  </ul>
</div>"""
    return shell(ctx, "", body, "home")


def games(ctx: dict, cats: list[dict], money=None) -> str:
    money = money or (lambda v: f"{v}")
    items = "".join(_app(c, money, show_from=True) for c in cats)
    empty = f'<div class="empty">{icon("apps")}<p>ما فيه ألعاب معروضة حالياً.</p></div>' if not cats else ""
    body = f"""
<div class="wrap page rise">
  <h1 class="page__title">الألعاب</h1>
  <label class="search" style="margin:0 0 20px">{icon("search")}<span class="sr">بحث</span>
    <input type="search" placeholder="ابحث عن لعبة" data-search-input autocomplete="off" enterkeyhint="search"></label>
  <section class="sec" style="margin:0"><ul class="grid" role="list" data-searchable>{items}</ul></section>
  {empty}
</div>"""
    return shell(ctx, "الألعاب", body, "games")


def _pack(p: dict, money, checked: bool) -> str:
    amount, unit = split_amount(p["name"])
    data = (f'data-name="{esc(p["name"])}" data-price-text="{esc(money(p["price"]))}" '
            f'data-fields="{esc(json.dumps(p["fields"], ensure_ascii=False))}" data-kind="{p["qty_kind"]}" '
            f'data-min="{p["qty_min"]}" data-max="{p["qty_max"]}" '
            f'data-choices="{esc(json.dumps(p["qty_choices"]))}"')
    prefix = "من " if p["qty_kind"] != "one" else ""
    big = (f'<span class="pack__amt" dir="ltr">{esc(amount)}</span><span class="pack__unit" dir="auto">{esc(unit)}</span>'
           if amount else f'<span class="pack__amt" style="font-size:17px;line-height:24px" dir="auto">{esc(unit)}</span>')
    return (f'<label class="pack"><input type="radio" name="pid" value="{p["id"]}" {data}{" checked" if checked else ""}>'
            f'<span class="pack__coin" aria-hidden="true">{icon("coin")}</span>{big}'
            f'<span class="pack__price">{prefix}{esc(money(p["price"]))}</span>'
            f'<span class="pack__check" aria-hidden="true">{icon("check")}</span></label>')


def _game(ctx: dict, cat: dict, money, selected: int | None) -> str:
    products = cat["products"]
    pick = next((p for p in products if p["id"] == selected), products[0] if products else None)
    packs = "".join(_pack(p, money, p is pick) for p in products)
    fields = ""
    if pick:
        for i, label in enumerate(pick["fields"]):
            numeric = ' inputmode="numeric"' if i == 0 else ""
            hint = "مثال: 5123456789" if i == 0 else label
            fields += (f'<label class="field"><span>{esc(label)}</span><input name="f{i}" required maxlength="120" '
                       f'autocomplete="off" dir="auto"{numeric} placeholder="{esc(hint)}"></label>')
    body = f"""
<div class="wrap page rise">
  <a class="back" href="/games">{icon("chevron")}الألعاب</a>
  <div class="game-hero">{app_icon(cat, "app-ic--lg")}
    <div><h1 dir="auto">{esc(cat["name"])}</h1>
      <div class="tags"><span class="tag">{icon("bolt")}شحن فوري</span><span class="tag">{icon("box")}{len(products)} باقة</span></div></div>
  </div>
  <form class="buy" data-buy novalidate>
    <section class="step"><h2 class="step__t"><span class="step__n">1</span>اختر الباقة</h2>
      <div class="packs" role="radiogroup" aria-label="الباقات">{packs}</div></section>
    <section class="step"><h2 class="step__t"><span class="step__n">2</span>بيانات الشحن</h2>
      <div class="card"><div data-fields style="display:grid;gap:14px">{fields}</div>
        <div data-qty><input type="hidden" name="qty" value="1"></div>
        <p class="hint">{icon("shield")}تأكد من الآيدي، الشحن ينفذ مباشرة وما يتلغى بعد الدفع.</p>
        <p class="form-error" data-error role="alert"></p></div></section>
    <div class="buybar"><div class="buybar__in">
      <div class="buybar__sum"><small data-sel-name dir="auto">{esc(pick["name"] if pick else "")}</small>
        <b data-price>{esc(money(pick["price"])) if pick else ""}</b></div>
      <button class="iconbtn" type="submit" name="go" value="add" aria-label="أضف للسلة" title="أضف للسلة">{icon("bag")}<b class="plus-dot" aria-hidden="true">+</b></button>
      <button class="btn btn--primary" type="submit" name="go" value="buy">{icon("bolt")}اشحن الحين</button>
    </div></div>
  </form>
</div>"""
    return shell(ctx, cat["name"], body, "games")


def category(ctx: dict, cat: dict, money) -> str:
    return _game(ctx, cat, money, None)


def product(ctx: dict, info: dict, cat: dict, money) -> str:
    return _game(ctx, cat, money, info["id"])


def cart(ctx: dict, payments_on: bool, card_min: str = "0") -> str:
    body = f"""
<div class="wrap page" data-cart data-signed-in="{1 if ctx.get("user") else 0}" data-card="{1 if payments_on else 0}" data-min="{esc(card_min)}">
  <h1 class="page__title">السلة</h1>
  <template data-empty><div class="empty">{icon("bag")}<p>سلتك فاضية.</p><a class="btn btn--primary" href="/games">تصفح الألعاب</a></div></template>
  <div data-cart-body><div class="skeleton"></div></div>
  <div class="checkout card" data-checkout hidden>
    <div class="sum"><span>الإجمالي</span><b data-total></b></div>
    <div class="sum sum--muted" data-balance-row hidden><span>رصيد محفظتك</span><b data-balance></b></div>
    <fieldset class="pay" data-pay>
      <legend>طريقة الدفع</legend>
      <label class="opt"><input type="radio" name="method" value="wallet">{icon("wallet")}
        <span class="opt__t"><b>من المحفظة</b><small data-wallet-note></small></span></label>
      <label class="opt"><input type="radio" name="method" value="card">{icon("card")}
        <span class="opt__t"><b>مدى أو Apple Pay أو بطاقة</b><small data-card-note></small></span></label>
    </fieldset>
    <p class="form-error" data-error role="alert"></p>
    <button class="btn btn--primary btn--block" type="button" data-pay-btn>{icon("lock")}إتمام الدفع</button>
    <a class="btn btn--primary btn--block" href="/login?next=/cart" data-login-btn hidden>{icon("user")}سجّل دخولك للدفع</a>
    <p class="secure">{icon("shield")}دفع آمن، وما نحفظ بيانات بطاقتك</p>
  </div>
</div>"""
    return shell(ctx, "السلة", body, "cart")


def login(ctx: dict, next_url: str) -> str:
    bot = ctx.get("bot_username") or ""
    tg = ""
    if ctx.get("tg_login"):
        tg = (f'<a class="btn btn--tg btn--block" href="/auth/telegram/start?next={quote(next_url, safe="/")}">'
              f'{icon("send")}دخول عبر تيليجرام</a>'
              '<p class="or"><span>أو بكود يوصلك في البوت</span></p>')
    open_bot = (f'<a class="btn btn--block" href="https://t.me/{esc(bot)}?start=id" target="_blank" rel="noopener">'
                f'{icon("send")}افتح البوت <bdi dir="ltr">@{esc(bot)}</bdi></a>') if bot else ""
    body = f"""
<div class="wrap page narrow">
  <div class="auth rise" data-login data-next="{esc(next_url)}">
    <span class="auth__ic">{icon("user")}</span>
    <div><h1>تسجيل الدخول</h1><p class="muted">نفس حسابك ومحفظتك في البوت.</p></div>
    {tg}
    <form data-step="id" novalidate>
      <ol class="steps"><li><span>افتح البوت واضغط <bdi dir="ltr">/start</bdi></span></li><li>انسخ رقم الآيدي اللي يطلع لك في رسالة البوت</li><li>الصقه هنا، ويوصلك كود في تيليجرام</li></ol>
      {open_bot}
      <label class="field"><span>رقم الآيدي في تيليجرام</span>
        <input name="tg" inputmode="numeric" autocomplete="username" placeholder="مثال: 123456789" required dir="ltr"></label>
      <p class="form-error" data-error role="alert"></p>
      <button class="btn btn--primary btn--block" type="submit">أرسل الكود</button>
    </form>
    <form data-step="code" novalidate hidden>
      <label class="field"><span>الكود اللي وصلك في تيليجرام</span>
        <input name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="000000" required dir="ltr" class="code"></label>
      <p class="form-error" data-error role="alert"></p>
      <button class="btn btn--primary btn--block" type="submit">دخول</button>
      <div style="display:flex;justify-content:space-between">
        <button class="btn btn--quiet btn--sm" type="button" data-resend>كود جديد</button>
        <button class="btn btn--quiet btn--sm" type="button" data-change>تغيير الآيدي</button></div>
    </form>
  </div>
</div>"""
    return shell(ctx, "تسجيل الدخول", body, "account")


def orders(ctx: dict, items: list, money, params_of, flatten) -> str:
    cards = ""
    for o in items:
        label, tone = STATUS.get(o.status, ("قيد التحقق", "wait"))
        details = "".join(f'<div><dt>{esc(k)}</dt><dd dir="auto">{esc(v)}</dd></div>' for k, v in params_of(o))
        if o.player_name:
            details += f'<div><dt>اسم اللاعب</dt><dd dir="auto">{esc(o.player_name)}</dd></div>'
        if o.status == "accept" and o.replay:
            details += f'<div><dt>الرد</dt><dd dir="ltr" class="mono">{esc(flatten(o.replay))}</dd></div>'
        cards += (f'<li class="order"><div class="order__top"><b dir="auto">{esc(o.product_name)}'
                  f'{" × " + str(o.qty) if o.qty > 1 else ""}</b><span class="badge badge--{tone}">{label}</span></div>'
                  f'<div class="order__meta"><span class="num">{esc(money(o.amount))}</span><span>{when(o.created_at)}</span></div>'
                  f'<details><summary>التفاصيل</summary><dl>{details}'
                  f'<div><dt>رقم الطلب</dt><dd dir="ltr" class="mono">{esc(o.uuid)}</dd></div></dl></details></li>')
    if not items:
        cards = (f'<li class="empty">{icon("box")}<p>ما عندك طلبات للحين.</p>'
                 '<a class="btn btn--primary" href="/games">تصفح الألعاب</a></li>')
    body = f'<div class="wrap page"><h1 class="page__title">طلباتي</h1><ul class="orders rise" role="list">{cards}</ul></div>'
    return shell(ctx, "طلباتي", body, "orders")


def account(ctx: dict, user, entries: list, money) -> str:
    rows = "".join(
        f'<li><span>{esc(LEDGER.get(e.type, e.type))}</span>'
        f'<b class="{"plus" if e.amount > 0 else "minus"}" dir="ltr">{"+" if e.amount > 0 else ""}{esc(money(e.amount))}</b>'
        f'<small>{when(e.created_at)}</small></li>' for e in entries) or '<li class="muted">ما فيه حركات.</li>'
    topup = f'<a class="btn btn--primary btn--sm" href="/wallet">{icon("plus")}اشحن رصيدك</a>'
    body = f"""
<div class="wrap page rise">
  <h1 class="page__title">حسابي</h1>
  <div class="wallet-card">
    <span class="wallet-card__label">{icon("wallet")}رصيد المحفظة</span>
    <b>{esc(money(user.balance))}</b>
    <small>{esc(user.first_name or "")} · <bdi dir="ltr">{user.telegram_id}</bdi></small>
    {topup}
  </div>
  <section class="sec">{_head("آخر الحركات")}<ul class="ledger" role="list">{rows}</ul></section>
  <button class="btn btn--block" type="button" data-logout style="margin-top:24px">{icon("logout")}تسجيل الخروج</button>
</div>"""
    return shell(ctx, "حسابي", body, "account")


def wallet(ctx: dict, user, money, presets: list, low, high, enabled: bool) -> str:
    """Top up the wallet with a card (the bot sends customers here)."""
    if not enabled:
        form = ('<p class="muted">الدفع الإلكتروني متوقف حالياً. تقدر تشحن بطرق الدفع الأخرى '
                'من «➕ شحن الرصيد» في البوت.</p>')
    else:
        packs = "".join(
            f'<label class="pack"><input type="radio" name="amount" value="{esc(p)}"{" checked" if i == 0 else ""}>'
            f'<span class="pack__coin" aria-hidden="true">{icon("wallet")}</span>'
            f'<span class="pack__amt" dir="ltr">{esc(money(p))}</span>'
            f'<span class="pack__check" aria-hidden="true">{icon("check")}</span></label>'
            for i, p in enumerate(presets))
        form = f"""
  <form class="sec" data-topup novalidate>
    {_head("اختر المبلغ")}
    {f'<div class="packs" role="radiogroup" aria-label="المبالغ">{packs}</div>' if packs else ""}
    <label class="field" style="margin-top:14px"><span>أو اكتب مبلغ (من {esc(money(low))} إلى {esc(money(high))})</span>
      <input name="custom" inputmode="decimal" autocomplete="off" placeholder="مثال: 75" dir="ltr"></label>
    <p class="form-error" data-error role="alert"></p>
    <button class="btn btn--primary btn--block" type="submit" style="margin-top:14px">{icon("card")}متابعة للدفع</button>
    <p class="muted" style="text-align:center;font-size:13px;margin-top:10px">مدى · Apple Pay · فيزا · ماستركارد</p>
  </form>"""
    body = f"""
<div class="wrap page narrow rise">
  <h1 class="page__title">شحن الرصيد</h1>
  <div class="wallet-card">
    <span class="wallet-card__label">{icon("wallet")}رصيدك الحالي</span>
    <b>{esc(money(user.balance))}</b>
    <small>ينضاف لنفس محفظتك في البوت، وتشتري فيه من البوت أو الموقع.</small>
  </div>
  {form}
</div>"""
    return shell(ctx, "شحن الرصيد", body, "account")


def waiting(ctx: dict, topup_id: str) -> str:
    body = f"""
<div class="wrap page narrow">
  <div class="auth" data-wait="{esc(topup_id)}">
    <span class="auth__ic">{icon("bolt")}</span>
    <div><h1 data-wait-title>جاري تنفيذ طلبك</h1>
    <p class="muted" data-wait-text>نتأكد من الدفع وننفذ طلبك. لحظات، ويوصلك إشعار في تيليجرام.</p></div>
    <div class="skeleton" style="height:8px"></div>
    <a class="btn btn--block" href="/orders">طلباتي</a>
  </div>
</div>"""
    return shell(ctx, "جاري التنفيذ", body, "orders")


def message(ctx: dict, title: str, text: str, ic: str = "box", link: tuple[str, str] | None = None) -> str:
    action = f'<a class="btn btn--primary btn--block" href="{esc(link[0])}">{esc(link[1])}</a>' if link else ""
    body = (f'<div class="wrap page narrow"><div class="auth"><span class="auth__ic">{icon(ic)}</span>'
            f'<div><h1>{esc(title)}</h1><p class="muted">{esc(text)}</p></div>{action}</div></div>')
    return shell(ctx, title, body)
