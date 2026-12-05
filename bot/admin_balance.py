"""Owner panel: 🎟️ balance codes. Sell them on or off, the values, make codes,
and the list of every code: who bought it, who used it, stop the unused."""
from __future__ import annotations

import re
from decimal import Decimal

from . import admin_pages as A
from .admin_web import _Admin, _who
from .balance import MAX_GENERATE, MAX_VALUE, BalanceCodes, clean_values, masked
from .shop_pages import esc, when

STATES = {"active": "🟢 متاح", "used": "✅ مستخدم", "disabled": "⛔ موقوف"}
PAGE = 100


def _date(moment) -> str:
    return f'<span class="n" dir="ltr">{esc(when(moment))}</span>' if moment else "—"


class BalancePage(_Admin):
    @property
    def codes(self) -> BalanceCodes:
        return self.s.catalog.own.balance

    async def get(self) -> None:
        codes = self.codes
        on, values = await codes.enabled(), await codes.values()
        everything = await codes.all()
        query = re.sub(r"[^A-Za-z0-9]", "", self.get_query_argument("q", ""))[:30].upper()
        status = self.get_query_argument("s", "")
        shown = [c for c in everything
                 if (not query or query in c["code"].replace("-", ""))
                 and (status not in STATES or c["status"] == status)]

        def total(state: str) -> tuple[int, Decimal]:
            group = [c for c in everything if c["status"] == state]
            return len(group), sum((c["value"] for c in group), Decimal(0))

        (active_n, active_v), (used_n, used_v) = total("active"), total("used")
        sold = sum(1 for c in everything if c["source"] == "sold")
        summary = (f'<div class="kpis kpis--flat"><div class="kpi"><small>متاحة (ما انستخدمت)</small><b>{active_n}</b>'
                   f'<small class="n">بقيمة {_n(active_v)}</small></div>'
                   f'<div class="kpi"><small>انستخدمت</small><b>{used_n}</b><small class="n">بقيمة {_n(used_v)}</small></div>'
                   f'<div class="kpi"><small>انباعت من المتجر</small><b>{sold}</b></div></div>')

        parts = [A.panel("", A.switch("/admin/balance?do=on", self.csrf, on, "بيع أكواد الرصيد")
                         + '<p class="hint-box" style="margin-top:8px">لما يكون متوقف ينشال قسم «أكواد الرصيد» '
                           "من المتجر والبوت، والأكواد اللي انباعت تظل تشتغل عادي.</p>" + summary)]
        batch = self.get_query_argument("batch", "")
        if re.fullmatch(r"[0-9a-f]{12}", batch):
            fresh = [c for c in everything if c["batch"] == batch]
            if fresh:
                listing = "\n".join(c["code"] for c in reversed(fresh))
                parts.append(A.panel(
                    f"✨ الأكواد الجديدة ({len(fresh)} × {_n(fresh[0]['value'])})",
                    f'<textarea readonly rows="{min(12, len(fresh) + 1)}" dir="ltr" class="codes-out" '
                    f'onclick="this.select()">{esc(listing)}</textarea>'
                    '<p class="hint-box" style="margin-top:8px">انسخها الحين. تقدر ترجع تشوف أي كود من القائمة '
                    "تحت (اضغط عليه).</p>"))
        parts.append(A.panel("الفئات", A.form(
            "/admin/balance", self.csrf,
            '<input type="hidden" name="do" value="values">'
            + A.field("values", "المبالغ اللي تنباع (افصل بفاصلة، لين 8)", value=", ".join(map(str, values)),
                      ltr=True, inputmode="numeric")
            + '<p class="muted" style="margin:-4px 0 12px">سعر كل كود = قيمته. أرقام صحيحة من 1 إلى '
              f"{MAX_VALUE}.</p>", "حفظ الفئات")))
        parts.append(A.panel("توليد أكواد", A.form(
            "/admin/balance", self.csrf,
            '<input type="hidden" name="do" value="make">'
            + A.field("value", "قيمة الكود", inputmode="numeric", ltr=True, placeholder="50")
            + A.field("count", f"كم كود (لين {MAX_GENERATE})", inputmode="numeric", ltr=True, value="1")
            + A.field("note", "ملاحظة لك (اختياري)", required=False, placeholder="جوائز مسابقة"),
            "توليد")
            + '<p class="hint-box" style="margin-top:12px">للجوائز أو البيع برا المتجر. ما ينخصم من أحد، '
              "واللي يستخدمه ينضاف له المبلغ. تقدر توقف أي كود ما انستخدم.</p>"))

        rows = []
        for c in shown[:PAGE]:
            cell = (f'<details><summary dir="ltr">{esc(masked(c["code"]))}</summary>'
                    f'<code dir="ltr">{esc(c["code"])}</code></details>')
            if c["source"] == "sold":
                buyer = await self.s.repo.get_user_by_hash(c["buyer_hash"]) if c["buyer_hash"] else None
                origin = "🛒 انباع لـ " + _who(buyer)
                if c["order_uuid"]:
                    origin += f'<br><a class="muted n" href="/admin/order?q={c["order_uuid"]}">الطلب</a>'
            else:
                origin = "🎁 منك" + (f'<br><span class="muted">{esc(c["note"])}</span>' if c["note"] else "")
            used = "—"
            if c["status"] == "used":
                user = await self.s.repo.get_user_by_hash(c["used_by"]) if c["used_by"] else None
                used = _who(user) + "<br>" + _date(c["used_at"])
            action = ""
            if c["status"] in ("active", "disabled"):
                stop = c["status"] == "active"
                action = A.post("/admin/balance", self.csrf, "إيقاف" if stop else "تفعيل",
                                fields={"do": "stop" if stop else "start", "code": c["id"]},
                                style="btn--quiet" if stop else "btn--ok")
            rows.append([cell, f'<b class="n">{_n(c["value"])}</b>', STATES.get(c["status"], c["status"]),
                         origin + "<br>" + _date(c["created_at"]), used, action])
        options = "".join(f'<option value="{k}"{" selected" if k == status else ""}>{esc(v)}</option>'
                          for k, v in [("", "الكل"), *STATES.items()])
        search = (f'<form method="get" action="/admin/balance" class="row" style="gap:8px;margin-bottom:12px;flex-wrap:wrap">'
                  f'<input name="q" value="{esc(query)}" placeholder="ابحث بجزء من الكود" dir="ltr" class="grow-input">'
                  f'<select name="s" class="grow-select">{options}</select>'
                  f'<button class="btn btn--sm" type="submit">بحث</button></form>')
        note = (f'<p class="muted" style="margin-top:8px">يظهر أول {PAGE} من {len(shown)}.</p>'
                if len(shown) > PAGE else "")
        parts.append(A.panel(f"📋 الأكواد ({len(everything)})", search + A.table(
            ["الكود (اضغط للعرض)", "القيمة", "الحالة", "المصدر", "استخدمه", ""], rows,
            "ما فيه أكواد بهذا البحث." if (query or status) else "ما فيه أكواد للحين.") + note))
        self.page("🎟️ أكواد الرصيد", "".join(parts))

    async def post(self) -> None:
        codes = self.codes
        do = self.get_query_argument("do", "") or self.arg("do", 10)
        if do == "on":
            on = self.arg("on") == "1"
            await codes.set_enabled(on)
            self.s.catalog.own.invalidate()
            await self.log("balance_codes", "on" if on else "off")
            return self.back("/admin/balance", "on" if on else "off")
        if do == "values":
            values = clean_values(self.arg("values", 200))
            if not values:
                return self.back("/admin/balance", "bad")
            await codes.set_values(values)
            await self.log("balance_values", ",".join(map(str, values)))
            return self.back("/admin/balance", "saved")
        if do == "make":
            try:
                value, count = int(self.arg("value", 6)), int(self.arg("count", 4) or "1")
            except ValueError:
                return self.back("/admin/balance", "bad")
            if not (0 < value <= MAX_VALUE and 0 < count <= MAX_GENERATE):
                return self.back("/admin/balance", "bad")
            batch, made = await codes.generate(value, count, self.arg("note", 60), self.owner_id)
            await self.log("balance_make", f"{len(made)} x {value} batch={batch}")
            return self.back(f"/admin/balance?batch={batch}", "codes_made")
        if do in ("stop", "start"):
            done = await codes.set_disabled(self.arg("code", 100), disabled=do == "stop")
            await self.log("balance_" + do, "ok" if done else "refused")
            return self.back("/admin/balance", ("code_stopped" if do == "stop" else "code_started") if done
                             else "code_busy")
        self.back("/admin/balance", "bad")


def _n(amount) -> str:
    return f"{Decimal(amount).quantize(Decimal('0.01'))}"


def balance_routes(kw: dict) -> list:
    return [(r"/admin/balance/?", BalancePage, kw)]
