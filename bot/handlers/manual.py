"""The owner's answer to a customer's transfer (manualpay.py): the buttons under its picture."""
from __future__ import annotations

import logging

from telegram import InlineKeyboardButton, Update
from telegram.ext import ContextTypes

from .common import esc, home_markup, support_url, svc
from .owner import _audit, owner_only

log = logging.getLogger(__name__)


@owner_only
async def decide(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    _, action, rid = q.data.split(":")
    approve = action == "a"
    shop = context.application.bot_data.get("shop")
    result = await shop.manual.decide(rid, approve, update.effective_user.id) if shop else None
    if result is None:
        request = await shop.manual.get(rid) if shop else None
        state = {"approved": "انقبل وانضاف الرصيد", "rejected": "انرفض"}.get(request.status if request else "")
        await q.answer(f"تقرر من قبل: {state}" if state else "هذا الطلب مو موجود", show_alert=True)
        return await _close(q, ("✅ " if request.status == "approved" else "❌ ") + state) if state else None
    request, balance = result
    s = svc(context)
    amount = s.money(request.amount)
    await q.answer("انضاف الرصيد ✅" if approve else "انرفض الطلب")
    await _audit(context, update, "manual_topup_ok" if approve else "manual_topup_no", f"{request.way} {request.amount} {rid}")
    await _close(q, f"✅ <b>انقبل وانضاف {amount}</b>" if approve else "❌ <b>انرفض</b>")
    user = await s.repo.get_user_by_hash(request.user_hash)
    if user is None:
        return
    if approve:
        text = (f"✅ <b>انضاف رصيدك</b>\n\nالمبلغ: {amount}\nالطريقة: {esc(request.title)}\n"
                f"رصيدك الحالي: {s.money(balance)}")
        markup = home_markup([InlineKeyboardButton("🛒 المنتجات", callback_data="m:shop")])
    else:
        text = (f"❌ <b>ما قدرنا نأكد تحويلك</b>\n\nالمبلغ: {amount}\nالطريقة: {esc(request.title)}\n"
                "ما انضاف رصيد. لو حوّلت فعلاً تواصل مع الدعم وأرسل لهم إثبات التحويل.")
        link = support_url(s.settings.support_contact)
        markup = home_markup(*([[InlineKeyboardButton("🎧 الدعم", url=link)]] if link else []))
    try:
        await context.bot.send_message(user.telegram_id, text, parse_mode="HTML", reply_markup=markup)
    except Exception as exc:
        log.info("Could not tell a customer about a transfer: %s", type(exc).__name__)


async def _close(q, state: str) -> None:
    """The picture keeps its details, says what was decided, and loses its buttons."""
    try:
        await q.edit_message_caption(f"{q.message.caption_html or ''}\n\n{state}", parse_mode="HTML")
    except Exception as exc:
        log.info("Could not update a transfer's message: %s", type(exc).__name__)
