"""Owner's customer list (rich message): every customer with name, username,
ID and balance, and under each one a collapsible section with their numbers,
last orders, last wallet moves, the player IDs they top up, their transfers and
action buttons. Banned customers have their own list.

Read-only: nothing here changes a balance or an order. The buttons reuse the
owner panel's existing actions (charge / debit ask for an amount and a
confirmation; banning asks for a confirmation first).
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from .handlers.common import LEDGER_LABELS, STATUS_LABELS
from .money import CENT, ZERO
from .repo import Repo, User, normalize_player_id, utcnow
from .rich import esc, table
from .stats import RIYADH

PAGE = 10           # customers per page (each one carries a full section)
BANNED_PAGE = 20
PREBANNED_SHOWN = 10  # banned in advance, listed under the banned customers
MANY_PLAYER_IDS = 3  # more distinct player IDs than this gets a ⚠️


def _n(amount: Decimal) -> str:
    return f"{amount.quantize(CENT, rounding=ROUND_HALF_UP)}"


def _day(moment: datetime | None) -> str:
    return moment.astimezone(RIYADH).strftime("%Y-%m-%d") if moment else "—"


def _time(moment: datetime | None) -> str:
    return moment.astimezone(RIYADH).strftime("%Y-%m-%d %H:%M") if moment else "—"


def _username(user: User) -> str:
    return f"@{user.username}" if user.username else "—"


def pages_of(total: int, size: int) -> int:
    return max(1, (total + size - 1) // size)


def _nav(prefix: str, page: int, pages: int) -> list[InlineKeyboardButton]:
    row = []
    if page > 0:
        row.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"a:{prefix}:{page - 1}"))
    if page + 1 < pages:
        row.append(InlineKeyboardButton("التالي ➡️", callback_data=f"a:{prefix}:{page + 1}"))
    return row


async def _section(repo: Repo, index: int, user: User, doc: dict, currency: str) -> str:
    """The collapsible block for one customer."""
    orders = await repo.orders_by_hash(user.hash)
    ledger = await repo.ledger_by_hash(user.hash, limit=5)
    sent, received = await repo.transfers_of(user.hash)

    done = [o for o in orders if o.status == "accept"]
    rejected = sum(1 for o in orders if o.status == "reject")
    spent = sum((o.amount for o in done), ZERO)
    profit = sum((o.amount - o.cost for o in done), ZERO)
    favourite = Counter(o.product_name for o in done).most_common(1)
    # The first field of every order is the player ID; same ID however it was typed.
    players = Counter(normalize_player_id(next(iter(o.params.values()), ""))
                      for o in orders if o.params)
    players.pop("", None)

    def moves(items: list) -> str:
        ok = [t for t in items if t.status == "approved"]
        pending = sum(1 for t in items if t.status == "pending")
        text = f"{len(ok)} · {_n(sum((t.amount for t in ok), ZERO))}"
        return text + (f" (+{pending} معلّق)" if pending else "")

    many = len(players) > MANY_PLAYER_IDS
    rows = [
        ["📅 التسجيل", _day(user.created_at)],
        ["🕒 آخر نشاط", _time(doc.get("last_seen"))],
        ["✅ ناجحة / ❌ مرفوضة", f"{len(done)} / {rejected}"],
        ["🛒 مجموع الشراء", _n(spent)],
        ["📈 ربحك منه", f"<b>{_n(profit)}</b>"],
        ["⭐ المنتج المفضل",
         f"{esc(favourite[0][0])} × {favourite[0][1]}" if favourite else "—"],
        ["🎮 آيديات الشحن", f"{len(players)}{' ⚠️ كثيرة' if many else ''}"],
        ["🔄 حوّل لغيره", moves(sent)],
        ["🔄 وصله تحويل", moves(received)],
    ]
    parts = [f"<details><summary>{index}. {esc(user.first_name or '—')} ({esc(_username(user))})"
             f" — {user.telegram_id} · {_n(user.balance)}</summary>",
             table(["", ""], rows)]
    if players:
        ids = " · ".join(f"<code>{esc(k)}</code> × {c}" for k, c in players.most_common(15))
        parts.append(f"<details><summary>🎮 الآيديات ({len(players)})</summary><p>{ids}</p></details>")
    if orders:
        parts.append("<details><summary>📦 آخر 5 طلبات</summary>" + table(
            ["التاريخ", "المنتج", "المبلغ", "الحالة"],
            [[_time(o.created_at), esc(o.product_name), _n(o.amount),
              esc(STATUS_LABELS.get(o.status, o.status))] for o in orders[:5]]) + "</details>")
    if ledger:
        parts.append("<details><summary>🧾 آخر 5 عمليات محفظة</summary>" + table(
            ["التاريخ", "العملية", "المبلغ"],
            [[_time(e.created_at), esc(LEDGER_LABELS.get(e.type, e.type)),
              ("+" if e.amount > 0 else "") + _n(e.amount)] for e in ledger]) + "</details>")
    uid = user.telegram_id
    chat = (f'<a href="https://t.me/{esc(user.username)}">💬 مراسلة</a>' if user.username
            else f'<a href="tg://user?id={uid}">💬 مراسلة</a>')
    parts.append(
        "<p>"
        f'<tg-button type="callback_data" data="a:cc:{uid}">👤 البطاقة</tg-button> '
        f'<tg-button type="callback_data" style="success" data="a:uc:{uid}">💰 شحن</tg-button> '
        f'<tg-button type="callback_data" style="danger" data="a:ud:{uid}">➖ خصم</tg-button> '
        f'<tg-button type="callback_data" style="danger" data="a:bq:{uid}">🚫 حظر</tg-button>'
        f"</p><p>{chat}</p></details>")
    return "".join(parts)


async def customers_page(repo: Repo, page: int, currency: str,
                         owner_ids: frozenset[int] = frozenset(),
                         now: datetime | None = None) -> tuple[str, str, InlineKeyboardMarkup]:
    """(rich HTML, plain fallback, keyboard) for one page of active customers."""
    now = now or utcnow()
    everyone = [(u, d) for u, d in await repo.all_users()
                if not u.banned and u.telegram_id not in owner_ids]
    everyone.sort(key=lambda ud: ud[0].created_at or now, reverse=True)
    pages = pages_of(len(everyone), PAGE)
    page = min(max(page, 0), pages - 1)
    chunk = everyone[page * PAGE:(page + 1) * PAGE]

    head = (f"<h2>👥 العملاء</h2><p>صفحة {page + 1} من {pages} · {len(everyone)} عميل "
            f"(بدون المحظورين والمالك) · المبالغ بـ {esc(currency)}</p>")
    listing = table(["#", "الاسم", "اليوزر", "الآيدي", "الرصيد"], [
        [str(page * PAGE + i), esc(u.first_name or "—"), esc(_username(u)), str(u.telegram_id),
         _n(u.balance)] for i, (u, _) in enumerate(chunk, 1)])
    sections = [await _section(repo, page * PAGE + i, u, d, currency)
                for i, (u, d) in enumerate(chunk, 1)]
    rich = (head + listing + "<h3>📂 تفاصيل كل عميل</h3>" + "".join(sections)
            + "<footer>اضغط على اسم العميل لفتح تفاصيله</footer>")

    plain = [f"👥 <b>العملاء</b> — صفحة {page + 1} من {pages}",
             f"عدد العملاء: {len(everyone)}", ""]
    plain += [f"{page * PAGE + i}. {esc(u.first_name or '—')} {esc(_username(u))} — "
              f"<code>{u.telegram_id}</code> — {_n(u.balance)}" for i, (u, _) in enumerate(chunk, 1)]

    b = InlineKeyboardButton
    rows = []
    nav = _nav("cl", page, pages)
    if nav:
        rows.append(nav)
    rows.append([b("⛔ المحظورين", callback_data="a:cb:0"), b("🔙 لوحة المالك", callback_data="a:home")])
    return rich, "\n".join(plain), InlineKeyboardMarkup(rows)


def plain_card_buttons(rich_markup: InlineKeyboardMarkup, users: list[User]) -> InlineKeyboardMarkup:
    """Keyboard for the plain fallback: a card button per customer, then the usual rows."""
    b = InlineKeyboardButton
    cards = [b(f"👤 {(u.first_name or str(u.telegram_id))[:18]}", callback_data=f"a:cc:{u.telegram_id}")
             for u in users]
    rows = [cards[i:i + 2] for i in range(0, len(cards), 2)]
    return InlineKeyboardMarkup([*rows, *rich_markup.inline_keyboard])


async def page_users(repo: Repo, page: int, owner_ids: frozenset[int] = frozenset()) -> list[User]:
    everyone = [u for u, _ in await repo.all_users() if not u.banned and u.telegram_id not in owner_ids]
    everyone.sort(key=lambda u: u.created_at or utcnow(), reverse=True)
    page = min(max(page, 0), pages_of(len(everyone), PAGE) - 1)
    return everyone[page * PAGE:(page + 1) * PAGE]


async def banned_page(repo: Repo, page: int, currency: str) -> tuple[str, str, InlineKeyboardMarkup]:
    banned = [(u, d) for u, d in await repo.all_users() if u.banned]
    banned.sort(key=lambda ud: ud[1].get("banned_at") or ud[0].created_at or utcnow(), reverse=True)
    pages = pages_of(len(banned), BANNED_PAGE)
    page = min(max(page, 0), pages - 1)
    chunk = banned[page * BANNED_PAGE:(page + 1) * BANNED_PAGE]
    total = sum((u.balance for u, _ in banned), ZERO)
    rows_html = [[str(page * BANNED_PAGE + i), esc(u.first_name or "—"), esc(_username(u)),
                  str(u.telegram_id), _n(u.balance), _day(d.get("banned_at"))]
                 for i, (u, d) in enumerate(chunk, 1)]
    rich = (f"<h2>⛔ العملاء المحظورين</h2><p>صفحة {page + 1} من {pages} · {len(banned)} محظور · "
            f"أرصدتهم: <b>{_n(total)}</b> {esc(currency)}</p>")
    rich += (table(["#", "الاسم", "اليوزر", "الآيدي", "الرصيد", "تاريخ الحظر"], rows_html)
             if chunk else "<p>ما فيه عملاء محظورين ✅</p>")
    rich += "<footer>فك الحظر من الأزرار تحت</footer>"
    plain = [f"⛔ <b>العملاء المحظورين</b> — {len(banned)}"]
    plain += [f"{r[0]}. {r[1]} {r[2]} — <code>{r[3]}</code> — {r[4]} — {r[5]}" for r in rows_html]
    if not chunk:
        plain.append("ما فيه عملاء محظورين ✅")
    early = await repo.prebanned() if page == 0 else []
    if early:  # banned before they opened the bot
        shown = early[:PREBANNED_SHOWN]
        rich += (f"<h3>🕒 حظر مسبق ({len(early)})</h3><p>ما دخلوا البوت للحين، وأول ما يدخلون يكونون موقوفين.</p>"
                 + table(["الآيدي", "تاريخ الحظر"], [[str(i), _day(at)] for i, at in shown]))
        plain.append(f"\n🕒 <b>حظر مسبق</b> — {len(early)}")
        plain += [f"<code>{i}</code> — {_day(at)}" for i, at in shown]
    b = InlineKeyboardButton
    keyboard = [[b(f"✅ فك حظر {(u.first_name or str(u.telegram_id))[:20]}",
                   callback_data=f"a:ub:{u.telegram_id}")] for u, _ in chunk]
    keyboard += [[b(f"✅ شيل الحظر المسبق {i}", callback_data=f"a:ub:{i}")] for i, _ in early[:PREBANNED_SHOWN]]
    nav = _nav("cb", page, pages)
    if nav:
        keyboard.append(nav)
    keyboard.append([b("👥 العملاء", callback_data="a:cl:0"), b("🔙 لوحة المالك", callback_data="a:home")])
    return rich, "\n".join(plain), InlineKeyboardMarkup(keyboard)


# -- invoices per customer ---------------------------------------------------------------
TOP_INVOICES = 10       # customers listed
LAST_INVOICES = 10      # invoices shown under each one


def _invoice_state(topup, now: datetime) -> str:
    if topup.status == "paid":
        return "✅ مدفوعة"
    if topup.expired(now):
        return "❌ انرفض الدفع" if topup.last_error else "⌛ منتهية"
    return "⏳ بانتظار الدفع"


async def invoices_page(repo: Repo, currency: str, owner_ids: frozenset[int] = frozenset(),
                        now: datetime | None = None
                        ) -> tuple[str, str, InlineKeyboardMarkup, list[User]]:
    """(rich HTML, plain fallback, keyboard, listed customers): the 10 customers
    with the most top-up invoices, each with their counts, amounts and last invoices."""
    now = now or utcnow()
    users = {u.hash: u for u, _ in await repo.all_users()}
    owners = {repo.user_hash(i) for i in owner_ids}
    by_user: dict[str, list] = {}
    for t in await repo.all_topups():
        if t.user_hash not in owners:
            by_user.setdefault(t.user_hash, []).append(t)

    def total(items) -> Decimal:
        return sum((t.amount for t in items), ZERO)

    everything = [t for items in by_user.values() for t in items]
    paid_all = [t for t in everything if t.status == "paid"]
    ranked = sorted(by_user.items(), key=lambda kv: (len(kv[1]), total(kv[1])), reverse=True)
    top = ranked[:TOP_INVOICES]

    head = (f"<h2>🧾 فواتير العملاء</h2><p>أعلى {TOP_INVOICES} عملاء بعدد فواتير الشحن · "
            f"من البداية · المبالغ بـ {esc(currency)}</p>")
    summary = table(["", "العدد", "المبلغ"], [
        ["🧾 كل الفواتير", str(len(everything)), _n(total(everything))],
        ["✅ المدفوعة", str(len(paid_all)), f"<b>{_n(total(paid_all))}</b>"],
        ["👥 عملاء سوّوا فواتير", str(len(by_user)), ""],
    ])

    def who(uhash: str) -> tuple[str, str, str]:
        u = users.get(uhash)
        if u is None:
            return "—", "—", "—"
        name = esc(u.first_name or "—") + (" ⛔" if u.banned else "")
        return name, esc(_username(u)), str(u.telegram_id)

    listing_rows, sections, plain = [], [], [f"🧾 <b>فواتير العملاء</b> — أعلى {TOP_INVOICES}", ""]
    for i, (uhash, items) in enumerate(top, 1):
        items.sort(key=lambda t: t.created_at or now, reverse=True)
        paid = [t for t in items if t.status == "paid"]
        open_ = [t for t in items if t.status != "paid" and not t.expired(now)]
        declined = [t for t in items if t.status != "paid" and t.expired(now) and t.last_error]
        expired = [t for t in items if t.status != "paid" and t.expired(now) and not t.last_error]
        rate = f"{round(100 * len(paid) / len(items))}%"
        name, username, uid = who(uhash)
        listing_rows.append([str(i), name, username, str(len(items)), _n(total(items)),
                             f"{len(paid)} · {_n(total(paid))}"])
        rows = [
            ["🧾 الفواتير", f"{len(items)} · {_n(total(items))}"],
            ["✅ مدفوعة", f"{len(paid)} · <b>{_n(total(paid))}</b>"],
            ["⌛ منتهية بدون دفع", f"{len(expired)} · {_n(total(expired))}"],
            ["❌ انرفض الدفع", f"{len(declined)} · {_n(total(declined))}"],
            ["⏳ بانتظار الدفع", f"{len(open_)} · {_n(total(open_))}"],
            ["📈 نسبة الدفع", rate],
            ["🕒 آخر فاتورة", _time(items[0].created_at)],
        ]
        last = table(["التاريخ", "المبلغ", "الحالة"],
                     [[_time(t.created_at), _n(t.amount), _invoice_state(t, now)]
                      for t in items[:LAST_INVOICES]])
        card = (f'<p><tg-button type="callback_data" data="a:cc:{uid}">👤 البطاقة</tg-button></p>'
                if uid != "—" else "")
        sections.append(f"<details><summary>{i}. {name} ({username}) — 🧾 {len(items)} · "
                        f"{_n(total(items))}</summary>" + table(["", ""], rows)
                        + f"<details><summary>📋 آخر {LAST_INVOICES} فواتير</summary>{last}</details>"
                        + card + "</details>")
        plain.append(f"{i}. {name} {username} — <code>{uid}</code> — 🧾 {len(items)} · "
                     f"{_n(total(items))} — ✅ {len(paid)} · {_n(total(paid))}")

    if top:
        rich = (head + summary
                + table(["#", "الاسم", "اليوزر", "الفواتير", "المبلغ", "المدفوع"], listing_rows)
                + "<h3>📂 فواتير كل عميل</h3>" + "".join(sections)
                + "<footer>اضغط على اسم العميل لفتح فواتيره</footer>")
    else:
        rich = head + "<p>ما فيه فواتير للحين.</p>"
        plain.append("ما فيه فواتير للحين.")
    b = InlineKeyboardButton
    markup = InlineKeyboardMarkup([[b("🔄 تحديث", callback_data="a:ci"),
                                    b("🔙 لوحة المالك", callback_data="a:home")]])
    listed = [users[h] for h, _ in top if h in users]
    return rich, "\n".join(plain), markup, listed
