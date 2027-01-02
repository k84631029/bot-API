"""Owner tools. Every handler re-checks the caller's Telegram ID against
OWNER_IDS (from the environment) — hiding the button is not protection."""
from __future__ import annotations

import functools
import logging
import re
import secrets
import time
from decimal import Decimal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from ..g4s import G4SError, G4SUnavailable
from ..money import InvalidAmount, parse_user_amount, sell_total, to_decimal
from ..own import is_own_id
from ..pages import short_amount
from ..rich import edit_rich, send_rich, table
from ..stats import build_stats, stats_markup
from ..repo import InsufficientFunds, UserNotFound, utcnow
from .common import esc, order_text, reply, send_with_fallback, site_button, site_link, svc, when
from ..customers import banned_page, customers_page, invoices_page, page_users, plain_card_buttons

log = logging.getLogger(__name__)
UUID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")
CAT_KEY_RE = re.compile(r"^[0-9a-f]{10}$")
PV_PAGE = 10

COMMANDS_HELP = """<b>الأوامر</b> (اختيارية، الأزرار تسوي نفس الشي)
<code>/credit ID المبلغ [ملاحظة]</code> · <code>/debit ID المبلغ</code>
<code>/user ID</code> · <code>/ban ID</code> · <code>/unban ID</code> (أو @يوزر بدل الآيدي)
<code>/products</code> · <code>/margin 10</code> · <code>/maintenance on|off</code>
<code>/order UUID</code> · <code>/refund UUID</code> · <code>/recheck</code> · <code>/logs</code>
<code>/stats</code> الإحصائيات"""

# How long a "send me the ID / amount" prompt stays active.
STEP_TTL_SECONDS = 600
MARGIN_PRESETS = ("5", "8", "10", "12", "15", "20", "25", "30")
MAX_FIXED_PRICE = Decimal("100000")
FP_PAGE = 15
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")



def owner_only(fn):
    @functools.wraps(fn)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if user is None or not svc(context).is_owner(user.id):
            if update.callback_query:
                await update.callback_query.answer()
            return None
        return await fn(update, context)
    return wrapper


def _parse_tg_id(raw: str) -> int:
    raw = raw.strip().translate(_AR_DIGITS)
    if not raw.isdigit():
        raise ValueError
    return int(raw)


async def _target(context, raw: str) -> tuple[int | None, str]:
    """(Telegram ID, "") from an ID or a @username; (None, why) if not found.
    A username is found among customers first, then by asking Telegram (needs
    TG_API_ID / TG_API_HASH), which works for people who never opened the bot."""
    from ..tgresolve import ResolveError, clean_username

    try:
        return _parse_tg_id(raw), ""
    except ValueError:
        pass
    name = clean_username(raw)
    if name is None:
        return None, "اكتب آيدي (أرقام) أو يوزر مثل @ahmed."
    s = svc(context)
    known = await s.repo.find_by_username(name)
    if known is not None:
        return known.telegram_id, ""
    resolver = context.application.bot_data.get("resolver")
    if resolver is None:
        return None, (f"@{esc(name)} مو من عملاء البوت، فما أعرف آيديه. استخدم الآيدي، "
                      "أو أضف TG_API_ID و TG_API_HASH في Render عشان أبحث في تيليجرام.")
    try:
        found = await resolver.resolve(name)
    except ResolveError as exc:
        return None, esc(str(exc))
    if found is None:
        return None, f"ما فيه حساب في تيليجرام باليوزر @{esc(name)}."
    return found, ""


async def _audit(context, update: Update, action: str, details: str, shown: str | None = None) -> None:
    await svc(context).repo.log_owner(update.effective_user.id, action, details, shown)


def _web_panel_url(context) -> str:
    """Opens the owner web panel already signed in, when the bot runs it."""
    return site_link(context, "admin")


def _panel_markup(maintenance: bool, web_url: str = "") -> InlineKeyboardMarkup:
    b = InlineKeyboardButton
    web = [[site_button("🌐 لوحة المالك على الموقع", web_url)]] if web_url else []
    return InlineKeyboardMarkup(web + [
        [b("📊 الإحصائيات", callback_data="a:st")],
        [b("💰 شحن رصيد عميل", callback_data="a:cr"), b("➖ خصم من عميل", callback_data="a:db")],
        [b("👥 العملاء", callback_data="a:cl:0"), b("⛔ العملاء المحظورين", callback_data="a:cb:0")],
        [b("🧾 فواتير العملاء", callback_data="a:ci")],
        [b("👤 إدارة عميل", callback_data="a:us"), b("🚫 آيديات محظورة", callback_data="a:bl")],
        [b("🔄 التحويل بين العملاء", callback_data="a:tf")],
        [b("💳 الدفع الإلكتروني", callback_data="a:py")],
        [b("🧩 المنتجات المعروضة", callback_data="a:pv:0"), b("📈 نسبة الربح", callback_data="a:mg")],
        [b("🎯 أسعار المنتجات", callback_data="a:fp:0")],
        [b("🔍 تحقق اسم اللاعب", callback_data="a:nc")],
        [b("📋 الطلبات المعلّقة", callback_data="a:open"), b("🔍 بحث عن طلب", callback_data="a:od")],
        [b("💳 رصيدي عند المزود", callback_data="a:bal"),
         b("🔄 تحقق من المعلّقة", callback_data="a:rc")],
        [b("🟢 إيقاف الصيانة" if maintenance else "🔴 تشغيل الصيانة", callback_data="a:mt"),
         b("📜 سجل المالك", callback_data="a:logs")],
        [b("❔ الأوامر", callback_data="a:help")],
    ])


CANCEL_MARKUP = InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data="a:cx")]])


@owner_only
async def panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    _clear_step(context)
    maintenance = await s.runtime.maintenance()
    margin = await s.runtime.margin()
    status = "🔴 مفعّلة (البيع متوقف)" if maintenance else "🟢 البيع شغّال"
    shown = len(await s.runtime.visible_products())
    await reply(update, "🛠 <b>لوحة المالك</b>\n\n"
                        f"الحالة: {status}\nنسبة الربح: {margin}%\n"
                        f"المنتجات المعروضة للعملاء: {shown}\n\nاختر من الأزرار:",
                reply_markup=_panel_markup(maintenance, _web_panel_url(context)))


@owner_only
async def panel_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    parts = q.data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    if action in {"pv", "pk", "pt", "pa", "cn", "pn", "fp", "fk", "fe", "fr"}:
        await _products_button(update, context, action, parts[2:])
        return
    arg = parts[2] if len(parts) > 2 else ""
    if action in _BUTTONS:
        await _BUTTONS[action](update, context, arg)
        return
    if action == "bal":
        await provider_balance(update, context)
    elif action == "open":
        await open_orders(update, context)
    elif action == "mt":
        s = svc(context)
        new = not await s.runtime.maintenance()
        await _set_maintenance(update, context, new)
        await send_with_fallback(q.edit_message_reply_markup, _panel_markup(new, _web_panel_url(context)))
    elif action == "logs":
        await logs(update, context)
    elif action == "rf" and UUID_RE.match(arg):
        await _do_refund(update, context, arg)


async def provider_balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    try:
        bal, _ = await s.api.profile()
    except (G4SError, G4SUnavailable) as exc:
        await reply(update, f"تعذّر جلب الرصيد: {esc(exc)}")
        return
    await reply(update, f"💳 رصيدك عند game4station: <b>{bal}</b>")


async def open_orders(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    orders = await s.repo.open_orders(limit=30)
    if not orders:
        await reply(update, "ما فيه طلبات معلّقة ✅")
        return
    rows = [[InlineKeyboardButton(
        f"{o.product_name[:25]} — {o.status} — {when(o.created_at)}",
        callback_data=f"a:oi:{o.uuid}")] for o in orders]
    await reply(update, f"📋 <b>الطلبات المعلّقة ({len(orders)})</b>\n"
                        "اضغط على الطلب لتفاصيله أو لاسترجاع المبلغ:",
                reply_markup=InlineKeyboardMarkup(rows))


async def _set_maintenance(update, context, on: bool) -> None:
    s = svc(context)
    await s.repo.update_settings(maintenance=on)
    s.runtime.invalidate()
    await _audit(context, update, "maintenance", "on" if on else "off")
    await reply(update, "🔴 تم تفعيل الصيانة، البيع متوقف." if on else "🟢 تم إيقاف الصيانة، البيع شغّال.")


@owner_only
async def maintenance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    arg = (context.args[0].lower() if context.args else "")
    if arg not in {"on", "off"}:
        await reply(update, "الاستخدام: <code>/maintenance on</code> أو <code>/maintenance off</code>")
        return
    await _set_maintenance(update, context, arg == "on")


@owner_only
async def margin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    if len(context.args) != 1:
        await reply(update, f"النسبة الحالية: {await s.runtime.margin()}%\nالاستخدام: <code>/margin 10</code>")
        return
    try:
        value = _parse_margin(context.args[0])
    except InvalidAmount:
        await reply(update, "نسبة غير صالحة (0 إلى 500).")
        return
    await _set_margin(update, context, value)


def _parse_margin(text: str) -> Decimal:
    value = to_decimal(text.strip().translate(_AR_DIGITS).rstrip("%").strip())
    if value < 0 or value > 500:
        raise InvalidAmount("margin out of range")
    return value


async def _set_margin(update: Update, context: ContextTypes.DEFAULT_TYPE, value: Decimal) -> None:
    s = svc(context)
    await s.repo.update_settings(margin_percent=str(value))
    s.runtime.invalidate()
    await _audit(context, update, "margin", str(value))
    await reply(update, f"✅ نسبة الربح صارت {value}%")


async def _adjust(update: Update, context: ContextTypes.DEFAULT_TYPE, sign: int) -> None:
    cmd = "credit" if sign > 0 else "debit"
    if len(context.args) < 2:
        await reply(update, f"الاستخدام: <code>/{cmd} ID المبلغ [ملاحظة]</code> (أو @يوزر بدل الآيدي)")
        return
    try:
        amount = parse_user_amount(context.args[1])
    except InvalidAmount:
        await reply(update, "المبلغ غير صالح (موجب وبحد أقصى خانتين عشريتين).")
        return
    tg_id, why = await _target(context, context.args[0])
    if tg_id is None:
        await reply(update, why)
        return
    note = " ".join(context.args[2:])[:200]
    await _apply_adjust(update, context, tg_id, amount, sign, note)


async def _apply_adjust(update: Update, context: ContextTypes.DEFAULT_TYPE, tg_id: int,
                        amount: Decimal, sign: int, note: str) -> None:
    s = svc(context)
    cmd = "credit" if sign > 0 else "debit"
    kind = "owner_credit" if sign > 0 else "owner_debit"
    try:
        new_balance = await s.repo.adjust_balance(
            tg_id, amount * sign, kind, note=note, actor=s.repo.user_hash(update.effective_user.id))
    except UserNotFound:
        await reply(update, "العميل غير مسجّل. لازم يفتح البوت ويضغط /start أول.")
        return
    except InsufficientFunds as exc:
        await reply(update, f"رصيد العميل ما يكفي للخصم ({s.money(exc.balance)}).")
        return
    await _audit(context, update, cmd, f"{tg_id} {amount} {note}", shown=f"{tg_id} {amount}")
    await reply(update, f"✅ تم. رصيد العميل {tg_id} الجديد: {s.money(new_balance)}")
    verb = "إضافة" if sign > 0 else "خصم"
    try:
        await context.bot.send_message(
            tg_id, f"💰 تم {verb} {s.money(amount)} {'إلى' if sign > 0 else 'من'} رصيدك.\n"
                   f"رصيدك الحالي: {s.money(new_balance)}")
    except Exception as exc:  # user may have blocked the bot
        log.info("Could not notify %s: %s", tg_id, exc)


@owner_only
async def credit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _adjust(update, context, +1)


@owner_only
async def debit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _adjust(update, context, -1)


@owner_only
@owner_only
async def lookup_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/بحث typed to the store bot: the owner's account answers when it is connected,
    else the bot answers with what it can see itself (see lookup.py)."""
    from ..lookup import BotFinder, Lookup

    data = context.application.bot_data
    look, note = data.get("lookup"), ""
    if look is None:
        async def resolve(name: str) -> int | None:
            tg_id, _ = await _target(context, name)
            return tg_id

        look = Lookup(svc(context), BotFinder(context.bot, resolve), None, update.effective_user.id)
        why = data.get("userbot_why") or "ما اتصل للحين"
        note = (f"\n\nℹ️ حسابك مو متصل ({esc(why)})، فالمعلومات من البوت: "
                "يشوف بس اللي فتحوا البوت، والقنوات والقروبات العامة.")
    await reply(update, await look.answer(update.effective_message.text or "") + note,
                disable_web_page_preview=True)


@owner_only
async def user_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await reply(update, "الاستخدام: <code>/user ID</code> أو <code>/user @يوزر</code>")
        return
    tg_id, why = await _target(context, context.args[0])
    if tg_id is None:
        await reply(update, why)
        return
    await _user_card(update, context, tg_id)


async def _user_card(update: Update, context: ContextTypes.DEFAULT_TYPE, tg_id: int,
                     edit: bool = False) -> None:
    s = svc(context)
    user = await s.repo.get_user(tg_id)
    if user is None:
        early = await s.repo.is_prebanned(tg_id)
        b = InlineKeyboardButton
        await reply(update, f"👤 <code>{tg_id}</code> ما دخل البوت للحين.\n"
                            + ("⛔ محظور مسبقاً: أول ما يدخل يكون حسابه موقوف." if early
                               else "تقدر تحظره من الحين، قبل ما يدخل."),
                    reply_markup=InlineKeyboardMarkup([[b(
                        "✅ شيل الحظر المسبق" if early else "🚫 حظر مسبق", callback_data=f"a:ub:{tg_id}")]]))
        return
    orders = await s.repo.orders_for_user(tg_id, limit=5)
    lines = [
        f"👤 <b>{esc(user.first_name)}</b> @{esc(user.username or '-')}",
        f"ID: <code>{user.telegram_id}</code>",
        f"الرصيد: {s.money(user.balance)}",
        f"محظور: {'نعم' if user.banned else 'لا'}",
        f"التسجيل: {when(user.created_at)}",
        "\nآخر الطلبات:" if orders else "\nما عنده طلبات.",
    ]
    lines += [f"• {esc(o.product_name)} — {o.status} — {s.money(o.amount)} — <code>{o.uuid}</code>"
              for o in orders]
    b = InlineKeyboardButton
    markup = InlineKeyboardMarkup([
        [b("💰 شحن", callback_data=f"a:uc:{tg_id}"), b("➖ خصم", callback_data=f"a:ud:{tg_id}")],
        [b("✅ فك الحظر" if user.banned else "🚫 حظر", callback_data=f"a:ub:{tg_id}")],
        [b("🔙 لوحة المالك", callback_data="a:home")],
    ])
    text = "\n".join(lines)
    if edit:
        await _edit_or_reply(update, text, markup)
    else:
        await reply(update, text, reply_markup=markup)


async def _ban(update: Update, context: ContextTypes.DEFAULT_TYPE, banned: bool) -> None:
    s = svc(context)
    cmd = "ban" if banned else "unban"
    if not context.args:
        await reply(update, f"الاستخدام: <code>/{cmd} ID</code> أو <code>/{cmd} @يوزر</code>")
        return
    tg_id, why = await _target(context, context.args[0])
    if tg_id is None:
        await reply(update, why)
        return
    if banned and s.is_owner(tg_id):
        await reply(update, "ما تقدر تحظر مالك.")
        return
    try:
        early = await s.repo.set_banned(tg_id, banned)
    except UserNotFound:
        await reply(update, f"<code>{tg_id}</code> مو محظور ولا دخل البوت.")
        return
    s.forget_user(tg_id)
    await _audit(context, update, cmd + ("_early" if early else ""), str(tg_id))
    if early and banned:
        await reply(update, f"✅ تم حظر <code>{tg_id}</code> مسبقاً: ما دخل البوت للحين، "
                            "وأول ما يدخل يكون حسابه موقوف.")
    elif early:
        await reply(update, f"✅ انشال الحظر المسبق عن <code>{tg_id}</code>.")
    else:
        await reply(update, f"✅ تم {'حظر' if banned else 'فك حظر'} <code>{tg_id}</code>")


@owner_only
async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _ban(update, context, True)


@owner_only
async def unban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _ban(update, context, False)


@owner_only
async def order_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/order UUID, or /order and a receipt number (12 digits, spaces allowed)."""
    from ..receipts import clean_number

    s = svc(context)
    number = clean_number("".join(context.args or []))
    if number:
        found = await s.orders.receipts.find(number)
        if found is None:
            await reply(update, f"🧾 ما فيه إيصال برقم <code>{number}</code>.")
        elif found.get("kind") == "order":
            await _order_card(update, context, found["ref"])
        elif found.get("kind") == "checkout":
            from ..shop import RECEIPTS, line_uuid

            doc = await s.repo.store.get(RECEIPTS, found["ref"]) or {}
            lines = doc.get("lines") or []
            await reply(update, f"🧾 إيصال <code>{number}</code> من الموقع: {len(lines)} طلب، "
                                f"{s.money(to_decimal(doc.get('total', '0')))}، "
                                f"{'بطاقة' if doc.get('method') == 'card' else 'المحفظة'}.")
            for i in range(len(lines)):
                if await s.repo.get_order(line_uuid(found["ref"], i)) is not None:
                    await _order_card(update, context, line_uuid(found["ref"], i))
        else:
            topup = await s.repo.get_topup(found["ref"])
            state = "مدفوع" if topup is not None and topup.status == "paid" else "ما تم الدفع"
            amount = s.money(topup.amount) if topup is not None else "—"
            await reply(update, f"🧾 إيصال <code>{number}</code>: شحن محفظة بالبطاقة، {amount}، {state}.")
        return
    if not context.args or not UUID_RE.match(context.args[0]):
        await reply(update, "الاستخدام: <code>/order UUID</code> أو <code>/order رقم الإيصال</code>")
        return
    await _order_card(update, context, context.args[0])


async def _order_card(update: Update, context: ContextTypes.DEFAULT_TYPE, order_uuid: str) -> None:
    s = svc(context)
    order = await s.repo.get_order(order_uuid)
    if order is None:
        await reply(update, "الطلب غير موجود.")
        return
    user = await s.repo.get_user_by_hash(order.user_hash)
    extra = (f"\nالعميل: <code>{user.telegram_id if user else '?'}</code>"
             f"\nتكلفة متوقعة: {order.cost} | سعر المزود: {order.provider_price or '-'}"
             f"\nرقم المزود: {esc(order.provider_order_id or '-')}"
             f"\nمحاولات: {order.attempts} | آخر خطأ: {esc(order.last_error or '-')}")
    rows = []
    if not order.is_final:
        rows.append([InlineKeyboardButton(
            "↩️ استرجاع المبلغ للعميل", callback_data=f"a:rq:{order.uuid}")])
    if _order_player_id(order):
        rows.append([InlineKeyboardButton(
            "🚫 حظر آيدي اللاعب هذا", callback_data=f"a:bo:{order.uuid}")])
    await reply(update, order_text(order, s, detailed=True) + extra,
                reply_markup=InlineKeyboardMarkup(rows) if rows else None)


@owner_only
async def refund(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args or not UUID_RE.match(context.args[0]):
        await reply(update, "الاستخدام: <code>/refund UUID</code>")
        return
    await _refund_prompt(update, context, context.args[0])


async def _refund_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE, order_uuid: str) -> None:
    s = svc(context)
    order = await s.repo.get_order(order_uuid)
    if order is None:
        await reply(update, "الطلب غير موجود.")
        return
    if order.is_final:
        await reply(update, f"الطلب حالته نهائية ({order.status})، ما يحتاج استرجاع.")
        return
    markup = InlineKeyboardMarkup([[InlineKeyboardButton(
        "تأكيد الاسترجاع", callback_data=f"a:rf:{order.uuid}")]])
    await reply(update, order_text(order, s) +
                "\n\n⚠️ تأكد من لوحة game4station إن الطلب ما تنفّذ قبل الاسترجاع.",
                reply_markup=markup)


async def _do_refund(update: Update, context: ContextTypes.DEFAULT_TYPE, order_uuid: str) -> None:
    s = svc(context)
    order = await s.orders.owner_refund(order_uuid)
    if order is None:
        await reply(update, "الطلب صار نهائي مسبقاً، ما تم أي استرجاع.")
        return
    await _audit(context, update, "refund", order_uuid)
    await reply(update, f"✅ تم استرجاع {s.money(order.amount)} للعميل.")
    user = await s.repo.get_user_by_hash(order.user_hash)
    if user:
        try:
            await context.bot.send_message(
                user.telegram_id, "↩️ تم إلغاء طلبك ورجع المبلغ لمحفظتك.\n\n" + order_text(order, s),
                parse_mode="HTML")
        except Exception as exc:
            log.info("Could not notify %s: %s", user.telegram_id, exc)


@owner_only
async def recheck(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _recheck(update, context)


async def _recheck(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    done = await s.orders.reconcile()
    await reply(update, f"✅ تم التحقق. طلبات اكتملت الآن: {done}")


@owner_only
async def logs(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    entries = await s.repo.owner_logs(limit=20)
    if not entries:
        await reply(update, "السجل فاضي.")
        return
    lines = ["📜 <b>سجل المالك</b>"]
    lines += [f"{when(at)} | {owner} | {esc(action)} | {esc(details)}"
              for at, owner, action, details in entries]
    await reply(update, "\n".join(lines))


# ---------------------------------------------------------------------------
# Which products customers can see
# ---------------------------------------------------------------------------
@owner_only
async def products_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _pv_categories(update, context, 0)


async def _products_button(update: Update, context: ContextTypes.DEFAULT_TYPE,
                           action: str, args: list[str]) -> None:
    """Callback data:
      a:pv:<page>                       categories
      a:pk:<cat>:<page>                 products of a category
      a:pt:<cat>:<page>:<product_id>    toggle one product
      a:pa:<cat>:<page>:<1|0>           show/hide the whole category
      a:cn:<cat>:<page>                 rename the category
      a:pn:<cat>:<page>:<product_id>    rename a product
      a:fp:<page>                       fixed prices: categories
      a:fk:<cat>:<page>                 fixed prices of a category
      a:fe:<cat>:<page>:<product_id>    type a fixed price
      a:fr:<cat>:<page>:<product_id>    back to the general margin
    """
    try:
        if action == "pv":
            await _pv_categories(update, context, int(args[0]))
            return
        if action == "fp":
            await _fp_categories(update, context, int(args[0]))
            return
        key, page = args[0], int(args[1])
        if not CAT_KEY_RE.match(key) or page < 0:
            return
        if action == "pk":
            await _pv_category(update, context, key, page)
        elif action == "pt":
            await _pv_toggle(update, context, key, page, int(args[2]))
        elif action == "pa" and args[2] in {"0", "1"}:
            await _pv_whole_category(update, context, key, page, args[2] == "1")
        elif action == "cn":
            await _ask_rename(update, context, "category", key, page, key)
        elif action == "pn":
            await _ask_rename(update, context, "product", key, page, str(int(args[2])))
        elif action == "fk":
            await _fp_category(update, context, key, page, edit=True)
        elif action == "fe":
            await _fp_prompt(update, context, key, page, int(args[2]))
        elif action == "fr":
            await _set_fixed_price(update, context, key, page, int(args[2]), None)
    except (IndexError, ValueError):
        return
    except (G4SError, G4SUnavailable) as exc:
        log.warning("Catalog load failed: %s", exc)
        await reply(update, "تعذّر تحميل المنتجات من game4station الحين، جرّب بعد شوي.")


async def _edit_or_reply(update: Update, text: str, markup: InlineKeyboardMarkup) -> None:
    q = update.callback_query
    if q and q.message:
        try:
            await q.edit_message_text(text, reply_markup=markup, parse_mode="HTML")
            return
        except BadRequest as exc:
            if "not modified" in str(exc).lower():
                return
    await reply(update, text, reply_markup=markup)


def _nav(prefix: str, page: int, total: int) -> list[InlineKeyboardButton]:
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"{prefix}:{page - 1}"))
    if (page + 1) * PV_PAGE < total:
        nav.append(InlineKeyboardButton("التالي ➡️", callback_data=f"{prefix}:{page + 1}"))
    return nav


async def _pv_categories(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int) -> None:
    s = svc(context)
    try:
        cats = await s.catalog.categories()  # every product, visible or not
    except (G4SError, G4SUnavailable) as exc:
        log.warning("Catalog load failed: %s", exc)
        await reply(update, "تعذّر تحميل المنتجات من game4station الحين، جرّب بعد شوي.")
        return
    if not cats:
        await reply(update, "ما فيه منتجات عند المزود.")
        return
    visible = await s.runtime.visible_products()
    rows = []
    for c in cats[page * PV_PAGE:(page + 1) * PV_PAGE]:
        on = sum(1 for p in c.products if p.id in visible)
        mark = "✅" if on == len(c.products) else ("🟡" if on else "⬜")
        name = await s.runtime.category_name(c)
        rows.append([InlineKeyboardButton(f"{mark} {name[:45]} ({on}/{len(c.products)})",
                                          callback_data=f"a:pk:{c.key}:0")])
    if nav := _nav("a:pv", page, len(cats)):
        rows.append(nav)
    shown = sum(1 for c in cats for p in c.products if p.id in visible)
    text = ("🧩 <b>المنتجات المعروضة للعملاء</b>\n"
            f"المعروض الحين: {shown} منتج\n\n"
            "✅ كل القسم ظاهر  🟡 بعضه  ⬜ مخفي\nاختر القسم:")
    await _edit_or_reply(update, text, InlineKeyboardMarkup(rows))


async def _pv_category(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str,
                       page: int) -> None:
    s = svc(context)
    cat = await s.catalog.category(key)
    if cat is None:
        await _pv_categories(update, context, 0)
        return
    visible = await s.runtime.visible_products()
    rows = []
    for p in cat.products[page * PV_PAGE:(page + 1) * PV_PAGE]:
        mark = "✅" if p.id in visible else "⬜"
        min_qty = p.qty.choices[0] if p.qty.kind == "choices" else p.qty.min
        price = await s.runtime.price(p, min_qty)
        na = " ⛔" if not p.available else ""
        name = await s.runtime.product_name(p)
        fixed = await s.runtime.fixed_price(p)
        tag = " · 🎯" if fixed is not None else ""
        row = [InlineKeyboardButton(f"{mark} {name[:28]} — {s.money(price)}{tag}{na}",
                                    callback_data=f"a:pt:{key}:{page}:{p.id}")]
        if p.qty.kind == "one":
            row.append(InlineKeyboardButton("🎯", callback_data=f"a:fe:{key}:{page}:{p.id}"))
        row.append(InlineKeyboardButton("✏️", callback_data=f"a:pn:{key}:{page}:{p.id}"))
        rows.append(row)
    rows.append([InlineKeyboardButton("✅ إظهار الكل", callback_data=f"a:pa:{key}:{page}:1"),
                 InlineKeyboardButton("⬜ إخفاء الكل", callback_data=f"a:pa:{key}:{page}:0")])
    rows.append([InlineKeyboardButton("✏️ تغيير اسم القسم", callback_data=f"a:cn:{key}:{page}")])
    if nav := _nav(f"a:pk:{key}", page, len(cat.products)):
        rows.append(nav)
    rows.append([InlineKeyboardButton("🔙 الأقسام", callback_data="a:pv:0")])
    shown_name = await s.runtime.category_name(cat)
    text = f"🧩 <b>{esc(shown_name)}</b>\n"
    if shown_name != cat.name:
        text += f"(اسمه عند المزود: {esc(cat.name)})\n"
    text += ("اضغط على المنتج عشان تظهره للعملاء أو تخفيه.\n✅ ظاهر  ⬜ مخفي\n"
             "🎯 سعر ثابت للمنتج · ✏️ لتغيير اسم المنتج")
    if any(not p.available for p in cat.products):
        text += "\n⛔ غير متوفر عند المزود (ما يظهر للعملاء لين يتوفر)"
    await _edit_or_reply(update, text, InlineKeyboardMarkup(rows))


async def _pv_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str, page: int,
                     product_id: int) -> None:
    s = svc(context)
    product = await s.catalog.product(product_id)
    if product is None:
        await _pv_category(update, context, key, page)
        return
    s.runtime.invalidate()  # decide from the latest saved state, not the cache
    show = not await s.runtime.is_visible(product_id)
    await s.repo.set_products_visible([product_id], show)
    s.runtime.invalidate()
    await _audit(context, update, "product_show" if show else "product_hide",
                 f"{product_id} {product.name}")
    await _pv_category(update, context, key, page)


async def _pv_whole_category(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str,
                             page: int, show: bool) -> None:
    s = svc(context)
    cat = await s.catalog.category(key)
    if cat is None:
        await _pv_categories(update, context, 0)
        return
    await s.repo.set_products_visible([p.id for p in cat.products], show)
    s.runtime.invalidate()
    await _audit(context, update, "category_show" if show else "category_hide", cat.name)
    await _pv_category(update, context, key, page)


# ---------------------------------------------------------------------------
# Button flows: the owner taps, and types only an ID or an amount when asked.
# State lives in context.user_data (per owner, in memory):
#   owner_step = {"kind": "user_id"|"amount"|"margin"|"order", "at": t, ...}
#   owner_op   = {"id": nonce, "sign": ±1, "tg_id": int, "amount": str, "note": str}
# A money change runs only after the owner taps the confirm button carrying the
# matching nonce, and the op is removed before it runs, so a double tap can't
# apply it twice.
# ---------------------------------------------------------------------------
def _set_step(context: ContextTypes.DEFAULT_TYPE, kind: str, **data) -> None:
    context.user_data.pop("draft", None)  # drop any half-finished purchase
    context.user_data.pop("owner_op", None)
    context.user_data["owner_step"] = {"kind": kind, "at": time.monotonic(), **data}


def _get_step(context: ContextTypes.DEFAULT_TYPE) -> dict | None:
    step = context.user_data.get("owner_step")
    if step and time.monotonic() - step["at"] > STEP_TTL_SECONDS:
        context.user_data.pop("owner_step", None)
        return None
    return step


def _clear_step(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("owner_step", None)
    context.user_data.pop("owner_op", None)


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Called for free text before the customer flow. Returns True if the text
    answered an owner prompt."""
    user = update.effective_user
    if user is None or not svc(context).is_owner(user.id):
        return False
    step = _get_step(context)
    if not step:
        return False
    s = svc(context)
    text = (update.effective_message.text or "").strip()
    kind = step["kind"]

    if kind == "user_id":
        try:
            tg_id = _parse_tg_id(text)
        except ValueError:
            await reply(update, "الآيدي لازم يكون أرقام بس. أرسله مرة ثانية:",
                        reply_markup=CANCEL_MARKUP)
            return True
        target = await s.repo.get_user(tg_id)
        if target is None:
            await reply(update, "هذا العميل غير مسجّل. لازم يفتح البوت ويضغط /start أول.\n"
                                "أرسل آيدي ثاني:", reply_markup=CANCEL_MARKUP)
            return True
        if step["then"] == "manage":
            _clear_step(context)
            await _user_card(update, context, tg_id)
        else:
            await _ask_amount(update, context, step["then"], tg_id)
        return True

    if kind == "amount":
        parts = text.split(maxsplit=1)
        try:
            amount = parse_user_amount(parts[0])
        except (IndexError, InvalidAmount):
            await reply(update, "مبلغ غير صالح. اكتب رقم موجب، بحد أقصى خانتين بعد الفاصلة، "
                                "مثل <code>50</code> أو <code>12.5</code>:",
                        reply_markup=CANCEL_MARKUP)
            return True
        note = parts[1][:200] if len(parts) > 1 else ""
        if step["sign"] < 0:
            target = await s.repo.get_user(step["tg_id"])
            if target is not None and target.balance < amount:
                await reply(update, f"رصيد العميل ما يكفي، رصيده {s.money(target.balance)}.\n"
                                    "أرسل مبلغ أقل:", reply_markup=CANCEL_MARKUP)
                return True
        await _ask_confirm(update, context, step["sign"], step["tg_id"], amount, note)
        return True

    if kind == "deliver":
        if not text or len(text) > MAX_DELIVERY_TEXT:
            await reply(update, f"النص لازم يكون بين حرف و {MAX_DELIVERY_TEXT} حرف. أرسله مرة ثانية:",
                        reply_markup=CANCEL_MARKUP)
            return True
        _clear_step(context)
        await _deliver(update, context, step["uuid"], text)
        return True

    if kind == "margin":
        try:
            value = _parse_margin(text)
        except InvalidAmount:
            await reply(update, "نسبة غير صالحة. اكتب رقم من 0 إلى 500، مثل <code>12</code>:",
                        reply_markup=CANCEL_MARKUP)
            return True
        _clear_step(context)
        await _set_margin(update, context, value)
        return True

    if kind == "fixed_price":
        try:
            value = parse_user_amount(text)
            if value > MAX_FIXED_PRICE:
                raise InvalidAmount("too large")
        except InvalidAmount:
            await reply(update, "سعر غير صالح. اكتب المبلغ بالريال، مثل <code>10</code> أو "
                                "<code>4.50</code>:", reply_markup=CANCEL_MARKUP)
            return True
        _clear_step(context)
        await _set_fixed_price(update, context, step["key"], step["page"], step["product_id"], value)
        return True

    if kind == "rename":
        if text == "-":
            name = None
        elif not text or len(text) > 60 or "\n" in text:
            await reply(update, "اسم غير صالح. اكتبه في سطر واحد (حد أقصى 60 حرف):",
                        reply_markup=CANCEL_MARKUP)
            return True
        else:
            name = text
        _clear_step(context)
        await s.repo.set_display_name(step["target"], step["key"], name)
        s.runtime.invalidate()
        await _audit(context, update, f"rename_{step['target']}",
                     f"{step['original']} -> {name or '(الاسم الأصلي)'}")
        await reply(update, f"✅ تم. الاسم الجديد: <b>{esc(name)}</b>" if name
                    else f"✅ رجع الاسم الأصلي: <b>{esc(step['original'])}</b>")
        await _pv_category(update, context, step["cat"], step["page"])
        return True

    if kind == "block_player":
        if not text or len(text) > 120 or "\n" in text:
            await reply(update, "آيدي غير صالح. أرسله في سطر واحد (حد أقصى 120 حرف):",
                        reply_markup=CANCEL_MARKUP)
            return True
        _clear_step(context)
        await _block(update, context, text)
        await _blocked_list(update, context, edit=False)
        return True

    if kind == "topup_limit":
        try:
            value = parse_user_amount(text.split()[0] if text else "")
        except InvalidAmount:
            await reply(update, "مبلغ غير صالح. اكتب رقم، مثل <code>150</code>:",
                        reply_markup=CANCEL_MARKUP)
            return True
        if not await _save_limit(update, context, step["which"], value):
            return True
        _clear_step(context)
        await _payments_menu(update, context, edit=False)
        return True

    if kind == "order":
        if not UUID_RE.match(text):
            await reply(update, "رقم الطلب غير صالح. انسخه كامل من رسالة الطلب:",
                        reply_markup=CANCEL_MARKUP)
            return True
        _clear_step(context)
        await _order_card(update, context, text)
        return True

    _clear_step(context)
    return False


async def _ask_user(update: Update, context: ContextTypes.DEFAULT_TYPE, then: str) -> None:
    _set_step(context, "user_id", then=then)
    title = {"credit": "💰 شحن رصيد عميل", "debit": "➖ خصم من رصيد عميل",
             "manage": "👤 إدارة عميل"}[then]
    await reply(update, f"<b>{title}</b>\n\nأرسل آيدي العميل (أرقام).\n"
                        "العميل يلقى رقمه عنده في زر «➕ شحن الرصيد».",
                reply_markup=CANCEL_MARKUP)


async def _ask_amount(update: Update, context: ContextTypes.DEFAULT_TYPE, then: str,
                      tg_id: int) -> None:
    s = svc(context)
    target = await s.repo.get_user(tg_id)
    if target is None:
        await reply(update, "العميل غير مسجّل.")
        return
    sign = 1 if then == "credit" else -1
    _set_step(context, "amount", sign=sign, tg_id=tg_id)
    title = "💰 شحن رصيد" if sign > 0 else "➖ خصم من الرصيد"
    await reply(update, f"<b>{title}</b>\n"
                        f"العميل: {esc(target.first_name)} (<code>{tg_id}</code>)\n"
                        f"رصيده الحالي: {s.money(target.balance)}\n\n"
                        "أرسل المبلغ. وإذا تبي تضيف ملاحظة، اكتبها بعد المبلغ بمسافة، مثل:\n"
                        "<code>50 تحويل بنكي</code>",
                reply_markup=CANCEL_MARKUP)


async def _ask_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE, sign: int, tg_id: int,
                       amount: Decimal, note: str) -> None:
    s = svc(context)
    context.user_data.pop("owner_step", None)
    op_id = secrets.token_hex(4)
    context.user_data["owner_op"] = {"id": op_id, "sign": sign, "tg_id": tg_id,
                                     "amount": str(amount), "note": note}
    target = await s.repo.get_user(tg_id)
    after = (target.balance + amount * sign) if target else None
    lines = ["⚠️ <b>تأكيد " + ("الشحن" if sign > 0 else "الخصم") + "</b>",
             f"العميل: {esc(target.first_name if target else '')} (<code>{tg_id}</code>)",
             f"المبلغ: <b>{'+' if sign > 0 else '-'}{s.money(amount)}</b>"]
    if note:
        lines.append(f"ملاحظة: {esc(note)}")
    if after is not None:
        lines.append(f"الرصيد بعد العملية: {s.money(after)}")
    markup = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ تأكيد", callback_data=f"a:cf:{op_id}"),
        InlineKeyboardButton("❌ إلغاء", callback_data="a:cx"),
    ]])
    await reply(update, "\n".join(lines), reply_markup=markup)


async def _remove_buttons(update: Update) -> None:
    q = update.callback_query
    if q and q.message:
        try:
            await q.edit_message_reply_markup(None)
        except BadRequest:
            pass


async def _btn_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE, op_id: str) -> None:
    op = context.user_data.get("owner_op")
    if not op or op["id"] != op_id:
        await reply(update, "انتهت صلاحية هذي العملية، أو تنفّذت مسبقاً.")
        return
    context.user_data.pop("owner_op", None)  # before any await: a double tap finds nothing
    await _remove_buttons(update)
    await _apply_adjust(update, context, op["tg_id"], to_decimal(op["amount"]), op["sign"],
                        op["note"])


async def _btn_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE, _arg: str) -> None:
    _clear_step(context)
    await _remove_buttons(update)
    await reply(update, "تم الإلغاء.")


async def _btn_home(update: Update, context: ContextTypes.DEFAULT_TYPE, _arg: str) -> None:
    await panel(update, context)


async def _btn_help(update: Update, context: ContextTypes.DEFAULT_TYPE, _arg: str) -> None:
    await reply(update, COMMANDS_HELP)


async def _btn_user_action(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str,
                           then: str) -> None:
    try:
        tg_id = _parse_tg_id(arg)
    except ValueError:
        return
    await _ask_amount(update, context, then, tg_id)


async def _btn_toggle_ban(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str) -> None:
    s = svc(context)
    try:
        tg_id = _parse_tg_id(arg)
    except ValueError:
        return
    target = await s.repo.get_user(tg_id)
    banned = not (target.banned if target is not None else await s.repo.is_prebanned(tg_id))
    if banned and s.is_owner(tg_id):
        await reply(update, "ما تقدر تحظر مالك.")
        return
    await s.repo.set_banned(tg_id, banned)
    s.forget_user(tg_id)
    await _audit(context, update, "ban" if banned else "unban", str(tg_id))
    await _user_card(update, context, tg_id, edit=True)


async def _margin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, edit: bool) -> None:
    s = svc(context)
    current = await s.runtime.margin()
    example = sell_total(Decimal("10"), 1, current)
    buttons = [InlineKeyboardButton(("✅ " if Decimal(p) == current else "") + f"{p}%",
                                    callback_data=f"a:ms:{p}") for p in MARGIN_PRESETS]
    rows = [buttons[i:i + 4] for i in range(0, len(buttons), 4)]
    rows.append([InlineKeyboardButton("✏️ اكتب نسبة ثانية", callback_data="a:mx")])
    rows.append([InlineKeyboardButton("🔙 لوحة المالك", callback_data="a:home")])
    custom = len(await s.runtime.fixed_prices())
    text = (f"📈 <b>نسبة الربح الحالية: {current}%</b>\n"
            + (f"(ما تشمل {custom} منتج لها سعر ثابت، تعدّلها من «🎯 أسعار المنتجات»)\n"
               if custom else "")
            + "\n"
            f"مثال: منتج سعره عند المزود {s.money(Decimal('10'))} "
            f"يطلع للعميل بـ {s.money(example)}.\n\nاختر نسبة جديدة:")
    markup = InlineKeyboardMarkup(rows)
    if edit:
        await _edit_or_reply(update, text, markup)
    else:
        await reply(update, text, reply_markup=markup)


async def _btn_margin_set(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str) -> None:
    if arg not in MARGIN_PRESETS:
        return
    await _set_margin(update, context, Decimal(arg))
    await _margin_menu(update, context, edit=True)


async def _btn_margin_custom(update: Update, context: ContextTypes.DEFAULT_TYPE, _arg: str) -> None:
    _set_step(context, "margin")
    await reply(update, "اكتب نسبة الربح اللي تبيها (رقم من 0 إلى 500)، مثل <code>12</code>:",
                reply_markup=CANCEL_MARKUP)


async def _btn_order_search(update: Update, context: ContextTypes.DEFAULT_TYPE, _arg: str) -> None:
    _set_step(context, "order")
    await reply(update, "🔍 أرسل رقم الطلب. تلقاه في رسالة الطلب عند العميل («رقم الطلب»):",
                reply_markup=CANCEL_MARKUP)


async def _btn_order_info(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str) -> None:
    if UUID_RE.match(arg):
        await _order_card(update, context, arg)


async def _btn_refund_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str) -> None:
    if UUID_RE.match(arg):
        await _refund_prompt(update, context, arg)


async def _btn_recheck(update: Update, context: ContextTypes.DEFAULT_TYPE, _arg: str) -> None:
    await _recheck(update, context)


# action -> handler(update, context, arg); `arg` is the text after "a:<action>:".
# ---------------------------------------------------------------------------
# Manual orders of the owner's own products: deliver (with a text) or refund.
#   a:jo:<uuid> deliver → asks for a text   a:jd:<uuid> deliver without text
#   a:jx:<uuid> refund → asks to confirm    a:jr:<uuid> refund   a:jb:<uuid> back
# ---------------------------------------------------------------------------
MAX_DELIVERY_TEXT = 2000


async def _manual_card(s, order) -> tuple[str, InlineKeyboardMarkup]:
    customer = await s.repo.get_user_by_hash(order.user_hash)
    who = "—"
    if customer is not None:
        who = (f"{esc(customer.first_name or '-')}"
               + (f" (@{esc(customer.username)})" if customer.username else "")
               + f" · 🆔 <code>{customer.telegram_id}</code>")
    lines = ["✋ <b>طلب يدوي</b>", f"📦 {esc(order.product_name)}", f"👤 {who}"]
    for i, value in enumerate(order.params.values()):
        label = order.labels[i] if i < len(order.labels) and order.labels[i] else f"خانة {i + 1}"
        lines.append(f"📝 {esc(label)}: <code>{esc(value)}</code>")
    if order.qty > 1:
        lines.append(f"🔢 الكمية: {order.qty}")
    lines += [f"💰 {s.money(order.amount)}", f"🧾 <code>{order.uuid}</code>"]
    b = InlineKeyboardButton
    markup = InlineKeyboardMarkup([[b("✅ تم التسليم", callback_data=f"a:jo:{order.uuid}"),
                                    b("❌ استرجاع", callback_data=f"a:jx:{order.uuid}")]])
    return "\n".join(lines), markup


async def send_manual_order(app, order) -> None:
    """OrderService.notify_manual: a manual order waits for the owner."""
    s = app.bot_data["svc"]
    text, markup = await _manual_card(s, order)
    for owner_id in s.settings.owner_ids:
        try:
            await app.bot.send_message(owner_id, text, parse_mode="HTML", reply_markup=markup)
        except Exception as exc:
            log.warning("Could not tell owner %s about manual order %s: %s", owner_id, order.uuid, exc)


async def _manual_button(update: Update, context: ContextTypes.DEFAULT_TYPE, action: str, arg: str) -> None:
    s = svc(context)
    q = update.callback_query
    if not UUID_RE.match(arg or ""):
        return
    order = await s.repo.get_order(arg)
    if order is None or order.status != "manual":
        _clear_step(context)
        state = STATUS_DONE.get(order.status, "منتهي") if order else "غير موجود"
        await q.edit_message_reply_markup(None)
        await reply(update, f"هذا الطلب {state}.")
        return
    card, markup = await _manual_card(s, order)
    b = InlineKeyboardButton
    if action == "jo":
        _set_step(context, "deliver", uuid=order.uuid)
        await q.edit_message_text(
            card + "\n\n✍️ أرسل الحين النص اللي يوصل للعميل (كود، بيانات دخول، ملاحظة)، "
                   "أو اضغط «تسليم بدون نص».", parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[b("📦 تسليم بدون نص", callback_data=f"a:jd:{order.uuid}")],
                                               [b("🔙 رجوع", callback_data=f"a:jb:{order.uuid}")]]))
    elif action == "jd":
        _clear_step(context)
        await _deliver(update, context, order.uuid, "", card)
    elif action == "jx":
        _clear_step(context)
        await q.edit_message_text(
            card + f"\n\n↩️ متأكد؟ يرجع {s.money(order.amount)} لمحفظة العميل.", parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[b("↩️ نعم، استرجع", callback_data=f"a:jr:{order.uuid}")],
                                               [b("🔙 رجوع", callback_data=f"a:jb:{order.uuid}")]]))
    elif action == "jr":
        final = await s.orders.owner_refund(order.uuid)
        if final is not None:
            await s.orders.notify_user(final)
            await _audit(context, update, "own_refund", order.uuid)
        await q.edit_message_text(card + "\n\n↩️ <b>تم الاسترجاع</b>، ووصل العميل إشعار.", parse_mode="HTML")
    else:  # back
        _clear_step(context)
        await q.edit_message_text(card, parse_mode="HTML", reply_markup=markup)


STATUS_DONE = {"accept": "تم تسليمه", "reject": "مسترجع"}


async def _deliver(update: Update, context: ContextTypes.DEFAULT_TYPE, order_uuid: str, text: str,
                   card: str | None = None) -> None:
    s = svc(context)
    final = await s.orders.own_deliver(order_uuid, text)
    if final is None:
        await reply(update, "هذا الطلب منتهي مسبقاً.")
        return
    await s.orders.notify_user(final)
    await _audit(context, update, "own_deliver", order_uuid)
    done = "✅ <b>تم التسليم</b>، ووصل العميل إشعار" + ("، ومعه النص." if text else ".")
    if card is not None and update.callback_query:
        await update.callback_query.edit_message_text(card + "\n\n" + done, parse_mode="HTML")
    else:
        await reply(update, done)


_BUTTONS = {
    "jo": lambda u, c, a: _manual_button(u, c, "jo", a),
    "jd": lambda u, c, a: _manual_button(u, c, "jd", a),
    "jx": lambda u, c, a: _manual_button(u, c, "jx", a),
    "jr": lambda u, c, a: _manual_button(u, c, "jr", a),
    "jb": lambda u, c, a: _manual_button(u, c, "jb", a),
    "cr": lambda u, c, a: _ask_user(u, c, "credit"),
    "db": lambda u, c, a: _ask_user(u, c, "debit"),
    "us": lambda u, c, a: _ask_user(u, c, "manage"),
    "uc": lambda u, c, a: _btn_user_action(u, c, a, "credit"),
    "ud": lambda u, c, a: _btn_user_action(u, c, a, "debit"),
    "ub": _btn_toggle_ban,
    "cf": _btn_confirm,
    "cx": _btn_cancel,
    "home": _btn_home,
    "help": _btn_help,
    "mg": lambda u, c, a: _margin_menu(u, c, edit=False),
    "ms": _btn_margin_set,
    "mx": _btn_margin_custom,
    "od": _btn_order_search,
    "oi": _btn_order_info,
    "rq": _btn_refund_prompt,
    "rc": _btn_recheck,
    "bl": lambda u, c, a: _blocked_list(u, c, edit=False),
    "ba": lambda u, c, a: _btn_block_ask(u, c),
    "bu": lambda u, c, a: _btn_unblock(u, c, a),
    "bo": lambda u, c, a: _btn_block_from_order(u, c, a),
    "tf": lambda u, c, a: _transfers_menu(u, c, edit=True),
    "tt": lambda u, c, a: _btn_toggle_transfers(u, c),
    "tl": lambda u, c, a: _transfers_list(u, c, a, edit=True),
    "ta": lambda u, c, a: _btn_decide(u, c, a, approve=True, from_list=False),
    "tr": lambda u, c, a: _btn_decide(u, c, a, approve=False, from_list=False),
    "la": lambda u, c, a: _btn_decide(u, c, a, approve=True, from_list=True),
    "lr": lambda u, c, a: _btn_decide(u, c, a, approve=False, from_list=True),
    "st": lambda u, c, a: _send_stats(u, c),
    "cl": lambda u, c, a: _customers(u, c, a, banned=False),
    "cb": lambda u, c, a: _customers(u, c, a, banned=True),
    "cc": lambda u, c, a: _btn_customer_card(u, c, a),
    "ci": lambda u, c, a: _invoices(u, c),
    "bq": lambda u, c, a: _btn_ban_confirm(u, c, a),
    "dr": lambda u, c, a: _btn_toggle_report(u, c),
    "nc": lambda u, c, a: _name_check_menu(u, c),
    "nt": lambda u, c, a: _btn_toggle_name_check(u, c, a),
    "py": lambda u, c, a: _payments_menu(u, c, edit=True),
    "yt": lambda u, c, a: _btn_toggle_payments(u, c),
    "ym": lambda u, c, a: _limit_menu(u, c, a),
    "ys": lambda u, c, a: _btn_set_limit(u, c, a),
    "yc": lambda u, c, a: _btn_custom_limit(u, c, a),
    "yl": lambda u, c, a: _topups_list(u, c),
    "wk": lambda u, c, a: _web_action(u, c, a, approve=True),
    "wx": lambda u, c, a: _web_action(u, c, a, approve=False),
    "wl": lambda u, c, a: _web_logout_all(u, c),
}


async def _web_logout_all(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    admin = context.application.bot_data.get("admin")
    if admin is None:
        return
    count = await admin.logout_all()
    await admin.log(update.effective_user.id, "logout_all", str(count))
    await reply(update, f"🚪 انتهت كل جلسات لوحة الموقع ({count}). أي أحد داخل لازم يسجّل من جديد.")


async def _web_action(update: Update, context: ContextTypes.DEFAULT_TYPE, action_id: str,
                      approve: bool) -> None:
    """✅ / ❌ on an action asked from the owner web panel."""
    admin = context.application.bot_data.get("admin")
    if admin is None:
        return
    result = await admin.decide(action_id, update.effective_user.id, approve)
    q = update.callback_query
    try:
        await q.edit_message_text((q.message.text_html if q.message else "") + "\n\n" + esc(result),
                                  parse_mode="HTML")
    except BadRequest:
        await reply(update, esc(result))



# ---------------------------------------------------------------------------
# Blocked player IDs (the in-game ID a customer types when ordering)
# ---------------------------------------------------------------------------
BLOCK_TAG_RE = re.compile(r"^[0-9a-f]{32}$")


def _order_player_id(order) -> str:
    """The player ID of an order: `playerId`, else the first value entered."""
    return order.params.get("playerId") or next(iter(order.params.values()), "")


async def _block(update: Update, context: ContextTypes.DEFAULT_TYPE, player_id: str) -> None:
    s = svc(context)
    created = await s.repo.block_player(player_id, update.effective_user.id)
    if created:
        await _audit(context, update, "player_block", player_id, shown="")
        await reply(update, f"✅ تم حظر الآيدي <code>{esc(player_id)}</code>.\n"
                            "أي طلب عليه ينرفض قبل الخصم، ويوصلك تنبيه.")
    else:
        await reply(update, f"الآيدي <code>{esc(player_id)}</code> محظور من قبل.")


async def _blocked_list(update: Update, context: ContextTypes.DEFAULT_TYPE, edit: bool) -> None:
    s = svc(context)
    entries = await s.repo.blocked_players(limit=30)
    rows = [[InlineKeyboardButton("➕ حظر آيدي", callback_data="a:ba")]]
    rows += [[InlineKeyboardButton(f"✅ فك حظر {value[:40]}", callback_data=f"a:bu:{tag}")]
             for tag, value, _ in entries]
    rows.append([InlineKeyboardButton("🔙 لوحة المالك", callback_data="a:home")])
    if entries:
        lines = ["🚫 <b>آيديات اللاعبين المحظورة</b>", ""]
        lines += [f"• <code>{esc(value)}</code> — {when(at)}" for _, value, at in entries]
        if len(entries) == 30:
            lines.append("\n(يعرض آخر 30)")
        lines.append("\nاضغط «فك حظر» عشان ترجّع الآيدي مسموح.")
    else:
        lines = ["🚫 <b>آيديات اللاعبين المحظورة</b>", "", "ما فيه آيديات محظورة."]
    text = "\n".join(lines)
    markup = InlineKeyboardMarkup(rows)
    if edit:
        await _edit_or_reply(update, text, markup)
    else:
        await reply(update, text, reply_markup=markup)


async def _btn_block_ask(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _set_step(context, "block_player")
    await reply(update, "🚫 أرسل آيدي اللاعب اللي تبي تحظره:", reply_markup=CANCEL_MARKUP)


async def _btn_unblock(update: Update, context: ContextTypes.DEFAULT_TYPE, tag: str) -> None:
    if not BLOCK_TAG_RE.match(tag):
        return
    s = svc(context)
    value = await s.repo.unblock_player(tag)
    if value is not None:
        await _audit(context, update, "player_unblock", value, shown="")
    await _blocked_list(update, context, edit=True)


async def _btn_block_from_order(update: Update, context: ContextTypes.DEFAULT_TYPE,
                                order_uuid: str) -> None:
    if not UUID_RE.match(order_uuid):
        return
    s = svc(context)
    order = await s.repo.get_order(order_uuid)
    player_id = _order_player_id(order) if order else ""
    if not player_id:
        await reply(update, "ما لقيت آيدي لاعب في هذا الطلب.")
        return
    await _block(update, context, player_id)



async def _ask_rename(update: Update, context: ContextTypes.DEFAULT_TYPE, target: str,
                      cat_key: str, page: int, key: str) -> None:
    """Ask the owner for a new name for a category or a product."""
    s = svc(context)
    cat = await s.catalog.category(cat_key)
    if cat is None:
        await _pv_categories(update, context, 0)
        return
    if target == "category":
        original, current = cat.name, await s.runtime.category_name(cat)
    else:
        product = next((p for p in cat.products if str(p.id) == key), None)
        if product is None:
            return
        original, current = product.name, await s.runtime.product_name(product)
    _set_step(context, "rename", target=target, key=key, cat=cat_key, page=page,
              original=original)
    what = "القسم" if target == "category" else "المنتج"
    await reply(update, f"✏️ <b>تغيير اسم {what}</b>\n"
                        f"الاسم الحالي: {esc(current)}\n"
                        f"اسمه عند المزود: {esc(original)}\n\n"
                        "أرسل الاسم الجديد اللي يشوفه العملاء.\n"
                        "أو أرسل <code>-</code> عشان ترجّع اسم المزود.",
                reply_markup=CANCEL_MARKUP)



# ---------------------------------------------------------------------------
# Transfers between customers: on/off switch, requests, approve / reject
# ---------------------------------------------------------------------------
TRANSFER_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_LIST_TITLES = {"p": "⏳ التحويلات المعلّقة", "a": "✅ التحويلات المقبولة",
                "r": "❌ التحويلات المرفوضة"}


def _who(user, fallback: str = "?") -> str:
    if user is None:
        return fallback
    return f"{user.first_name or user.telegram_id} ({user.telegram_id})"


async def _parties(s, transfer):
    return (await s.repo.get_user_by_hash(transfer.from_hash),
            await s.repo.get_user_by_hash(transfer.to_hash))


def _decision_markup(transfer_id: str, prefix: str = "t") -> InlineKeyboardMarkup:
    """prefix "t": buttons on the alert message; "l": buttons inside the list."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ موافقة", callback_data=f"a:{prefix}a:{transfer_id}"),
        InlineKeyboardButton("❌ رفض", callback_data=f"a:{prefix}r:{transfer_id}"),
    ]])


async def notify_new_transfer(context: ContextTypes.DEFAULT_TYPE, transfer, from_id: int,
                              from_name: str, to_id: int, to_name: str) -> None:
    """Tell every owner about a new transfer, with approve / reject buttons."""
    await send_transfer_alert(context.bot, svc(context), transfer, from_id, from_name, to_id, to_name)


async def send_transfer_alert(bot, s, transfer, from_id: int, from_name: str, to_id: int, to_name: str,
                              where: str = "") -> None:
    """The owners' alert for a new transfer (from the bot or the website). `s`: money() and settings."""
    text = ("🔄 <b>طلب تحويل جديد</b>\n\n"
            f"من: {esc(from_name)} (<code>{from_id}</code>)\n"
            f"إلى: {esc(to_name)} (<code>{to_id}</code>)\n"
            f"المبلغ: <b>{s.money(transfer.amount)}</b>\n\n"
            "المبلغ انخصم من المرسل ومحجوز لين تقرر." + where)
    for owner_id in s.settings.owner_ids:
        try:
            await bot.send_message(owner_id, text, parse_mode="HTML", reply_markup=_decision_markup(transfer.id))
        except Exception as exc:
            log.warning("Could not alert owner %s about a transfer: %s", owner_id, exc)


async def _transfers_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, edit: bool) -> None:
    s = svc(context)
    on = await s.runtime.transfers_enabled()
    pending = await s.repo.pending_transfers(limit=100)
    cfg = s.settings
    b = InlineKeyboardButton
    text = ("🔄 <b>التحويل بين العملاء</b>\n\n"
            f"الحالة: {'🟢 شغّال' if on else '🔴 متوقف'}\n"
            f"الحدود: من {s.money(cfg.transfer_min)} إلى {s.money(cfg.transfer_max)}، "
            f"{cfg.transfers_per_day} تحويلات في اليوم لكل عميل\n"
            f"معلّقة تنتظر قرارك: {len(pending)}")
    markup = InlineKeyboardMarkup([
        [b("🔴 إيقاف التحويل" if on else "🟢 تشغيل التحويل", callback_data="a:tt")],
        [b(f"⏳ المعلّقة ({len(pending)})", callback_data="a:tl:p")],
        [b("✅ المقبولة", callback_data="a:tl:a"), b("❌ المرفوضة", callback_data="a:tl:r")],
        [b("🔙 لوحة المالك", callback_data="a:home")],
    ])
    if edit:
        await _edit_or_reply(update, text, markup)
    else:
        await reply(update, text, reply_markup=markup)


async def _btn_toggle_transfers(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    on = not await s.runtime.transfers_enabled()
    await s.repo.update_settings(transfers_enabled=on)
    s.runtime.invalidate()
    await _audit(context, update, "transfers", "on" if on else "off")
    await _transfers_menu(update, context, edit=True)


async def _transfers_list(update: Update, context: ContextTypes.DEFAULT_TYPE, kind: str,
                          edit: bool) -> None:
    if kind not in _LIST_TITLES:
        return
    s = svc(context)
    if kind == "p":
        items = await s.repo.pending_transfers(limit=30)
    else:
        items = await s.repo.recent_transfers("approved" if kind == "a" else "rejected", limit=20)
    b = InlineKeyboardButton
    lines = [f"<b>{_LIST_TITLES[kind]}</b>", ""]
    rows = []
    for t in items:
        sender, receiver = await _parties(s, t)
        stamp = when(t.created_at if kind == "p" else t.decided_at)
        lines.append(f"• {stamp} | {esc(_who(sender))} → {esc(_who(receiver))} | "
                     f"<b>{s.money(t.amount)}</b>")
        if kind == "p":
            short = (f"{(sender.first_name if sender else '?')[:12]}→"
                     f"{(receiver.first_name if receiver else '?')[:12]}")
            rows.append([b(f"✅ {s.money(t.amount)} {short}", callback_data=f"a:la:{t.id}"),
                         b("❌ رفض", callback_data=f"a:lr:{t.id}")])
    if not items:
        lines.append("ما فيه تحويلات.")
    rows.append([b("🔙 التحويلات", callback_data="a:tf")])
    text, markup = "\n".join(lines), InlineKeyboardMarkup(rows)
    if edit:
        await _edit_or_reply(update, text, markup)
    else:
        await reply(update, text, reply_markup=markup)


async def _btn_decide(update: Update, context: ContextTypes.DEFAULT_TYPE, transfer_id: str,
                      approve: bool, from_list: bool) -> None:
    if not TRANSFER_ID_RE.match(transfer_id):
        return
    s = svc(context)
    result = await s.repo.decide_transfer(transfer_id, approve, update.effective_user.id)
    if result is None:
        await reply(update, "هذا التحويل تقرر مسبقاً.")
        if from_list:
            await _transfers_list(update, context, "p", edit=True)
        return
    transfer, new_balance = result
    sender, receiver = await _parties(s, transfer)
    sender_name = sender.first_name if sender and sender.first_name else "?"
    receiver_name = receiver.first_name if receiver and receiver.first_name else "?"
    amount = s.money(transfer.amount)
    await _audit(context, update, "transfer_approve" if approve else "transfer_reject",
                 f"{_who(sender)} -> {_who(receiver)} {transfer.amount}", shown=f"{transfer_id} {transfer.amount}")
    home = InlineKeyboardMarkup([[InlineKeyboardButton("🏠 القائمة", callback_data="m:home")]])
    if approve:
        messages = [
            (receiver, "✅ تمت الموافقة على التحويل\n\n"
                       f"من: {esc(sender_name)}\n"
                       f"🆔: <code>{sender.telegram_id if sender else '?'}</code>\n"
                       f"المبلغ: {amount}\n"
                       f"رصيدك الحالي: {s.money(new_balance)}",
             InlineKeyboardMarkup([[InlineKeyboardButton("🛒 المنتجات", callback_data="m:shop"),
                                    InlineKeyboardButton("🏠 القائمة", callback_data="m:home")]])),
            (sender, f"✅ وصل تحويلك إلى {esc(receiver_name)} ({amount})\n\n"
                     "شكراً لاستخدامك خدمة التحويل 🌹", home),
        ]
    else:
        messages = [
            (sender, "❌ المالك رفض التحويل، ورجع المبلغ لمحفظتك.\n"
                     f"المبلغ: {amount}\nرصيدك الحالي: {s.money(new_balance)}", home),
            (receiver, f"❌ تم إلغاء التحويل من {esc(sender_name)}.", home),
        ]
    for user, text, markup in messages:
        if user is None:
            continue
        try:
            await context.bot.send_message(user.telegram_id, text, parse_mode="HTML",
                                           reply_markup=markup)
        except Exception as exc:
            log.info("Could not notify %s about a transfer: %s", user.telegram_id, exc)

    result_line = (f"✅ وافقت على تحويل {amount} من {esc(_who(sender))} إلى {esc(_who(receiver))}"
                   if approve else
                   f"❌ رفضت تحويل {amount} من {esc(_who(sender))}، ورجع المبلغ له.")
    if from_list:
        await reply(update, result_line)
        await _transfers_list(update, context, "p", edit=True)
    else:
        await _edit_or_reply(update, result_line, InlineKeyboardMarkup(
            [[InlineKeyboardButton("🔄 التحويلات", callback_data="a:tf")]]))


# ---------------------------------------------------------------------------
# Online payments (EdfaPay): switch, invoice limits, latest invoices
# ---------------------------------------------------------------------------
LIMIT_PRESETS = {"x": ("100", "150", "200", "300", "500"), "n": ("5", "10", "20", "30")}
LIMIT_TITLES = {"x": "📏 أعلى مبلغ للفاتورة", "n": "🔻 أقل مبلغ للفاتورة"}
LIMIT_MAX = Decimal("10000")


def _sar(amount: Decimal) -> str:
    return f"{short_amount(amount)} ر.س"


async def _payments_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, edit: bool) -> None:
    s = svc(context)
    pay = s.payments
    ready = bool(pay and pay.ready)
    on = await s.runtime.payments_enabled()
    low, high = await pay.limits() if pay else (s.settings.topup_min, s.settings.topup_max)
    if not ready:
        missing = [name for name, value in (("EDFAPAY_API_KEY", s.settings.edfapay_api_key),
                                            ("EDFAPAY_WEBHOOK_SECRET", s.settings.edfapay_webhook_secret))
                   if not value]
        status = ("⚪️ غير مربوط بعد\nأضف في Render: " + "، ".join(f"<code>{m}</code>" for m in missing)
                  if missing else "⚪️ غير مربوط بعد (البوت لازم يشتغل على Render)")
    else:
        status = "🟢 شغّال" if on else "🔴 متوقف (العملاء يشوفون الطرق اليدوية بس)"
    b = InlineKeyboardButton
    text = ("💳 <b>الدفع الإلكتروني (EdfaPay)</b>\n\n"
            f"الحالة: {status}\n"
            f"الفاتورة: من {_sar(low)} إلى {_sar(high)}\n"
            f"مدة الفاتورة: {s.settings.topup_minutes} دقيقة")
    rows = []
    if ready:
        rows.append([b("🔴 إيقاف الدفع الإلكتروني" if on else "🟢 تشغيل الدفع الإلكتروني",
                       callback_data="a:yt")])
    rows += [
        [b(f"📏 حد الفاتورة: {_sar(high)}", callback_data="a:ym:x"),
         b(f"🔻 أقل مبلغ: {_sar(low)}", callback_data="a:ym:n")],
        [b("📋 آخر الفواتير", callback_data="a:yl")],
        [b("🔙 لوحة المالك", callback_data="a:home")],
    ]
    markup = InlineKeyboardMarkup(rows)
    if edit:
        await _edit_or_reply(update, text, markup)
    else:
        await reply(update, text, reply_markup=markup)


async def _btn_toggle_payments(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    on = not await s.runtime.payments_enabled()
    await s.repo.update_settings(payments_enabled=on)
    s.runtime.invalidate()
    await _audit(context, update, "payments", "on" if on else "off")
    await _payments_menu(update, context, edit=True)


async def _limit_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, which: str) -> None:
    if which not in LIMIT_PRESETS:
        return
    s = svc(context)
    low, high = await s.runtime.topup_limits(s.settings.topup_min, s.settings.topup_max)
    current = high if which == "x" else low
    b = InlineKeyboardButton
    presets = [b(("✅ " if Decimal(v) == current else "") + _sar(Decimal(v)),
                 callback_data=f"a:ys:{which}{v}") for v in LIMIT_PRESETS[which]]
    rows = [presets[i:i + 3] for i in range(0, len(presets), 3)]
    rows.append([b("✏️ اكتب مبلغ ثاني", callback_data=f"a:yc:{which}")])
    rows.append([b("🔙 الدفع الإلكتروني", callback_data="a:py")])
    await _edit_or_reply(update, f"<b>{LIMIT_TITLES[which]}</b>\nالحالي: {_sar(current)}\n\n"
                                 "اختر مبلغ:", InlineKeyboardMarkup(rows))


async def _save_limit(update: Update, context: ContextTypes.DEFAULT_TYPE, which: str,
                      value: Decimal) -> bool:
    """Store the new limit if it makes sense; otherwise explain why and return False."""
    s = svc(context)
    low, high = await s.runtime.topup_limits(s.settings.topup_min, s.settings.topup_max)
    if value > LIMIT_MAX:
        await reply(update, f"أعلى حد ممكن {_sar(LIMIT_MAX)}.", reply_markup=CANCEL_MARKUP)
        return False
    if which == "x" and value < low:
        await reply(update, f"حد الفاتورة لازم يكون {_sar(low)} أو أكثر (أقل مبلغ حالياً).",
                    reply_markup=CANCEL_MARKUP)
        return False
    if which == "n" and value > high:
        await reply(update, f"أقل مبلغ لازم يكون {_sar(high)} أو أقل (حد الفاتورة حالياً).",
                    reply_markup=CANCEL_MARKUP)
        return False
    field = "topup_max" if which == "x" else "topup_min"
    await s.repo.update_settings(**{field: str(value)})
    s.runtime.invalidate()
    await _audit(context, update, field, str(value))
    await reply(update, f"✅ {LIMIT_TITLES[which]}: <b>{_sar(value)}</b>")
    return True


async def _btn_set_limit(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str) -> None:
    which, value = arg[:1], arg[1:]
    if which not in LIMIT_PRESETS or value not in LIMIT_PRESETS[which]:
        return
    if await _save_limit(update, context, which, Decimal(value)):
        await _payments_menu(update, context, edit=True)


async def _btn_custom_limit(update: Update, context: ContextTypes.DEFAULT_TYPE, which: str) -> None:
    if which not in LIMIT_PRESETS:
        return
    _set_step(context, "topup_limit", which=which)
    await reply(update, f"<b>{LIMIT_TITLES[which]}</b>\nاكتب المبلغ بالريال، مثل <code>150</code>:",
                reply_markup=CANCEL_MARKUP)


async def _topups_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    items = await s.repo.recent_topups(limit=20)
    now = utcnow()
    lines = ["📋 <b>آخر فواتير الشحن الإلكتروني</b>", ""]
    for t in items:
        user = await s.repo.get_user_by_hash(t.user_hash)
        state = ("✅ مدفوعة" if t.status == "paid" else
                 "⌛ منتهية" if t.expired(now) else "⏳ بانتظار الدفع")
        lines.append(f"• {when(t.created_at)} | {esc(_who(user))} | <b>{_sar(t.amount)}</b> | {state}")
    if not items:
        lines.append("ما فيه فواتير للحين.")
    await _edit_or_reply(update, "\n".join(lines), InlineKeyboardMarkup(
        [[InlineKeyboardButton("🔙 الدفع الإلكتروني", callback_data="a:py")]]))


# ---------------------------------------------------------------------------
# Player-name lookup (PUBG): which categories show the name at confirmation
# ---------------------------------------------------------------------------
async def _name_check_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    try:
        cats = [c for c in await s.catalog.categories(await s.runtime.visible_products())
                if not all(is_own_id(p.id) for p in c.products)]  # the provider's games only
    except (G4SError, G4SUnavailable) as exc:
        await reply(update, f"تعذّر تحميل الأقسام: {esc(exc)}")
        return
    b = InlineKeyboardButton
    rows = []
    for cat in cats[:40]:
        on = await s.runtime.name_check(cat.key)
        name = await s.runtime.category_name(cat)
        rows.append([b(f"{'✅' if on else '❌'} {name[:45]}", callback_data=f"a:nt:{cat.key}")])
    rows.append([b("🔙 لوحة المالك", callback_data="a:home")])
    text = ("🔍 <b>تحقق من اسم اللاعب (ببجي)</b>\n\n"
            "في الأقسام ✅:\n"
            "• في الموقع، تحت خانة الآيدي زر «تحقق من الاسم» للعميل المسجّل دخول، وهو الوحيد اللي يسأل المزود في الموقع. "
            "اللي تحقق يشوف الاسم في السلة وصفحة الدفع، وينحفظ مع طلبه.\n"
            "• في البوت يطلع اسم اللاعب في تأكيد الطلب.\n\n"
            "الحماية:\n"
            "• نحفظ الاسم 24 ساعة، ونفس الآيدي ما نسأل عنه المزود مرة ثانية.\n"
            "• كل عميل 10 أسئلة للمزود بالساعة (الزر والبوت مع بعض)، ولو طلع له 5 آيديات بدون لاعب يوقف له ساعة وتوصلك رسالة.\n"
            "• اللي مو مسجّل دخول ما نسأل المزود عشانه.\n"
            "• الموقع كله ما يتعدى 30 سؤال بالدقيقة و300 بالساعة.\n\n"
            "فعّله لأقسام ببجي بس. إذا ما لقينا الاسم، يكمّل الطلب بدونه.\n\n"
            "اضغط على القسم للتشغيل أو الإيقاف:")
    if not cats:
        text = "ما فيه أقسام معروضة للعملاء. شغّل منتجات من «🧩 المنتجات المعروضة» أول."
    await _edit_or_reply(update, text, InlineKeyboardMarkup(rows))


async def _btn_toggle_name_check(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str) -> None:
    if not CAT_KEY_RE.match(key):
        return
    s = svc(context)
    on = await s.repo.toggle_name_check(key)
    s.runtime.invalidate()
    await _audit(context, update, "name_check", f"{key} {'on' if on else 'off'}")
    await _name_check_menu(update, context)


# ---------------------------------------------------------------------------
# Fixed prices (rich message): a product sold one at a time can have a fixed
# customer price; everything else follows the general margin.
# ---------------------------------------------------------------------------
async def _show_rich(update: Update, context: ContextTypes.DEFAULT_TYPE, rich_html: str,
                     plain_html: str, markup: InlineKeyboardMarkup, edit: bool) -> None:
    q = update.callback_query
    if edit and q and q.message and await edit_rich(context.bot, q.message.chat_id,
                                                    q.message.message_id, rich_html, markup):
        return
    await send_rich(context.bot, update.effective_chat.id, rich_html, plain_html, markup)


async def _fp_categories(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int) -> None:
    s = svc(context)
    cats = await s.catalog.categories()  # every product, shown or not
    named = sorted([(await s.runtime.category_name(c), c) for c in cats], key=lambda nc: nc[0])
    prices = await s.runtime.fixed_prices()
    losing = await s.runtime.losing_ids(await s.catalog.all_products())
    chunk = named[page * PV_PAGE:(page + 1) * PV_PAGE]
    rows_html, plain, buttons = [], ["🎯 <b>أسعار المنتجات</b>", ""], []
    for i, (name, c) in enumerate(chunk, page * PV_PAGE + 1):
        fixed = sum(1 for p in c.products if p.id in prices and p.qty.kind == "one")
        stopped = sum(1 for p in c.products if p.id in losing)
        rows_html.append([str(i), esc(name), str(len(c.products)), str(fixed),
                          f"⛔ {stopped}" if stopped else "—"])
        plain.append(f"{i}. {esc(name)} — {len(c.products)} منتج · 🎯 {fixed}"
                     + (f" · ⛔ {stopped}" if stopped else ""))
        buttons.append([InlineKeyboardButton(f"{'⛔ ' if stopped else ''}{name[:40]}",
                                             callback_data=f"a:fk:{c.key}:0")])
    margin = await s.runtime.margin()
    rich = (f"<h2>🎯 أسعار المنتجات</h2><p>النسبة الدائمة: <b>{margin}%</b> · "
            f"منتجات بسعر ثابت: <b>{len(prices)}</b> · المبالغ بـ {esc(s.settings.currency_symbol)}</p>"
            + table(["#", "القسم", "المنتجات", "🎯 ثابت", "متوقف"], rows_html)
            + "<footer>اختر القسم من الأزرار تحت</footer>")
    if nav := _nav("a:fp", page, len(named)):
        buttons.append(nav)
    buttons.append([InlineKeyboardButton("🔙 لوحة المالك", callback_data="a:home")])
    await _show_rich(update, context, rich, "\n".join(plain), InlineKeyboardMarkup(buttons),
                     edit=True)


async def _fp_category(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str, page: int,
                       edit: bool) -> None:
    s = svc(context)
    cat = await s.catalog.category(key)
    if cat is None:
        await _fp_categories(update, context, 0)
        return
    visible = await s.runtime.visible_products()
    margin = await s.runtime.margin()
    rows_html, plain, buttons = [], [], []
    for p in cat.products[page * FP_PAGE:(page + 1) * FP_PAGE]:
        qty = p.qty.choices[0] if p.qty.kind == "choices" else p.qty.min
        name = await s.runtime.product_name(p)
        cost = p.price * qty
        sell = await s.runtime.price(p, qty)
        fixed = await s.runtime.fixed_price(p)
        if await s.runtime.losing(p):
            kind = "⛔ متوقف (خسارة)"
        elif fixed is not None:
            kind = "🎯 ثابت"
        elif p.qty.kind == "one":
            kind = f"٪ {margin}%"
        else:
            kind = f"٪ {margin}% (كمية)"
        hidden = "" if p.id in visible else " (مخفي)"
        profit = sell - cost
        rows_html.append([esc(name[:40]) + hidden, f"{cost.quantize(Decimal('0.001'))}",
                          s.money(sell), f"{profit.quantize(Decimal('0.01'))}", kind])
        plain.append(f"• {esc(name[:40])}{hidden} — التكلفة {cost.quantize(Decimal('0.001'))} · "
                     f"البيع {s.money(sell)} · {kind}")
        if p.qty.kind == "one":
            buttons.append(InlineKeyboardButton(f"✏️ {name[:24]}", callback_data=f"a:fe:{key}:{page}:{p.id}"))
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    if nav := _nav_size(f"a:fk:{key}", page, len(cat.products), FP_PAGE):
        rows.append(nav)
    rows.append([InlineKeyboardButton("🔙 الأقسام", callback_data="a:fp:0"),
                 InlineKeyboardButton("🏠 لوحة المالك", callback_data="a:home")])
    shown_name = await s.runtime.category_name(cat)
    rich = (f"<h2>🎯 أسعار: {esc(shown_name)}</h2><p>النسبة الدائمة: <b>{margin}%</b> · "
            f"المبالغ بـ {esc(s.settings.currency_symbol)}</p>"
            + table(["المنتج", "التكلفة", "سعر البيع", "ربحك", "النوع"], rows_html)
            + "<p>🎯 ثابت: سعر انت حددته · ٪: من النسبة الدائمة · "
              "⛔ متوقف: السعر الثابت أقل من تكلفة المزود، ما يظهر للعملاء</p>"
            + "<footer>✏️ اضغط على المنتج تحت عشان تحط له سعر ثابت. "
              "المنتجات اللي فيها كمية تبقى على النسبة.</footer>")
    plain_html = "\n".join([f"🎯 <b>أسعار: {esc(shown_name)}</b> (النسبة الدائمة {margin}%)", ""] + plain)
    await _show_rich(update, context, rich, plain_html, InlineKeyboardMarkup(rows), edit=edit)


def _nav_size(prefix: str, page: int, total: int, size: int) -> list[InlineKeyboardButton]:
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"{prefix}:{page - 1}"))
    if (page + 1) * size < total:
        nav.append(InlineKeyboardButton("التالي ➡️", callback_data=f"{prefix}:{page + 1}"))
    return nav


async def _fp_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str, page: int,
                     product_id: int) -> None:
    s = svc(context)
    p = await s.catalog.product(product_id)
    if p is None or p.qty.kind != "one":
        await reply(update, "هذا المنتج فيه كمية، فسعره يمشي على النسبة الدائمة.")
        return
    fixed = await s.runtime.fixed_price(p)
    now = (f"{s.money(fixed)} 🎯 ثابت" if fixed is not None
           else f"{s.money(await s.runtime.price(p, 1))} (النسبة الدائمة {await s.runtime.margin()}%)")
    _set_step(context, "fixed_price", key=key, page=page, product_id=product_id)
    rows = []
    if fixed is not None:
        rows.append([InlineKeyboardButton("↩️ رجوع للنسبة الدائمة",
                                          callback_data=f"a:fr:{key}:{page}:{product_id}")])
    rows.append([InlineKeyboardButton("❌ إلغاء", callback_data="a:cx")])
    await reply(update, f"🎯 <b>{esc(await s.runtime.product_name(p))}</b>\n\n"
                        f"تكلفة المزود: {p.price}\n"
                        f"السعر الحالي: {now}\n\n"
                        "اكتب سعر البيع الثابت بالريال، مثل <code>10</code> أو <code>4.50</code>:",
                reply_markup=InlineKeyboardMarkup(rows))


async def _set_fixed_price(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str, page: int,
                           product_id: int, value: Decimal | None) -> None:
    s = svc(context)
    p = await s.catalog.product(product_id)
    if p is None or p.qty.kind != "one":
        return
    _clear_step(context)
    await s.repo.set_product_price(product_id, value)
    s.runtime.invalidate()
    s.runtime.losing_reported.pop(product_id, None)
    name = await s.runtime.product_name(p)
    await _audit(context, update, "fixed_price",
                 f"{product_id} {p.name} -> {value if value is not None else 'النسبة الدائمة'}")
    if value is None:
        text = (f"↩️ <b>{esc(name)}</b> رجع للنسبة الدائمة ({await s.runtime.margin()}%).\n"
                f"سعره الحين: {s.money(await s.runtime.price(p, 1))}")
    else:
        text = (f"✅ سعر <b>{esc(name)}</b> صار {s.money(value)} ثابت.\n"
                f"ربحك فيه: {s.money(value - p.price)}")
        if p.price > value:
            s.runtime.losing_reported[product_id] = p.price  # he knows: no alert for this cost
            text += (f"\n\n⚠️ السعر أقل من تكلفة المزود ({p.price})، "
                     "فالمنتج متوقف عن البيع لين ترفع السعر.")
    if update.callback_query:
        await _remove_buttons(update)
    await reply(update, text)
    await _fp_category(update, context, key, page, edit=False)


# ---------------------------------------------------------------------------
# Statistics (rich message) and the nightly report switch
# ---------------------------------------------------------------------------
async def _send_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    rich_html, plain_html = await build_stats(s.repo, s.settings.currency_symbol)
    await send_rich(context.bot, update.effective_chat.id, rich_html, plain_html,
                    stats_markup(await s.runtime.daily_report()))


@owner_only
async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send_stats(update, context)


async def _btn_toggle_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    on = not await s.runtime.daily_report()
    await s.repo.update_settings(daily_report=on)
    s.runtime.invalidate()
    await _audit(context, update, "daily_report", "on" if on else "off")
    try:
        await update.callback_query.edit_message_reply_markup(stats_markup(on))
    except BadRequest:
        pass
    await reply(update, "📩 التقرير اليومي " + ("🟢 شغّال، يوصلك كل يوم الساعة 12 بالليل."
                                              if on else "🔴 متوقف."))


# ---------------------------------------------------------------------------
# Customer list and banned list (rich messages, read-only)
# ---------------------------------------------------------------------------
async def _customers(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str,
                     banned: bool) -> None:
    s = svc(context)
    page = int(arg) if arg.isdigit() else 0
    if banned:
        rich_html, plain_html, markup = await banned_page(s.repo, page, s.settings.currency_symbol)
        plain_markup = markup
    else:
        owners = s.settings.owner_ids
        rich_html, plain_html, markup = await customers_page(s.repo, page, s.settings.currency_symbol,
                                                             owner_ids=owners)
        plain_markup = plain_card_buttons(markup, await page_users(s.repo, page, owners))
    q = update.callback_query
    # Replace the tapped message in place (page turns); if Telegram refuses,
    # send the list as a new message.
    if q and q.message and await edit_rich(context.bot, q.message.chat_id, q.message.message_id,
                                           rich_html, markup):
        return
    await send_rich(context.bot, update.effective_chat.id, rich_html, plain_html, markup,
                    fallback_markup=plain_markup)


async def _invoices(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Top 10 customers by top-up invoices (rich message, read-only)."""
    s = svc(context)
    rich_html, plain_html, markup, listed = await invoices_page(
        s.repo, s.settings.currency_symbol, owner_ids=s.settings.owner_ids)
    q = update.callback_query
    if q and q.message and await edit_rich(context.bot, q.message.chat_id, q.message.message_id,
                                           rich_html, markup):
        return
    await send_rich(context.bot, update.effective_chat.id, rich_html, plain_html, markup,
                    fallback_markup=plain_card_buttons(markup, listed))


async def _btn_customer_card(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str) -> None:
    try:
        tg_id = _parse_tg_id(arg)
    except ValueError:
        return
    await _user_card(update, context, tg_id)


async def _btn_ban_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE, arg: str) -> None:
    s = svc(context)
    try:
        tg_id = _parse_tg_id(arg)
    except ValueError:
        return
    target = await s.repo.get_user(tg_id)
    if target is None:
        await reply(update, "العميل غير مسجّل.")
        return
    if target.banned:
        await reply(update, "هذا العميل محظور من قبل.")
        return
    b = InlineKeyboardButton
    await reply(update, f"⚠️ <b>تأكيد الحظر</b>\n\n{esc(target.first_name or '')} "
                        f"(<code>{tg_id}</code>)\nبعد الحظر ما يقدر يستخدم البوت.",
                reply_markup=InlineKeyboardMarkup([[
                    b("🚫 تأكيد الحظر", callback_data=f"a:ub:{tg_id}"),
                    b("❌ إلغاء", callback_data="a:cx")]]))
