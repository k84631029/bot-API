"""Battle-royale look for PUBG categories: a drop-zone hero (cargo plane, supply
crate on a parachute, map grid with a shrinking safe zone, an original soldier,
floating coins) and packages shown as 3D supply crates by rarity tier.

All artwork here is original and drawn in SVG/CSS. No game logos, characters or
screenshots are used; owner-supplied category images still take priority."""
from __future__ import annotations

import re

from .shop_pages import esc, icon, shell

_BR_WORDS = ("pubg", "ببجي", " uc ", " uc", "uc ")
TIERS = [("common", "عادي"), ("rare", "نادر"), ("epic", "ملحمي"), ("legendary", "أسطوري")]

PLANE = """<svg class="br-plane" viewBox="0 0 220 70" aria-hidden="true" focusable="false">
<path d="M8 38c0-6 8-10 22-10h132c18 0 34 4 46 10-12 6-28 10-46 10H30C16 48 8 44 8 38z" fill="#2a3a33"/>
<path d="M92 30l26-26h14l-12 26zM92 46l26 22h14l-12-22z" fill="#22302a"/>
<path d="M14 34l-8-18h10l14 14z" fill="#22302a"/>
<path d="M176 32h20c4 2 8 4 10 6h-30z" fill="#9fd3e6" opacity=".8"/>
<circle cx="118" cy="24" r="3" fill="#f2a900"/><circle cx="118" cy="52" r="3" fill="#f2a900"/>
</svg>"""

CHUTE = """<svg class="br-chute" viewBox="0 0 120 90" aria-hidden="true" focusable="false">
<path d="M6 40C10 16 34 4 60 4s50 12 54 36c-8-6-18-6-27 0-8-6-19-6-27 0-8-6-19-6-27 0-9-6-19-6-27 0z" fill="#e4572e"/>
<path d="M33 40C36 20 46 6 60 4c14 2 24 16 27 36-8-6-19-6-27 0-8-6-19-6-27 0z" fill="#f4f1e8"/>
<path d="M8 40l46 48M33 40l23 48M60 40v48M87 40l-23 48M112 40L66 88" stroke="#f4f1e8" stroke-width="1.2" opacity=".75"/>
</svg>"""

CRATE = """<svg class="{cls}" viewBox="0 0 120 100" aria-hidden="true" focusable="false">
<path d="M10 30l50-22 50 22-50 22z" fill="#f6b11b"/>
<path d="M10 30v46l50 22V52z" fill="#c9800a"/>
<path d="M110 30v46L60 98V52z" fill="#a86400"/>
<path d="M10 52l50 22 50-22M60 52v46" stroke="#5b3a06" stroke-width="2.5" fill="none" opacity=".55"/>
<path d="M22 38l18-8M80 30l18 8" stroke="#fff6d6" stroke-width="3" stroke-linecap="round" opacity=".7"/>
<rect x="28" y="62" width="14" height="10" rx="2" transform="skewY(24)" fill="#5b3a06" opacity=".5"/>
</svg>"""

SOLDIER = """<svg class="br-soldier" viewBox="0 0 200 260" aria-hidden="true" focusable="false">
<path d="M30 260c4-58 28-92 70-96 42 4 66 38 70 96z" fill="#3d4b3a"/>
<path d="M58 260l8-70 34 18 34-18 8 70z" fill="#556b4e"/>
<path d="M74 196l26 14 26-14" stroke="#2a3428" stroke-width="6" fill="none"/>
<rect x="62" y="214" width="22" height="26" rx="4" fill="#2f3a2c"/><rect x="116" y="214" width="22" height="26" rx="4" fill="#2f3a2c"/>
<path d="M66 124c0-30 15-48 34-48s34 18 34 48v18c0 16-15 30-34 30s-34-14-34-30z" fill="#c69472"/>
<path d="M68 136h64v14c0 14-14 24-32 24s-32-10-32-24z" fill="#262b24"/>
<path d="M56 118c0-34 20-58 44-58s44 24 44 58c-14-6-29-9-44-9s-30 3-44 9z" fill="#4a5a44"/>
<path d="M54 118c14-8 30-11 46-11s32 3 46 11v8c-14-6-30-9-46-9s-32 3-46 9z" fill="#3a4736"/>
<rect x="70" y="112" width="60" height="16" rx="8" fill="#1d2420"/>
<rect x="74" y="115" width="24" height="10" rx="5" fill="#f2a900" opacity=".85"/><rect x="102" y="115" width="24" height="10" rx="5" fill="#f2a900" opacity=".85"/>
<path d="M78 117h10" stroke="#fff" stroke-width="2" stroke-linecap="round" opacity=".7"/>
</svg>"""


def is_br(cat: dict) -> bool:
    name = f" {cat['name'].lower()} "
    return any(word in name for word in _BR_WORDS)


def amount_of(name: str) -> str:
    """The biggest number in a package name ("UC 660" -> "660"), or ""."""
    numbers = [n.replace(",", "") for n in re.findall(r"\d[\d,]*", name.translate(
        str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))]
    numbers = [n for n in numbers if n.isdigit()]
    return max(numbers, key=int) if numbers else ""


def coin(cls: str, label: str = "UC") -> str:
    return (f'<span class="br-coin {cls}" aria-hidden="true"><span class="br-coin__in">'
            f'<span class="br-coin__face">{esc(label)}</span>'
            f'<span class="br-coin__face br-coin__face--back">{esc(label)}</span></span></span>')


def _tier(index: int, count: int) -> tuple[str, str]:
    return TIERS[min(len(TIERS) - 1, index * len(TIERS) // max(count, 1))]


def category(ctx: dict, cat: dict, money) -> str:
    products = sorted(cat["products"], key=lambda p: p["price"])
    cards = ""
    for i, p in enumerate(products):
        tier, tier_name = _tier(i, len(products))
        amount = amount_of(p["name"]) if p["qty_kind"] == "one" else ""
        big = (f'<span class="br-card__amount" dir="ltr">{esc(amount)}</span>'
               f'<span class="br-card__unit">UC</span>') if amount else \
            f'<span class="br-card__amount br-card__amount--text" dir="auto">{esc(p["name"])}</span>'
        prefix = "من " if p["qty_kind"] != "one" else ""
        rest = re.sub(r"(?i)\buc\b|شدة|شده|شدات", "", p["name"].replace(amount, "", 1)).strip(" -–|") if amount else ""
        name_line = f'<span class="br-card__name" dir="auto">{esc(p["name"])}</span>' if rest else ""
        cards += (
            f'<li style="--i:{i}"><a class="br-card br-card--{tier}" href="/i/{p["id"]}" data-tilt '
            f'data-search="{esc(p["name"])}">'
            f'<span class="br-card__shine" aria-hidden="true"></span>'
            f'<span class="br-card__tier">{tier_name}</span>'
            f'<span class="br-card__art">{CRATE.format(cls="br-card__crate")}{coin("br-coin--card")}</span>'
            f'{big}{name_line}'
            f'<span class="br-card__foot"><b>{prefix}{esc(money(p["price"]))}</b>'
            f'<span class="br-card__cta">اشحن{icon("chevron", "flip")}</span></span></a></li>')
    hero_image = (f'<img class="br-hero__img" src="{esc(cat["image"])}" alt="" loading="eager">'
                  if cat.get("image") else "")
    body = f"""
<div class="br">
  <section class="br-hero" data-tilt-scene>
    {hero_image}
    <div class="br-map" aria-hidden="true">
      <svg class="br-zone" viewBox="0 0 400 400" preserveAspectRatio="xMidYMid slice">
        <circle class="br-zone__outer" cx="250" cy="170" r="150"/>
        <circle class="br-zone__safe" cx="250" cy="170" r="90"/>
        <path class="br-path" d="M-20 60L420 250"/>
      </svg>
    </div>
    {PLANE}
    <div class="br-drop" aria-hidden="true">{CHUTE}{CRATE.format(cls="br-drop__crate")}</div>
    {SOLDIER}
    {coin("br-coin--a")}{coin("br-coin--b")}{coin("br-coin--c")}
    <div class="br-hero__text wrap">
      <a class="br-back" href="/games">{icon("chevron")}الألعاب</a>
      <h1 class="br-hero__title" dir="auto">{esc(cat["name"])}</h1>
      <p class="br-hero__sub">اختر صندوقك، والشحن ينزل لحسابك مباشرة.</p>
      <ul class="br-stats" role="list">
        <li>{icon("box")}{len(products)} باقة</li>
        <li>{icon("coin")}يبدأ من {esc(money(cat["from_price"]))}</li>
        <li>{icon("bolt")}شحن تلقائي</li>
      </ul>
    </div>
  </section>
  <div class="wrap br-body">
    <div class="head"><h2 class="title">{icon("box")}صناديق الإمداد</h2></div>
    <ul class="br-grid" role="list">{cards}</ul>
  </div>
</div>"""
    return shell(ctx, cat["name"], body, "games")


def product_media(cat: dict) -> str:
    """The crate art for a PUBG product page (owner image first)."""
    if cat.get("image"):
        return f'<img src="{esc(cat["image"])}" alt="">'
    return f'<span class="br-pmedia">{CRATE.format(cls="br-pmedia__crate")}{coin("br-coin--p")}</span>'
