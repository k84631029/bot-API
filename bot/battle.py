"""حاسبة معركة الشعبية: the owner's popularity-battle calculator, as its bot does it.

Each side's popularity (a team's support, in a team battle) becomes points by a table; the side with
more popularity wins (a tie counts as a loss). The winner gets their points plus half the loser's;
the loser gets half their own. «المنزل» is worked out exactly like «الفردية».

The page (/battle) works it out with app.js as you type, from the same tables (handed to it in the
page), and here for a page opened with the numbers in its link.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

INF = float("inf")
# (from, to, points), popularity counted in whole numbers
SOLO = ((0, 2_000, 6), (2_001, 4_000, 10), (4_001, 8_000, 14), (8_001, 15_000, 16), (15_001, 50_000, 20),
        (50_001, 120_000, 24), (120_001, 260_000, 28), (260_001, 500_000, 32), (500_001, 900_000, 36),
        (900_001, 2_000_000, 40), (2_000_001, 8_000_000, 42), (8_000_001, INF, 44))
TEAM = ((0, 5_000, 6), (5_001, 12_000, 10), (12_001, 26_000, 14), (26_001, 48_000, 16), (48_001, 120_000, 20),
        (120_001, 200_000, 24), (200_001, 400_000, 28), (400_001, 560_000, 32), (560_001, 800_000, 34),
        (800_001, 1_600_000, 36), (1_600_001, 3_200_000, 38), (3_200_001, 6_000_000, 40), (6_000_001, INF, 42))
MAX_DIGITS = 12


@dataclass(frozen=True)
class Mode:
    key: str
    title: str        # «معركة الشعبية — الفردية»
    tab: str          # the switch's label
    icon: str
    me: str           # what the first box asks for
    opp: str          # and the second
    me_side: str      # who the first card is
    opp_side: str
    result: str       # what the result is called
    tiers: tuple
    win_note: str
    lose_note: str


MODES = {
    "i": Mode("i", "الفردية", "فردية", "user", "شعبيتك", "شعبية خصمك", "أنت", "الخصم", "الناتج", SOLO,
              "فوز = نقاطك + نصف نقاط خصمك", "خسارة = تأخذ نصف نقاطك فقط"),
    "t": Mode("t", "الفريق", "فريق", "users", "مجموع دعم تيمك", "مجموع دعم تيم الخصم", "تيمك", "تيم الخصم", "لكل شخص",
              TEAM, "فوز = نقاطكم كاملة + نصف نقاط التيم ضدكم", "خسارة = تأخذون نصف نقاطكم فقط"),
    "h": Mode("h", "المنزل", "المنزل", "home", "شعبيتك", "شعبية خصمك", "أنت", "الخصم", "الناتج", SOLO,
              "فوز = نقاطك + نصف نقاط خصمك", "خسارة = تأخذ نصف نقاطك فقط"),
}


def mode_of(raw: str | None) -> Mode:
    return MODES.get((raw or "").strip().lower()[:1], MODES["i"])


def clean(raw: str | None) -> int | None:
    """A number as typed ("300,000", "٣٠٠٠٠٠", " 300 000 "), or None when empty or too long."""
    digits = re.sub(r"\D", "", (raw or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")))
    if not digits or len(digits) > MAX_DIGITS:
        return None
    return int(digits)


def points(n: int, tiers: tuple) -> int:
    return next((p for lo, hi, p in tiers if lo <= n <= hi), 0)


def show(x: float) -> str:
    """Whole numbers as they are, halves with one decimal ("44", "12.5")."""
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def group(n: int) -> str:
    return f"{n:,}"


@dataclass(frozen=True)
class Battle:
    my: int
    opp: int
    my_points: int
    opp_points: int
    win: bool
    my_result: float
    opp_result: float


def fight(my: int, opp: int, mode: Mode) -> Battle:
    mp, op = points(my, mode.tiers), points(opp, mode.tiers)
    win = my > opp  # a tie is a loss, as in the bot
    if win:
        return Battle(my, opp, mp, op, True, mp + op / 2, op / 2)
    return Battle(my, opp, mp, op, False, mp / 2, op + mp / 2)


def tiers_json() -> str:
    """The tables for app.js, as [from, to or null, points]."""
    import json

    def rows(t):
        return [[lo, None if hi == INF else hi, p] for lo, hi, p in t]
    return json.dumps({"i": rows(SOLO), "t": rows(TEAM), "h": rows(SOLO)}, separators=(",", ":"))
