"""Owner statistics and the nightly report.

Everything is read with date-range queries on `created_at` (single-field, so no
extra Firestore index) and added up here. The stats screen uses rolling windows
(last 24 hours / 7 days / 30 days); the nightly report covers the Riyadh day.

  sales    = what customers paid for completed orders
  provider = the provider's price at order time for those orders
  profit   = sales - provider
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from .money import CENT, ZERO
from .repo import OPEN_STATUSES, Repo, utcnow
from .rich import esc, table

RIYADH = timezone(timedelta(hours=3))


@dataclass
class Totals:
    sales: Decimal = ZERO
    provider: Decimal = ZERO
    ok: int = 0
    rejected: int = 0
    open: int = 0
    online: Decimal = ZERO
    online_n: int = 0
    manual: Decimal = ZERO
    manual_n: int = 0
    new_users: int = 0
    products: Counter = field(default_factory=Counter)        # name -> completed orders
    product_sales: dict = field(default_factory=lambda: defaultdict(lambda: ZERO))

    @property
    def profit(self) -> Decimal:
        return self.sales - self.provider


def day_start(moment: datetime) -> datetime:
    """Midnight (Riyadh) of the day `moment` falls on, as a UTC datetime."""
    local = moment.astimezone(RIYADH)
    return local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)


def periods(now: datetime) -> dict[str, tuple[datetime, datetime]]:
    """Rolling windows ending now, so each one always contains the shorter ones."""
    return {"day": (now - timedelta(hours=24), now),
            "week": (now - timedelta(days=7), now),
            "month": (now - timedelta(days=30), now)}


async def collect(repo: Repo, ranges: dict[str, tuple[datetime, datetime]]) -> dict[str, Totals]:
    """One read per collection from the earliest start, then split by range."""
    start = min(r[0] for r in ranges.values())
    orders = await repo.orders_since(start)
    ledger = await repo.ledger_since(start)
    joined = await repo.users_since(start)
    out = {key: Totals() for key in ranges}

    def inside(moment, key):
        lo, hi = ranges[key]
        return moment is not None and lo <= moment < hi

    for key, t in out.items():
        for o in orders:
            if not inside(o.created_at, key):
                continue
            if o.status == "accept":
                t.ok += 1
                t.sales += o.amount
                t.provider += o.cost
                t.products[o.product_name] += 1
                t.product_sales[o.product_name] += o.amount
            elif o.status == "reject":
                t.rejected += 1
            elif o.status in OPEN_STATUSES:
                t.open += 1
        for e in ledger:
            if not inside(e.created_at, key):
                continue
            if e.type in ("topup", "card_pay"):  # every card payment, a top-up or a website order
                t.online += e.amount
                t.online_n += 1
            elif e.type == "owner_credit":
                t.manual += e.amount
                t.manual_n += 1
        t.new_users = sum(1 for moment in joined if inside(moment, key))
    return out


# -- rendering --------------------------------------------------------------------------
def _n(amount: Decimal) -> str:
    return f"{amount.quantize(CENT, rounding=ROUND_HALF_UP)}"


def _stamp(moment: datetime) -> str:
    return moment.astimezone(RIYADH).strftime("%Y-%m-%d %H:%M")


ROWS = (
    ("💰 المبيعات", lambda t: _n(t.sales)),
    ("🏭 للمزود", lambda t: _n(t.provider)),
    ("📈 الربح الصافي", lambda t: f"<b>{_n(t.profit)}</b>"),
    ("✅ طلبات ناجحة", lambda t: str(t.ok)),
    ("❌ طلبات مرفوضة", lambda t: str(t.rejected)),
    ("💳 شحن إلكتروني", lambda t: f"{_n(t.online)} ({t.online_n})"),
    ("🏦 شحن يدوي", lambda t: f"{_n(t.manual)} ({t.manual_n})"),
    ("👥 عملاء جدد", lambda t: str(t.new_users)),
)
HOW = ("المبيعات: الطلبات الناجحة فقط. «للمزود»: سعر المزود وقت الطلب. "
       "الربح الصافي = المبيعات − للمزود. المرفوضة رجع مبلغها للعميل ولا تدخل في المبيعات. "
       "الشحن: رصيد انضاف للمحافظ (المبلغ وعدد العمليات).")


def _top(t: Totals, limit: int = 5) -> list[tuple[str, int, Decimal]]:
    return [(name, count, t.product_sales[name]) for name, count in t.products.most_common(limit)]


def stats_messages(totals: dict[str, Totals], now: datetime, currency: str) -> tuple[str, str]:
    """(rich HTML, plain-message HTML fallback) for the stats screen."""
    day, week, month = totals["day"], totals["week"], totals["month"]
    rows = [[label, fn(day), fn(week), fn(month)] for label, fn in ROWS]
    top = _top(month)
    rich = [f"<h2>📊 الإحصائيات</h2><p>المبالغ بـ {esc(currency)} · آخر تحديث {_stamp(now)}</p>",
            table(["", "آخر 24 ساعة", "آخر 7 أيام", "آخر 30 يوم"], rows)]
    if top:
        rich.append("<h3>🏆 أكثر المنتجات مبيعاً (آخر 30 يوم)</h3>")
        rich.append(table(["#", "المنتج", "طلبات", "مبيعات"],
                          [[str(i), esc(name), str(count), _n(amount)]
                           for i, (name, count, amount) in enumerate(top, 1)]))
    if month.open:
        rich.append(f"<p>⏳ طلبات قيد التنفيذ الآن: <b>{month.open}</b></p>")
    rich.append(f"<details><summary>ℹ️ كيف تنحسب الأرقام</summary><p>{esc(HOW)}</p></details>")
    rich.append(f"<footer>كل فترة تنتهي وقت التحديث ({_stamp(now)}) وتبدأ قبلها "
                "بـ 24 ساعة أو 7 أيام أو 30 يوم</footer>")

    plain = [f"📊 <b>الإحصائيات</b> (المبالغ بـ {esc(currency)})\n"]
    for title, t in (("آخر 24 ساعة", day), ("آخر 7 أيام", week), ("آخر 30 يوم", month)):
        plain.append(f"<b>{title}</b>")
        plain += [f"{label}: {fn(t)}" for label, fn in ROWS]
        plain.append("")
    if top:
        plain.append("<b>🏆 الأكثر مبيعاً (آخر 30 يوم)</b>")
        plain += [f"{i}. {esc(name)} — {count} طلب — {_n(amount)}"
                  for i, (name, count, amount) in enumerate(top, 1)]
    return "".join(rich), "\n".join(plain)


def report_messages(t: Totals, month: Totals, day: datetime, currency: str) -> tuple[str, str]:
    """The nightly report for the Riyadh day starting at `day`."""
    label = day.astimezone(RIYADH).strftime("%Y-%m-%d")
    rows = [[name, fn(t)] for name, fn in ROWS]
    top = _top(t)
    rich = [f"<h2>📩 تقرير يوم {label}</h2><p>المبالغ بـ {esc(currency)}</p>",
            table(["", "اليوم"], rows)]
    if top:
        rich.append("<h3>🏆 الأكثر مبيعاً اليوم</h3>")
        rich.append(table(["المنتج", "طلبات", "مبيعات"],
                          [[esc(name), str(count), _n(amount)] for name, count, amount in top]))
    rich.append(f"<p>📅 آخر 30 يوم: مبيعات <b>{_n(month.sales)}</b> · "
                f"ربح <b>{_n(month.profit)}</b> · طلبات {month.ok}</p>")
    rich.append("<footer>توقفه أو تشغّله من 📊 الإحصائيات</footer>")

    plain = [f"📩 <b>تقرير يوم {label}</b> (المبالغ بـ {esc(currency)})\n"]
    plain += [f"{name}: {fn(t)}" for name, fn in ROWS]
    if top:
        plain.append("\n<b>🏆 الأكثر مبيعاً اليوم</b>")
        plain += [f"• {esc(name)} — {count} طلب — {_n(amount)}" for name, count, amount in top]
    plain.append(f"\n📅 آخر 30 يوم: مبيعات {_n(month.sales)} · ربح {_n(month.profit)} · "
                 f"طلبات {month.ok}")
    return "".join(rich), "\n".join(plain)


def stats_markup(report_on: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardButton
    return InlineKeyboardMarkup([
        [b("🔄 تحديث", callback_data="a:st"),
         b(f"📩 التقرير اليومي: {'🟢 شغّال' if report_on else '🔴 متوقف'}", callback_data="a:dr")],
        [b("🔙 لوحة المالك", callback_data="a:home")],
    ])


async def build_stats(repo: Repo, currency: str, now: datetime | None = None) -> tuple[str, str]:
    now = now or utcnow()
    return stats_messages(await collect(repo, periods(now)), now, currency)


async def build_report(repo: Repo, currency: str, now: datetime | None = None) -> tuple[str, str]:
    """Report for the day that just ended (run just after midnight Riyadh)."""
    now = now or utcnow()
    end = day_start(now)
    start = end - timedelta(days=1)
    totals = await collect(repo, {"day": (start, end), "month": (end - timedelta(days=30), end)})
    return report_messages(totals["day"], totals["month"], start, currency)
