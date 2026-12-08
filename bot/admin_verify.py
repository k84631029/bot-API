"""Owner panel: 🧾 checking receipts (receipts.py). On or off, how long a receipt
can be checked, how many wrong numbers a visitor may try, a receipt by its number
(with who paid, which the public page never shows), the visitors refused right now,
and 📜 the log of every check, on its own page."""
from __future__ import annotations

from . import admin_pages as A
from .admin_web import _Admin
from .receipts import BOUNDS, RESULTS, clean_number, clean_tg, fmt
from .shop_pages import esc, receipt_facts, when
from .shop_web import _params_of

HOME, LOG = "/admin/verify", "/admin/verify/log"


def _num(name: str, label: str, value: int) -> str:
    low, high = BOUNDS[name]
    return A.field(name, f"{label} ({low} إلى {high})", value=str(value), inputmode="numeric", ltr=True)


class _Verify(_Admin):
    @property
    def receipts(self):
        return self.s.orders.receipts

    @property
    def shop(self):
        return self.s.app.bot_data.get("shop")


class VerifyPage(_Verify):
    async def get(self) -> None:
        st = await self.receipts.settings(fresh=True)
        switch = A.switch(HOME, self.csrf, st["on"], "التحقق من الإيصالات")
        form = A.form(HOME, self.csrf, '<input type="hidden" name="do" value="limits">'
                      + _num("hours", "مدة التحقق بالساعات من وقت الدفع", st["hours"])
                      + _num("per_min", "أرقام غلط مسموحة في الدقيقة لكل زائر", st["per_min"])
                      + _num("per_hour", "أرقام غلط مسموحة في الساعة لكل زائر", st["per_hour"])
                      + _num("keep_days", "مدة حفظ سجل التحقق بالأيام", st["keep_days"])
                      + '<p class="hint-box">الزائر يُعرف بجهازه وبآيدي تيليجرام اللي يكتبه. لو وصل الحد، '
                        "يترفض كل تحقق منه لين تخلص الدقيقة أو الساعة. التحقق الصحيح ما ينحسب. "
                        "سطور السجل الأقدم من مدة الحفظ تنحذف لحالها؛ الإيصالات وأرقامها ما تنحذف أبداً.</p>", "حفظ")
        settings = (switch + '<div style="margin-top:14px">' + form + "</div>"
                    + '<p class="hint-box" style="margin-top:12px">كل دفعة جديدة لها رقم إيصال من 12 رقم عشوائي، '
                      'يطلع في الإيصال وفي رسالة البوت. صفحة التحقق للعملاء: <a href="/v">/v</a></p>')

        raw = self.get_query_argument("n", "")[:24]
        found = ""
        if raw:
            number = clean_number(raw)
            found = await self._receipt(number) if number else '<p class="muted">رقم الإيصال 12 رقم.</p>'
        search = (f'<form class="inline" method="get" action="{HOME}" style="flex-wrap:wrap">'
                  f'<input class="grow-input" name="n" value="{esc(raw)}" inputmode="numeric" dir="ltr" '
                  f'placeholder="4831 2207 9512" aria-label="رقم الإيصال">'
                  f'<button class="btn btn--primary btn--sm" type="submit">بحث</button></form>{found}')

        blocks = await self.receipts.blocks(st)
        rows = [[("آيدي " if b["kind"] == "tg" else "جهاز ") + f'<code dir="ltr">{esc(b["who"])}</code>',
                 f'{b["fails"]} غلط', f"باقي {max(1, -(-b['wait'] // 60))} دقيقة",
                 A.post(HOME, self.csrf, "فك الحظر", fields={"do": "unblock", "key": b["key"]}, size="btn--xs")]
                for b in blocks]
        blocked = A.table(["الزائر", "المحاولات", "الحظر", ""], rows, "ما فيه أحد محظور الحين.")

        body = (A.panel("الإعدادات", settings)
                + A.panel("ابحث برقم إيصال", search)
                + A.panel("📜 سجل التحقق", f'<a class="btn btn--primary" href="{LOG}">افتح السجل</a>'
                                         '<p class="hint-box" style="margin-top:10px">كل تحقق: الوقت، '
                                         "آيدي تيليجرام اللي انكتب، الرقم، والنتيجة.</p>")
                + A.panel(f"المحظورين الحين ({len(blocks)})", blocked))
        self.page("التحقق من الإيصالات", body)

    async def _receipt(self, number: str) -> str:
        """A receipt for the owner: what the check page shows, who paid, and who checked it."""
        shop = self.shop
        details = await shop.receipt_details(number) if shop is not None else None
        if details is None:
            return f'<p class="muted" style="margin-top:12px">ما فيه إيصال برقم <code dir="ltr">{number}</code>.</p>'
        user = await self.s.repo.get_user_by_hash(details["user_hash"]) if details["user_hash"] else None
        who = (f'<p style="margin-top:12px">الدافع: <b dir="auto">{esc(user.first_name or "")}</b> '
               f'<a href="/admin/customers/{user.telegram_id}" dir="ltr">{user.telegram_id}</a></p>' if user else "")
        checks = [d for d in await self.receipts.recent(500) if d.get("number") == number]
        seen = "".join(f'<li><bdi dir="ltr">{when(d.get("at"))}</bdi>: <code dir="ltr">{d.get("tg_id")}</code> '
                       f'{RESULTS.get(d.get("result"), d.get("result"))}</li>' for d in checks[:20])
        seen = (f'<p class="sc-label">مين تحقق منه ({len(checks)})</p><ul class="hint-box">{seen}</ul>'
                if checks else '<p class="hint-box">محد تحقق منه للحين.</p>')
        return (f'<div class="vres" style="margin-top:14px">{who}'
                + receipt_facts(details, self.s.money, _params_of) + seen + "</div>")

    async def post(self) -> None:
        do = self.arg("do", 10)
        st = await self.receipts.settings(fresh=True)
        if do == "unblock":
            await self.receipts.unblock(self.arg("key", 40))
            await self.log("verify_unblock", self.arg("key", 40))
            return self.back(HOME, "visitor_unblocked")
        if do == "limits":
            try:
                values = {k: int(self.arg(k, 4)) for k in ("hours", "per_min", "per_hour", "keep_days")}
            except ValueError:
                return self.back(HOME, "bad")
            await self.receipts.save_settings(st["on"], **values)
            await self.log("verify_settings", " ".join(f"{k}={v}" for k, v in values.items()))
            return self.back(HOME)
        on = self.arg("on", 1) == "1"  # the switch
        await self.receipts.save_settings(on, st["hours"], st["per_min"], st["per_hour"], st["keep_days"])
        await self.log("verify_switch", "on" if on else "off")
        self.back(HOME)


class VerifyLog(_Verify):
    """📜 Every check, newest first; narrow it to a number or a Telegram ID."""
    async def get(self) -> None:
        n_raw, tg_raw = self.get_query_argument("n", "")[:24], self.get_query_argument("tg", "")[:20]
        number, tg = clean_number(n_raw), clean_tg(tg_raw)
        rows = []
        for d in await self.receipts.recent(500):
            if (number and d.get("number") != number) or (tg and d.get("tg_id") != tg):
                continue
            typed, signed = d.get("tg_id") or 0, d.get("signed_in") or 0
            mark = (' <span class="state state--on">✓ مسجّل دخول</span>' if signed and signed == typed else
                    (f' <span class="hint-box">مسجّل بـ <code dir="ltr">{signed}</code></span>' if signed else ""))
            num = d.get("number") or ""
            rows.append([f'<bdi dir="ltr" style="white-space:nowrap">{when(d.get("at"))}</bdi>',
                         f'<a href="tg://user?id={typed}" dir="ltr">{typed}</a>{mark}',
                         f'<a href="{HOME}?n={num}" dir="ltr" style="white-space:nowrap">{fmt(num)}</a>' if num else "—",
                         RESULTS.get(d.get("result"), d.get("result") or ""),
                         f'<code dir="ltr">{esc(d.get("ip") or "")}</code>'])
            if len(rows) >= 200:
                break
        filters = (f'<form class="inline" method="get" action="{LOG}" style="flex-wrap:wrap;margin-bottom:14px">'
                   f'<input class="grow-input" name="n" value="{esc(n_raw)}" inputmode="numeric" dir="ltr" '
                   f'placeholder="رقم الإيصال" aria-label="رقم الإيصال">'
                   f'<input class="grow-input" name="tg" value="{esc(tg_raw)}" inputmode="numeric" dir="ltr" '
                   f'placeholder="آيدي تيليجرام" aria-label="آيدي تيليجرام">'
                   f'<button class="btn btn--primary btn--sm" type="submit">عرض</button>'
                   + (f'<a class="btn btn--sm" href="{LOG}">الكل</a>' if (n_raw or tg_raw) else "") + "</form>")
        table = A.table(["الوقت", "آيدي تيليجرام", "رقم الإيصال", "النتيجة", "الجهاز"], rows, "ما فيه تحقق للحين.")
        note = ('<p class="hint-box" style="margin-top:12px">آخر 200 تحقق. «مسجّل دخول» يعني الآيدي اللي انكتب '
                "هو نفس حساب الزائر في الموقع؛ غير كذا الآيدي مكتوب بيده وممكن يكون غلط. الجهاز رمز مختصر "
                "لعنوان الزائر، يتكرر لنفس الجهاز.</p>")
        self.page("سجل التحقق", A.panel("", filters + table + note), back=(HOME, "التحقق من الإيصالات"))


def verify_routes(kw: dict) -> list:
    return [(rf"{HOME}/?", VerifyPage, kw), (rf"{LOG}/?", VerifyLog, kw)]
