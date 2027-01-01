"""HTML for the web store: mobile first, right to left, app-store style.
Everything that comes from the catalog, the owner or the customer is escaped.
Styles and script come from /s/app.css and /s/app.js (see shop_assets), so the
pages run under a strict Content-Security-Policy without inline scripts."""
from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from .banners import as_time
from .delivery import SLOW, within
from .own import is_own_id
from .ratings import NOTE_MAX
from .receipts import fmt as receipt_fmt
from .shop_assets import APP_CSS, APP_JS, PHONE3D_JS

ASSET_VERSION = hashlib.sha1((APP_CSS + APP_JS).encode()).hexdigest()[:10]
PHONE3D_VERSION = hashlib.sha1(PHONE3D_JS.encode()).hexdigest()[:10]
# the owner's PUBG screenshots for «كذا يوصلك طلبك», in the order they play (see FRIEND_STEPS)
GIFT_SHOTS_DIR = Path(__file__).with_name("static") / "gift"
GIFT_SHOTS_DATA = {i: (GIFT_SHOTS_DIR / f"{i}.webp").read_bytes() for i in range(1, 7)}
GIFT_SHOTS_VERSION = hashlib.sha1(b"".join(GIFT_SHOTS_DATA.values())).hexdigest()[:10]
RIYADH = timezone(timedelta(hours=3))

STATUS = {
    "processing": ("قيد التنفيذ", "wait"),
    "wait": ("قيد التنفيذ", "wait"),
    "manual": ("قيد التنفيذ", "wait"),
    "unknown": ("قيد التحقق", "wait"),
    "accept": ("مكتمل", "ok"),
    "reject": ("مرفوض، ورجع المبلغ", "bad"),
}
# How each kind of product reaches the customer, as the game page says it:
# the tag at the top, the title of step 2, and the note under the fields (icon, text).
DELIVERY = {
    "id": ("bolt", "شحن فوري", "بيانات الشحن", "shield", "تأكد من الآيدي، الشحن ينفذ مباشرة وما يتلغى بعد الدفع"),
    "code": ("bolt", "تسليم فوري", "التسليم", "ticket", "الكود يطلع لك مباشرة بعد الدفع، وتلقاه في طلباتي"),
    "service": ("clock", "ينفذ بعد الطلب", "بيانات الطلب", "clock", "نبدأ طلبك بعد الدفع، وتتابعه من طلباتي"),
}
# In place of «فوري» once the orders show that a pack of the game takes longer (delivery.SLOW).
DELIVERY_SLOW = {"id": "شحن تلقائي", "code": "تسليم تلقائي"}
# The details sheet of a pack (the eye button): how it arrives, and what to check before paying.
DETAILS = {
    "id": ("الشحن يتنفذ تلقائياً بعد الدفع على الآيدي اللي تكتبه، ويوصل لحسابك في اللعبة. تتابع حالته من طلباتي",
           "تأكد من الآيدي قبل الدفع، لأن الشحن ما يتلغى بعد ما يتنفذ"),
    "code": ("بعد الدفع يطلع لك الكود في صفحة الطلب وفي طلباتي، وتنسخه بضغطة",
             "الكود ما يتلغى ولا ينرد بعد ما يطلع لك"),
    "service": ("بعد الدفع يوصلنا طلبك وننفذه بأنفسنا. يبقى «قيد التنفيذ» لين نخلصه، وبعدها يصير «مكتمل» في طلباتي",
                "تأكد من البيانات اللي تكتبها قبل الدفع"),
}
LEDGER = {
    "order": "طلب", "refund": "استرجاع", "owner_credit": "شحن", "owner_debit": "خصم",
    "transfer_out": "تحويل", "transfer_in": "تحويل وارد", "transfer_refund": "استرجاع تحويل",
    "topup": "شحن إلكتروني", "code_redeem": "شحن بكود", "card_pay": "دفع بالبطاقة",
    "uc_fee": "رسوم شحن كود UC", "uc_fee_back": "استرجاع رسوم كود UC",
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
    # swords and users: Lucide (ISC License)
    "swords": '<path d="M14.5 17.5 3 6V3h3l11.5 11.5"/><path d="m13 19 6-6M16 16l4 4M19 21l2-2"/>'
              '<path d="M14.5 6.5 18 3h3v3l-3.5 3.5"/><path d="m5 14 4 4M7 17l-3 3M3 19l2 2"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>'
             '<path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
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
    "edit": '<path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 1 1 8 0v4"/>',
    "send": '<path d="M10 14L21 3M21 3l-6.5 18a.55.55 0 0 1-1 0L10 14l-7-3.5a.55.55 0 0 1 0-1L21 3"/>',
    "logout": '<path d="M14 8V6a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h7a2 2 0 0 0 2-2v-2"/><path d="M9 12h12l-3-3m0 6l3-3"/>',
    "check": '<path d="M5 12l5 5L20 7"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h11"/>',
    "copy": '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "alert": '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
    "chat": '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>',
    "doc": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    "receipt": '<path d="M5 21V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16l-3-2-2 2-2-2-2 2-2-2-3 2"/><path d="M9 8h6M9 12h6"/>',
    "down": '<path d="M12 5v14M6 13l6 6 6-6"/>',
    "up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "swap": '<path d="M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/>',
    "undo": '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
    "minus": '<path d="M5 12h14"/>',
    "star": '<path d="M12 3.2l2.6 5.3 5.8.85-4.2 4.1 1 5.8L12 16.5l-5.2 2.75 1-5.8-4.2-4.1 5.8-.85z"/>',
    "hourglass": '<path d="M6 3h12M6 21h12"/><path d="M7.5 3v2.6c0 1.9 1.7 3.4 4.5 6.4-2.8 3-4.5 4.5-4.5 6.4V21'
                 'M16.5 3v2.6c0 1.9-1.7 3.4-4.5 6.4 2.8 3 4.5 4.5 4.5 6.4V21"/>',
    "repeat": '<path d="M16.5 3l3 3-3 3"/><path d="M4.5 11V9.5A3.5 3.5 0 0 1 8 6h11.5"/><path d="M7.5 21l-3-3 3-3"/>'
              '<path d="M19.5 13v1.5A3.5 3.5 0 0 1 16 18H4.5"/>',
}


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def icon(name: str, cls: str = "") -> str:
    return (f'<svg class="ic {cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
            f'focusable="false">{_ICONS.get(name, _ICONS["gamepad"])}</svg>')


def when(dt) -> str:
    return dt.astimezone(RIYADH).strftime("%Y-%m-%d %H:%M") if dt else ""


_MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")


def nice_when(dt, now: datetime | None = None) -> str:
    """A time the way a customer says it: "اليوم، 1:13 ص", "أمس، 11:40 م", "13 ديسمبر، 1:13 ص"."""
    if not dt:
        return ""
    t = dt.astimezone(RIYADH)
    today = (now or datetime.now(timezone.utc)).astimezone(RIYADH).date()
    clock = f"{t.hour % 12 or 12}:{t.minute:02d} {'ص' if t.hour < 12 else 'م'}"
    gap = (t.date() - today).days
    if gap in (-1, 0, 1):
        day = ("أمس", "اليوم", "بكرة")[gap + 1]
    else:
        day = f"{t.day} {_MONTHS[t.month - 1]}" + ("" if t.year == today.year else f" {t.year}")
    return f"{day}، {clock}"


def packs_word(n: int) -> str:
    """"باقة وحدة", "باقتين", "3 باقات", "11 باقة"."""
    if n == 1:
        return "باقة وحدة"
    if n == 2:
        return "باقتين"
    return f"{n} باقات" if 3 <= n <= 10 else f"{n} باقة"


def games_word(n: int) -> str:
    """"لعبة وحدة", "لعبتين", "3 ألعاب", "11 لعبة"."""
    if n == 1:
        return "لعبة وحدة"
    if n == 2:
        return "لعبتين"
    return f"{n} ألعاب" if 3 <= n <= 10 else f"{n} لعبة"


def ratings_word(n: int) -> str:
    """"تقييم واحد", "تقييمين", "3 تقييمات", "11 تقييم", "103 تقييمات"."""
    if n == 1:
        return "تقييم واحد"
    if n == 2:
        return "تقييمين"
    return f"{n} تقييمات" if 3 <= n % 100 <= 10 else f"{n} تقييم"


# ⭐ ratings (ratings.py): a filled star, drawn as one shape so it can be half lit
_STAR = '<path d="M12 2.6l2.83 5.74 6.33.92-4.58 4.47 1.08 6.3L12 17.05l-5.66 2.98 1.08-6.3L2.84 9.26l6.33-.92z"/>'
STAR_SAY = ("", "سيئ", "مقبول", "جيد", "جيد جداً", "ممتاز")


def _star(cls: str = "") -> str:
    return (f'<svg class="star{(" " + cls) if cls else ""}" viewBox="0 0 24 24" aria-hidden="true" '
            f'focusable="false">{_STAR}</svg>')


def stars_given(n: int) -> str:
    """Five stars, the first n lit (from the right, the way the page reads)."""
    return "".join(_star("is-on" if i < n else "") for i in range(5))


def game_rating(rating: tuple[float, int] | None) -> str:
    """Under the game's name: all its products' ratings together (from ratings.SHOW_FROM ratings)."""
    if not rating:
        return ""
    avg, n = rating
    shown = f"{avg:.1f}"
    fill = max(0.0, min(100.0, avg / 5 * 100))
    row = "".join(_star() for _ in range(5))
    return (f'<p class="grate"><span class="sr">التقييم {shown} من 5، من {ratings_word(n)}</span>'
            f'<span class="grate__stars" aria-hidden="true" style="--fill:{fill:.0f}%">'
            f'<span class="grate__bg">{row}</span><span class="grate__fg">{row}</span></span>'
            f'<b class="num" aria-hidden="true">{shown}</b><small aria-hidden="true">({ratings_word(n)})</small></p>')


def more_word(n: int) -> str:
    """The words under "+n" on the last ticket of a row."""
    return "باقات ثانية" if 3 <= n <= 10 else ("باقتين ثانيتين" if n == 2 else "باقة ثانية")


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


def person_initials(name: str) -> str:
    """A person's letter for when there's no photo: the first letter of the name, symbols and digits
    left out ("بو خالد {TR}" -> "ب"); two for a Latin first and last name ("Sara Ali" -> "SA")."""
    words = re.findall(r"[^\W\d_]+", name or "")
    if not words:
        digits = re.sub(r"\D", "", name or "")
        return digits[:1] or "•"
    if words[0].isascii():
        return (words[0][0] + (words[1][0] if len(words) > 1 and words[1].isascii() else "")).upper()
    return words[0][0]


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
FOOT_COLS = (  # (group, its icon, its links): each group is a button that opens a small menu
    ("المتجر", "gamepad", (("/games", "كل الألعاب", "apps"), ("/cart", "السلة", "bag"), ("/orders", "طلباتي", "box"))),
    ("حسابي", "user", (("ACCOUNT", "حسابي", "user"), ("/wallet", "شحن الرصيد", "wallet"),
                       ("/statement", "كشف الحساب", "card"))),
    ("المساعدة", "headset", (("/support", "الدعم والأسئلة", "headset"), ("/v", "تحقق من إيصال", "receipt"),
                             ("BOT", "البوت في تيليجرام", "send"))),
    ("السياسات", "shield", (("/terms", "الشروط والأحكام", "doc"), ("/refund", "سياسة الاسترداد", "undo"),
                            ("/privacy", "سياسة الخصوصية", "lock"))),
)
# ways to pay at the foot of the pages; their icons are from Flowbite Icons (MIT License, (c) 2024 Themesberg)
_FB = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false">{}</svg>'
PAY_METHODS = (
    ("المحفظة", "wallet", _FB.format(
        '<path fill-rule="evenodd" d="M12 14a3 3 0 0 1 3-3h4a2 2 0 0 1 2 2v2a2 2 0 0 1-2 2h-4a3 3 0 0 1-3-3Zm3-1a1 1 0 1 0 0 2h4v-2h-4Z" clip-rule="evenodd"/>'
        '<path fill-rule="evenodd" d="M12.293 3.293a1 1 0 0 1 1.414 0L16.414 6h-2.828l-1.293-1.293a1 1 0 0 1 0-1.414ZM12.414 6 9.707 3.293a1 1 0 0 0-1.414 0L5.586 6h6.828ZM4.586 7l-.056.055A2 2 0 0 0 3 9v10a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2h-4a5 5 0 0 1 0-10h4a2 2 0 0 0-1.53-1.945L17.414 7H4.586Z" clip-rule="evenodd"/>')),
    ("مدى", "card", _FB.format(
        '<path fill-rule="evenodd" d="M4 5a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2H4Zm0 6h16v6H4v-6Z" clip-rule="evenodd"/>'
        '<path fill-rule="evenodd" d="M5 14a1 1 0 0 1 1-1h2a1 1 0 1 1 0 2H6a1 1 0 0 1-1-1Zm5 0a1 1 0 0 1 1-1h5a1 1 0 1 1 0 2h-5a1 1 0 0 1-1-1Z" clip-rule="evenodd"/>')),
    ("Apple Pay", "apple", _FB.format(
        '<path d="M17.537 12.625a4.421 4.421 0 0 0 2.684 4.047 10.96 10.96 0 0 1-1.384 2.845c-.834 1.218-1.7 2.432-3.062 2.457-1.34.025-1.77-.794-3.3-.794-1.531 0-2.01.769-3.275.82-1.316.049-2.317-1.318-3.158-2.532-1.72-2.484-3.032-7.017-1.27-10.077A4.9 4.9 0 0 1 8.91 6.884c1.292-.025 2.51.869 3.3.869.789 0 2.27-1.075 3.828-.917a4.67 4.67 0 0 1 3.66 1.984 4.524 4.524 0 0 0-2.16 3.805m-2.52-7.432A4.4 4.4 0 0 0 16.06 2a4.482 4.482 0 0 0-2.945 1.516 4.185 4.185 0 0 0-1.061 3.093 3.708 3.708 0 0 0 2.967-1.416Z"/>')),
    ("فيزا", "visa", _FB.format(
        '<path fill-rule="evenodd" d="M2 6.3c0-1.1.9-2 2-2h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-12Zm12.5 3.2c.4 0 .8 0 1.1.2l-.1 1h-.1a2 2 0 0 0-1-.3c-.5 0-.7.3-.7.5s.2.3.7.5c.7.4 1 .8 1 1.3 0 1-.8 1.7-2.2 1.7-.6 0-1.1-.2-1.4-.3l.2-1h.1c.4.2.7.3 1.2.3.4 0 .8-.2.8-.5 0-.2-.2-.3-.7-.6-.5-.2-1.1-.6-1.1-1.3 0-.9 1-1.5 2.2-1.5Zm3.5 0h1l1 4.8h-1.2l-.2-.7H17l-.3.7h-1.3l1.9-4.4c.1-.3.3-.3.7-.3Zm-6.2 0h-1.3l-.8 4.8H11l.8-4.8Zm-4.5 3.3-.1-.7-.5-2.2c0-.3-.3-.3-.6-.4h-2v.1l1.2.5.1.2 1.1 4H8l2-4.7H8.7l-1.3 3.2Z" clip-rule="evenodd"/>')),
    ("ماستركارد", "master", _FB.format(
        '<path fill-rule="evenodd" d="M4 4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2H4Zm5.178 12.137a4.137 4.137 0 1 1 1.036-8.144A6.113 6.113 0 0 0 8.726 12c0 1.531.56 2.931 1.488 4.006a4.114 4.114 0 0 1-1.036.131ZM10.726 12c0-1.183.496-2.252 1.294-3.006A4.125 4.125 0 0 1 13.315 12a4.126 4.126 0 0 1-1.294 3.006A4.126 4.126 0 0 1 10.726 12Zm4.59 0a6.11 6.11 0 0 1-1.489 4.006 4.137 4.137 0 1 0 0-8.013A6.113 6.113 0 0 1 15.315 12Z" clip-rule="evenodd"/>')),
)
_FB_WALLET = ('<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
              'stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M17 8H5m12 0a1 1 0 0 1 1 1v2.6M17 8l-4-4M5 8a1 1 0 0 0-1 '
              '1v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2.6M5 8l4-4 4 4m6 4h-4a2 2 0 1 0 0 4h4a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1Z"/></svg>')
_FB_LOCK = ('<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true" focusable="false">'
            '<path d="M12 14v3m-3-6V7a3 3 0 1 1 6 0v4m-8 0h10a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1Z"/></svg>')
_WAVES = ('<svg class="sf__waves" viewBox="0 24 150 28" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
          '<defs><path id="sfw" d="M-160 44c30 0 58-18 88-18s58 18 88 18 58-18 88-18 58 18 88 18v44h-352z"/></defs><g>'
          '<use href="#sfw" x="48" y="0" fill="rgba(240,165,58,.16)"/><use href="#sfw" x="48" y="3" fill="rgba(226,150,95,.24)"/>'
          '<use href="#sfw" x="48" y="5" fill="rgba(226,150,95,.38)"/><use href="#sfw" x="48" y="7" fill="#1F1915"/></g></svg>')


def site_foot(ctx: dict) -> str:
    """The foot of every page but the payment steps: gentle waves, help, the store's links and policies."""
    store, bot = ctx["store"], ctx.get("bot_username") or ""
    about = ctx.get("help")  # a page's own help (the order page: about that order), else the store's
    link, wa = ((about.get("tg", ""), about.get("wa", "")) if about
                else (ctx.get("support") or "", ctx.get("whatsapp") or ""))
    help_t, help_s = ((about["title"], about["sub"]) if about else ("تحتاج مساعدة؟", "كلمنا ونرد عليك بأسرع وقت"))
    talk = "".join(
        f'<a class="sf__btn sf__btn--{cls}" href="{esc(href)}" target="_blank" rel="noopener">{icon(ic)}<span>{label}</span></a>'
        for href, cls, ic, label in ((link, "tg", "send", "تيليجرام"), (wa, "wa", "chat", "واتساب")) if href)
    groups = []
    for title, ic, items in FOOT_COLS:
        rows = []
        for href, text, row_ic in items:
            if href == "ACCOUNT":
                href = "/account" if ctx.get("user") else "/login"
            elif href == "BOT":
                if not bot:
                    continue
                href = f"https://t.me/{bot}"
            away = ' target="_blank" rel="noopener"' if href.startswith("https://") else ""
            rows.append(f'<a href="{esc(href)}"{away}>{icon(row_ic)}<span>{text}</span></a>')
        groups.append(f'<details class="sf__dd" name="sfdd"><summary class="sf__ddbtn">'
                      f'<span class="sf__ddic">{icon(ic)}</span><span class="sf__ddt">{title}</span>{icon("chevron")}</summary>'
                      f'<nav class="sf__menu" aria-label="{title}">{"".join(rows)}</nav></details>')
    pays = "".join(f'<li class="is-{key}"><span class="sf__tile">{svg}</span><span class="sf__tl" dir="auto">{name}</span></li>'
                   for name, key, svg in PAY_METHODS)
    owner = (f'<bdi dir="ltr">© {datetime.now(RIYADH).year} {esc(store)}</bdi>' if store.isascii()
             else f'<bdi dir="ltr">© {datetime.now(RIYADH).year}</bdi> <bdi>{esc(store)}</bdi>')
    return f"""<footer class="sf">{_WAVES}<div class="sf__body"><div class="wrap">
  <div class="sf__top">
    <section class="sf__help"><span class="sf__help-ic">{icon("headset")}</span>
      <div class="sf__help-t"><b>{help_t}</b><small>{help_s}</small></div>
      {f'<div class="sf__talk">{talk}</div>' if talk else ""}</section>
    <div class="sf__dds">{"".join(groups)}</div>
  </div>
  <section class="sf__end"><h2 class="sf__pay-h">طرق الدفع</h2>
    <ul class="sf__dock" aria-label="طرق الدفع">{pays}</ul>
    <ul class="sf__notes"><li>{_FB_LOCK}<span>البطاقات عن طريق بوابة <bdi dir="ltr">EdfaPay</bdi></span></li>
      <li>{_FB_WALLET}<span>المحفظة من رصيدك في المتجر</span></li></ul>
    <p class="sf__copy">{owner}<span>جميع الحقوق محفوظة</span></p></section>
</div></div></footer>"""


def shell(ctx: dict, title: str, body: str, tab: str = "", extra_class: str = "", desc: str = "",
          foot: str = "small") -> str:
    """foot: the shared footer on most pages; "" leaves it out (the cart and the payment steps)."""
    store = ctx["store"]
    # what a shared link shows in Telegram or WhatsApp under the title
    desc = desc or f"اشحن ألعابك من {store}: اختر الباقة، اكتب الآيدي، وادفع بمدى أو Apple Pay أو من رصيدك"
    user = ctx.get("user")
    if user:
        account = (f'<a class="pill pill--bal" href="/account" aria-label="رصيد المحفظة">{icon("wallet")}'
                   f'<span class="num bal">{esc(user["balance_text"])}</span></a>')
    else:
        account = f'<a class="pill" href="/login">{icon("user")}<span>دخول</span></a>'

    def tab_link(name: str, href: str, ic: str, label: str, extra: str = "") -> str:
        current = ' aria-current="page"' if tab == name else ""
        return f'<a class="tab" href="{href}"{current}>{icon(ic)}<span>{label}</span>{extra}</a>'

    def top_link(name: str, href: str, label: str) -> str:
        current = ' aria-current="page"' if tab == name else ""
        return f'<a href="{href}"{current}>{label}</a>'

    topnav = "".join([
        top_link("home", "/", "الرئيسية"), top_link("games", "/games", "الألعاب"),
        top_link("redeem", "/redeem", "شحن أكواد") if ctx.get("redeem_on") else "",
        top_link("battle", "/battle", "حاسبة المعركة"),
        top_link("orders", "/orders", "طلباتي"),
        top_link("account", "/account" if user else "/login", "حسابي"),
    ])
    tabs = "".join([
        tab_link("home", "/", "home", "الرئيسية"),
        tab_link("games", "/games", "apps", "الألعاب"),
        tab_link("cart", "/cart", "bag", "السلة", '<b class="count" data-cart-count hidden></b>'),
        tab_link("orders", "/orders", "box", "طلباتي"),
        tab_link("account", "/account" if user else "/login", "user", "حسابي"),
    ])
    first = store.split()[0] if store.split() else "TR"
    mark = first[:2].upper() if first.isascii() else first[0]
    drawer = _drawer(ctx)
    logo = ctx.get("logo")
    size = f' width="{logo["w"]}" height="{logo["h"]}"' if logo and logo["w"] and logo["h"] else ""
    brand = (f'<a class="brand brand--logo" href="/"><img class="brand__logo" src="{esc(logo["url"])}" alt="{esc(store)}"{size}></a>'
             if logo else f'<a class="brand" href="/"><span class="brand__mark" dir="ltr">{esc(mark[:2])}</span><span dir="auto">{esc(store)}</span></a>')
    full_title = f"{title} | {store}" if title else store
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#15110E">
<meta name="robots" content="noindex">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="ar_SA">
<meta property="og:site_name" content="{esc(store)}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(desc)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=Readex+Pro:wght@500;600;700&display=swap">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/s/app.css?v={ASSET_VERSION}">
</head>
<body class="{extra_class}">
<header class="bar">
  <div class="wrap bar__in">
    <button class="iconbtn bar__menu" type="button" data-drawer-open aria-controls="drawer" aria-expanded="false" aria-label="القائمة">{icon("menu")}</button>
    {brand}
    <nav class="topnav" aria-label="الأقسام">{topnav}</nav>
    <div class="bar__end">
      {account}
      <a class="iconbtn bar__cart" href="/cart" aria-label="السلة">{icon("bag")}<b class="count" data-cart-count hidden></b></a>
    </div>
  </div>
</header>
{drawer}
{notice_bar(ctx.get("notice")) if foot else ""}<main id="main">{body}</main>
{site_foot(ctx) if foot else ""}
<nav class="tabbar" aria-label="التنقل">{tabs}</nav>
<div class="toast" role="status" aria-live="polite" data-toast></div>
<script src="/s/app.js?v={ASSET_VERSION}" defer></script>
</body>
</html>"""


# the phone's side menu (☰): what the bottom bar does not hold. Its games come from
# shop.nav_games; the rest are the store's own pages, in groups split by a line.
DRAWER_GROUPS = (
    ("حسابي", (("/ids", "آيدياتي المحفوظة", "gamepad"), ("/statement", "كشف الحساب", "receipt"),
               ("/transfers", "التحويلات", "swap"), ("/security", "الأمان والأجهزة", "shield"))),
    ("المساعدة", (("/support", "الدعم والأسئلة", "headset"), ("/v", "تحقق من إيصال", "receipt"),
                  ("BOT", "البوت في تيليجرام", "send"))),
)
DRAWER_SMALL = (("/terms", "الشروط والأحكام"), ("/refund", "سياسة الاسترداد"), ("/privacy", "سياسة الخصوصية"))


def _drawer(ctx: dict) -> str:
    """The side menu the ☰ in a phone's header opens (app.js): the account and its balance, the
    first games, then the account's pages, help and the policies. Phones and tablets only."""
    user, bot = ctx.get("user"), ctx.get("bot_username") or ""
    if user:
        name = user.get("name") or "حسابي"
        who = (f'<a class="dw-who" href="/account">{_face(name, str(user.get("id") or name.encode().hex()), user.get("photo", ""))}'
               f'<span class="dw-who__t"><b dir="auto">{esc(name)}</b><small>رصيدك <span class="num">{esc(user["balance_text"])}</span></small></span>'
               f'{icon("chevron", "flip")}</a>'
               f'<div class="dw-acts"><a class="btn btn--primary" href="/wallet">{icon("wallet")}شحن الرصيد</a>'
               + (f'<a class="btn" href="/transfer">{icon("swap")}تحويل</a>' if ctx.get("xfer") else "") + '</div>')
    else:
        who = (f'<div class="dw-guest"><p>سجّل دخولك عشان تشوف رصيدك وطلباتك</p>'
               f'<a class="btn btn--primary btn--block" href="/login">{icon("user")}سجّل دخول بتيليجرام</a></div>')
    games = "".join(
        f'<li><a class="dw-game" href="/c/{g["key"]}" style="--c:{color_of(g["key"])}">'
        + (f'<img src="{esc(g["image"])}" alt="" loading="lazy">' if g.get("image")
           else f'<span class="dw-game__mark" dir="ltr">{esc(initials(g["name"]))}</span>')
        + f'<span dir="auto">{esc(g["name"])}</span></a></li>' for g in ctx.get("nav") or [])
    feature = (f'<a class="dw-feature" href="/redeem"><span class="dw-feature__ic" aria-hidden="true">{icon("ticket")}</span>'
               '<span class="dw-feature__t"><b>شحن أكواد UC</b><small>عندك كود؟ اشحنه على حسابك خلال ثواني</small></span>'
               f'{icon("chevron", "flip")}</a>') if ctx.get("redeem_on") else ""
    feature += (f'<a class="dw-feature dw-feature--vs" href="/battle"><span class="dw-feature__ic" aria-hidden="true">{icon("swords")}</span>'
                '<span class="dw-feature__t"><b>حاسبة معركة الشعبية</b><small>الفردية والفريق والمنزل</small></span>'
                f'{icon("chevron", "flip")}</a>')
    games_sec = (f'<section class="dw-sec"><h2>ألعابنا</h2><ul class="dw-games" role="list">{games}</ul>'
                 f'<a class="dw-more" href="/games">كل الألعاب{icon("chevron", "flip")}</a></section>') if games else ""
    groups = ""
    for title, links in DRAWER_GROUPS:
        items = ""
        for href, label, ic in links:
            if href == "BOT":
                if not bot:
                    continue
                href = f"https://t.me/{bot}"
            elif href in ("/ids", "/statement", "/transfers", "/security") and not user:
                continue
            elif href == "/transfers" and not ctx.get("xfer"):
                continue
            away = ' target="_blank" rel="noopener"' if href.startswith("https://") else ""
            items += f'<li><a class="dw-link" href="{esc(href)}"{away}>{icon(ic)}<span>{label}</span></a></li>'
        if items:
            groups += f'<section class="dw-sec"><h2>{title}</h2><ul role="list">{items}</ul></section>'
    small = "".join(f'<a href="{href}">{label}</a>' for href, label in DRAWER_SMALL)
    out = (f'<button class="dw-out" type="button" data-logout>{icon("logout")}تسجيل الخروج</button>' if user else "")
    return f"""<div class="drawer" id="drawer" data-drawer hidden>
  <div class="drawer__dim" data-drawer-close></div>
  <aside class="drawer__panel" role="dialog" aria-modal="true" aria-label="القائمة" tabindex="-1">
    <div class="drawer__head"><b>القائمة</b><button class="iconbtn" type="button" data-drawer-close aria-label="إغلاق">{icon("x")}</button></div>
    <div class="drawer__body">
      {who}
      {feature}
      {games_sec}
      {groups}
      <nav class="dw-small" aria-label="السياسات">{small}</nav>
      {out}
    </div>
  </aside>
</div>"""


# Effects ported from Magic UI (magicui.design, MIT License, (c) Magic UI): plain markup that
# shop_assets.APP_CSS draws, so they run without React and under the strict CSP.
FX_SPOT = '<i class="fx-spot" aria-hidden="true"></i>'  # Magic Card: a copper ring and light under the pointer
FX_BEAM = '<i class="fx-beam" aria-hidden="true"></i>'  # Border Beam: a light running round the edge
FX_DOTS = '<i class="fx-dots" aria-hidden="true"></i>'  # Dot Pattern
SHIMMER = ('<i class="shim" aria-hidden="true"><i></i></i>'  # Shimmer Button: a spark round the edge
           '<i class="shim__bg" aria-hidden="true"></i>')


def _head(title: str, more: str = "") -> str:
    link = (f'<a class="more" href="{esc(more)}">الكل{icon("chevron", "flip")}</a>' if more else "")
    return f'<div class="head"><h2>{esc(title)}</h2>{link}</div>'


def _tile(cat: dict, money=None, big: bool = False) -> str:
    """A game as a poster: the owner's picture (best 3:4) with its name over the foot of it. big: the
    home page's first game, two cards wide and tall, with its count of packs and lowest price."""
    art = (f'<img src="{esc(cat["image"])}" alt="" loading="lazy">' if cat.get("image")
           else f'<span class="tile__mark" dir="ltr">{esc(initials(cat["name"]))}</span>')
    meta = ""
    if money is not None and cat.get("products"):
        meta = (f'<span class="tile__meta">تبدأ من <bdi class="num" dir="rtl">{esc(money(cat["from_price"]))}</bdi></span>'
                if not big else
                f'<span class="tile__meta">{packs_word(len(cat["products"]))}، تبدأ من '
                f'<bdi class="num" dir="rtl">{esc(money(cat["from_price"]))}</bdi></span>')
    li = ' class="is-big"' if big else ""
    return (f'<li{li}><a class="tile{" tile--big" if big else ""}" href="/c/{cat["key"]}" '
            f'data-search="{esc(cat["name"])}" style="--c:{color_of(cat["key"])}">{FX_SPOT}<span class="tile__art">{art}</span>'
            f'<span class="tile__cap"><span class="tile__name" dir="auto">{esc(cat["name"])}</span>{meta}</span></a></li>')


def _tiles(cats: list[dict], money=None) -> str:
    return f'<ul class="tiles" role="list" data-searchable>{"".join(_tile(c, money) for c in cats)}</ul>'


_BOLD = re.compile(r"\*\*(.+?)\*\*")


def rich(text: str) -> str:
    """The owner's description of a pack, with a few marks (all else is plain text):
    "# " a small heading, "- " a list item, "> " a note in a box, **bold**, an empty line
    between paragraphs."""
    out, para, items = [], [], []

    def inline(line: str) -> str:
        return _BOLD.sub(r"<b>\1</b>", esc(line))

    def flush() -> None:
        if para:
            out.append("<p>" + "<br>".join(para) + "</p>")
            para.clear()
        if items:
            out.append('<ul class="rt-list">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>")
            items.clear()

    for raw in (text or "").replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            flush()
        elif line[:2] in ("- ", "• "):
            if para:
                flush()
            items.append(inline(line[2:].strip()))
        elif line[:2] in ("# ", "> "):
            flush()
            tag = '<h3 class="rt-h">' if line[0] == "#" else '<p class="rt-note">'
            out.append(tag + inline(line[2:].strip()) + ("</h3>" if line[0] == "#" else "</p>"))
        else:
            if items:
                flush()
            para.append(inline(line))
    flush()
    return "".join(out)


def pack_face(p: dict, mode: str = "auto") -> tuple[str, str]:
    """(big, small) text of a pack: a number big and the rest under it, or the whole name."""
    amount, unit = split_amount(p["name"])
    if mode == "full" or not amount:
        return "", p["name"]
    return amount, unit


# -- pages ----------------------------------------------------------------------------------

_NO_MATCH = ('<div class="empty" data-search-empty hidden>' + icon("search") +
             '<p>ما لقينا لعبة أو باقة بهذا الاسم. جرّب اسم اللعبة بالعربي أو بالإنجليزي</p></div>')


def _search(placeholder: str) -> str:
    return (f'<label class="search">{icon("search")}<span class="sr">بحث</span>'
            f'<input type="search" placeholder="{placeholder}" data-search-input autocomplete="off" enterkeyhint="search"></label>')


# «كذا يوصلك الشحن», on the PUBG game page only: a 3D phone (WebGL, /s/phone3d.js) plays the
# four steps on the store's own screens while the visitor scrolls past: the game's real packs,
# the ID sheet, paying, the receipt. With a mouse it can be dragged round; on touch screens it
# only plays. Without WebGL2 or with reduced motion: the four steps as a plain list.
HOWTO_STEPS = (("اختر الباقة", "لكل باقة يوجد سعر"),
               ("اكتب آيديك", "الشحن يتم على نفس الآيدي، لا تخطئ فيه"),
               ("ادفع", "بمدى أو Apple Pay أو من رصيد محفظتك"),
               ("الشحن فوري", "ويمكنك التحقق منه من قسم طلباتي"))
HOWTO_LAST_SLOW = ("الشحن تلقائي", "وتتابعه من قسم طلباتي")
HOWTO_SHORT = ("الباقة", "الآيدي", "الدفع", "الشحن")
HOWTO_NOTES = ("لكل باقة يوجد سعر", "الشحن يتم على نفس الآيدي، لا تخطئ فيه",
               "مدى أو Apple Pay أو من المحفظة", "الشحن فوري، تحقق منه من طلباتي")
_PUBG = re.compile(r"pubg|ببجي|بوبجي|شدات|\buc\b", re.I)
# «كذا يوصلك طلبك»: the same phone on a game of the owner's products (manual products: the order
# waits for him, he delivers by hand) that he sends inside PUBG, its order flow set to «friend» in the
# showcase: the store's three steps, then the phone turns sideways into the game and plays his own
# screenshots (bot/static/gift, served at /s/g/): the player found by ID, the friend request, the
# squad in the mode, the gift sent; then the order complete once he presses «تم التسليم».
FRIEND_STEPS = (("اختر الهيبة", "لكل هيبة له سعرها"),
                ("اكتب بياناتك", "نضيفك داخل ببجي على نفس الآيدي، لا تخطئ فيه"),
                ("ادفع", "بمدى أو Apple Pay أو من رصيد محفظتك، وطلبك يوصلنا"),
                ("نضيفك داخل ببجي", "نفتح اللعبة وندوّر آيديك ونرسل لك طلب صداقة، اقبله"),
                ("الطلب في الطور", "ندخل {mode} سوا ونرسل الهيبة لقاعدتك، وطلبك يصير مكتمل"))
FRIEND_SHORT = ("الهيبة", "البيانات", "الدفع", "الإضافة", "الطور")
FRIEND_NOTES = ("لكل هيبة سعرها", "نضيفك على نفس الآيدي", "مدى أو Apple Pay أو من المحفظة",
                "اقبل طلب الصداقة داخل اللعبة", "لازم تكون معنا في الطور")
# the phone's words: what it says on the store's page, under the last shot, and when it is done
FRIEND_SAY = {"pick": "اختر الهيبة", "sent": "نرسل الهيبة لقاعدتك", "done": "وصل طلبك لقاعدتك"}
GIFT_SHOTS = len(GIFT_SHOTS_DATA)  # bot/static/gift/1.webp …, in the order they play
_ID_LABEL = re.compile(r"[آاأإ]يدي|\bid\b", re.I)  # a field that asks for the player's ID
PLAYER_ID_RE = re.compile(r"[0-9]{7,15}")  # the provider's player ID, as the page's script checks it


def id_field(p: dict) -> int:
    """Which of a product's fields asks for the player's ID (the first that says so), or -1."""
    return next((i for i, label in enumerate(p.get("fields") or []) if _ID_LABEL.search(label)), -1)


def _phone_packs(cat: dict) -> list[dict]:
    """The packs the phone can show: topped up to a player ID, one at a time, a number in the name."""
    return [p for p in cat["products"] if p.get("delivery") == "id" and p["qty_kind"] == "one"
            and split_amount(p["name"])[0]]


def is_pubg(cat: dict) -> bool:
    return bool(_PUBG.search(" ".join([cat["name"]] + [p["name"] for p in cat["products"]])))


def _howto(cat: dict, pick: dict, money, flow: dict | None = None) -> str:
    """flow: the owner's gifts sent inside the game ({"kind": "friend", "mode": ...}): five steps."""
    gift = bool(flow)
    packs = cat["products"] if gift else _phone_packs(cat)
    shown = packs[:4] if pick in packs[:4] else packs[:3] + [pick]
    amount, unit = split_amount(pick["name"])
    mode = flow["mode"] if gift else ""
    steps = [(t, d.format(mode=mode)) for t, d in FRIEND_STEPS] if gift else HOWTO_STEPS
    short, notes = (FRIEND_SHORT, FRIEND_NOTES) if gift else (HOWTO_SHORT, HOWTO_NOTES)
    slow = not gift and _slow(cat["products"], "id")
    if slow:
        steps, notes = (*steps[:3], HOWTO_LAST_SLOW), (*notes[:3], "، ".join(HOWTO_LAST_SLOW))
    cfg = {
        "game": cat["name"], "icon": cat.get("image") or "",
        "packs": [{"n": split_amount(p["name"])[0], "name": p["name"], "price": money(p["price"]),
                   "img": p.get("image") or ""} for p in shown],
        "pick": shown.index(pick), "count": amount.split(".")[0],
        "unit": "شدة" if re.fullmatch(r"\s*uc\s*", unit, re.I) else unit,
        "field": (pick.get("fields") or ["ايدي اللاعب"])[0],
        "steps": [list(s) for s in steps], "short": list(short), "notes": list(notes),
    }
    if gift:
        cfg.update(flow="friend", mode=mode, count="", buy="اطلب الآن", say=FRIEND_SAY,
                   fields=list(pick.get("fields") or [])[:3], idAt=id_field(pick),
                   qty={"min": pick["qty_min"], "max": pick["qty_max"]} if pick.get("qty_kind") == "range" else None,
                   shots=[f"/s/g/{i}.webp?v={GIFT_SHOTS_VERSION}" for i in range(1, GIFT_SHOTS + 1)])
    title, sub = (("كذا يوصلك طلبك", "تطلب من الموقع، ونرسل لك الطلب بأنفسنا من داخل ببجي")
                  if gift else ("كذا يوصلك الشحن", "اختر الباقة، اكتب الآيدي، ادفع، والشحن يوصلك " + ("تلقائياً" if slow else "فوراً")))
    rail = "".join(f'<li><i><b></b></i>{i + 1}. {esc(t)}</li>' for i, t in enumerate(short))
    items = "".join(f'<li><b>{i + 1}</b><strong>{esc(t)}</strong><span>{esc(d)}</span></li>'
                    for i, (t, d) in enumerate(steps))
    return f"""
  <section class="h3d{" h3d--5" if gift else ""}" data-h3d data-search-hide aria-labelledby="h3d-t" data-cfg="{esc(json.dumps(cfg, ensure_ascii=False))}">
    <div class="h3d__head"><h2 id="h3d-t">{title}</h2>
      <p>{sub}</p></div>
    <div class="h3d__story" data-h3d-story>
      <div class="h3d__stage">
        <ol class="h3d__rail" aria-hidden="true">{rail}</ol>
        <ol class="h3d__steps">{items}</ol>
        <div class="h3d__view" data-h3d-view hidden></div>
        <p class="h3d__say" aria-live="polite"><b data-h3d-t></b><span data-h3d-b></span></p>
      </div>
    </div>
    <script src="/s/phone3d.js?v={PHONE3D_VERSION}" defer></script>
  </section>"""


# -- the owner's banners (banners.py): offers above the games, a notice under the header ---------
_OUT = ' target="_blank" rel="noopener noreferrer"'


def _promo(b: dict, first: bool, preview: bool, now) -> str:
    link = b["link"]
    href = (link if preview else f"/b/{b['id']}") if link else ""  # the preview's taps aren't counted
    out = _OUT if link.startswith("https://") else ""
    lazy = "" if first else ' loading="lazy"'
    art = (f'<img class="promo__img" src="{esc(b["img"])}" alt="" width="1600" height="800" decoding="async"{lazy}>'
           if b["img"] else FX_DOTS)
    go = (f'<span class="promo__go">{esc(b["button"] or "تسوّق الحين")}{icon("chevron", "flip")}</span>'
          if href else "")
    if b["title"] or b["text"]:
        t = f'<b class="promo__t">{esc(b["title"])}</b>' if b["title"] else ""
        x = f'<span class="promo__x">{esc(b["text"])}</span>' if b["text"] else ""
        words = f'<span class="promo__shade" aria-hidden="true"></span><span class="promo__body">{t}{x}{go}</span>'
        name = ""
    else:  # the picture says it all: only the button, if the owner named one
        words = f'<span class="promo__body promo__body--end">{go}</span>' if go and b["button"] else ""
        name = f' aria-label="{esc(b["button"] or "عرض من المتجر")}"'
    tag = ""
    if preview:
        when = nice_when(as_time(b["start"]), now) if b.get("state") == "soon" else ""
        label = {"live": "شغّالة الحين", "off": "متوقفة", "soon": f"تبدأ {when}"}.get(b.get("state", "live"), "")
        tag = f'<span class="promo__tag">{esc(label)}</span>'
    inner = art + words + tag + FX_BEAM  # a light running round the edge
    card = (f'<a class="promo__card" href="{esc(href)}"{out}{name}>{inner}</a>' if href
            else f'<div class="promo__card">{inner}</div>')
    return f'<li class="promo">{card}</li>'


def promo_strip(offers: list[dict], preview: bool = False, now=None) -> str:
    """The offers above the games: one fills the row; more sit side by side on a wide screen,
    and on a phone or a tablet they swipe and turn by themselves every 4 seconds (APP_JS),
    with dots under them that the script shows."""
    if not offers:
        return ""
    cards = "".join(_promo(b, i == 0, preview, now) for i, b in enumerate(offers))
    dots = ""
    if len(offers) > 1:
        on = ' is-on" aria-current="true'  # the first one, until the script moves it
        dots = "".join(f'<button class="promos__dot{on if i == 0 else ""}" type="button" aria-label="العرض {i + 1}">'
                       '<i></i></button>' for i in range(len(offers)))
        dots = f'<div class="promos__dots">{dots}</div>'
    return (f'<section class="promos promos--{min(len(offers), 3)}" aria-label="العروض">'
            f'<ul class="promos__row" role="list">{cards}</ul>{dots}</section>')


def notice_bar(n: dict | None, preview: bool = False, now=None) -> str:
    """The owner's notice, under the header (maintenance and the like)."""
    if not n:
        return ""
    link = n["link"]
    href = (link if preview else f"/b/{n['id']}") if link else ""
    more = f'<a class="notice__go" href="{esc(href)}"{_OUT if link.startswith("https://") else ""}>التفاصيل</a>' if href else ""
    text = f'<span class="notice__x">{esc(n["text"])}</span>' if n["text"] else ""
    tag = ""
    if preview and n.get("state") in ("soon", "off"):
        label = "متوقف" if n["state"] == "off" else "يبدأ " + nice_when(as_time(n["start"]), now)
        tag = f'<span class="notice__tag">{esc(label)}</span>'
    return (f'<div class="notice" role="status"><div class="wrap notice__in">{icon("alert")}'
            f'<p><b>{esc(n["title"])}</b>{text}{more}</p>{tag}</div></div>')


def home(ctx: dict, cats: list[dict], money, offers: list[dict] | None = None, preview: bool = False) -> str:
    """The home page: the owner's offers, then the games, the first one big."""
    cats = [c for c in cats if c["products"]]
    strip = promo_strip(offers or [], preview, datetime.now(timezone.utc))
    if preview:
        strip = ('<p class="promos__pv">معاينة لك أنت بس: تشوف كل العروض اللي ما انتهت، حتى المتوقفة واللي ما بدأت. '
                 'العملاء يشوفون الشغّالة بس.</p>' + (strip or '<p class="promos__pv">ما فيه عروض للحين.</p>'))
    if not cats:
        body = (f'<div class="wrap home">{strip}<h1 class="page__title">الألعاب</h1>'
                f'<div class="empty">{icon("box")}<p>ما فيه منتجات معروضة حالياً. ارجع قريب</p></div></div>')
        return shell(ctx, "", body, "home", foot="big")
    tiles = "".join(_tile(c, money, big=(i == 0 and len(cats) > 2)) for i, c in enumerate(cats))
    body = f"""
<div class="wrap home rise">
  {strip}<h1 class="page__title">الألعاب</h1>
  <ul class="tiles tiles--home" role="list">{tiles}</ul>
</div>"""
    return shell(ctx, "", body, "home", foot="big")


def games(ctx: dict, cats: list[dict], money=None) -> str:
    money = money or (lambda v: f"{v}")
    empty = f'<div class="empty">{icon("apps")}<p>ما فيه ألعاب معروضة حالياً</p></div>' if not cats else ""
    body = f"""
<div class="wrap page rise">
  <div class="games-top"><h1 class="page__title">الألعاب</h1>
    <p class="games-top__n">{games_word(len(cats))}</p></div>
  {_search("ابحث عن لعبة") if cats else ""}
  <section class="sec games-list">{_tiles(cats, money)}</section>
  {_NO_MATCH}{empty}
</div>"""
    return shell(ctx, "الألعاب", body, "games")


def _pack(p: dict, money, checked: bool, mode: str = "auto", size: str = "m") -> str:
    amount, unit = pack_face(p, mode)
    data = (f'data-name="{esc(p["name"])}" data-price-text="{esc(money(p["price"]))}" '
            f'data-fields="{esc(json.dumps(p["fields"], ensure_ascii=False))}" data-kind="{p["qty_kind"]}" '
            f'data-delivery="{p.get("delivery", "id")}" {_time_data(p)} '
            f'data-min="{p["qty_min"]}" data-max="{p["qty_max"]}" '
            f'data-choices="{esc(json.dumps(p["qty_choices"]))}"'
            + (f' data-stock="{p["stock"]}"' if p.get("stock") is not None else ""))
    prefix = "من " if p["qty_kind"] != "one" else ""
    big = (f'<span class="pack__amt" dir="ltr">{esc(amount)}</span><span class="pack__unit" dir="auto">{esc(unit)}</span>'
           if amount else f'<span class="pack__name" dir="auto">{esc(unit)}</span>')
    # The eye button sits beside the label, not in it: tapping it opens the details without picking the pack.
    return (f'<div class="pack-slot"><label class="pack pack--{size}">{FX_BEAM}{FX_SPOT}<input type="radio" name="pid" value="{p["id"]}" {data}'
            f'{" checked" if checked else ""}>'
            f'<span class="pack__coin" aria-hidden="true">{icon("coin")}</span>{big}'
            f'<span class="pack__price">{prefix}{esc(money(p["price"]))}</span>'
            f'<span class="pack__check" aria-hidden="true">{icon("check")}</span></label>'
            f'<button class="pack__info" type="button" data-sheet-open="{p["id"]}" aria-label="تفاصيل {esc(p["name"])}">'
            f'{icon("eye")}</button></div>')


def _gcard(p: dict, money, checked: bool, mode: str = "auto", size: str = "m", id_at: int = -1) -> str:
    """A provider's pack as a card: the number of the pack large in a tile, the name under it
    and the price (how it is delivered is in its details, the eye button), with the owner's crossed-out
    price and its discount when he set one. Picking it lights the card. id_at: which of its
    fields is a player ID (digits only), like the provider's; -1: none."""
    amount, unit = pack_face(p, mode if mode == "full" else "auto")
    data = (f'data-name="{esc(p["name"])}" data-price-text="{esc(money(p["price"]))}" '
            f'data-fields="{esc(json.dumps(p["fields"], ensure_ascii=False))}" data-kind="{p["qty_kind"]}" '
            f'data-delivery="{p.get("delivery", "id")}" {_time_data(p)} '
            f'data-min="{p["qty_min"]}" data-max="{p["qty_max"]}" '
            f'data-choices="{esc(json.dumps(p["qty_choices"]))}"'
            + (f' data-stock="{p["stock"]}"' if p.get("stock") is not None else "")
            + (f' data-idat="{id_at}"' if id_at >= 0 else ""))
    face_num, _ = split_amount(p["name"])
    image = p.get("image", "")
    face = bool(amount) and not image.startswith("/img/p")  # «325» with «UC» under it, in the tile
    if image.startswith("/img/p"):  # the owner's picture for this pack: the whole name goes under it
        tile = f'<img class="gcard__img" src="{esc(image)}" alt="" loading="lazy" decoding="async">'
    elif face_num:
        tile = (f'<span class="gcard__num" dir="ltr">{esc(face_num)}</span>'
                + (f'<span class="gcard__unit" dir="auto">{esc(unit)}</span>' if face and unit else ""))
    else:
        tile = f'<span class="gcard__coin" aria-hidden="true">{icon("coin")}</span>'
    name = p["name"] if image or not amount else unit
    prefix = "من " if p["qty_kind"] != "one" else ""
    was = p.get("was")
    off = (f'<span class="gcard__off" dir="ltr">−{round((was - p["price"]) / was * 100)}%</span>' if was else "")
    old = (f'<s class="gcard__was"><span class="sr">بدل </span><bdi dir="rtl">{esc(money(was))}</bdi></s>' if was else "")
    wrap = " gcard--wrap" if is_own_id(p["id"]) else ""  # the owner's products: long names, shown whole
    row = "" if face and face_num else f'<span class="gcard__row"><span class="gcard__name" dir="auto">{esc(name)}</span></span>'
    return (f'<div class="pack-slot pack-slot--card"><label class="gcard gcard--{size}{wrap}{" gcard--face" if face and face_num else ""}">'
            f'{FX_BEAM}{FX_SPOT}'
            f'<input type="radio" name="pid" value="{p["id"]}" {data}{" checked" if checked else ""}>{off}'
            f'<span class="gcard__tile">{tile}'
            f'<span class="gcard__tick" aria-hidden="true">{icon("check")}</span></span>{row}'
            f'<span class="gcard__price"><b><bdi dir="rtl">{prefix}{esc(money(p["price"]))}</bdi></b>{old}</span></label>'
            f'<button class="pack__info" type="button" data-sheet-open="{p["id"]}" aria-label="تفاصيل {esc(p["name"])}">'
            f'{icon("eye")}</button></div>')


def _slow(products: list[dict], kind: str) -> bool:
    """Whether a pack of this kind is known to take longer than «فوري» can mean."""
    return any((p.get("secs") or 0) > SLOW for p in products if p.get("delivery", "id") == kind)


def _tag(kind: str, slow: bool) -> str:
    return icon(DELIVERY[kind][0]) + ((DELIVERY_SLOW.get(kind) if slow else None) or DELIVERY[kind][1])


def _kind_tags(kind: str, now: str, pick: dict | None, products: list[dict]) -> str:
    """The tag at the top for this kind; two of them, one shown for the picked pack, when a pack is slow."""
    if not (_slow(products, kind) and kind in DELIVERY_SLOW):
        return f'<span class="tag"{_shown(kind, now)}>{_tag(kind, False)}</span>'
    on = bool(pick) and _slow([pick], now)
    return "".join(f'<span class="tag" data-if-slow="{int(slow)}"{_shown(kind, now if slow is on else "")}>{_tag(kind, slow)}</span>'
                   for slow in (False, True))


def _time_text(p: dict) -> str:
    """«غالباً يوصل خلال دقيقة», or "" while its orders are too few to say."""
    return "" if p.get("secs") is None else f'غالباً يوصل {within(p["secs"])}'


def _time_data(p: dict) -> str:
    """The same for the page's script, on the pack's radio button."""
    slow = _slow([p], p.get("delivery", "id"))
    return f'data-time="{_time_text(p)}"' + (' data-slow="1"' if slow else "")


def _details(p: dict, money) -> str:
    """What the eye button shows: the pack, how it arrives, what we need, how many, and before paying."""
    kind = p.get("delivery", "id")
    many = p["qty_kind"] == "range"
    price = esc(money(p["price"]))
    if many and is_own_id(p["id"]):
        price_line = f'{price} <small>للوحدة</small>'
    elif p["qty_kind"] != "one":
        price_line = f'<small>من</small> {price}'
    else:
        price_line = price
    how, check = DETAILS[kind]
    if kind == "code" and many:
        how += " لو طلبت أكثر من واحد، كل كود يطلع في مربع لحاله"
    need = ("ما يحتاج منك أي بيانات" if not p["fields"]
            else "، ".join(f"«{esc(label)}»" for label in p["fields"]))
    if p["qty_kind"] == "one":
        qty = "واحد في كل طلب، وتقدر تضيف غيره للسلة"
    elif p["qty_kind"] == "choices":
        qty = "تختار الكمية من القائمة"
    elif is_own_id(p["id"]):
        qty = f'تختار من 1 إلى <bdi class="num">{p["qty_max"]}</bdi> في الطلب الواحد'
        if p.get("stock") is not None:
            qty += f' المتوفر الحين: <bdi class="num">{p["stock"]}</bdi>.'
    else:
        qty = (f'من <bdi class="num">{p["qty_min"]}</bdi> إلى <bdi class="num">{p["qty_max"]}</bdi>، '
               "والسعر يتغير حسب الكمية")
    check += ' ولو ما تنفذ الطلب لأي سبب، يرجع المبلغ كامل لرصيدك. <a href="/refund">سياسة الاسترداد</a>'

    def row(ic: str, title: str, text: str) -> str:
        return f'<div><span class="dfacts__ic">{icon(ic)}</span><dt>{title}</dt><dd>{text}</dd></div>'

    tag = DELIVERY[kind]
    return (f'<template data-sheet-for="{p["id"]}">'
            f'<h2 class="sheet__t" id="sheet-t" dir="auto">{esc(p["name"])}</h2>'
            f'<div class="sheet__meta"><b class="sheet__price">{price_line}</b>'
            f'<span class="tag">{_tag(kind, _slow([p], kind))}</span></div>'
            + (f'<div class="sheet__desc rt">{rich(p["desc"])}</div>' if p.get("desc") else "")
            + '<dl class="dfacts">'
            + row(tag[3] if kind != "id" else "bolt", "طريقة التسليم", how)
            + (row("clock", "وقت التوصيل", f"{_time_text(p)}. محسوب من آخر الطلبات المكتملة لهذي الباقة")
               if _time_text(p) else "")
            + row("receipt", "المطلوب منك", need)
            + row("box", "الكمية", qty)
            + row("shield", "قبل الدفع", check)
            + "</dl></template>")


_SHEET = ('<div class="sheet" data-sheet hidden><div class="sheet__scrim" data-sheet-close></div>'
          '<section class="sheet__panel" role="dialog" aria-modal="true" aria-labelledby="sheet-t" tabindex="-1">'
          '<span class="sheet__grab" aria-hidden="true"></span>'
          f'<button class="sheet__x" type="button" data-sheet-close aria-label="إغلاق">{icon("x")}</button>'
          '<div class="sheet__body" data-sheet-body></div>'
          '<div class="sheet__foot"><button class="btn btn--primary btn--block" type="button" data-sheet-pick>'
          f'{icon("check")}اختر هذي الباقة</button></div></section></div>')


# shown above the ID on the provider's pages and when the cart's ID is changed
ID_WARNING = (
    f'<div class="warnbox">{icon("alert")}<div><b>تأكد من الآيدي قبل لا تكمل</b><ul>'
    '<li>الشحن يروح للآيدي اللي تكتبه مباشرة، ولو كان غلط ما نقدر نرجعه ولا نحوّله</li>'
    '<li>انسخ الآيدي من ملفك داخل اللعبة، لا تكتبه من ذاكرتك</li>'
    '<li>أرقام بس، بدون مسافات ولا اسم اللاعب</li>'
    '<li>ما نطلب كلمة سر ولا رقم جوال، لا تعطيها لأحد</li></ul></div></div>')


def _friend_warning(mode: str) -> str:
    """The sheet's note on a game of gifts sent inside the game: the ID, and being there with us."""
    return (f'<div class="warnbox">{icon("alert")}<div><b>قبل لا تكمل</b><ul>'
            '<li>بعد الدفع يوصلنا طلبك، ونفتح ببجي ونضيفك على الآيدي اللي تكتبه بالضبط، ولو كان غلط ما نقدر نوصل لك</li>'
            f'<li>اقبل طلب الصداقة داخل اللعبة وادخل معنا طور <bdi dir="auto">{esc(mode)}</bdi>، ونرسل الهدية لقاعدتك من داخل الطور</li>'
            '<li>تتابع طلبك من طلباتي، ويصير مكتمل أول ما يوصلك طلبك</li>'
            '<li>ما نطلب كلمة سر ولا رقم جوال، لا تعطيها لأحد</li></ul></div></div>')


def _shown(kind: str, now: str) -> str:
    """Marks a part that belongs to one kind of product; only the picked pack's kind shows."""
    return f' data-show-for="{kind}"' + ("" if kind == now else " hidden")


def _ncheck(enabled: bool) -> str:
    """«تحقق من الاسم» under the provider's player ID (games where the owner turned the name check on):
    the answer shows under it, and goes once the ID changes. app.js draws the same for other packs."""
    return ('<div class="ncheck" data-ncheck><button type="button" class="btn btn--sm ncheck__go" data-ncheck-go'
            f'{"" if enabled else " disabled"}>{icon("search")}تحقق من الاسم</button>'
            '<p class="ncheck__out" data-ncheck-out aria-live="polite"></p></div>')


def _saved_chips(saved: list[dict], now: str) -> str:
    """The customer's saved IDs for this game, above the ID field: one tap fills it."""
    if not saved:
        return ""
    chips = "".join(
        f'<button class="who sids__one" type="button" data-use-id="{esc(i["v"])}">'
        f'<span class="who__av" style="--c:{color_of(i["v"])}">{esc(initials(i["l"] or i["v"]))}</span>'
        f'<span class="sids__t"><bdi>{esc(i["l"] or "آيدي محفوظ")}</bdi><small dir="ltr">{esc(i["v"])}</small></span></button>'
        for i in saved)
    return (f'<div class="sids"{_shown("id", now)}><div class="sids__h"><span>آيدياتك المحفوظة</span>'
            f'<a href="/ids">إدارة</a></div><div class="sids__list">{chips}</div></div>')


def _game(ctx: dict, cat: dict, money, selected: int | None, saved: list[dict] | None = None,
          prefill: str = "", rating: tuple[float, int] | None = None) -> str:
    products = cat["products"]  # in the owner's order (or from the cheapest)
    pick = next((p for p in products if p["id"] == selected), products[0] if products else None)
    mode, size, place = cat.get("name_mode", "auto"), cat.get("name_size", "m"), cat.get("qty_place", "card")
    # the provider's packs are cards; the owner's own products keep their tickets, unless he gave one of
    # them a picture: then all of the game's products are cards, so the page stays one look
    pictured = any(is_own_id(p["id"]) and str(p.get("image", "")).startswith("/img/p") for p in products)
    provider = any(not is_own_id(p["id"]) for p in products)
    # a game of the owner's gifts sent inside the game (its flow set in the showcase): the provider's
    # way, cards and a sheet for the fields, and «كذا يوصلك طلبك» under them
    flow = cat.get("flow") if not provider and (cat.get("flow") or {}).get("kind") == "friend" else None
    friend = flow is not None

    def id_at(p: dict) -> int:  # the field that takes the player's ID, on a game delivered inside PUBG
        return id_field(p) if friend else -1

    packs = "".join(_pack(p, money, p is pick, mode, size) if is_own_id(p["id"]) and not (pictured or friend)
                    else _gcard(p, money, p is pick, mode, size, id_at(p)) for p in products)
    cards = pictured or provider or friend
    names_on = provider and bool(cat.get("name_check"))  # «تحقق من الاسم» under the player ID
    details = "".join(_details(p, money) for p in products)
    now = pick.get("delivery", "id") if pick else "id"
    kinds = [k for k in DELIVERY if any(p.get("delivery", "id") == k for p in products)]
    fields = ""
    if pick:
        for i, label in enumerate(pick["fields"]):
            # the provider's player ID: digits (and the ID field on a game delivered inside PUBG); the
            # owner's other fields: their own words
            player_id = (i == 0 and now == "id") or i == id_at(pick)
            kind = (' maxlength="15" inputmode="numeric" pattern="[0-9]*" dir="ltr" data-id' if player_id
                    else ' maxlength="120" dir="auto"')
            hint = "مثال: 5123456789" if player_id else label
            value = f' value="{esc(prefill)}"' if player_id and prefill else ""
            fields += (f'<label class="field"><span>{esc(label)}</span><input name="f{i}" required '
                       f'autocomplete="off"{kind} placeholder="{esc(hint)}"{value}></label>')
            if player_id and now == "id" and names_on:
                fields += _ncheck(bool(PLAYER_ID_RE.fullmatch(prefill)))
    single = pick is None or pick["qty_kind"] == "one"
    bare = not fields and (single or place != "card")  # nothing to fill in the card: it is just the note
    qty = f'<div data-qty{" hidden" if single else ""}><input type="hidden" name="qty" value="1"></div>'
    # the provider's games: no step for the ID on the page; after the pack is picked,
    # «اشحن الآن» opens a sheet with the ID, its warning and two ways on: pay now, or put
    # it in the cart and go on shopping
    in_sheet = provider or friend  # the owner's own products keep their steps on the page, pictures or not
    qty_step = (f'<section class="step step--qty" data-qty-step{" hidden" if single else ""}>'
                f'<h2 class="step__t"><span class="step__n"></span>الكمية</h2><div class="card">{qty}</div></section>'
                if place == "step" and not in_sheet else "")
    tags = "".join(_kind_tags(k, now, pick, products) for k in kinds)
    titles = "".join(f'<span{_shown(k, now)}>{DELIVERY[k][2]}</span>' for k in kinds)
    notes = "".join(f'<p class="hint"{_shown(k, now)}>{icon(DELIVERY[k][3])}{DELIVERY[k][4]}</p>' for k in kinds)
    if in_sheet:
        notes = _friend_warning(flow["mode"]) if friend else "".join(
            (f'<div{_shown(k, now)}>{ID_WARNING}</div>' if k == "id" else
             f'<p class="hint"{_shown(k, now)}>{icon(DELIVERY[k][3])}{DELIVERY[k][4]}</p>') for k in kinds)
        data_step = f"""
    <div class="sheet sheet--id" data-isheet hidden><div class="sheet__scrim" data-isheet-close></div>
      <section class="sheet__panel" role="dialog" aria-modal="true" aria-labelledby="isheet-t" tabindex="-1">
        <span class="sheet__grab" aria-hidden="true"></span>
        <button class="sheet__x" type="button" data-isheet-close aria-label="إغلاق">{icon("x")}</button>
        <div class="sheet__body">
          <h2 class="sheet__t" id="isheet-t">{titles}</h2>
          <div class="isheet__pick"><span class="isheet__pic" data-isheet-pic></span>
            <span class="isheet__what"><b dir="auto" data-isheet-name></b><small data-isheet-price></small></span></div>
          <div class="isheet__card{" is-bare" if bare else ""}" data-buy-card>{_saved_chips(saved or [], now)}<div data-fields-box>{fields}</div>
            {qty if place != "packs" else ""}</div>
          {notes}
          <p class="form-error" data-error role="alert"></p>
        </div>
        <div class="sheet__foot sheet__foot--two">
          <button class="btn btn--primary btn--shimmer" type="submit" name="go" value="buy" data-isheet-go>{SHIMMER}{icon("bolt")}متابعة للدفع</button>
          <button class="btn" type="submit" name="go" value="add">{icon("bag")}أكمل التسوق</button></div>
      </section></div>"""
    else:
        data_step = f"""<section class="step step--data"><h2 class="step__t"><span class="step__n"></span>{titles}</h2>
      <div class="card{" is-bare" if bare else ""}" data-buy-card><div data-fields-box>{fields}</div>
        {qty if place == "card" else ""}
        {notes}
        <p class="form-error" data-error role="alert"></p></div></section>"""
    # the 3D walk-through under the packs, on the PUBG page (the provider's packs, topped up to an ID)
    phone = ""
    if friend and pick:
        phone = _howto(cat, pick, money, flow)
    elif in_sheet and is_pubg(cat) and _phone_packs(cat):
        ids = _phone_packs(cat)
        phone = _howto(cat, ids[1] if len(ids) > 1 else ids[0], money)
    took = _time_text(pick) if pick else ""  # how long the picked pack takes, under its price
    if any(_time_text(p) for p in products):
        took = f'<small class="buybar__time" data-sel-time{"" if took else " hidden"}>{icon("clock")}<span>{took}</span></small>'
    # no rising entrance here: a moving page would carry the sheet with it instead of the screen
    body = f"""
<div class="wrap page{"" if in_sheet else " rise"}">
  <a class="crumb" href="/games">{icon("chevron")}كل الألعاب</a>
  <section class="ghero">{_glow(cat)}{app_icon(cat, "app-ic--hero")}
    <div class="ghero__t"><h1 dir="auto">{esc(cat["name"])}</h1>{game_rating(rating)}
      <p class="ghero__meta">{tags}{f'<span class="ghero__from">تبدأ من <bdi class="num" dir="rtl">{esc(money(cat["from_price"]))}</bdi></span>' if cat.get("from_price") is not None and products else ""}</p></div>
  </section>
  <form class="buy" data-buy{' data-names="1"' if names_on else ""}{' data-in="1"' if ctx.get("user") else ""} novalidate>
    <section class="step step--packs{" step--solo" if in_sheet else ""}"><h2 class="step__t"><span class="step__n"></span>{"اختر الهيبة" if friend else "اختر الباقة"}<small class="step__count">{packs_word(len(products))}</small></h2>
      <div class="packs{" packs--cards" if cards else ""}" role="radiogroup" aria-label="الباقات">{packs}</div>{f'<div class="qty-under">{qty}</div>' if place == "packs" else ""}</section>
    {qty_step}
    {data_step}
    <div class="buybar"><div class="buybar__in">
      <div class="buybar__sum"><small data-sel-name dir="auto">{esc(pick["name"] if pick else "")}</small>
        <b data-price>{esc(money(pick["price"])) if pick else ""}</b>{took}</div>
      {"" if in_sheet else f'<button class="iconbtn" type="submit" name="go" value="add" aria-label="أضف للسلة" title="أضف للسلة">{icon("bag")}<b class="plus-dot" aria-hidden="true">+</b></button>'}
      <button class="btn btn--primary btn--shimmer" type="submit" name="go" value="buy">{SHIMMER}{icon("bolt")}{"اطلب الآن" if friend else "اشحن الآن"}</button>
    </div></div>
  </form>
  {phone}
  {details}
</div>
{_SHEET}"""
    return shell(ctx, cat["name"], body, "games", desc=f"باقات {cat['name']} وأسعارها في {ctx['store']}، والدفع بمدى أو Apple Pay أو من رصيدك")


def _glow(cat: dict) -> str:
    """The game's own picture (or its colour), blurred, as a soft light behind its icon: each game's page
    takes its colours without a box round its head."""
    image = str(cat.get("image") or "")
    safe = image.startswith(("/img/", "https://")) and not any(c in image for c in "'\"()\\ \n")
    paint = f"background-image:url('{esc(image)}')" if safe else f"background:{color_of(cat['key'])}"
    return f'<span class="ghero__glow{"" if safe else " ghero__glow--plain"}" aria-hidden="true" style="{paint}"></span>'


def category(ctx: dict, cat: dict, money, saved: list[dict] | None = None, prefill: str = "",
             rating: tuple[float, int] | None = None) -> str:
    return _game(ctx, cat, money, None, saved, prefill, rating)


def product(ctx: dict, info: dict, cat: dict, money, saved: list[dict] | None = None, prefill: str = "",
            rating: tuple[float, int] | None = None) -> str:
    return _game(ctx, cat, money, info["id"], saved, prefill, rating)


def _failed_box(failed: dict | None, money, what: str) -> str:
    """The payment did not go through: say so, nothing was taken, try again."""
    if not failed:
        return ""
    retry = (f'<a class="btn btn--primary btn--sm" href="/p/{esc(failed["id"])}">{icon("card")}حاول مرة ثانية</a>'
             if failed["retry"] else "")
    return (f'<div class="paybad rise" role="alert"><span class="paybad__ic">!</span>'
            f'<div class="paybad__txt"><b>ما تمت عملية الدفع</b>'
            f'<small>ما انخصم شي من بطاقتك. {esc(what)}</small></div>{retry}</div>')


def cart(ctx: dict, payments_on: bool, card_min: str = "0", failed: dict | None = None) -> str:
    restore = ""
    if failed and failed["items"]:
        restore = f' data-restore="{esc(json.dumps(failed["items"], ensure_ascii=False))}"'
    body = f"""
<div class="wrap page" data-cart data-signed-in="{1 if ctx.get("user") else 0}" data-card="{1 if payments_on else 0}" data-min="{esc(card_min)}"{restore}>
  <div class="cart-head"><h1 class="page__title">السلة</h1>
    <ol class="csteps" aria-label="خطوات الشراء"><li aria-current="step"><span>{icon("bag")}</span>السلة</li>
      <li><span>{icon("lock")}</span>الدفع</li><li><span>{icon("bolt")}</span>التنفيذ</li></ol></div>
  {_failed_box(failed, None, "سلتك على حالها، تقدر تدفع مرة ثانية أو تغيّر طريقة الدفع")}
  <template data-empty><div class="empty">{icon("bag")}<p>سلتك فاضية</p><a class="btn btn--primary" href="/games">تصفح الألعاب</a></div></template>
  <div class="cart-grid">
  <div data-cart-body><div class="skeleton"></div><div class="skeleton"></div></div>
  <div class="sheet sheet--id" data-esheet hidden><div class="sheet__scrim" data-esheet-close></div>
    <form class="sheet__panel" role="dialog" aria-modal="true" aria-labelledby="esheet-t" tabindex="-1" novalidate data-esheet-form>
      <span class="sheet__grab" aria-hidden="true"></span>
      <button class="sheet__x" type="button" data-esheet-close aria-label="إغلاق">{icon("x")}</button>
      <div class="sheet__body">
        <h2 class="sheet__t" id="esheet-t">تعديل البيانات</h2>
        <div class="isheet__pick"><span class="isheet__pic" data-esheet-pic></span>
          <span class="isheet__what"><b dir="auto" data-esheet-name></b><small data-esheet-game></small></span></div>
        <div class="isheet__card" data-esheet-fields></div>
        <div data-esheet-warn hidden>{ID_WARNING}</div>
        <p class="form-error" data-esheet-error role="alert"></p>
      </div>
      <div class="sheet__foot"><button class="btn btn--primary btn--block" type="submit">{icon("check")}حفظ</button></div>
    </form></div>
  <div class="checkout card" data-checkout hidden>
    <h2 class="checkout__t">ملخص الطلب</h2>
    <div class="sum"><span>الإجمالي</span><b data-total></b></div>
    <div class="sum sum--muted" data-balance-row hidden><span>رصيد محفظتك</span><b data-balance></b></div>
    <div class="checkout__cut" aria-hidden="true"></div>
    <fieldset class="pay" data-pay>
      <legend>طريقة الدفع</legend>
      <label class="opt">{FX_BEAM}<input type="radio" name="method" value="wallet"><span class="opt__ic">{icon("wallet")}</span>
        <span class="opt__t"><b>من المحفظة</b><small data-wallet-note></small></span></label>
      <label class="opt">{FX_BEAM}<input type="radio" name="method" value="card"><span class="opt__ic">{icon("card")}</span>
        <span class="opt__t"><b>مدى أو Apple Pay أو بطاقة</b><small data-card-note></small></span></label>
    </fieldset>
    <p class="form-error" data-error role="alert"></p>
    <p class="consent">بالضغط على «إتمام الدفع» توافق على <a href="/terms">الشروط والأحكام</a> وعلى تنفيذ طلبك فوراً، والطلب بعد تنفيذه ما يُلغى</p>
    <button class="btn btn--primary btn--block btn--shimmer" type="button" data-pay-btn>{SHIMMER}{icon("lock")}إتمام الدفع</button>
    <a class="btn btn--primary btn--block" href="/login?next=/cart" data-login-btn hidden>{icon("user")}سجّل دخولك للدفع</a>
    <ul class="checkout__pms" role="list" aria-label="طرق الدفع">{"".join(f'<li title="{esc(n)}"><span class="bt__pm is-{k}">{svg}</span><span class="sr">{n}</span></li>' for n, k, svg in PAY_METHODS)}</ul>
    <p class="secure">{icon("shield")}دفع آمن عن طريق <bdi dir="ltr">EdfaPay</bdi> وما نحفظ بيانات بطاقتك</p>
  </div>
  </div>
</div>"""
    return shell(ctx, "السلة", body, "cart", foot="")


def login(ctx: dict, next_url: str) -> str:
    bot = ctx.get("bot_username") or ""
    open_bot = (f'<a class="btn btn--block" href="https://t.me/{esc(bot)}?start=id" target="_blank" rel="noopener">'
                f'{icon("send")}افتح البوت <bdi dir="ltr">@{esc(bot)}</bdi></a>') if bot else ""
    body = f"""
<div class="wrap page login-split">
  <aside class="login-side" aria-hidden="true">{FX_DOTS}<i class="bt__glow"></i>
    <p class="login-side__k">حساب واحد</p>
    <p class="login-side__h">نفس محفظتك وطلباتك في البوت والموقع</p>
    <ul><li>{icon("wallet")}رصيدك نفسه، تشحن من هنا وتشتري من هناك</li>
      <li>{icon("box")}طلباتك وإيصالاتها في مكان واحد</li>
      <li>{icon("shield")}ما نطلب كلمة سر، الكود يوصلك في تيليجرام</li></ul>
  </aside>
  <div class="auth rise" data-login data-next="{esc(next_url)}">
    <span class="auth__ic">{icon("user")}</span>
    <div><h1>تسجيل الدخول</h1><p class="muted">نفس حسابك ومحفظتك في البوت</p></div>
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
      <p class="muted auth__hint">ما وصلك كود؟ افتح البوت واضغط <bdi dir="ltr">/start</bdi>، وتأكد إن الآيدي صحيح وإنك ما حظرت البوت، وبعدها اضغط «كود جديد»</p>
      <div style="display:flex;justify-content:space-between">
        <button class="btn btn--quiet btn--sm" type="button" data-resend>كود جديد</button>
        <button class="btn btn--quiet btn--sm" type="button" data-change>تغيير الآيدي</button></div>
    </form>
  </div>
</div>"""
    return shell(ctx, "تسجيل الدخول", body, "account")


def switch_account(ctx: dict, current: tuple[str, int], new: tuple[str, int], token: str) -> str:
    """A sign-in link from the bot for another account than the one signed in here: never
    switched without asking (someone may have sent their own link, to have money paid into it)."""
    body = f"""
<div class="wrap page narrow">
  <div class="auth rise">
    <span class="auth__ic">{icon("user")}</span>
    <div><h1>تبي تبدّل الحساب؟</h1>
    <p class="muted">هذا رابط دخول لحساب ثاني غير اللي داخل فيه الحين</p></div>
    <div class="auth__who">
      <span>داخل الحين: <b dir="auto">{esc(current[0] or current[1])}</b> · <bdi dir="ltr">{esc(current[1])}</bdi></span>
      <span>الرابط لحساب: <b dir="auto">{esc(new[0] or new[1])}</b> · <bdi dir="ltr">{esc(new[1])}</bdi></span>
    </div>
    <p class="auth__warn">إذا أحد أرسل لك هذا الرابط لا تبدّل: أي رصيد تشحنه بعدها يروح لحسابه</p>
    <a class="btn btn--primary btn--block" href="/">خلني على حسابي</a>
    <form method="post" action="/auth/tg/switch"><input type="hidden" name="t" value="{esc(token)}">
      <button class="btn btn--block" type="submit">ادخل باسم <bdi dir="auto">{esc(new[0] or new[1])}</bdi></button></form>
  </div>
</div>"""
    return shell(ctx, "تبديل الحساب", body, "account", foot="")


REDEEM_STATES = {"done": ("ok", "check", "انشحن"), "failed": ("bad", "x", "ما انشحن"),
                 "review": ("wait", "clock", "قيد المراجعة"), "wait": ("wait", "clock", "جاري الشحن")}


def redeem_row(r: dict) -> str:
    """One line of «شحناتي»: what, for whom, how it went. app.js draws the same for a new one."""
    tone, ic, word = REDEEM_STATES.get(r.get("state"), REDEEM_STATES["wait"])
    who = (f'<b dir="auto">{esc(r["name"])}</b> · ' if r.get("name") else "") + f'<bdi dir="ltr">{esc(r.get("player", ""))}</bdi>'
    what = (f'<bdi dir="ltr">{esc(r["uc"])}</bdi>' if r.get("uc") else
            esc(r.get("title") or "") if r.get("state") in ("failed", "review") else "")
    proof = (f'<a class="rd-row__proof" href="/redeem/{esc(r["id"])}/proof.webp" target="_blank" rel="noopener">'
             f'{icon("receipt")}صورة الإثبات</a>' if r.get("proof") else "")
    return (f'<li class="rd-row rd-row--{tone}" data-rd-row data-id="{esc(r["id"])}" data-state="{esc(r.get("state", ""))}">'
            f'<span class="rd-row__mark" aria-hidden="true">{icon(ic)}</span>'
            f'<span class="rd-row__body"><span class="rd-row__who">{who}</span>'
            f'<code class="rd-row__code" dir="ltr">{esc(r.get("code", ""))}</code>'
            + (f'<span class="rd-row__what">{what}</span>' if what else "")
            + f'</span><span class="rd-row__end"><span class="badge badge--{tone}" data-rd-badge>{word}</span>'
            f'<small>{esc(nice_when(r.get("at")))}</small>{proof}</span></li>')


def redeem_result(r: dict, money=None) -> str:
    """The ticket stamped with how it went (the inside of [data-rd-result])."""
    state = r.get("state")
    fee = r.get("fee") or 0
    fee_text = esc(money(fee)) if money and fee else ""
    who = (f'<p class="rd-who"><b dir="auto">{esc(r["name"])}</b><bdi dir="ltr">{esc(r.get("player", ""))}</bdi></p>'
           if r.get("name") else f'<p class="rd-who"><bdi dir="ltr">{esc(r.get("player", ""))}</bdi></p>')
    facts = [("الكود", f'<code dir="ltr">{esc(r.get("code", ""))}</code>')]
    if r.get("order_no"):
        facts.append(("رقم الطلب", f'<code dir="ltr">{esc(r["order_no"])}</code>'))
    if r.get("at"):
        facts.append(("الوقت", esc(nice_when(r["at"]))))
    if fee_text and state == "done":
        facts.append(("رسوم الشحن", f'<bdi>{fee_text}</bdi>'))
    dl = '<dl class="rd-facts">' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts) + "</dl>"
    again = f'<button class="btn" type="button" data-rd-again>{icon("ticket")}اشحن كود ثاني</button>'
    if state == "done":
        proof = (f'<a class="btn btn--primary" href="/redeem/{esc(r["id"])}/proof.webp" target="_blank" rel="noopener">'
                 f'{icon("receipt")}صورة الإثبات</a>' if r.get("proof") else "")
        top = (f'<span class="rd-stamp">{icon("check")}تم الشحن</span><p class="rd-k">وصل لحساب</p>{who}'
               + (f'<p class="rd-big" dir="auto">{esc(r["uc"])}</p>' if r.get("uc") else ""))
        acts = f'<div class="rd-acts">{proof or again}{again if proof else ""}</div>'
        tone = "is-ok"
    elif state == "review":
        top = (f'<span class="rd-stamp">{icon("clock")}قيد المراجعة</span><p class="rd-title">{esc(r.get("title", ""))}</p>'
               f'<p class="rd-hint">{esc(r.get("hint", ""))}</p>'
               + (f'<p class="rd-note">{icon("wallet")}<span>رسوم الشحن (<bdi>{fee_text}</bdi>) محجوزة، '
                  'وترجع لرصيدك إذا طلع إن الكود ما انشحن</span></p>' if fee_text else ""))
        acts = f'<div class="rd-acts">{again}</div>'
        tone = "is-wait"
    else:
        top = (f'<span class="rd-stamp">{icon("x")}ما انشحن</span><p class="rd-title">{esc(r.get("title", ""))}</p>'
               f'<p class="rd-hint">{esc(r.get("hint", ""))}</p>{who}'
               + (f'<p class="rd-back">{icon("undo")}<span>رجعت رسوم الشحن (<bdi>{fee_text}</bdi>) لرصيدك</span></p>'
                  if fee_text and r.get("fee_back") else ""))
        acts = (f'<div class="rd-acts"><button class="btn btn--primary" type="button" data-rd-edit>{icon("undo")}جرّب مرة ثانية</button>'
                f'{again}</div>' if r.get("again") else
                f'<div class="rd-acts"><button class="btn btn--primary" type="button" data-rd-again>{icon("ticket")}اشحن كود ثاني</button></div>')
        tone = "is-bad"
    return (f'<div class="rd-tk__half" data-tone="{tone}">{top}</div><div class="rd-tk__cut" aria-hidden="true"></div>'
            f'<div class="rd-tk__half">{dl}{acts}</div>')


def redeem(ctx: dict, enabled: bool, history: list[dict], limits: dict, money=None, owner: bool = False) -> str:
    """«شحن أكواد UC»: the customer's own code onto a player ID (redeem.py). The code is a
    ticket like everything else in the store: the ID above the perforation, the code below it;
    confirming shows whose account it goes to, then the ticket is stamped with the result."""
    rows = "".join(redeem_row(r) for r in history)
    empty = '<li class="rd-empty" data-rd-empty>ما شحنت أكواد للحين. أول كود تشحنه يطلع هنا.</li>'
    closed = ("" if enabled else
              f'<div class="rd-off">{icon("alert")}<div><b>الخدمة متوقفة الحين</b>'
              '<p>نرجعها قريب إن شاء الله. تقدر تشتري UC مباشرة من صفحة الألعاب</p></div></div>')
    off = "" if enabled else " disabled"
    fee = limits.get("fee") or 0
    fee_text = esc(money(fee)) if money and fee else ""
    price = (f"رسوم الشحن <bdi>{fee_text}</bdi> لكل كود، تنخصم من رصيدك إذا انشحن." if fee_text else "الخدمة مجانية.")
    if owner and fee_text:  # the owner pays no fee: said here, so a test from his account isn't read as a fault
        price = (f"رسوم الشحن للعملاء <bdi>{fee_text}</bdi> لكل كود. أنت المالك، فما ينخصم من رصيدك شي "
                 "(جرّب الرسوم من حساب عميل).")
    fee_tip = (f'<li>{icon("wallet")}<span>رسوم الشحن <bdi>{fee_text}</bdi> من رصيدك، وإذا ما انشحن الكود ترجع لك</span></li>'
               if fee_text else "")
    body = f"""
<div class="wrap page rd rise">
  <div class="rd__grid">
    <section class="rd__main" aria-labelledby="rd-title">
      <h1 class="page__title" id="rd-title">شحن أكواد UC</h1>
      <p class="rd__lede">عندك كود UC؟ اكتب آيدي حسابك والكود، ونشحنه لك خلال ثواني. {price}</p>
      {closed}
      <form class="rd-tk" data-redeem novalidate>
        <div class="rd-tk__half">
          <label class="field"><span>آيدي اللاعب</span>
            <input name="pid" inputmode="numeric" dir="ltr" autocomplete="off" maxlength="20" placeholder="مثال: 5123456789" data-rd-pid{off}></label>
        </div>
        <div class="rd-tk__cut" aria-hidden="true"></div>
        <div class="rd-tk__half">
          <label class="field"><span class="rd-tk__label">كود UC <small class="rd-count" data-rd-count>0 / 18</small></span>
            <input class="rd-code" name="code" dir="ltr" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false"
              maxlength="40" placeholder="18 حرف ورقم" data-rd-code{off}></label>
          <p class="form-error" data-error role="alert"></p>
          <button class="btn btn--primary btn--block btn--shimmer" type="submit" data-rd-go disabled>{SHIMMER}{icon("bolt")}شحن</button>
        </div>
      </form>

      <section class="rd-tk rd-tk--confirm" data-rd-confirm hidden aria-labelledby="rd-confirm-t">
        <div class="rd-tk__half">
          <p class="rd-k" id="rd-confirm-t">بتشحن على حساب</p>
          <p class="rd-who"><b dir="auto" data-rd-cname></b><bdi dir="ltr" data-rd-cid></bdi></p>
          <p class="rd-warn" data-rd-cwarn hidden>{icon("alert")}<span>ما قدرنا نتحقق من الاسم الحين. تأكد من الآيدي قبل ما تأكد</span></p>
        </div>
        <div class="rd-tk__cut" aria-hidden="true"></div>
        <div class="rd-tk__half">
          <p class="rd-k">الكود</p>
          <code class="rd-mask" dir="ltr" data-rd-cmask></code>
          <p class="rd-fee" data-rd-cfree hidden>{icon("wallet")}<span>بدون رسوم: أنت المالك</span></p>
          <p class="rd-fee" data-rd-cfee hidden>{icon("wallet")}<span>رسوم الشحن <b data-rd-cfeev></b> · رصيدك بعدها <b data-rd-cafter></b></span></p>
          <p class="rd-warn" data-rd-cshort hidden>{icon("alert")}<span>رصيدك ما يكفي لرسوم الشحن (<b data-rd-cfeev2></b>)</span></p>
          <p class="rd-note">{icon("lock")}<span>الشحن ما يتلغى بعد التأكيد، فتأكد إن الحساب حسابك</span></p>
          <p class="form-error" data-rd-cerror role="alert"></p>
          <a class="btn btn--block" href="/wallet" data-rd-topup hidden>{icon("wallet")}شحن الرصيد</a>
          <div class="rd-acts"><button class="btn btn--primary btn--shimmer" type="button" data-rd-yes>{SHIMMER}{icon("check")}تأكيد الشحن</button>
            <button class="btn" type="button" data-rd-edit>{icon("edit")}تعديل</button></div>
        </div>
      </section>

      <section class="rd-tk rd-tk--wait" data-rd-wait hidden aria-live="polite">{FX_BEAM}
        <div class="rd-tk__half">
          <p class="rd-k">جاري الشحن</p>
          <p class="rd-who"><b dir="auto" data-rd-wname></b><bdi dir="ltr" data-rd-wid></bdi></p>
        </div>
        <div class="rd-tk__cut rd-tk__cut--run" aria-hidden="true"><i></i></div>
        <div class="rd-tk__half">
          <ol class="rd-steps">
            <li class="is-done">{icon("check")}<span>استلمنا الكود</span></li>
            <li class="is-now"><span class="rd-spin" aria-hidden="true"></span><span>نشحنه في Midasbuy… عادة ياخذ 20 ثانية</span></li>
            <li>{icon("coin")}<span>يوصل الـ UC لحسابك</span></li>
          </ol>
          <p class="rd-note">تقدر تسكر الصفحة، والنتيجة تطلع في «شحناتي»</p>
        </div>
      </section>

      <section class="rd-tk rd-tk--result" data-rd-result hidden aria-live="polite"></section>
    </section>

    <aside class="rd__side">
      <section class="rd-hist" aria-labelledby="rd-hist-t">
        <h2 id="rd-hist-t">شحناتي</h2>
        <ul class="rd-list" data-rd-list role="list">{rows or empty}</ul>
      </section>
      <section class="rd-tips" aria-labelledby="rd-tips-t">
        <h2 id="rd-tips-t">قبل ما تشحن</h2>
        <ul role="list">
          <li>{icon("ticket")}<span>أي كود UC أصلي من Midasbuy، وهو 18 حرف ورقم</span></li>
          <li>{icon("user")}<span>نعرض لك اسم الحساب قبل الشحن، وتأكد إنه حسابك</span></li>
          <li>{icon("undo")}<span>إذا ما انشحن والكود ما انستخدم، تقدر تشحنه مرة ثانية</span></li>
          {fee_tip}
          <li>{icon("clock")}<span>تقدر تشحن {int(limits.get("per_hour", 10))} أكواد بالساعة و{int(limits.get("per_day", 30))} باليوم</span></li>
        </ul>
      </section>
    </aside>
  </div>
</div>"""
    return shell(ctx, "شحن أكواد UC", body, "redeem", foot="")


def _copy(value: str) -> str:
    return (f'<button class="copy" type="button" data-copy="{esc(value)}" aria-label="نسخ">'
            f'{icon("copy")}<span>نسخ</span></button>')


def _codebox(value: str, label: str = "") -> str:
    """A code (or delivery text) as a ticket: its label and «نسخ» on top, the code under them on a line of its own.
    A code breaks only at its dashes when it must; text with lines keeps them."""
    text = chr(10) in value
    label = label or ("التسليم" if text else "الكود")
    shown = esc(value) if text else esc(value).replace("-", "-<wbr>")
    return (f'<div class="codebox{" codebox--text" if text else ""}"><span class="codebox__label">{esc(label)}</span>'
            f'{_copy(value)}<b dir="auto" class="mono">{shown}</b></div>')


def _order_ref(o) -> tuple[str, str, str]:
    """(label, shown, to copy): the receipt number, or the long order number for orders from before receipt numbers."""
    if getattr(o, "receipt_no", ""):
        return "رقم الإيصال", receipt_fmt(o.receipt_no), o.receipt_no
    return "رقم الطلب", o.uuid, o.uuid


def order_card(o, money, params_of, flatten, art: dict | None = None, own: bool = False,
               link: bool = False) -> str:
    """One order: what, to whom, how much, its status, and the code or reply.
    link=True: the card opens the order's own page (its receipt)."""
    label, tone = STATUS.get(o.status, ("قيد التحقق", "wait"))
    art = art or {"key": o.product_name.encode().hex()[:6] or "0", "name": o.product_name, "image": ""}
    rows = ""
    for i, (k, v) in enumerate(params_of(o)):
        if i == 0 and not own:
            rows += f'<div class="ocard__row"><span>التسليم إلى</span><b dir="ltr">{esc(v)}</b></div>'
            if o.player_name:  # kept on the order when it was paid: never looked up again
                rows += f'<div class="ocard__row"><span>اسم اللاعب</span><b dir="auto">{esc(o.player_name)}</b></div>'
        else:
            rows += f'<div class="ocard__row"><span>{esc(k)}</span><b dir="auto">{esc(v)}</b></div>'
    rows += f'<div class="ocard__row"><span>المبلغ</span><b class="num">{esc(money(o.amount))}</b></div>'
    extra = ""
    if o.status == "accept" and o.replay:
        if own:  # the owner's codes or delivery text: the thing the customer bought
            extra = "".join(_codebox(value) for value in (str(v) for v in o.replay if str(v).strip()))
        else:
            extra = (f'<p class="ocard__note">{icon("check")}تفاصيل التسليم: '
                     f'<span dir="auto">{esc(flatten(o.replay))}</span></p>')
    elif o.status == "reject":
        extra = ('<p class="ocard__note ocard__note--bad">ما تنفذ الطلب، ورجع المبلغ لمحفظتك</p>')
    ref_label, ref_shown, ref_copy = _order_ref(o)
    href = f"/order/{o.uuid}"
    opener = (f'<a class="ocard__open" href="{href}">عرض الإيصال{icon("chevron", "flip")}</a>' if link else "")
    if link and o.status == "accept":  # ⭐ rate it from its page, or the stars it was given
        rate = (f'<span class="ocard__stars"><span class="sr">تقييمك {o.rating} من 5</span>'
                f'<span aria-hidden="true">{stars_given(o.rating)}</span></span>' if o.rating
                else f'<a class="ocard__rate" href="{href}#rate">{_star()}قيّم الطلب</a>')
        opener = f'<div class="ocard__foot">{rate}{opener}</div>'
    return (f'<li class="ocard{" ocard--link" if link else ""}"{f" data-href={chr(34)}{href}{chr(34)}" if link else ""}>'
            f'{FX_BEAM if tone == "wait" else ""}<div class="ocard__head">{app_icon(art)}'
            f'<div class="ocard__title"><b dir="auto">{esc(o.product_name)}{" × " + str(o.qty) if o.qty > 1 else ""}</b>'
            f'<small>{icon("clock")}<bdi>{nice_when(o.created_at)}</bdi></small></div>'
            f'<span class="badge badge--{tone}">{label}</span></div>'
            f'<div class="ocard__rows">{rows}</div>{extra}'
            f'<details class="ocard__more"><summary>{ref_label}</summary>'
            f'<div class="ocard__id"><code dir="ltr">{esc(ref_shown)}</code>{_copy(ref_copy)}</div></details>'
            f'{opener}</li>')


def order_cards(items: list, money, params_of, flatten, arts: dict | None = None,
                own_ids: frozenset = frozenset()) -> str:
    """The cards of «طلباتي» (the page, and each «تحميل المزيد»): each opens its order."""
    arts = arts or {}
    return "".join(order_card(o, money, params_of, flatten, arts.get(o.product_id), o.product_id in own_ids,
                              link=True) for o in items)


def orders(ctx: dict, items: list, money, params_of, flatten, arts: dict | None = None,
           own_ids: frozenset = frozenset(), more: bool = False) -> str:
    cards = order_cards(items, money, params_of, flatten, arts, own_ids)
    if not items:
        cards = (f'<li class="empty">{icon("box")}<p>ما عندك طلبات للحين</p>'
                 '<a class="btn btn--primary" href="/games">تصفح الألعاب</a></li>')
    button = (f'<button class="btn btn--block more-orders" type="button" data-more-orders="{len(items)}">'
              'تحميل المزيد</button>' if more else "")
    body = (f'<div class="wrap page"><div class="page__head"><h1 class="page__title">طلباتي</h1>'
            f'<a class="btn btn--sm page__act" href="/v" aria-label="تحقق من إيصال">{icon("shield")}تحقق</a></div>'
            f'<ul class="ocards ocards--grid rise" role="list" data-orders>{cards}</ul>{button}'
            '<p class="form-error" data-more-error role="alert"></p></div>')
    return shell(ctx, "طلباتي", body, "orders")


def _meta_no(rn: dict | None, old: str) -> str:
    """The receipt's number in the line under the thanks: the 12 digits, or the old short code."""
    if rn:
        return ""  # it has its own box under this line
    return f'<span>{icon("receipt")}<bdi dir="ltr">#{esc(old)}</bdi></span>'


def _rn_box(rn: dict | None) -> str:
    """The receipt number, to copy, and until when anyone may check it on /v."""
    if not rn:
        return ""
    until = (f'<small class="rnum__note">أي أحد تعطيه الرقم يقدر <a href="/v?n={esc(rn["number"])}">يتأكد منه</a> لين '
             f'<bdi>{nice_when(rn["until"])}</bdi></small>' if rn.get("until") else "")
    return (f'<div class="rnum"><span class="rnum__k">رقم الإيصال</span><b class="rnum__v" dir="ltr">{esc(rn["text"])}</b>'
            f'{_copy(rn["number"])}{until}</div>')


_RATE_SAID = {
    "ok": ("ok", "شكراً على تقييمك 🤍"),
    "noted": ("ok", "وصلت ملاحظتك لصاحب المتجر، شكراً لك"),
    "pick": ("bad", "اختر عدد النجوم أول"),
    "note_bad": ("bad", "ما انحفظت الملاحظة، تأكد إنك كتبت شي"),
    "already": ("bad", "قيّمت هذا الطلب قبل، والتقييم ما يتغيّر"),
    "not_done": ("bad", "تقدر تقيّم الطلب بعد ما يتنفذ"),
}


def _note_field(on: bool = False) -> str:
    return (f'<label class="field rate__note{" is-on" if on else ""}"><span>وش صار؟ '
            '<small>اختياري، يشوفها صاحب المتجر بس</small></span>'
            f'<textarea name="note" rows="3" maxlength="{NOTE_MAX}" dir="auto" '
            'placeholder="مثلاً: تأخر الشحن، أو وصلني غير اللي طلبته"></textarea></label>')


def _rate_box(o, rate: dict | None) -> str:
    """«قيّم طلبك» under a completed order: the stars to pick (final once sent), or the ones given and,
    after 3 stars or less, a note only the owner reads."""
    if not rate:
        return ""
    tone, said = _RATE_SAID.get(rate.get("said") or "", ("", ""))
    flash = f'<p class="rate__said rate__said--{tone}" role="status">{esc(said)}</p>' if said else ""
    action = f"/order/{esc(o.uuid)}/rate"
    n = rate["stars"]
    if not n:
        picks = "".join(
            f'<input class="sr" type="radio" name="stars" value="{k}" id="rs{k}" required>'
            f'<label for="rs{k}" title="{STAR_SAY[k]}">{_star()}<span class="sr">{k} من 5، {STAR_SAY[k]}</span></label>'
            for k in range(5, 0, -1))  # 5 first: lit from the right with ~ (see .stars in the CSS)
        says = ('<span data-s="0">اختر من نجمة إلى 5 نجوم</span>'
                + "".join(f'<span data-s="{k}">{STAR_SAY[k]}</span>' for k in range(1, 6)))
        body = (f'<form class="card rate rate--new" method="post" action="{action}">{flash}'
                f'<fieldset class="stars"><legend class="sr">كم نجمة تعطي هذا الطلب؟</legend>{picks}</fieldset>'
                f'<p class="stars__say" aria-hidden="true">{says}</p>{_note_field()}'
                f'<button class="btn btn--primary btn--block" type="submit">{icon("send")}إرسال التقييم</button>'
                '<p class="rate__fine">التقييم نهائي بعد الإرسال، ويدخل في تقييم اللعبة اللي يشوفه الكل</p></form>')
    else:
        given = (f'<div class="rate__done"><span class="rate__given"><span class="sr">تقييمك {n} من 5</span>'
                 f'<span aria-hidden="true">{stars_given(n)}</span></span><b>{STAR_SAY[n]}</b></div>')
        if rate.get("can_note"):
            extra = (f'<form class="rate__more" method="post" action="{action}"><input type="hidden" name="do" value="note">'
                     f'{_note_field(True)}<button class="btn btn--block" type="submit">{icon("send")}إرسال الملاحظة</button></form>')
        elif rate.get("noted"):
            extra = f'<p class="rate__fine">{icon("check")}وصلتنا ملاحظتك، شكراً لك</p>'
        else:
            extra = '<p class="rate__fine">شكراً لك، تقييمك يساعد غيرك يختار</p>'
        body = f'<div class="card rate">{flash}{given}{extra}</div>'
    return f'<section class="sec" id="rate">{_head("تقييمك" if n else "قيّم طلبك")}{body}</section>'


def _receipt_item(o, money, params_of, flatten, art: dict | None, own: bool) -> str:
    """The order on its receipt: the product, where it went, and what came back (the code, or the delivery)."""
    art = art or {"key": o.product_name.encode().hex()[:6] or "0", "name": o.product_name, "image": ""}
    game = art.get("name") or ""
    rows = ""
    for i, (k, v) in enumerate(params_of(o)):
        if i == 0 and not own:
            rows += f'<div class="rcpt__row"><span>التسليم إلى</span><b dir="ltr">{esc(v)}</b></div>'
            if o.player_name:  # kept on the order when it was paid: never looked up again
                rows += f'<div class="rcpt__row"><span>اسم اللاعب</span><b dir="auto">{esc(o.player_name)}</b></div>'
        else:
            rows += f'<div class="rcpt__row"><span>{esc(k)}</span><b dir="auto">{esc(v)}</b></div>'
    if o.qty > 1:
        rows += f'<div class="rcpt__row"><span>الكمية</span><b class="num">{o.qty}</b></div>'
    got = ""
    if o.status == "accept" and o.replay:
        if own:  # the owner's codes or delivery text: the thing the customer bought
            got = "".join(_codebox(value) for value in (str(v) for v in o.replay if str(v).strip()))
        elif flatten(o.replay):
            got = _codebox(flatten(o.replay), "تفاصيل التسليم")
    return (f'<div class="rcpt__body"><div class="rcpt__item">{app_icon(art)}<div class="rcpt__what">'
            f'<b dir="auto">{esc(o.product_name)}</b>'
            f'{f"<small dir={chr(34)}auto{chr(34)}>{esc(game)}</small>" if game and game != o.product_name else ""}'
            f'</div></div>{f"<div class={chr(34)}rcpt__rows{chr(34)}>{rows}</div>" if rows else ""}{got}</div>')


def order_page(ctx: dict, o, name: str, money, params_of, flatten, art: dict | None, own: bool,
               method: str, rn: dict | None = None, rate: dict | None = None,
               again: str | None = None, help_links: list[tuple[str, str]] | None = None) -> str:
    """One order on its own, as one receipt (opened from «طلباتي»): its state on top, then the product,
    the payment and the receipt number; then the rating, ordering it again, and help with it."""
    store = ctx.get("store") or ""
    if o.status == "accept":
        mood, title, line, ic = "ok", "تم تنفيذ طلبك", f"شكراً لتسوّقك من {store} 🤍", "check"
    elif o.status == "reject":
        mood, title, line, ic = "bad", "ما تنفذ طلبك", "رجع المبلغ لمحفظتك، وتقدر تطلب مرة ثانية", "x"
    else:
        mood, title, line, ic = "wait", "طلبك قيد التنفيذ", "نتابعه الحين، والصفحة تتحدث لحالها", "hourglass"
    pay = (f'{icon("card")}مدى · Apple Pay · بطاقة' if method == "card" else f'{icon("wallet")}المحفظة')
    refresh = '<meta http-equiv="refresh" content="6">' if mood == "wait" else ""
    number = o.uuid.replace("-", "")[:8].upper()  # orders from before receipt numbers
    old = "" if rn else (f'<details class="ocard__more rcpt__old"><summary>رقم الطلب كامل</summary>'
                         f'<div class="ocard__id"><code dir="ltr">{esc(o.uuid)}</code>{_copy(o.uuid)}</div></details>')
    again_label = ("جرّب مرة ثانية" if mood == "bad"
                   else ("اطلب مرة ثانية" if own else "اشحن مرة ثانية"))
    if again and mood != "wait":
        actions = (f'<a class="btn btn--primary btn--block" href="{esc(again)}">{icon("repeat")}{again_label}</a>'
                   f'<a class="btn btn--block" href="/orders">{icon("box")}طلباتي</a>')
    else:
        actions = (f'<a class="btn btn--primary btn--block" href="/orders">{icon("box")}طلباتي</a>'
                   '<a class="btn btn--block" href="/games">متابعة التسوق</a>')
    body = f"""{refresh}
<div class="wrap page narrow rise">
  <section class="rcpt rcpt--order">
    <div class="rcpt__hero rcpt__hero--{mood}">
      <span class="rcpt__check">{icon(ic)}</span>
      <h1>{title}</h1>
      <p>{esc(line)}</p>
    </div>
    <div class="rcpt__meta">
      <span>{icon("user")}<bdi>{esc(name)}</bdi></span>
      {_meta_no(rn, number)}
      <span>{icon("clock")}<bdi>{nice_when(o.created_at)}</bdi></span>
    </div>
    {_receipt_item(o, money, params_of, flatten, art, own)}
    <div class="rcpt__sum">
      <div class="rcpt__row"><span>طريقة الدفع</span><b class="rcpt__method">{pay}</b></div>
      <div class="rcpt__row rcpt__total"><span>الإجمالي</span><b class="num">{esc(money(o.amount))}</b></div>
    </div>
    {_rn_box(rn)}{old}
  </section>
  {_rate_box(o, rate)}
  <div class="rcpt__actions">{actions}</div>
</div>"""
    if help_links:  # «مشكلة في هذا الطلب؟» in the foot: support with the order's number already written
        ctx = {**ctx, "help": {"title": "مشكلة في هذا الطلب؟", "sub": "كلمنا، ورقم طلبك مكتوب في الرسالة",
                               **{kind: href for href, kind in help_links}}}
    return shell(ctx, "تفاصيل الطلب", body, "orders")


def topup_receipt(ctx: dict, r: dict, name: str, money) -> str:
    """Back from paying a wallet top-up: thanks, who, when, how much, the balance now."""
    store, bot = ctx.get("store") or "", ctx.get("bot_username") or ""
    paid = r["state"] == "paid"
    mood = "ok" if paid else "wait"
    line = (f"انضاف {money(r['amount'])} لمحفظتك، وتقدر تشتري فيه من الموقع أو البوت"
            if paid else "نتأكد من الدفع، الصفحة تتحدث لحالها")
    back = (f'<a class="btn btn--block" href="https://t.me/{esc(bot)}">الرجوع للبوت</a>' if bot else "")
    refresh = "" if paid else '<meta http-equiv="refresh" content="4">'
    body = f"""{refresh}
<div class="wrap page narrow rise">
  <section class="rcpt">
    <div class="rcpt__hero rcpt__hero--{mood}">
      <span class="rcpt__check">{icon("check" if paid else "hourglass")}</span>
      <h1>{"تم شحن محفظتك 🤍" if paid else "جاري تأكيد الدفع"}</h1>
      <p>{esc(line)}</p>
    </div>
    <div class="rcpt__meta">
      <span>{icon("user")}<bdi>{esc(name)}</bdi></span>
      {_meta_no(r.get("rn"), r["number"])}
      <span>{icon("clock")}<bdi>{nice_when(r["at"])}</bdi></span>
    </div>
    {_rn_box(r.get("rn"))}
  </section>
  <section class="rcpt rcpt--sum">
    <div class="rcpt__row"><span>العملية</span><b>شحن المحفظة</b></div>
    <div class="rcpt__row"><span>طريقة الدفع</span><b class="rcpt__method">{icon("card")}مدى · Apple Pay · بطاقة</b></div>
    <div class="rcpt__row rcpt__total"><span>المبلغ</span><b class="num">{esc(money(r["amount"]))}</b></div>
    {f'<div class="rcpt__row"><span>رصيدك الحين</span><b class="num">{esc(money(r["balance"]))}</b></div>' if paid else ""}
  </section>
  <p class="muted" style="text-align:center;font-size:13px;margin:12px 0 0">شكراً لثقتك في {esc(store)}</p>
  <div class="rcpt__actions">
    <a class="btn btn--primary btn--block" href="/games">{icon("box")}تسوّق الحين</a>
    {back}
  </div>
</div>"""
    return shell(ctx, "شحن المحفظة", body, "account")


def receipt(ctx: dict, r: dict, name: str, money, params_of, flatten, arts: dict, own_ids: frozenset) -> str:
    """After paying (wallet or card): thanks, who, when, what, how it was paid."""
    store = ctx.get("store") or ""
    orders_ = [i["order"] for i in r["items"] if i["order"] is not None]
    if not r["paid"]:
        mood, line = "wait", "نتأكد من الدفع وننفذ طلبك، الصفحة تتحدث لحالها"
    elif any(o.status == "reject" for o in orders_) or len(orders_) < len(r["items"]):
        mood, line = "bad", "بعض المنتجات ما تنفذت، ومبلغها رجع لمحفظتك"
    elif all(o.status == "accept" for o in orders_):
        mood, line = "ok", "تم تنفيذ طلبك بنجاح، استمتع 🎮"
    else:
        mood, line = "wait", "طلبك وصلنا وجاري تنفيذه، ويوصلك إشعار في تيليجرام"
    cards = ""
    for item in r["items"]:
        o = item["order"]
        if o is not None:
            cards += order_card(o, money, params_of, flatten, arts.get(o.product_id), o.product_id in own_ids)
        else:
            cards += (f'<li class="ocard ocard--skip"><div class="ocard__head"><div class="ocard__title">'
                      f'<b dir="auto">{esc(item["name"])}</b><small>{"بانتظار الدفع" if not r["paid"] else "ما انطلب"}</small>'
                      f'</div><span class="num">{esc(money(item["total"]))}</span></div></li>')
    if r["method"] == "card":
        method = f'{icon("card")}مدى · Apple Pay · بطاقة'
        pay_rows = f'<div class="rcpt__row"><span>المدفوع بالبطاقة</span><b class="num">{esc(money(r["card"]))}</b></div>'
        if r["wallet"] > 0:
            pay_rows += f'<div class="rcpt__row"><span>من المحفظة</span><b class="num">{esc(money(r["wallet"]))}</b></div>'
    else:
        method = f'{icon("wallet")}المحفظة'
        pay_rows = ""
    refresh = '<meta http-equiv="refresh" content="4">' if mood == "wait" else ""
    body = f"""{refresh}
<div class="wrap page narrow rise">
  <section class="rcpt">
    <div class="rcpt__hero rcpt__hero--{mood}">
      <span class="rcpt__check">{icon("check" if mood == "ok" else ("hourglass" if mood == "wait" else "receipt"))}</span>
      <h1>شكراً لتسوّقك من {esc(store)} 🤍</h1>
      <p>{esc(line)}</p>
    </div>
    <div class="rcpt__meta">
      <span>{icon("user")}<bdi>{esc(name)}</bdi></span>
      {_meta_no(r.get("rn"), r["number"])}
      <span>{icon("clock")}<bdi>{nice_when(r["created_at"])}</bdi></span>
    </div>
    {_rn_box(r.get("rn"))}
  </section>
  <section class="sec">{_head(f"المنتجات ({len(r['items'])})")}<ul class="ocards" role="list">{cards}</ul></section>
  <section class="rcpt rcpt--sum">
    <div class="rcpt__row"><span>طريقة الدفع</span><b class="rcpt__method">{method}</b></div>
    <div class="rcpt__row"><span>المجموع الفرعي</span><b class="num">{esc(money(r["total"]))}</b></div>
    {pay_rows}
    <div class="rcpt__row rcpt__total"><span>الإجمالي</span><b class="num">{esc(money(r["total"]))}</b></div>
  </section>
  <div class="rcpt__actions">
    <a class="btn btn--primary btn--block" href="/orders">{icon("box")}طلباتي</a>
    <a class="btn btn--block" href="/games">متابعة التسوق</a>
  </div>
</div>"""
    return shell(ctx, "الإيصال", body, "orders")


PAY_STATES = {"waiting": ("بانتظار الدفع", "wait"), "failed": ("ما تم الدفع", "bad"),
              "gone": ("ما عاد موجود", "bad")}


def receipt_facts(d: dict, money, params_of) -> str:
    """A receipt as the check page (and the owner) sees it: when, how much, how it was
    paid, and each order with its state and everything typed for it."""
    method = ("بطاقة (مدى · Apple Pay)" if d["method"] == "card" else "المحفظة")
    what = "شحن المحفظة" if d["kind"] == "topup" else ""
    rows = (f'<div class="rcpt__row"><span>رقم الإيصال</span><b dir="ltr">{esc(d["text"])}</b></div>'
            f'<div class="rcpt__row"><span>الوقت</span><b><bdi>{nice_when(d["at"])}</bdi></b></div>'
            + (f'<div class="rcpt__row"><span>العملية</span><b>{what}</b></div>' if what else "")
            + f'<div class="rcpt__row"><span>طريقة الدفع</span><b>{method}</b></div>'
            f'<div class="rcpt__row rcpt__total"><span>المبلغ</span><b class="num">{esc(money(d["total"]))}</b></div>')
    if d["pay"] != "paid":
        label, tone = PAY_STATES[d["pay"]]
        rows += f'<div class="rcpt__row"><span>الدفع</span><span class="badge badge--{tone}">{label}</span></div>'
    elif d["kind"] == "topup":
        rows += '<div class="rcpt__row"><span>الدفع</span><span class="badge badge--ok">تم</span></div>'
    lines = ""
    for line in d["lines"]:
        o = line["order"]
        label, tone = STATUS.get(o.status, ("قيد التحقق", "wait")) if o is not None else ("ما انطلب", "bad")
        fields = "".join(f'<div class="ocard__row"><span>{esc(k)}</span><b dir="auto">{esc(v)}</b></div>'
                         for k, v in (params_of(o) if o is not None else []))
        if o is not None and o.player_name:  # kept on the order when it was paid
            fields += f'<div class="ocard__row"><span>اسم اللاعب</span><b dir="auto">{esc(o.player_name)}</b></div>'
        lines += (f'<li class="vline"><div class="vline__head"><b dir="auto">{esc(line["name"])}'
                  f'{" × " + str(line["qty"]) if line["qty"] > 1 else ""}</b>'
                  f'<span class="badge badge--{tone}">{label}</span></div>'
                  f'<div class="ocard__rows">{fields}<div class="ocard__row"><span>المبلغ</span>'
                  f'<b class="num">{esc(money(line["total"]))}</b></div></div></li>')
    return (f'<div class="vfacts">{rows}</div>'
            + (f'<ul class="vlines" role="list">{lines}</ul>' if lines else ""))


def verify_page(ctx: dict, number: str, who: tuple[str, int] | None, result: dict | None, money, params_of,
                hours: int) -> str:
    """/v: anyone checks a receipt number is ours. Checking needs signing in with Telegram,
    so the owner's log knows who checked (who: the visitor's name and ID, None if not signed in)."""
    store = ctx.get("store") or ""
    r = result or {}
    state = r.get("state", "")
    err_n = "رقم الإيصال 12 رقم، تلقاه تحت الشكر في الإيصال" if state == "bad_number" else ""
    out = ""
    if state == "ok":
        out = (f'<section class="vres vres--ok"><h2>{icon("shield")}إيصال حقيقي من {esc(store)}</h2>'
               + receipt_facts(r["details"], money, params_of)
               + f'<p class="vres__foot">التحقق منه متاح لين <bdi>{nice_when(r["until"])}</bdi></p></section>')
    elif state == "expired":
        out = (f'<section class="vres vres--wait"><h2>{icon("clock")}انتهت مدة التحقق</h2>'
               f'<p>الرقم لإيصال حقيقي، بس تفاصيله ما عادت تنعرض بعد {hours} ساعات من الدفع</p></section>')
    elif state == "missing":
        out = (f'<section class="vres vres--bad"><h2>{icon("alert")}ما فيه إيصال بهذا الرقم</h2>'
               "<p>الصورة ممكن تكون مزوّرة، أو الرقم انكتب غلط. تأكد من الأرقام الـ 12.</p></section>")
    elif state == "blocked":
        mins = max(1, -(-int(r.get("wait", 60)) // 60))
        out = (f'<section class="vres vres--bad"><h2>{icon("alert")}محاولات كثيرة</h2>'
               f"<p>جرّب بعد {mins} دقيقة</p></section>")
    elif state == "off":
        out = f'<section class="vres vres--wait"><h2>{icon("clock")}التحقق من الإيصالات موقوف حالياً</h2></section>'
    body = f"""
<div class="wrap page narrow rise">
  <h1 class="page__title">تحقق من إيصال</h1>
  <p class="lead">اكتب رقم الإيصال اللي في الصورة، ولو كان حقيقي نعرض لك الإيصال الأصلي من عندنا</p>
  <form class="card vform" method="post" action="/v" novalidate>
    <label class="field"><span>رقم الإيصال</span>
      <input name="n" value="{esc(number)}" inputmode="numeric" autocomplete="off" dir="ltr" maxlength="24"
             placeholder="4831 2207 9512" required{' aria-invalid="true"' if err_n else ""}>
      {f'<small class="field__err">{err_n}</small>' if err_n else ""}</label>
    {(f'<p class="vform__who">{icon("user")}<span>تتحقق بحسابك: <bdi>{esc(who[0])}</bdi> '
      f'<bdi dir="ltr">#{who[1]}</bdi>. نسجّل الحساب مع كل تحقق</span></p>') if who else
     f'<p class="vform__who">{icon("user")}<span>التحقق يحتاج تسجيل دخول بتيليجرام، عشان نعرف مين تحقق من الإيصال</span></p>'}
    <button class="btn btn--primary btn--block" type="submit">{icon("shield")}{"تحقق" if who else "سجّل دخول وتحقق"}</button>
  </form>
  {out}
</div>"""
    return shell(ctx, "تحقق من إيصال", body, "")


def _menu(groups) -> str:
    """Grouped links, each a row: an icon, what it is, a hint, and an arrow."""
    out = []
    for title, items in groups:
        rows = []
        for href, ic, name, hint in items:
            away = ' target="_blank" rel="noopener"' if href.startswith("https://") else ""
            rows.append(f'<li><a class="menu__item" href="{esc(href)}"{away}><span class="menu__ic">{icon(ic)}</span>'
                        f'<span class="menu__t"><b>{esc(name)}</b><small>{esc(hint)}</small></span>'
                        f'{icon("chevron", "flip menu__go")}</a></li>')
        out.append(f'<section class="menu"><h2 class="menu__h">{esc(title)}</h2>'
                   f'<ul class="menu__list" role="list">{"".join(rows)}</ul></section>')
    return "".join(out)


def account(ctx: dict, user, money, transfers_on: bool = False) -> str:
    """The wallet as a card (its balance counts up once, the customer's Telegram photo on it), two
    shortcuts under it, then the rest of the account as grouped links. Top-up and transfer are in
    the side menu."""
    quick = [("/statement", "receipt", "كشف الحساب", "كل حركات محفظتك"),  # top-up and transfer: the side menu
             ("/ids", "gamepad", "آيدياتي", "تختار منها وقت الشراء")]
    tiles = "".join(f'<a class="qa" href="{h}">{FX_SPOT}<span class="qa__ic">{icon(ic)}</span>'
                    f'<b>{t}</b><small>{hint}</small></a>' for h, ic, t, hint in quick)
    groups = [
        ("الشحن", [("/orders", "box", "طلباتي", "حالة طلباتك وأكوادك"),
                   ("/transfers", "swap", "التحويلات", "اللي أرسلتها واللي وصلتك")]),
        ("الحساب", [("/security", "shield", "الأمان", "الأجهزة الداخلة على حسابك وسجل النشاط"),
                    ("/support", "headset", "الدعم", "تواصل معنا، والأسئلة الشائعة")]),
    ]
    name = user.first_name or ""
    body = f"""
<div class="wrap page acct rise"><div class="acct__grid">
  <div class="acct__main">
    <h1 class="page__title">حسابي</h1>
    <div class="wallet-card">{FX_DOTS}{FX_BEAM}
      <span class="wallet-card__label">{icon("wallet")}رصيد المحفظة</span>
      <button class="wallet-card__eye" type="button" data-hide-bal aria-pressed="false" aria-label="إخفاء الرصيد">{icon("eye")}</button>
      <b class="bal" data-ticker>{esc(money(user.balance))}</b>
      <span class="wallet-card__me">{_face(name or str(user.telegram_id), str(user.telegram_id), (ctx.get("user") or {}).get("photo", ""))}
        <span><bdi>{esc(name)}</bdi> <bdi dir="ltr">#{user.telegram_id}</bdi></span></span>
    </div>
    <nav class="quick" aria-label="اختصارات المحفظة">{tiles}</nav>
  </div>
  <div class="acct__side">
    {_menu(groups)}
    <button class="btn btn--block btn--quiet acct-out" type="button" data-logout>{icon("logout")}تسجيل الخروج</button>
  </div>
</div></div>"""
    return shell(ctx, "حسابي", body, "account")


# -- «كشف الحساب» ------------------------------------------------------------------------
STATEMENT_CHIPS = (("", "الكل"), ("in", "شحن"), ("buy", "شراء"), ("back", "استرجاع"), ("xfer", "تحويل"))
STATEMENT_PERIODS = (("", "كل الوقت"), ("7", "آخر 7 أيام"), ("30", "آخر 30 يوم"), ("90", "آخر 90 يوم"))
MOVES = {  # type: (what it is, icon)
    "topup": ("شحن المحفظة", "card"), "card_pay": ("دفع بالبطاقة", "card"),
    "owner_credit": ("إضافة رصيد", "plus"), "owner_debit": ("خصم من الرصيد", "minus"),
    "code_redeem": ("شحن بكود", "ticket"), "order": ("شراء", "bag"), "refund": ("استرجاع", "undo"),
    "transfer_out": ("تحويل مرسل", "swap"), "transfer_in": ("تحويل وارد", "swap"),
    "transfer_refund": ("رجع لك تحويل", "undo"),
    "uc_fee": ("رسوم شحن كود UC", "ticket"), "uc_fee_back": ("رجعت رسوم كود UC", "undo"),
}


def _move(e) -> tuple[str, str, str]:
    """(title, the line under it, icon) of a wallet movement."""
    title, ic = MOVES.get(e.type, ("حركة", "wallet"))
    note = (e.note or "").strip()
    sub = {"topup": "بالبطاقة", "card_pay": "لطلب من الموقع", "transfer_out": f"إلى {note}",
           "transfer_in": f"من {note}", "transfer_refund": f"ما وصل {note}",
           "uc_fee": f"الكود {note}", "uc_fee_back": f"الكود {note} ما انشحن"}.get(e.type)
    if sub is None:
        sub = note or "من المتجر"
    return title, sub, ic


def _amt(sign: str, value, money) -> str:
    """A signed amount, the sign kept on the number's left like a bank statement (HTML)."""
    num, _, sym = money(value).partition(" ")
    return f'<bdi dir="ltr">{sign}{esc(num)}</bdi>' + (f" {esc(sym)}" if sym else "")


def _signed(e, money) -> str:
    return _amt("+" if e.amount > 0 else "−", abs(e.amount), money)


def _clock(dt) -> str:
    t = dt.astimezone(RIYADH)
    return f"{t.hour % 12 or 12}:{t.minute:02d} {'ص' if t.hour < 12 else 'م'}"


def _day(dt, today) -> str:
    d = dt.astimezone(RIYADH).date()
    gap = (d - today).days
    if gap in (0, -1):
        return ("أمس", "اليوم")[gap + 1]
    return f"{d.day} {_MONTHS[d.month - 1]}" + ("" if d.year == today.year else f" {d.year}")


def _stmt_url(kind: str = "", period: str = "", query: str = "", n: int = 0) -> str:
    params = [(k, v) for k, v in (("t", kind), ("p", period), ("q", query), ("n", str(n) if n else "")) if v]
    return "/statement" + ("?" + urlencode(params) if params else "")


def _back(href: str, label: str) -> str:
    return f'<a class="back" href="{esc(href)}" aria-label="{esc(label)}">{icon("chevron")}</a>'


def statement(ctx: dict, data: dict, money) -> str:
    kind, period, query = data["kind"], data["period"], data["query"]
    on = ' aria-current="true"'
    chips = "".join(f'<a class="chip" href="{esc(_stmt_url(k, period, query))}"{on if k == kind else ""}>{label}</a>'
                    for k, label in STATEMENT_CHIPS)
    periods = "".join(f'<a class="chip" href="{esc(_stmt_url(kind, p, query))}"{on if p == period else ""}>{label}</a>'
                      for p, label in STATEMENT_PERIODS)
    hidden = "".join(f'<input type="hidden" name="{n}" value="{esc(v)}">' for n, v in (("t", kind), ("p", period)) if v)
    today = datetime.now(timezone.utc).astimezone(RIYADH).date()
    days: list[tuple[str, list[str]]] = []
    for e in data["entries"]:
        title, sub, ic = _move(e)
        day = _day(e.created_at, today) if e.created_at else ""
        if not days or days[-1][0] != day:
            days.append((day, []))
        clock = f"، {_clock(e.created_at)}" if e.created_at else ""
        days[-1][1].append(
            f'<li><a class="mv{" mv--in" if e.amount > 0 else ""}" href="/statement/{esc(e.id)}">'
            f'<span class="mv__ic">{icon(ic)}</span>'
            f'<span class="mv__t"><b>{esc(title)}</b><small><bdi>{esc(sub)}</bdi>{clock}</small></span>'
            f'<span class="mv__n"><b class="num">{_signed(e, money)}</b>'
            f'<small>الرصيد {esc(money(e.balance_after))}</small></span></a></li>')
    if days:
        listing = "".join(f'<section class="stmt__day"><h2 class="stmt__date">{esc(d)}</h2>'
                          f'<ul class="mvs" role="list">{"".join(rows)}</ul></section>' for d, rows in days)
    elif kind or period or query:
        listing = (f'<div class="empty">{icon("search")}<p>ما لقينا حركات بهالبحث</p>'
                   f'<a class="btn btn--sm" href="/statement">عرض كل الحركات</a></div>')
    else:
        listing = (f'<div class="empty">{icon("receipt")}<p>ما فيه حركات على محفظتك للحين</p>'
                   f'<a class="btn btn--primary btn--sm" href="/wallet">{icon("plus")}شحن رصيد</a></div>')
    summary = (f'<div class="stmt__sum"><div class="sumbox sumbox--in"><span>{icon("down")}دخل محفظتك</span>'
               f'<b class="num" data-ticker>{_amt("+", data["total_in"], money)}</b></div>'
               f'<div class="sumbox"><span>{icon("up")}طلع منها</span>'
               f'<b class="num" data-ticker>{_amt("−", data["total_out"], money)}</b></div></div>') if days else ""
    more = (f'<a class="btn btn--block stmt__more" href="{esc(_stmt_url(kind, period, query, data["next"]))}">'
            f'تحميل المزيد</a>' if data["more"] else "")
    body = f"""
<div class="wrap page stmt rise">
  <div class="page__bar">{_back("/account", "رجوع لحسابي")}<h1 class="page__title">كشف الحساب</h1></div>
  <form class="stmt__find" action="/statement" method="get" role="search">
    <label class="search">{icon("search")}<span class="sr">ابحث في الحركات</span>
      <input type="search" name="q" value="{esc(query)}" maxlength="40" autocomplete="off" enterkeyhint="search"
             placeholder="رقم الإيصال أو الآيدي أو اسم المنتج"></label>{hidden}
  </form>
  <nav class="chips" aria-label="نوع الحركة">{chips}</nav>
  <nav class="chips chips--sm" aria-label="الفترة">{periods}</nav>
  {summary}
  {listing}
  {more}
</div>"""
    return shell(ctx, "كشف الحساب", body, "account")


def _face(name: str, key: str, src: str = "", cls: str = "who__av") -> str:
    """A person's Telegram photo, or their initials on a colour of their own."""
    if src:
        return f'<img class="{cls} face-img" src="{esc(src)}" alt="" loading="lazy" decoding="async">'
    return f'<span class="{cls}" style="--c:{color_of(key)}">{esc(person_initials(name))}</span>'


def _xfer_tabs(current: str) -> str:
    on = ' aria-current="page"'
    return (f'<nav class="seg" aria-label="التحويل"><a href="/transfer"{on if current == "send" else ""}>تحويل رصيد</a>'
            f'<a href="/transfers"{on if current == "list" else ""}>سجل التحويلات</a></nav>')


def transfer_page(ctx: dict, user, info: dict, money, error: str = "", to: str = "", amount: str = "") -> str:
    """Send part of the wallet to another customer: who (by Telegram ID) and how much."""
    if not info["on"]:
        form = (f'<div class="empty">{icon("swap")}<p>التحويل بين العملاء متوقف حالياً</p>'
                f'<a class="btn btn--sm" href="/transfers">سجل التحويلات</a></div>')
    else:
        recent = "".join(f'<a class="who" href="/transfer?to={tid}">{_face(name, str(tid), src)}<bdi>{esc(name)}</bdi></a>'
                         for tid, name, src in info["recent"])
        recent = (f'<div class="who-row"><span class="who-row__h">حوّلت لهم قبل</span>'
                  f'<div class="who-row__list">{recent}</div></div>') if recent else ""
        presets = [v for v in (5, 10, 20, 50, 100) if info["min"] <= v <= info["max"]]
        chips = "".join(f'<button class="chip" type="button" data-fill="amount" data-value="{v}">{v}</button>' for v in presets)
        err = f'<p class="form-error" role="alert">{icon("alert")}{esc(error)}</p>' if error else ""
        form = f"""
  <form class="xfer" action="/transfer/confirm" method="get" novalidate>
    <label class="field"><span>آيدي المستلم</span>
      <input name="to" value="{esc(to)}" inputmode="numeric" dir="ltr" maxlength="15" autocomplete="off" placeholder="مثال: 123456789"></label>
    <p class="hint">{icon("user")}<span>يلقاه صاحبك في «حسابي» تحت رصيده، أو في «حسابي» في البوت</span></p>
    {recent}
    <label class="field"><span>المبلغ</span>
      <input name="amount" value="{esc(amount)}" inputmode="decimal" dir="ltr" maxlength="10" autocomplete="off" placeholder="مثال: 20"></label>
    {f'<div class="chips chips--fill">{chips}</div>' if chips else ""}
    <p class="hint">{icon("alert")}<span>من <bdi>{esc(money(info["min"]))}</bdi> إلى <bdi>{esc(money(info["max"]))}</bdi> للتحويل الواحد، وباقي لك اليوم {info["left"]} من {info["per_day"]} تحويلات</span></p>
    {err}
    <button class="btn btn--primary btn--block" type="submit">متابعة</button>
    <p class="muted xfer__note">يوصل لصاحبك بعد موافقة المتجر، وإذا ما وافق يرجع المبلغ لمحفظتك</p>
  </form>"""
    body = f"""
<div class="wrap page narrow rise">
  <div class="page__bar">{_back("/account", "رجوع لحسابي")}<h1 class="page__title">تحويل رصيد</h1></div>
  {_xfer_tabs("send")}
  <div class="xfer-bal"><span>{icon("wallet")}رصيدك</span><b class="num bal">{esc(money(user.balance))}</b></div>
  {form}
</div>"""
    return shell(ctx, "تحويل رصيد", body, "account")


def transfer_confirm(ctx: dict, c: dict, money) -> str:
    """The last look before the money leaves: who, how much, the balance after."""
    back = f'/transfer?{urlencode({"to": c["to"], "amount": str(c["amount"])})}'
    body = f"""
<div class="wrap page narrow rise">
  <div class="page__bar">{_back(back, "رجوع للتعديل")}<h1 class="page__title">تأكيد التحويل</h1></div>
  <section class="rcpt">
    <div class="rcpt__hero">
      {_face(c["name"], str(c["to"]), c["avatar"], "rcpt__check rcpt__face") if c["avatar"] else f'<span class="rcpt__check">{icon("swap")}</span>'}
      <h2 class="mv__big num">{_amt("", c["amount"], money)}</h2>
      <p>إلى <bdi>{esc(c["name"])}</bdi></p>
    </div>
  </section>
  <section class="rcpt rcpt--sum">
    <div class="rcpt__row"><span>المستلم</span><b><bdi>{esc(c["name"])}</bdi> <bdi dir="ltr" class="num">#{c["to"]}</bdi></b></div>
    <div class="rcpt__row"><span>المبلغ</span><b class="num">{esc(money(c["amount"]))}</b></div>
    <div class="rcpt__row"><span>رصيدك بعد التحويل</span><b class="num">{esc(money(c["after"]))}</b></div>
  </section>
  <p class="hint xfer__warn">{icon("alert")}<span>تأكد من الآيدي. بعد التأكيد ما تقدر تلغي التحويل، ويوصل لصاحبك بعد موافقة المتجر</span></p>
  <p class="form-error" data-error role="alert"></p>
  <div class="rcpt__actions">
    <button class="btn btn--primary btn--block" type="button" data-transfer data-to="{c["to"]}" data-amount="{esc(c["amount"])}"
            data-tid="{esc(c["tid"])}">{icon("check")}تأكيد التحويل</button>
    <a class="btn btn--block" href="{esc(back)}">تعديل</a>
  </div>
</div>"""
    return shell(ctx, "تأكيد التحويل", body, "account", foot="")


TRANSFER_TABS = (("", "الكل"), ("out", "المرسلة"), ("in", "المستلمة"))


def transfers_page(ctx: dict, rows: list[dict], which: str, money) -> str:
    """«سجل التحويلات»: what the customer sent and received, with where each one stands."""
    on = ' aria-current="true"'
    tabs = "".join(f'<a class="chip" href="/transfers{"?f=" + k if k else ""}"{on if k == which else ""}>{label}</a>'
                   for k, label in TRANSFER_TABS)
    states = {"pending": ("بانتظار موافقة المتجر", "wait"), "approved": ("وصل", "ok"), "rejected": ("ما تم", "bad")}
    items = []
    for r in rows:
        t, sent = r["transfer"], r["way"] == "out"
        state, mood = states.get(t.status, (t.status, "wait"))
        sign = "−" if sent else "+"
        tag = "a" if r["link"] else "div"
        href = f' href="{esc(r["link"])}"' if r["link"] else ""
        items.append(
            f'<li><{tag} class="mv{"" if sent else " mv--in"}{" mv--off" if t.status == "rejected" else ""}"{href}>'
            f'<span class="mv__ic">{icon("swap")}</span>'
            f'<span class="mv__t"><b>{"إلى" if sent else "من"} <bdi>{esc(r["name"])}</bdi></b>'
            f'<small>{esc(nice_when(t.created_at))}</small></span>'
            f'<span class="mv__n"><b class="num">{_amt(sign, t.amount, money)}</b>'
            f'<small class="badge--{mood}">{esc(state)}</small></span></{tag}></li>')
    listing = (f'<ul class="mvs xfers" role="list">{"".join(items)}</ul>' if items else
               f'<div class="empty">{icon("swap")}<p>ما فيه تحويلات{" هنا" if which else " للحين"}</p></div>')
    body = f"""
<div class="wrap page narrow rise">
  <div class="page__bar">{_back("/account", "رجوع لحسابي")}<h1 class="page__title">التحويلات</h1></div>
  {_xfer_tabs("list")}
  <nav class="chips" aria-label="نوع التحويل">{tabs}</nav>
  {listing}
</div>"""
    return shell(ctx, "التحويلات", body, "account")


def ids_page(ctx: dict, data: dict) -> str:
    """«آيدياتي المحفوظة»: the customer's player IDs by game, with a form to add one."""
    games, items = data["games"], data["items"]
    groups: dict[str, list[dict]] = {}
    for i in items:
        groups.setdefault(i["g"], []).append(i)
    sections = []
    for key, rows in groups.items():
        lis = []
        for i in sorted(rows, key=lambda r: not r["d"]):
            star = '<span class="sid__def">الافتراضي</span>' if i["d"] else ""
            bad = '<span class="sid__bad">محظور</span>' if i.get("blocked") else ""
            name = f'<small>اسم اللاعب: <bdi>{esc(i["n"])}</bdi></small>' if i["n"] else ""
            topup = ("" if i.get("blocked") or key not in games else
                     f'<a class="btn btn--sm btn--primary" href="/c/{esc(key)}?id={esc(i["v"])}">{icon("bolt")}اشحن له</a>')
            lis.append(f"""<li class="sid" data-sid="{esc(i["k"])}">
  <div class="sid__row"><span class="who__av" style="--c:{color_of(i["v"])}">{esc(initials(i["l"] or i["v"]))}</span>
    <span class="sid__t"><b><bdi>{esc(i["l"] or "آيدي محفوظ")}</bdi>{star}{bad}</b>
      <small dir="ltr" class="num">{esc(i["v"])}</small>{name}</span>{topup}</div>
  <details class="sid__more"><summary>{icon("edit")}تعديل</summary>
    <div class="sid__edit"><label class="field"><span>الاسم</span>
      <input name="label" value="{esc(i["l"])}" maxlength="20" autocomplete="off" placeholder="مثال: أنا، أخوي"></label>
      <div class="sid__acts"><button class="btn btn--sm" type="button" data-sid-op="rename">حفظ الاسم</button>
        {"" if i["d"] else '<button class="btn btn--sm" type="button" data-sid-op="default">اجعله الافتراضي</button>'}
        <button class="btn btn--sm btn--quiet sid__del" type="button" data-sid-op="del">{icon("trash")}حذف</button></div>
      <p class="form-error" data-error role="alert"></p></div></details></li>""")
        sections.append(f'<section class="menu"><h2 class="menu__h"><bdi>{esc(games.get(key, "لعبة غير متوفرة حالياً"))}</bdi></h2>'
                        f'<ul class="sids-list" role="list">{"".join(lis)}</ul></section>')
    if not games:
        add = '<p class="muted">ما فيه ألعاب تنشحن بالآيدي في المتجر الحين</p>'
    elif len(items) >= data["max"]:
        add = f'<p class="hint">{icon("alert")}<span>وصلت الحد: {data["max"]} آيديات. احذف واحد عشان تضيف غيره</span></p>'
    else:
        if len(games) == 1:
            game = f'<input type="hidden" name="game" value="{esc(next(iter(games)))}">'
        else:
            opts = "".join(f'<option value="{esc(k)}">{esc(n)}</option>' for k, n in games.items())
            game = f'<label class="field"><span>اللعبة</span><select name="game">{opts}</select></label>'
        add = f"""<form class="sid-add" data-sid-add novalidate>
    <h2 class="menu__h">إضافة آيدي</h2>
    <div class="card sid-add__card">{game}
      <label class="field"><span>الاسم (اختياري)</span><input name="label" maxlength="20" autocomplete="off" placeholder="مثال: أنا، أخوي"></label>
      <label class="field"><span>آيدي اللاعب</span><input name="value" required autocomplete="off" maxlength="15" inputmode="numeric" pattern="[0-9]*" dir="ltr" data-id placeholder="مثال: 5123456789"></label>
      <p class="form-error" data-error role="alert"></p>
      <button class="btn btn--primary btn--block" type="submit">{icon("plus")}حفظ الآيدي</button></div>
  </form>"""
    empty = (f'<div class="empty">{icon("gamepad")}<p>ما عندك آيديات محفوظة للحين. احفظ آيدي اللعب حقك وحق صاحبك، '
             f'وتختاره بضغطة وقت الشراء</p></div>') if not items else ""
    body = f"""
<div class="wrap page narrow rise">
  <div class="page__bar">{_back("/account", "رجوع لحسابي")}<h1 class="page__title">آيدياتي المحفوظة</h1></div>
  <p class="muted sid-count">{len(items)} من {data["max"]} آيديات</p>
  {empty}{"".join(sections)}
  {add}
</div>"""
    return shell(ctx, "آيدياتي المحفوظة", body, "account")


ACTIVITY_TEXT = {  # kind: (what happened, icon)
    "login": ("تسجيل دخول بالكود", "user"), "login_tg": ("تسجيل دخول عبر تيليجرام", "send"),
    "logout_one": ("تسجيل خروج جهاز", "logout"), "logout_others": ("تسجيل خروج الأجهزة الثانية", "logout"),
    "logout_all": ("تسجيل خروج كل الأجهزة", "logout"), "transfer": ("تحويل رصيد", "swap"),
}


def security_page(ctx: dict, data: dict) -> str:
    """🛡️ Where the account is signed in (sign any of them out), hide the balance, recent activity."""
    sessions = data["sessions"]
    others = [s for s in sessions if not s["current"]]
    rows = []
    for s in sessions:
        act = ('<span class="sid__def">هذا الجهاز</span>' if s["current"] else
               f'<button class="btn btn--sm btn--quiet sid__del" type="button" data-signout="one" data-id="{esc(s["id"])}">'
               f'{icon("logout")}طلّعه</button>')
        rows.append(f'<li class="mv"><span class="mv__ic">{icon("lock")}</span>'
                    f'<span class="mv__t"><b><bdi>{esc(s["device"] or "جهاز غير معروف")}</bdi></b>'
                    f'<small>{"تستخدمه الحين" if s["current"] else "آخر استخدام " + esc(nice_when(s["seen"]))}'
                    f'</small></span>{act}</li>')
    devices = f'<ul class="mvs" role="list">{"".join(rows)}</ul>' if rows else '<p class="muted">ما فيه أجهزة داخلة</p>'
    last = (max(sessions, key=lambda s: s["at"].timestamp() if hasattr(s["at"], "timestamp") else 0)
            if sessions else None)  # the latest sign-in
    dev = last["device"] if last else ""
    head = (f'<p>آخر دخول <bdi>{esc(nice_when(last["at"]))}</bdi>{" من <bdi>" + esc(dev) + "</bdi>" if dev else ""}</p>'
            if last else "")
    acts = []
    for a in data["activity"]:
        text, ic = ACTIVITY_TEXT.get(a["kind"], (a["kind"], "clock"))
        detail = a["detail"]
        if a["kind"] in ("logout_others", "logout_all") and detail.isdigit():
            detail = f"{detail} جهاز"
        acts.append(f'<li class="mv"><span class="mv__ic">{icon(ic)}</span><span class="mv__t"><b>{esc(text)}</b>'
                    f'<small><bdi>{esc(detail)}</bdi>{"، " if detail and a["at"] else ""}{esc(nice_when(a["at"]))}</small></span></li>')
    activity = (f'<ul class="mvs" role="list">{"".join(acts)}</ul>' if acts else
                '<p class="muted">ما فيه نشاط مسجّل للحين</p>')
    body = f"""
<div class="wrap page narrow rise">
  <div class="page__bar">{_back("/account", "رجوع لحسابي")}<h1 class="page__title">الأمان</h1></div>
  <section class="rcpt"><div class="rcpt__hero">
    <span class="rcpt__check">{icon("shield")}</span>
    <h2 class="sec-h">{len(sessions)} {"جهاز داخل" if len(sessions) != 2 else "جهازين داخلين"} على حسابك</h2>
    {head}
  </div></section>
  <section class="menu"><h2 class="menu__h">الأجهزة</h2>{devices}
    <p class="form-error" data-error role="alert"></p>
    <div class="sec-acts">
      {f'<button class="btn btn--block" type="button" data-signout="others">{icon("logout")}تسجيل الخروج من الأجهزة الثانية</button>' if others else ""}
      <button class="btn btn--block btn--quiet sid__del" type="button" data-signout="all">{icon("logout")}تسجيل الخروج من كل الأجهزة</button>
    </div>
    <p class="hint">{icon("alert")}<span>لو شفت جهاز ما تعرفه، طلّعه وتواصل معنا. وكل دخول جديد يوصلك عنه تنبيه في البوت، فيه زر يطلّع كل الأجهزة</span></p>
  </section>
  <section class="menu"><h2 class="menu__h">الخصوصية</h2>
    <label class="switch-row"><span><b>إخفاء الرصيد</b><small>يتغطى رصيدك في الموقع على هذا الجهاز، وتضغط عليه عشان تشوفه</small></span>
      <input type="checkbox" role="switch" data-hide-bal-switch></label>
  </section>
  <section class="menu"><h2 class="menu__h">سجل النشاط</h2>{activity}</section>
</div>"""
    return shell(ctx, "الأمان", body, "account")


FAQ = (
    ("كم ياخذ الشحن؟", "أغلب المنتجات تنشحن فوراً، ومنتجات «بعد الطلب» تنفذ خلال المدة المكتوبة في تفاصيلها. "
                      "وتتابع طلبك من «طلباتي»"),
    ("كتبت الآيدي غلط، وش أسوي؟", "الشحن يروح للآيدي اللي تكتبه مباشرة، ولو كان غلط ما نقدر نرجعه ولا نحوّله. "
                                  "عشان كذا انسخ الآيدي من ملفك داخل اللعبة، واحفظه في «آيدياتي المحفوظة»"),
    ("وش طرق الدفع؟", "مدى وApple Pay وفيزا وماستركارد، أو من رصيد محفظتك"),
    ("أقدر أسترد رصيدي؟", "الرصيد اللي ما استخدمته من شحنة بالبطاقة تقدر تسترده لبطاقتك خلال 72 ساعة من الشحن، مرة واحدة، "
                         "إذا كان أكثر من 40 ر.س، وتنخصم منه رسوم بوابة الدفع. التفاصيل في «سياسة الاسترداد»"),
    ("طلبي ما تنفذ؟", "إذا ما تنفذ الطلب يرجع المبلغ لمحفظتك، وتشوفه في «كشف الحساب»"),
    ("كيف أتأكد إن الإيصال حقيقي؟", "من «تحقق من إيصال» تكتب رقم الإيصال ونقول لك إذا كان صادر منّا"),
    ("كيف أحوّل رصيد لصاحبي؟", "من «حسابي» ← «تحويل رصيد»، يوصل لصاحبك بعد موافقة المتجر"),
)


def support_page(ctx: dict) -> str:
    """«الدعم»: talk to the store, the store's own answers, and its policies."""
    link, wa = ctx.get("support") or "", ctx.get("whatsapp") or ""
    talk = "".join(
        f'<a class="btn {cls}" href="{esc(href)}" target="_blank" rel="noopener">{icon(ic)}{label}</a>'
        for href, cls, ic, label in ((link, "btn--tg", "send", "تيليجرام"), (wa, "btn--wa", "chat", "واتساب")) if href)
    where = " أو ".join(name for href, name in ((link, "تيليجرام"), (wa, "واتساب")) if href)
    tiles = (("/v", "receipt", "تحقق من إيصال"), ("/orders", "box", "طلباتي"),
             ("/terms", "shield", "الشروط والأحكام"), ("/refund", "undo", "سياسة الاسترداد"))
    grid = "".join(f'<a class="help-tile fx-card" href="{h}">{FX_SPOT}{icon(i)}<span>{t}</span></a>' for h, i, t in tiles)
    faq = "".join(f'<details class="faq"><summary>{esc(q)}{icon("chevron", "faq__go")}</summary><p>{esc(a)}</p></details>'
                  for q, a in FAQ)
    body = f"""
<div class="wrap page narrow rise">
  <div class="page__bar">{_back("/account", "رجوع لحسابي")}<h1 class="page__title">الدعم</h1></div>
  <section class="rcpt"><div class="rcpt__hero">
    <span class="rcpt__check">{icon("headset")}</span>
    <h2 class="sec-h">كيف نقدر نساعدك؟</h2>
    <p>{f"كلمنا في {where}، ونرد عليك بأسرع وقت" if where else "نرد عليك بأسرع وقت"}</p>
  </div><div class="help-talk{" help-talk--two" if link and wa else ""}">{talk}</div></section>
  <div class="help-grid">{grid}</div>
  <section class="menu"><h2 class="menu__h">الأسئلة الشائعة</h2><div class="faqs">{faq}</div></section>
</div>"""
    return shell(ctx, "الدعم", body, "account")


POLICY_TABS = (("terms", "الشروط", "doc"), ("refund", "الاسترداد", "undo"), ("privacy", "الخصوصية", "lock"))


def policy(ctx: dict, kind: str, facts) -> str:
    """/terms, /refund, /privacy: the short version first, then every section, each one linkable."""
    from .policies import UPDATED, UPDATED_ISO, build

    title, summary, sections = build(kind, facts)
    here = ' aria-current="page"'
    tabs = "".join(f'<a href="/{k}"{here if k == kind else ""}>{icon(ic)}<span>{label}</span></a>'
                   for k, label, ic in POLICY_TABS)
    short = "".join(f"<li>{icon('check')}<span>{esc(line)}</span></li>" for line in summary)
    toc = "".join(f'<li><a href="#{sid}">{esc(head)}</a></li>' for sid, head, _ in sections)
    parts = "".join(f'<section class="pol-sec" id="{sid}" aria-labelledby="{sid}-h">'
                    f'<h2 id="{sid}-h"><span class="pol-sec__n num">{n}</span><span>{esc(head)}</span></h2>'
                    f'<div class="rt">{html}</div></section>'
                    for n, (sid, head, html) in enumerate(sections, 1))
    body = f"""
<div class="wrap page rise pol"><div class="pol__layout"><div class="pol__main">
  <div class="page__bar">{_back("/support", "رجوع للدعم")}<h1 class="page__title">{esc(title)}</h1></div>
  <nav class="seg seg--3 pol__tabs" aria-label="السياسات">{tabs}</nav>
  <p class="pol__date">{icon("clock")}<span>آخر تحديث <time datetime="{UPDATED_ISO}">{UPDATED}</time></span></p>
  <section class="pol-sum" aria-labelledby="pol-sum-h"><h2 id="pol-sum-h">باختصار</h2><ul>{short}</ul></section>
  <details class="faq pol-toc"><summary>المحتويات{icon("chevron", "faq__go")}</summary><ol>{toc}</ol></details>
  {parts}
  <aside class="pol-ask"><span class="pol-ask__ic">{icon("headset")}</span>
    <div><b>عندك سؤال عن هذي الصفحة؟</b><p>كلمنا، ونوضح لك أي نقطة</p></div>
    <a class="btn btn--primary" href="/support">الدعم</a></aside>
</div><nav class="pol__side" aria-label="المحتويات"><b>المحتويات</b><ol>{toc}</ol></nav></div></div>"""
    return shell(ctx, title, body, "account", desc=f"{title} في {ctx['store']}")


def battle(ctx: dict, mode, my: int | None, opp: int | None) -> str:
    """/battle: حاسبة معركة الشعبية. Two sides face each other across a VS; the result shows on each
    side as you type (app.js), the winner's side with the Border Beam round it. Opened with the
    numbers in its link (/battle?m=i&a=300000&b=100000), the result is in the page already."""
    from . import battle as B

    res = B.fight(my, opp, mode) if my is not None and opp is not None else None
    modes = "".join(
        f'<label><input class="sr" type="radio" name="m" value="{m.key}"{" checked" if m.key == mode.key else ""}>'
        f'<span>{icon(m.icon)}{m.tab}</span></label>' for m in B.MODES.values())
    labels = {m.key: {"title": m.title, "me": m.me, "opp": m.opp, "meSide": m.me_side, "oppSide": m.opp_side,
                      "res": m.result, "win": m.win_note, "lose": m.lose_note} for m in B.MODES.values()}
    import json
    data = json.dumps(labels, ensure_ascii=False, separators=(",", ":"))

    def side(key: str, who: str, ask: str, value: int | None, pts: str, out: str, state: str) -> str:
        letter = "a" if key == "me" else "b"
        return f"""<section class="vs-side vs-side--{key}{state}" aria-label="{who}">{FX_BEAM}
        <span class="vs-side__who" data-vs-{key}-side>{who}</span>
        <label class="vs-in"><span data-vs-{key}-ask>{ask}</span>
          <input name="{letter}" type="text" inputmode="numeric" autocomplete="off" maxlength="16" dir="ltr" placeholder="0"
            value="{B.group(value) if value is not None else ""}" data-vs-{letter}></label>
        <div class="vs-out"><span class="vs-pts"><b class="num" data-vs-{key}-pts>{pts}</b> نقطة</span>
          <span class="vs-res"><small data-vs-res-label>{mode.result}</small><b class="num" data-vs-{key}-res>{out}</b></span></div>
      </section>"""
    if res:
        me_state, opp_state = (" is-win", " is-lose") if res.win else (" is-lose", " is-win")
        me = side("me", mode.me_side, mode.me, my, str(res.my_points), B.show(res.my_result), me_state)
        op = side("opp", mode.opp_side, mode.opp, opp, str(res.opp_points), B.show(res.opp_result), opp_state)
        word, note = ("فوز", mode.win_note) if res.win else ("خسارة", mode.lose_note)
        verdict = (f'<div class="vs-verdict {"is-win" if res.win else "is-lose"}" data-vs-verdict aria-live="polite">'
                   f'<span class="vs-verdict__ic">{icon("check" if res.win else "x")}</span>'
                   f'<p><b data-vs-word>{word}</b><span data-vs-note>{note}</span></p></div>')
    else:
        me = side("me", mode.me_side, mode.me, my, "—", "—", "")
        op = side("opp", mode.opp_side, mode.opp, opp, "—", "—", "")
        verdict = (f'<div class="vs-verdict" data-vs-verdict aria-live="polite" hidden>'
                   f'<span class="vs-verdict__ic">{icon("check")}</span><p><b data-vs-word></b><span data-vs-note></span></p></div>')

    def table(key: str, title: str, tiers: tuple, word: str) -> str:
        rows = "".join(f'<tr><td class="num">{B.group(lo)} – {B.group(hi) if hi != B.INF else "وفوق"}</td>'
                       f'<td class="num">{p}</td></tr>' for lo, hi, p in tiers)
        on = "" if (key == "t") == (mode.key == "t") else " hidden"
        return (f'<table class="vs-table" data-vs-table="{key}"{on}><caption class="sr">{title}</caption>'
                f'<thead><tr><th>{word}</th><th>النقاط</th></tr></thead><tbody>{rows}</tbody></table>')
    link = f"/battle?m={mode.key}&a={my}&b={opp}" if res else "/battle"
    body = f"""
<div class="wrap page vs-page rise" data-battle data-tiers='{B.tiers_json()}' data-modes='{esc(data)}'>
  <header class="vs-head">{FX_DOTS}<span class="vs-head__ic">{icon("swords")}</span>
    <div><h1 class="page__title">حاسبة معركة الشعبية</h1><p>اكتب الشعبية، والنتيجة تطلع على طول</p></div></header>
  <form class="vs" method="get" action="/battle" data-vs>
    <fieldset class="seg seg--3 vs-modes"><legend class="sr">نوع المعركة</legend>{modes}</fieldset>
    <div class="vs-arena">{me}<span class="vs-badge" aria-hidden="true">VS</span>{op}</div>
    {verdict}
    <button class="btn btn--primary btn--block vs-go" type="submit">{icon("swords")}احسب</button>
    <button class="btn btn--ghost btn--block vs-share" type="button" data-copy="{esc(link)}" data-vs-share{"" if res else " hidden"}>{icon("copy")}انسخ رابط النتيجة</button>
  </form>
  <details class="faq vs-tiers"><summary>جدول النقاط{icon("chevron", "faq__go")}</summary>
    <div class="vs-tiers__in">{table("i", "جدول الفردية والمنزل", B.SOLO, "الشعبية")}{table("t", "جدول الفريق", B.TEAM, "مجموع الدعم")}
      <p class="vs-rule">التعادل يُحسب خسارة. والمنزل يُحسب مثل الفردية.</p></div></details>
</div>"""
    return shell(ctx, "حاسبة معركة الشعبية", body, "battle",
                 desc="احسب نتيجة معركة الشعبية: الفردية والفريق والمنزل")


TRANSFER_STATES = {"pending": ("بانتظار موافقة المتجر", "wait"), "approved": ("وصل", "ok"),
                   "rejected": ("ما تم، ورجع المبلغ لمحفظتك", "bad")}


def movement(ctx: dict, m: dict, money) -> str:
    """One wallet movement: what it was, when, how much, and what it was for."""
    e, order, t, other = m["entry"], m["order"], m["transfer"], m.get("other")
    title, sub, ic = _move(e)
    if other is not None:
        name = other["name"] or e.note or ""
        sub = {"transfer_out": f"تحويل إلى {name}", "transfer_in": f"تحويل من {name}",
               "transfer_refund": f"رجع لك تحويل كان إلى {name}"}.get(e.type, sub)
    def plain(text: str) -> str:
        return f"<b><bdi>{esc(text)}</bdi></b>"

    rows = [("نوع العملية", plain(title))]
    if e.created_at:
        rows.append(("التاريخ والوقت", plain(nice_when(e.created_at))))
    if order is not None:
        rows.append(("المنتج", plain(order.product_name)))
    elif e.type in ("transfer_out", "transfer_refund", "transfer_in"):
        rows.append(("من" if e.type == "transfer_in" else "إلى", plain((other or {}).get("name") or e.note)))
        if other is not None:
            rows.append(("آيدي الحساب", f'<b class="mv-no"><bdi dir="ltr" class="num">{other["id"]}</bdi>'
                                       f'{_copy(str(other["id"]))}</b>'))
    elif e.note and e.type in ("owner_credit", "owner_debit", "code_redeem"):
        rows.append(("ملاحظة", plain(e.note)))
    elif e.note and e.type in ("uc_fee", "uc_fee_back"):
        rows.append(("الكود", f'<b><code dir="ltr">{esc(e.note)}</code></b>'))
    if t is not None and e.type == "transfer_out":
        state, mood = TRANSFER_STATES.get(t.status, (t.status, "wait"))
        rows.append(("الحالة", f'<b class="badge--{mood}">{esc(state)}</b>'))
    if m["number"]:
        n = m["number"]
        shown = " ".join(n[i:i + 4] for i in range(0, len(n), 4))
        rows.append(("رقم الإيصال", f'<b class="mv-no"><bdi dir="ltr" class="num">{esc(shown)}</bdi>{_copy(n)}</b>'))
    if m["method"]:
        how = (icon("card") + "بطاقة") if m["method"] == "card" else (icon("wallet") + "المحفظة")
        rows.append(("طريقة الدفع", f'<b class="rcpt__method">{how}</b>'))
    rows.append(("الرصيد بعد العملية", f'<b class="num">{esc(money(e.balance_after))}</b>'))
    table = "".join(f'<div class="rcpt__row"><span>{k}</span>{v}</div>' for k, v in rows)
    acts = []
    if order is not None:
        acts.append(f'<a class="btn btn--primary btn--block" href="/order/{esc(order.uuid)}">{icon("box")}عرض الطلب</a>')
    elif e.type == "topup" and re.fullmatch(r"[0-9a-f]{32}", e.ref or ""):
        acts.append(f'<a class="btn btn--primary btn--block" href="/topup/{esc(e.ref)}">{icon("receipt")}عرض الإيصال</a>')
    acts.append('<a class="btn btn--block" href="/statement">كشف الحساب</a>')
    body = f"""
<div class="wrap page narrow rise">
  <div class="page__bar">{_back("/statement", "رجوع لكشف الحساب")}<h1 class="page__title">تفاصيل الحركة</h1></div>
  <section class="rcpt">
    <div class="rcpt__hero{" rcpt__hero--ok" if e.amount > 0 else ""}">
      {_face(other["name"], str(other["id"]), other["avatar"], "rcpt__check rcpt__face") if other else f'<span class="rcpt__check">{icon(ic)}</span>'}
      <h2 class="mv__big num">{_signed(e, money)}</h2>
      <p><bdi>{esc(sub)}</bdi></p>
    </div>
  </section>
  <section class="rcpt rcpt--sum">{table}</section>
  <div class="rcpt__actions">{"".join(acts)}</div>
</div>"""
    return shell(ctx, "تفاصيل الحركة", body, "account")


WAY_ICONS = {"barq": "bolt", "stc": "wallet"}


def _way(value: str, ic: str, name: str, on: bool, note: str = "", off: bool = False) -> str:
    """A way to top up, as a tile; the card's is as wide as the two above it."""
    wide = value == "card"
    label = f'<span class="opt__t"><b>{esc(name)}</b><small>{esc(note)}</small></span>' if wide else f"<b>{esc(name)}</b>"
    end = '<span class="way__off">متوقف مؤقتاً</span>' if off else f'<span class="way__ok" aria-hidden="true">{icon("check")}</span>'
    return (f'<label class="opt way{" way--wide" if wide else ""}">{FX_BEAM}<input type="radio" name="way" value="{value}"'
            f'{" checked" if on else ""}{" disabled" if off else ""}><span class="opt__ic">{icon(ic)}</span>{label}{end}</label>')


def wallet(ctx: dict, user, money, low, high, enabled: bool, ways: list = (), waiting: list = (),
           failed: dict | None = None) -> str:
    """Top up the wallet (the bot sends customers here): by a transfer to the owner (ways: manualpay.Way),
    or with a card, whose amount is written here. waiting: this customer's transfers still to be checked."""
    if not enabled and not ways:
        form = ('<p class="muted">شحن الرصيد من الموقع متوقف حالياً. تقدر تشحن بطرق الدفع الأخرى '
                'من «➕ شحن الرصيد» في البوت</p>')
    else:
        card = enabled and (not ways or failed is not None)  # what is picked first
        tiles = "".join(_way(w.key, WAY_ICONS.get(w.key, "wallet"), w.title, not card and i == 0) for i, w in enumerate(ways))
        tiles += _way("card", "card", "بطاقة", card, "مدى، Apple Pay، فيزا، ماستركارد", off=not enabled)
        form = f"""
  <form class="sec" data-topup novalidate>
    {_head("طريقة الشحن")}
    <div class="ways{" ways--one" if len(ways) == 1 else ""}" role="radiogroup" aria-label="طريقة الشحن">{tiles}</div>
    <label class="field way__amt" data-amt{"" if card else " hidden"}><span>اكتب المبلغ</span>
      <span class="amt"><input name="amount" inputmode="decimal" autocomplete="off" placeholder="مثال: 75" dir="ltr"><i>ر.س</i></span>
      <small>من <bdi dir="rtl">{esc(money(low))}</bdi> إلى <bdi dir="rtl">{esc(money(high))}</bdi></small></label>
    <p class="form-error" data-error role="alert"></p>
    <button class="btn btn--primary btn--block btn--shimmer" type="submit">{SHIMMER}<span data-go>{"متابعة للدفع" if card else "متابعة"}</span></button>
  </form>"""
    checking = "".join(
        f'<a class="mwait" href="/wallet/transfer/{esc(r.id)}"><span class="opt__ic">{icon("hourglass")}</span>'
        f'<span class="opt__t"><b>نراجع تحويلك</b><small><bdi dir="rtl">{esc(money(r.amount))}</bdi> عن طريق {esc(r.title)}</small></span>'
        f'{icon("chevron", "flip")}</a>' for r in waiting)
    body = f"""
<div class="wrap page narrow rise">
  <h1 class="page__title">شحن الرصيد</h1>
  {_failed_box(failed, money, "تقدر تحاول مرة ثانية أو تختار طريقة ثانية")}
  <div class="wallet-card">{FX_DOTS}
    <span class="wallet-card__label">{icon("wallet")}رصيدك الحالي</span>
    <b class="bal">{esc(money(user.balance))}</b>
    <span class="wallet-card__who">تشحن حساب: <b dir="auto">{esc(user.first_name or user.telegram_id)}</b> · <bdi dir="ltr">{esc(user.telegram_id)}</bdi></span>
    <small>ينضاف لنفس محفظتك في البوت، وتشتري فيه من البوت أو الموقع</small>
  </div>
  {checking}{form}
</div>"""
    return shell(ctx, "شحن الرصيد", body, "account", foot="")


def manual_page(ctx: dict, way, request_id: str) -> str:
    """Where to transfer, then what the customer sends back: the amount, a picture and the sender's name."""
    kind = "رقم الآيبان" if way.iban else f"رقم الجوال في {way.title}"
    body = f"""
<div class="wrap page narrow rise">
  <div class="page__bar">{_back("/wallet", "رجوع لشحن الرصيد")}<h1 class="page__title">حوّل عن طريق <span class="nw">{esc(way.title)}</span></h1></div>
  <div class="mpay">
    <div class="mpay__top"><span>{esc(kind)}</span>
      <div class="mpay__num{" is-long" if way.iban else ""}"><b><bdi dir="ltr">{esc(way.shown)}</bdi></b>{_copy(way.number)}</div></div>
    <div class="mpay__row"><small>اسم صاحب الحساب</small><b dir="auto">{esc(way.holder)}</b></div>
  </div>
  <form class="sec" data-manual data-way="{esc(way.key)}" data-rid="{esc(request_id)}" novalidate>
    {_head("بعد ما تحوّل")}
    <label class="field"><span>المبلغ اللي حوّلته</span>
      <span class="amt"><input name="amount" inputmode="decimal" autocomplete="off" placeholder="مثال: 50" dir="ltr"><i>ر.س</i></span></label>
    <label class="up"><input class="sr" type="file" name="proof" accept="image/png,image/jpeg,image/webp">
      <span class="up__pic" data-up-pic>{icon("receipt")}</span>
      <span class="opt__t"><b>صورة التحويل</b><small data-up-text>اضغط واختر الصورة من جوالك</small></span><i data-up-go>اختيار</i></label>
    <label class="field"><span>الاسم اللي حوّلت منه</span>
      <input name="sender" maxlength="60" autocomplete="name" placeholder="مثل ما هو مكتوب في {esc(way.title)}"></label>
    <p class="form-error" data-error role="alert"></p>
    <button class="btn btn--primary btn--block btn--shimmer" type="submit">{SHIMMER}{icon("send")}<span data-go>أرسلت التحويل</span></button>
    <p class="mpay__tip">{icon("clock")}<span>نراجع التحويل ونضيف الرصيد، ويوصلك إشعار في تيليجرام</span></p>
  </form>
</div>"""
    return shell(ctx, f"التحويل عن طريق {way.title}", body, "account", foot="")


def manual_status(ctx: dict, request, money) -> str:
    """A transfer the customer sent: received, being checked, then added (or not)."""
    done, no = request.status == "approved", request.status == "rejected"
    ic, title, text = (
        ("check", "انضاف رصيدك", "تقدر تشتري فيه الحين من الموقع أو البوت") if done else
        ("x", "ما قدرنا نأكد تحويلك", "ما انضاف رصيد. لو حوّلت فعلاً، تواصل مع الدعم وأرسل لهم إثبات التحويل") if no else
        ("hourglass", "نراجع تحويلك", "تقدر تسكّر الصفحة. أول ما ينضاف الرصيد يوصلك إشعار في تيليجرام"))

    def step(state: str, mark: str, label: str, at=None) -> str:
        clock = f"<small>{_clock(at)}</small>" if at else ""
        return f'<li class="{state}"><i>{icon(mark) if mark else ""}</i><b>{label}</b>{clock}</li>'

    steps = step("is-ok", "check", "وصلنا طلبك", request.created_at)
    if done:
        steps += step("is-ok", "check", "تأكدنا من وصول المبلغ") + step("is-ok", "check", "انضاف الرصيد لمحفظتك", request.decided_at)
    elif no:
        steps += step("is-no", "x", "ما وصلنا المبلغ", request.decided_at)
    else:
        steps += step("is-now", "clock", "نتأكد من وصول المبلغ") + step("", "", "ينضاف الرصيد لمحفظتك")
    support = ctx.get("whatsapp") or ctx.get("support") or "/support"
    body = f"""
<div class="wrap page narrow rise">
  <div class="mstate{" is-no" if no else ""}"><span class="mstate__ic">{icon(ic)}</span><h1>{title}</h1><p>{text}</p></div>
  <ol class="msteps" role="list">{steps}</ol>
  <div class="mpay mpay--two"><div><small>المبلغ</small><b dir="rtl">{esc(money(request.amount))}</b></div>
    <div><small>الطريقة</small><b>{esc(request.title)}</b></div></div>
  <a class="btn btn--primary btn--block" href="/games">{icon("apps")}تصفّح الألعاب</a>
  <a class="btn btn--block" href="{esc(support)}" rel="noopener">{icon("headset")}تواصل مع الدعم</a>
</div>"""
    return shell(ctx, title, body, "account", foot="")


def waiting(ctx: dict, topup_id: str) -> str:
    body = f"""
<div class="wrap page narrow">
  <div class="auth" data-wait="{esc(topup_id)}">
    <span class="auth__ic">{icon("bolt")}</span>
    <div><h1 data-wait-title>جاري تنفيذ طلبك</h1>
    <p class="muted" data-wait-text>نتأكد من الدفع وننفذ طلبك. لحظات، ويوصلك إشعار في تيليجرام</p></div>
    <div class="skeleton" style="height:8px"></div>
    <a class="btn btn--block" href="/orders">طلباتي</a>
  </div>
</div>"""
    return shell(ctx, "جاري التنفيذ", body, "orders", foot="")


def message(ctx: dict, title: str, text: str, ic: str = "box", link: tuple[str, str] | None = None) -> str:
    action = f'<a class="btn btn--primary btn--block" href="{esc(link[0])}">{esc(link[1])}</a>' if link else ""
    body = (f'<div class="wrap page narrow"><div class="auth"><span class="auth__ic">{icon(ic)}</span>'
            f'<div><h1>{esc(title)}</h1><p class="muted">{esc(text)}</p></div>{action}</div></div>')
    return shell(ctx, title, body)
