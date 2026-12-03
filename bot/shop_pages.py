"""HTML for the web store (mobile-first, right to left). Everything that comes
from the catalog, the owner or the customer is escaped. Styles and scripts are
served from /s/app.css and /s/app.js (see shop_assets) so the pages run under a
strict Content-Security-Policy without inline scripts."""
from __future__ import annotations

import hashlib
import html
from datetime import timedelta, timezone

from .shop_assets import APP_CSS, APP_JS

ASSET_VERSION = hashlib.sha1((APP_CSS + APP_JS).encode()).hexdigest()[:10]
RIYADH = timezone(timedelta(hours=3))

STATUS = {
    "processing": ("⏳", "قيد التنفيذ", "wait"),
    "wait": ("⏳", "قيد التنفيذ", "wait"),
    "unknown": ("⏳", "قيد التحقق", "wait"),
    "accept": ("✅", "مكتمل", "ok"),
    "reject": ("↩️", "مرفوض ورجع المبلغ", "bad"),
}
LEDGER = {
    "order": "طلب", "refund": "استرجاع", "owner_credit": "شحن", "owner_debit": "خصم",
    "transfer_out": "تحويل", "transfer_in": "تحويل وارد", "transfer_refund": "استرجاع تحويل",
    "topup": "شحن إلكتروني",
}
_PALETTE = [("#F6B11B", "#B45309"), ("#8B5CF6", "#4C1D95"), ("#FB7185", "#9F1239"),
            ("#38BDF8", "#075985"), ("#34D399", "#065F46"), ("#F87171", "#7F1D1D"),
            ("#A78BFA", "#5B21B6"), ("#22D3EE", "#155E75"), ("#FBBF24", "#92400E")]
_ICON_WORDS = [  # first match wins: Fortnite before PUBG ("v-bucks" contains "uc")
    (("fortnite", "فورت", "v-bucks", "vbucks"), "gem"),
    (("pubg", "ببجي", " uc", "uc "), "coin"),
    (("free fire", "فري فاير", "freefire", "جواهر"), "flame"),
    (("call of duty", "cod", "كول اوف", "كول أوف"), "trophy"),
    (("roblox", "روبلوكس", "robux"), "apps"),
    (("itunes", "apple", "google", "play", "steam", "psn", "playstation", "xbox", "بطاق", "card"),
     "card"),
    (("netflix", "shahid", "شاهد", "اشتراك", "spotify"), "ticket"),
]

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
}


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def icon(name: str, cls: str = "") -> str:
    return (f'<svg class="ic {cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
            f'focusable="false">{_ICONS.get(name, _ICONS["gamepad"])}</svg>')


def look(key: str, name: str) -> tuple[str, str, str]:
    """(icon, color 1, color 2) for a category, stable per category."""
    lowered = f" {name.lower()} "
    chosen = next((ic for words, ic in _ICON_WORDS if any(w in lowered for w in words)), "gamepad")
    g1, g2 = _PALETTE[int(key[:6] or "0", 16) % len(_PALETTE)]
    return chosen, g1, g2


def when(dt) -> str:
    return dt.astimezone(RIYADH).strftime("%Y-%m-%d %H:%M") if dt else ""


def _tile(cat: dict, size: str = "") -> str:
    ic, g1, g2 = look(cat["key"], cat["name"])
    inner = (f'<img src="{esc(cat["image"])}" alt="" loading="lazy">' if cat.get("image")
             else icon(ic))
    return f'<span class="tile {size}" style="--g1:{g1};--g2:{g2}">{inner}</span>'


# -- layout ---------------------------------------------------------------------------
def shell(ctx: dict, title: str, body: str, tab: str = "") -> str:
    store = ctx["store"]
    user = ctx.get("user")
    if user:
        account = (f'<a class="wallet" href="/account">{icon("wallet")}'
                   f'<span>{esc(user["balance_text"])}</span></a>')
    else:
        account = f'<a class="signin" href="/login">{icon("user")}<span>دخول</span></a>'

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
    full_title = f"{title} | {store}" if title else store
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#5B3DF5">
<meta name="robots" content="noindex">
<title>{esc(full_title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Almarai:wght@400;700;800&display=swap">
<link rel="stylesheet" href="/s/app.css?v={ASSET_VERSION}">
</head>
<body>
<header class="bar">
  <div class="wrap bar__in">
    <a class="brand" href="/"><span class="brand__mark">{icon("gamepad")}</span><span dir="auto">{esc(store)}</span></a>
    <div class="bar__end">
      {account}
      <a class="cartbtn" href="/cart" aria-label="السلة">{icon("bag")}<b class="count" data-cart-count hidden></b></a>
    </div>
  </div>
</header>
<main id="main">{body}</main>
<nav class="tabbar" aria-label="تنقل سريع">{tabs}</nav>
<div class="toast" role="status" aria-live="polite" data-toast></div>
<script src="/s/app.js?v={ASSET_VERSION}" defer></script>
</body>
</html>"""


def _section_head(title: str, ic: str, more: str = "") -> str:
    link = (f'<a class="more" href="{esc(more)}">عرض الكل{icon("chevron", "flip")}</a>'
            if more else "")
    return f'<div class="head"><h2 class="title">{icon(ic)}{esc(title)}</h2>{link}</div>'


def _product_card(info: dict, cat: dict, money) -> str:
    ic, g1, g2 = look(cat["key"], cat["name"])
    media = (f'<img src="{esc(cat["image"])}" alt="" loading="lazy">' if cat.get("image")
             else icon(ic))
    prefix = "من " if info["qty_kind"] != "one" else ""
    return (f'<li><a class="deal" href="/i/{info["id"]}" data-search="{esc(info["name"])} {esc(cat["name"])}" '
            f'style="--g1:{g1};--g2:{g2}">'
            f'<span class="deal__media">{media}</span>'
            f'<span class="deal__title" dir="auto">{esc(info["name"])}</span>'
            f'<span class="deal__row"><span class="deal__price">{prefix}{esc(money(info["price"]))}</span>'
            f'<span class="deal__go" aria-hidden="true">{icon("plus")}</span></span></a></li>')


# -- pages ------------------------------------------------------------------------------
def home(ctx: dict, cats: list[dict], money) -> str:
    greet = (f"أهلاً {esc(ctx['user']['name'])} 👋" if ctx.get("user") and ctx["user"]["name"]
             else f"أهلاً بك في {esc(ctx['store'])}")
    chips = "".join(
        f'<li><a class="chip" href="/c/{c["key"]}" style="--c:{look(c["key"], c["name"])[2]}">'
        f'<span class="chip__ic">{icon(look(c["key"], c["name"])[0])}</span>'
        f'<span dir="auto">{esc(c["name"])}</span></a></li>' for c in cats[:10])
    promos = "".join(
        f'<li><a class="promo" href="/c/{c["key"]}" style="--p1:{look(c["key"], c["name"])[1]};--p2:{look(c["key"], c["name"])[2]}">'
        + (f'<img class="promo__img" src="{esc(c["image"])}" alt="" loading="lazy">' if c.get("image") else
           f'<span class="promo__art" aria-hidden="true">{icon(look(c["key"], c["name"])[0])}</span>')
        + (f'<span class="promo__badge">{icon("flame")}الأكثر طلباً</span>' if i == 0 else "")
        + f'<span class="promo__body"><span class="promo__title" dir="auto">{esc(c["name"])}</span>'
        f'<span class="promo__sub">يبدأ من {esc(money(c["from_price"]))}</span>'
        f'<span class="promo__cta">اشحن الآن{icon("chevron", "flip")}</span></span></a></li>'
        for i, c in enumerate(cats[:4]))
    dots = "".join(f'<button type="button" class="dot" data-dot aria-label="الشريحة {i + 1}" '
                   f'aria-current="{"true" if i == 0 else "false"}"></button>'
                   for i in range(min(len(cats), 4))) if len(cats) > 1 else ""
    games = "".join(
        f'<li style="--i:{i}"><a class="game" href="/c/{c["key"]}" data-search="{esc(c["name"])}">'
        f'{_tile(c)}<span class="game__name" dir="auto">{esc(c["name"])}</span></a></li>'
        for i, c in enumerate(cats))
    rows = ""
    for c in cats[:8]:
        ic = look(c["key"], c["name"])[0]
        cards = "".join(_product_card(p, c, money) for p in c["products"][:10])
        rows += (f'<section class="sec">{_section_head(c["name"], ic, "/c/" + c["key"])}'
                 f'<ul class="deals scroll" role="list">{cards}</ul></section>')
    empty = ('<div class="empty">' + icon("box") +
             '<p>ما فيه منتجات معروضة حالياً. ارجع قريب!</p></div>') if not cats else ""
    body = f"""
<section class="hero wrap">
  <p class="hero__greet">{greet}</p>
  <h1 class="hero__title">اشحن ألعابك في ثواني</h1>
  <label class="search">{icon("search")}<input type="search" placeholder="ابحث عن لعبة أو باقة" aria-label="بحث" data-search-input autocomplete="off"></label>
  <ul class="chips scroll" role="list">{chips}</ul>
  <div class="promos-wrap" data-carousel>
    <ul class="promos scroll" role="list" data-track>{promos}</ul>
    <div class="dots">{dots}</div>
  </div>
</section>
<div class="wrap">
  <section class="sec">{_section_head("الألعاب", "gamepad", "/games")}<ul class="games" role="list" data-searchable>{games}</ul></section>
  <div data-searchable>{rows}</div>
  {empty}
  <section class="sec">
    <div class="head"><h2 class="title">{icon("shield")}ليش {esc(ctx["store"])}؟</h2></div>
    <ul class="trust" role="list">
      <li style="--t:#D97706"><span class="trust__ic">{icon("bolt")}</span><b>شحن تلقائي</b><span>طلبك يتنفذ مباشرة بعد الدفع.</span></li>
      <li style="--t:#059669"><span class="trust__ic">{icon("shield")}</span><b>دفع آمن</b><span>مدى و Apple Pay والبطاقات.</span></li>
      <li style="--t:#5B3DF5"><span class="trust__ic">{icon("wallet")}</span><b>محفظة واحدة</b><span>نفس رصيدك في البوت والموقع.</span></li>
      <li style="--t:#DB2777"><span class="trust__ic">{icon("headset")}</span><b>دعم فني</b><span>نساعدك في أي مشكلة.</span></li>
    </ul>
  </section>
</div>"""
    return shell(ctx, "", body, "home")


def games(ctx: dict, cats: list[dict]) -> str:
    tiles = "".join(
        f'<li style="--i:{i}"><a class="game" href="/c/{c["key"]}" data-search="{esc(c["name"])}">'
        f'{_tile(c)}<span class="game__name" dir="auto">{esc(c["name"])}</span></a></li>'
        for i, c in enumerate(cats))
    body = (f'<div class="wrap page"><h1 class="page__title">الألعاب</h1>'
            f'<label class="search">{icon("search")}<input type="search" placeholder="ابحث عن لعبة" '
            f'aria-label="بحث" data-search-input autocomplete="off"></label>'
            f'<ul class="games games--page" role="list" data-searchable>{tiles}</ul></div>')
    return shell(ctx, "الألعاب", body, "games")


def category(ctx: dict, cat: dict, money) -> str:
    from . import shop_br

    if shop_br.is_br(cat):
        return shop_br.category(ctx, cat, money)
    cards = "".join(_product_card(p, cat, money) for p in cat["products"])
    body = (f'<div class="wrap page"><div class="cat-head">{_tile(cat, "tile--lg")}'
            f'<div><h1 class="page__title" dir="auto">{esc(cat["name"])}</h1>'
            f'<p class="muted">{len(cat["products"])} باقة · يبدأ من {esc(money(cat["from_price"]))}</p></div></div>'
            f'<ul class="deals deals--grid" role="list">{cards}</ul></div>')
    return shell(ctx, cat["name"], body, "games")


def product(ctx: dict, info: dict, cat: dict, money) -> str:
    numeric = 'inputmode="numeric" '
    fields = "".join(
        f'<label class="field"><span>{esc(label)}</span>'
        f'<input name="f{i}" required maxlength="120" autocomplete="off" dir="auto" '
        f'{numeric if i == 0 else ""}placeholder="{esc(label)}"></label>'
        for i, label in enumerate(info["fields"]))
    if info["qty_kind"] == "choices":
        options = "".join(f'<option value="{n}">{n}</option>' for n in info["qty_choices"])
        qty = f'<label class="field"><span>الكمية</span><select name="qty">{options}</select></label>'
    elif info["qty_kind"] == "range":
        qty = (f'<label class="field"><span>الكمية (من {info["qty_min"]} إلى {info["qty_max"]})</span>'
               f'<input name="qty" type="number" inputmode="numeric" min="{info["qty_min"]}" '
               f'max="{info["qty_max"]}" value="{info["qty_min"]}" required></label>')
    else:
        qty = '<input type="hidden" name="qty" value="1">'
    from . import shop_br

    ic, g1, g2 = look(cat["key"], cat["name"])
    media = (f'<img src="{esc(cat["image"])}" alt="">' if cat.get("image") else icon(ic))
    br = shop_br.is_br(cat)
    if br:
        media = shop_br.product_media(cat)
        g1, g2 = "#3d4b3a", "#1d2420"
    body = f"""
<div class="wrap page{' page--br' if br else ''}">
  <a class="back" href="/c/{cat["key"]}">{icon("chevron")}<span dir="auto">{esc(cat["name"])}</span></a>
  <div class="pcard" style="--g1:{g1};--g2:{g2}">
    <div class="pcard__media">{media}</div>
    <div class="pcard__info">
      <h1 class="pcard__name" dir="auto">{esc(info["name"])}</h1>
      <p class="pcard__price" data-price>{esc(money(info["price"]))}</p>
    </div>
  </div>
  <form class="buy" data-buy data-pid="{info["id"]}" data-name="{esc(info["name"])}" novalidate>
    {fields}{qty}
    <p class="form-error" data-error role="alert"></p>
    <div class="buy__actions">
      <button class="btn btn--primary" type="submit" name="go" value="buy">{icon("bolt")}اشتر الآن</button>
      <button class="btn" type="submit" name="go" value="add">{icon("plus")}أضف للسلة</button>
    </div>
    <p class="hint">{icon("lock")}تأكد من الآيدي قبل الطلب، الشحن يتنفذ مباشرة وما يتلغى.</p>
  </form>
</div>"""
    return shell(ctx, info["name"], body, "games")


def cart(ctx: dict, payments_on: bool, card_min: str = "0") -> str:
    body = f"""
<div class="wrap page" data-cart data-signed-in="{1 if ctx.get("user") else 0}" data-card="{1 if payments_on else 0}" data-min="{esc(card_min)}">
  <h1 class="page__title">السلة</h1>
  <div data-cart-body><div class="skeleton"></div></div>
  <div class="checkout" data-checkout hidden>
    <div class="sum"><span>الإجمالي</span><b data-total></b></div>
    <div class="sum sum--muted" data-balance-row hidden><span>رصيد محفظتك</span><b data-balance></b></div>
    <fieldset class="pay" data-pay>
      <legend>طريقة الدفع</legend>
      <label class="pay__opt"><input type="radio" name="method" value="wallet">
        <span class="pay__ic">{icon("wallet")}</span><span><b>من المحفظة</b><small data-wallet-note></small></span></label>
      <label class="pay__opt"><input type="radio" name="method" value="card">
        <span class="pay__ic">{icon("card")}</span><span><b>مدى / Apple Pay / بطاقة</b><small data-card-note></small></span></label>
    </fieldset>
    <p class="form-error" data-error role="alert"></p>
    <button class="btn btn--primary btn--block" type="button" data-pay-btn>{icon("lock")}إتمام الدفع</button>
    <a class="btn btn--block" href="/login?next=/cart" data-login-btn hidden>{icon("user")}سجّل دخول للدفع</a>
  </div>
</div>"""
    return shell(ctx, "السلة", body, "cart")


def login(ctx: dict, next_url: str) -> str:
    bot = ctx.get("bot_username") or ""
    bot_link = (f'<a href="https://t.me/{esc(bot)}" target="_blank" rel="noopener">@{esc(bot)}</a>'
                if bot else "البوت")
    body = f"""
<div class="wrap page narrow">
  <div class="auth" data-login data-next="{esc(next_url)}">
    <span class="auth__ic">{icon("send")}</span>
    <h1 class="page__title">تسجيل الدخول</h1>
    <p class="muted">ادخل بنفس حسابك في {bot_link}. بنرسل لك كود في تيليجرام.</p>
    <form data-step="id" novalidate>
      <label class="field"><span>ايدي تيليجرام</span>
        <input name="tg" inputmode="numeric" autocomplete="username" placeholder="مثال: 123456789" required dir="ltr"></label>
      <p class="hint">تلقاه في البوت من «👤 حسابي».</p>
      <p class="form-error" data-error role="alert"></p>
      <button class="btn btn--primary btn--block" type="submit">{icon("send")}أرسل الكود</button>
    </form>
    <form data-step="code" novalidate hidden>
      <label class="field"><span>الكود اللي وصلك في تيليجرام</span>
        <input name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="••••••" required dir="ltr" class="code"></label>
      <p class="form-error" data-error role="alert"></p>
      <button class="btn btn--primary btn--block" type="submit">{icon("lock")}دخول</button>
      <button class="btn btn--ghost btn--block" type="button" data-resend>إرسال كود جديد</button>
    </form>
  </div>
</div>"""
    return shell(ctx, "تسجيل الدخول", body, "account")


def orders(ctx: dict, items: list, money, params_of, flatten) -> str:
    cards = ""
    for o in items:
        ic, label, tone = STATUS.get(o.status, ("⏳", o.status, "wait"))
        details = "".join(f'<div><dt>{esc(k)}</dt><dd dir="auto">{esc(v)}</dd></div>'
                          for k, v in params_of(o))
        if o.player_name:
            details += f'<div><dt>اسم اللاعب</dt><dd dir="auto">{esc(o.player_name)}</dd></div>'
        if o.status == "accept" and o.replay:
            details += f'<div><dt>الرد</dt><dd dir="ltr" class="mono">{esc(flatten(o.replay))}</dd></div>'
        cards += (f'<li class="order"><div class="order__top"><b dir="auto">{esc(o.product_name)} × {o.qty}</b>'
                  f'<span class="badge badge--{tone}">{ic} {label}</span></div>'
                  f'<div class="order__meta"><span>{esc(money(o.amount))}</span><span>{when(o.created_at)}</span></div>'
                  f'<details><summary>التفاصيل</summary><dl>{details}'
                  f'<div><dt>رقم الطلب</dt><dd dir="ltr" class="mono">{esc(o.uuid)}</dd></div></dl></details></li>')
    if not items:
        cards = (f'<li class="empty">{icon("box")}<p>ما عندك طلبات للحين.</p>'
                 '<a class="btn btn--primary" href="/">تسوّق الآن</a></li>')
    body = (f'<div class="wrap page"><h1 class="page__title">طلباتي</h1>'
            f'<ul class="orders" role="list">{cards}</ul></div>')
    return shell(ctx, "طلباتي", body, "orders")


def account(ctx: dict, user, entries: list, money) -> str:
    bot = ctx.get("bot_username") or ""
    rows = "".join(
        f'<li><span>{esc(LEDGER.get(e.type, e.type))}</span>'
        f'<b class="{"plus" if e.amount > 0 else "minus"}" dir="ltr">{"+" if e.amount > 0 else ""}{esc(money(e.amount))}</b>'
        f'<small>{when(e.created_at)}</small></li>' for e in entries) or '<li class="muted">ما فيه حركات.</li>'
    topup = (f'<a class="btn btn--primary" href="https://t.me/{esc(bot)}" target="_blank" rel="noopener">'
             f'{icon("plus")}شحن الرصيد من البوت</a>') if bot else ""
    body = f"""
<div class="wrap page">
  <h1 class="page__title">حسابي</h1>
  <div class="balance">
    <span>{icon("wallet")} رصيد المحفظة</span>
    <b>{esc(money(user.balance))}</b>
    <small dir="auto">{esc(user.first_name or "")} · <span dir="ltr">{user.telegram_id}</span></small>
    {topup}
  </div>
  <section class="sec"><div class="head"><h2 class="title">{icon("card")}آخر الحركات</h2></div>
  <ul class="ledger" role="list">{rows}</ul></section>
  <button class="btn btn--ghost btn--block" type="button" data-logout>{icon("logout")}تسجيل الخروج</button>
</div>"""
    return shell(ctx, "حسابي", body, "account")


def waiting(ctx: dict, topup_id: str) -> str:
    body = f"""
<div class="wrap page narrow">
  <div class="auth" data-wait="{esc(topup_id)}">
    <span class="auth__ic spin-ic">{icon("bolt")}</span>
    <h1 class="page__title" data-wait-title>جاري تنفيذ طلبك</h1>
    <p class="muted" data-wait-text>نتأكد من الدفع وننفذ طلبك. لحظات بس، ويوصلك إشعار في تيليجرام.</p>
    <a class="btn btn--primary btn--block" href="/orders">طلباتي</a>
  </div>
</div>"""
    return shell(ctx, "جاري التنفيذ", body, "orders")


def message(ctx: dict, title: str, text: str, ic: str = "box", link: tuple[str, str] | None = None) -> str:
    action = f'<a class="btn btn--primary" href="{esc(link[0])}">{esc(link[1])}</a>' if link else ""
    body = (f'<div class="wrap page narrow"><div class="auth"><span class="auth__ic">{icon(ic)}</span>'
            f'<h1 class="page__title">{esc(title)}</h1><p class="muted">{esc(text)}</p>{action}</div></div>')
    return shell(ctx, title, body)

