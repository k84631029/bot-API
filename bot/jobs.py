"""Background jobs and notifications."""
from __future__ import annotations

import logging
import time
from datetime import timedelta

from telegram.ext import Application, ContextTypes

from .g4s import G4SError, G4SUnavailable
from .handlers.common import Services, home_markup, order_text
from .handlers.rate import rate_line, rate_rows
from .repo import Order
from .rich import send_rich
from .stats import build_report

log = logging.getLogger(__name__)
LOW_BALANCE_REPEAT_SECONDS = 6 * 3600


def make_notifiers(app: Application):
    async def notify_user(order: Order) -> None:
        s: Services = app.bot_data["svc"]
        user = await s.repo.get_user_by_hash(order.user_hash)
        if user is None:
            return
        head = ("✅ اكتمل طلبك" if order.status == "accept"
                else "❌ الطلب انرفض، ورجع المبلغ لمحفظتك.")
        try:  # a completed order carries the stars to rate it (handlers/rate.py)
            await app.bot.send_message(user.telegram_id,
                                       f"{head}\n\n{order_text(order, s, detailed=True)}{rate_line(order)}",
                                       parse_mode="HTML", reply_markup=home_markup(*rate_rows(order)))
        except Exception as exc:
            log.info("Could not notify user about %s: %s", order.uuid, exc)
        quick = app.bot_data.get("quick")
        if quick is not None:  # a /pu quick charge: tell the chat too
            await quick.finished(order)

    async def alert_owner(text: str) -> None:
        s: Services = app.bot_data["svc"]
        for owner_id in s.settings.owner_ids:
            try:
                await app.bot.send_message(owner_id, text)
            except Exception as exc:
                log.warning("Could not alert owner %s: %s", owner_id, exc)

    return notify_user, alert_owner


async def reconcile_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    s: Services = context.application.bot_data["svc"]
    try:
        done = await s.orders.reconcile()
        if done:
            log.info("Reconciled %d orders", done)
    except Exception:
        log.exception("Reconcile job failed")


async def provider_balance_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    s: Services = context.application.bot_data["svc"]
    state = context.application.bot_data.setdefault("low_balance_alert_at", 0.0)
    try:
        balance, _ = await s.api.profile()
    except G4SError as exc:
        await s.orders.alert_owner(f"⚠️ فشل الاتصال بـ game4station: [{exc.code}] {exc.msg}")
        return
    except G4SUnavailable as exc:
        log.warning("Provider balance check failed: %s", exc)
        return
    if balance < s.settings.low_provider_balance:
        if time.monotonic() - state > LOW_BALANCE_REPEAT_SECONDS or state == 0.0:
            context.application.bot_data["low_balance_alert_at"] = time.monotonic()
            await s.orders.alert_owner(
                f"⚠️ رصيدك عند game4station قليل: {balance}\n"
                f"(الحد: {s.settings.low_provider_balance}). اشحن عشان ما تتوقف الطلبات.")
    else:
        context.application.bot_data["low_balance_alert_at"] = 0.0


async def cleanup_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    s: Services = context.application.bot_data["svc"]
    s.action_limiter.cleanup()
    s.order_limiter.cleanup()
    now = time.monotonic()
    for key in [k for k, (exp, _) in s.user_cache.items() if exp < now]:
        s.user_cache.pop(key, None)


async def redeem_follow_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """«شحن أكواد UC»: results nobody waited for on the page, and the tries again that are due."""
    redeem = context.application.bot_data.get("redeem")
    if redeem is None:
        return
    try:
        await redeem.follow()
    except Exception:
        log.exception("Redeem follow-up job failed")


async def verify_log_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """The receipt-check log keeps the owner's days only (receipts.py)."""
    s: Services = context.application.bot_data["svc"]
    try:
        lines, counters = await s.orders.receipts.prune()
        if lines or counters:
            log.info("Receipt checks cleaned: %d log lines, %d counters", lines, counters)
    except Exception:
        log.exception("Receipt-check cleanup failed")


async def delivery_times_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """How long each pack takes to arrive, from the orders completed since the last time (delivery.py)."""
    s: Services = context.application.bot_data["svc"]
    try:
        await s.orders.times.refresh()
    except Exception:
        log.exception("Delivery times job failed")


async def price_guard_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Fixed prices below the provider's cost: stop selling and tell the owner."""
    s: Services = context.application.bot_data["svc"]
    try:
        await s.orders.check_prices()
    except (G4SError, G4SUnavailable) as exc:
        log.warning("Price check skipped: %s", exc)
    except Exception:
        log.exception("Price check failed")


async def payment_status_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Open invoices: EdfaPay is asked whether they were paid."""
    s: Services = context.application.bot_data["svc"]
    if not (s.payments and s.payments.ready):
        return
    try:  # a paid invoice whose notice is late or lost: EdfaPay is asked directly
        await s.payments.confirm_open()
    except Exception:
        log.exception("Payment status check failed")


CATCH_UP = timedelta(hours=48)


async def missed_payments_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Right after a start, then every few hours: invoices from the last two days that
    a customer paid while their notice never reached us (the service was down, or
    EdfaPay's notice got lost) and that ran out before the minute job could ask."""
    s: Services = context.application.bot_data["svc"]
    if not (s.payments and s.payments.ready):
        return
    try:
        found = await s.payments.confirm_open(back=CATCH_UP)
    except Exception:
        log.exception("Missed payments check failed")
        return
    if found:
        log.warning("Missed payments check: %s paid invoice(s) applied late", found)


async def daily_report_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Just after midnight (Riyadh): yesterday's numbers to every owner."""
    s: Services = context.application.bot_data["svc"]
    try:
        if not await s.runtime.daily_report():
            return
        rich_html, plain_html = await build_report(s.repo, s.settings.currency_symbol)
    except Exception:
        log.exception("Daily report failed")
        return
    for owner_id in s.settings.owner_ids:
        try:
            await send_rich(context.bot, owner_id, rich_html, plain_html)
        except Exception as exc:
            log.warning("Could not send the daily report to %s: %s", owner_id, exc)
