"""⭐ Rating a completed order from the bot (the rules are in ratings.py).

The stars sit under the message of a completed order: tap a number, then «إرسال» (a rating is
final, so it takes two taps). With 3 stars or less the bot offers a note that only the owner reads;
the next text message is that note.

    rt:<order>:<n>   picked n stars: ask to send
    rb:<order>       back to the stars
    rs:<order>:<n>   send n stars (final)
    rv:<n>           the row that shows the rating once sent
    rn:<order>       write a note about it (3 stars or less, once)
"""
from __future__ import annotations

import logging
import time

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from ..ratings import NOTE_MAX, NOTE_UPTO, RateError, clean_note, stars_text
from .common import HOME_ROW, home_markup, reply, svc

log = logging.getLogger(__name__)

RATE_ASK = "⭐ كيف كانت تجربتك؟ قيّم طلبك من الأزرار تحت:"
NOTE_TTL = 600  # seconds the bot waits for the note
_OURS = ("rt:", "rb:", "rs:", "rv:")


def star_row(order_uuid: str) -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton(f"{n}⭐", callback_data=f"rt:{order_uuid}:{n}") for n in range(1, 6)]


def rate_rows(order) -> list[list[InlineKeyboardButton]]:
    """Rows for the message of an order: the stars while it can be rated, its stars once rated."""
    if order.status != "accept":
        return []
    if order.rating:
        return [_done_row(order.rating)]
    return [star_row(order.uuid)]


def rate_line(order) -> str:
    """The line under an order's text: ask for a rating, or show the one given."""
    if order.status != "accept":
        return ""
    return f"\n\n⭐ تقييمك: {stars_text(order.rating)}" if order.rating else f"\n\n{RATE_ASK}"


def _done_row(n: int) -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton(f"✅ تقييمك {n}⭐", callback_data=f"rv:{n}")]


def _others(q) -> list[list[InlineKeyboardButton]]:
    """The message's other buttons (home, back…), without the rating rows."""
    markup = getattr(q.message, "reply_markup", None) if q.message else None
    rows = []
    for row in (markup.inline_keyboard if markup else ()):
        kept = [b for b in row if not (b.callback_data or "").startswith(_OURS)]
        if kept:
            rows.append(kept)
    return rows or [HOME_ROW]


async def _put(q, top: list[list[InlineKeyboardButton]], done: int = 0) -> None:
    """Put these rows above the message's other buttons; with done, the text shows the stars too."""
    markup = InlineKeyboardMarkup([*top, *_others(q)])
    try:
        text = getattr(q.message, "text", None) if q.message else None
        if done and text:
            html = q.message.text_html
            line = f"⭐ تقييمك: {stars_text(done)}"
            html = html[: -len(RATE_ASK)] + line if html.endswith(RATE_ASK) else f"{html}\n\n{line}"
            await q.edit_message_text(html, parse_mode="HTML", reply_markup=markup)
        else:
            await q.edit_message_reply_markup(markup)
    except BadRequest as exc:
        if "not modified" not in str(exc).lower():
            log.info("Could not update a rating message: %s", exc)


async def _mine(update: Update, context: ContextTypes.DEFAULT_TYPE, order_uuid: str):
    """The order if it is this customer's, else None (and they are told)."""
    s = svc(context)
    order = await s.repo.get_order(order_uuid)
    if order is None or order.user_hash != s.repo.user_hash(update.effective_user.id):
        await update.callback_query.answer("الطلب غير موجود.", show_alert=True)
        return None
    return order


async def rate_pick(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    _, order_uuid, n = q.data.split(":")
    order = await _mine(update, context, order_uuid)
    if order is None:
        return
    if order.rating:
        await q.answer("قيّمت هذا الطلب قبل، والتقييم ما يتغيّر.", show_alert=True)
        await _put(q, [_done_row(order.rating)], done=order.rating)
        return
    if order.status != "accept":
        await q.answer(RateError.TEXT["not_done"], show_alert=True)
        return
    await q.answer("التقييم نهائي بعد الإرسال")
    await _put(q, [[InlineKeyboardButton(f"✅ إرسال {n}⭐", callback_data=f"rs:{order_uuid}:{n}"),
                    InlineKeyboardButton("↩️ تغيير", callback_data=f"rb:{order_uuid}")]])


async def rate_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    order = await _mine(update, context, q.data.split(":", 1)[1])
    if order is None:
        return
    await q.answer()
    await _put(q, rate_rows(order))


async def rate_send(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    q = update.callback_query
    _, order_uuid, n = q.data.split(":")
    stars = int(n)
    try:
        await s.orders.ratings.rate(order_uuid, s.repo.user_hash(update.effective_user.id), stars)
    except RateError as exc:
        await q.answer(str(exc), show_alert=True)
        if exc.code == "already":
            order = await s.repo.get_order(order_uuid)
            if order is not None and order.rating:
                await _put(q, [_done_row(order.rating)], done=order.rating)
        return
    await s.repo.log_user(update.effective_user.id, "rated_order", str(stars))
    await q.answer("شكراً على تقييمك 🌟")
    await _put(q, [_done_row(stars)], done=stars)
    if stars <= NOTE_UPTO:
        await reply(update, "وصلنا تقييمك، وآسفين إن التجربة ما كانت مثل ما تبي 🙏\n"
                            "تقدر تكتب لنا وش صار عشان نحسّنها. الملاحظة اختيارية، ويشوفها صاحب المتجر بس.",
                    reply_markup=home_markup([InlineKeyboardButton("📝 اكتب ملاحظة", callback_data=f"rn:{order_uuid}")]))


async def rate_view(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer(f"قيّمت هذا الطلب {q.data.split(':', 1)[1]} من 5، شكراً لك 🤍")


async def rate_note(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    s = svc(context)
    q = update.callback_query
    order_uuid = q.data.split(":", 1)[1]
    mine = await s.orders.ratings.mine(order_uuid, s.repo.user_hash(update.effective_user.id))
    if mine is None or mine["stars"] > NOTE_UPTO:
        await q.answer("ما فيه تقييم تكتب عنه ملاحظة.", show_alert=True)
        return
    if mine["noted"]:
        await q.answer("وصلتنا ملاحظتك على هذا الطلب، شكراً لك.", show_alert=True)
        return
    await q.answer()
    for key in ("draft", "xfer", "xfer_op"):  # the next message is the note, not an answer to those
        context.user_data.pop(key, None)
    context.user_data["rate_note"] = {"uuid": order_uuid, "at": time.monotonic()}
    await reply(update, f"📝 اكتب ملاحظتك في رسالة وحدة (حد أقصى {NOTE_MAX} حرف):",
                reply_markup=home_markup())


def clear_note(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("rate_note", None)


async def note_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """The note the customer was asked for. Returns True if the text was one."""
    step = context.user_data.get("rate_note")
    if not step:
        return False
    if time.monotonic() - step["at"] > NOTE_TTL:
        clear_note(context)
        return False
    s = svc(context)
    text = update.effective_message.text or ""
    if len(text) > NOTE_MAX:
        await reply(update, f"الملاحظة طويلة، اختصرها في {NOTE_MAX} حرف وأرسلها مرة ثانية:")
        return True
    clear_note(context)
    if not clean_note(text):
        await reply(update, "الملاحظة فاضية، ما انحفظ شي.", reply_markup=home_markup())
        return True
    ok = await s.orders.ratings.add_note(step["uuid"], s.repo.user_hash(update.effective_user.id), text)
    await reply(update, "✅ وصلت ملاحظتك لصاحب المتجر، شكراً لك." if ok
                else "ما قدرنا نحفظ الملاحظة، يمكن انكتبت قبل.", reply_markup=home_markup())
    return True
