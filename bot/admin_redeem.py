"""Owner panel: 🎟️ «شحن أكواد UC» (redeem.py). On or off, how many codes an account may send
an hour and a day and the whole store a day, the Spark account (requests left today; its
USDT balance is never spent here: this store never buys a subscription), the codes that need
the owner's answer, and the latest codes with who sent them."""
from __future__ import annotations

from . import admin_pages as A
from .admin_web import _Admin
from .redeem import BOUNDS, FEE_MAX, clean_fee
from .shop_pages import esc, when

HOME = "/admin/redeem"
NOWRAP = ' style="white-space:nowrap;word-break:normal"'
STATES = {"done": ("state--on", "✅ انشحن"), "failed": ("state--off", "❌ ما انشحن"),
          "review": ("state--off", "⏳ تحتاج مراجعة"), "wait": ("", "🔄 جاري الشحن")}
PROBLEMS = {
    "no_key": "ما فيه مفتاح. أضف SPARK_API_KEY في Render ← Environment (لا ترسله في أي شات)، وبعدها تشتغل الخدمة.",
    "AUTH": "مفتاح Spark غلط أو انلغى. حدّث SPARK_API_KEY في Render.",
    "NO_PLAN": "حساب Spark ما عنده خطة فعالة مع إضافة HTTP API.",
    "RATE_LIMIT": "Spark يقول طلبات كثيرة الحين. جرّب بعد دقيقة.",
    "down": "Spark ما يرد الحين. جرّب بعد شوي.",
}


def _num(name: str, label: str, value: int) -> str:
    low, high = BOUNDS[name]
    return A.field(name, f"{label} ({low} إلى {high})", value=str(value), inputmode="numeric", ltr=True)


def _pick(doc, *keys):
    """The first of keys that Spark's answer has (its fields differ a little between plans)."""
    if not isinstance(doc, dict):
        return None
    for key in keys:
        if doc.get(key) not in (None, ""):
            return doc[key]
    return None


class RedeemOwner(_Admin):
    @property
    def redeem(self):
        return self.s.app.bot_data.get("redeem")

    async def get(self) -> None:
        redeem = self.redeem
        if redeem is None:
            return self.page("شحن أكواد UC", A.panel("", '<p class="muted">الخدمة تشتغل مع المتجر على الموقع. '
                                                     "شغّل المتجر أول.</p>"))
        st = await redeem.settings(fresh=True)
        switch = A.switch(HOME, self.csrf, st["on"], "شحن الأكواد")
        form = A.form(HOME, self.csrf, '<input type="hidden" name="do" value="limits">'
                      + _num("per_hour", "أكواد بالساعة لكل عميل", st["per_hour"])
                      + _num("per_day", "أكواد باليوم لكل عميل", st["per_day"])
                      + _num("store_day", "أكواد باليوم للمتجر كله", st["store_day"])
                      + A.field("fee", f"رسوم الكود من محفظة العميل (0 مجاني، وأقصى {FEE_MAX})", value=str(st["fee"]),
                                inputmode="decimal", ltr=True)
                      + '<p class="hint-box">العميل يكتب آيدي اللاعب والكود، يشوف اسم الحساب والرسوم ويأكد، وبعدها ينشحن. '
                        "الرسوم تنخصم من محفظته وقت التأكيد، وإذا ما انشحن الكود ترجع له تلقائياً، والعمليات اللي تحت "
                        "المراجعة تظل محجوزة لين تقرر. كل كود ينحسب طلب واحد من خطتك في Spark. "
                        "أنت (المالك) ما عليك رسوم ولا حد الساعة واليوم.</p>",
                      "حفظ")
        settings = switch + '<div style="margin-top:14px">' + form + "</div>"

        account = await redeem.account()
        if account.get("error"):
            spark = f'<p class="muted">{esc(PROBLEMS.get(account["error"], "تعذّر قراءة حساب Spark الحين."))}</p>'
        else:
            quota, me = account.get("quota") or {}, account.get("me") or {}
            kpis = [("طلبات اليوم", _pick(quota, "usage_today", "used_today")),
                    ("الباقي اليوم", _pick(quota, "daily_left_subscription", "total_requests_left_approx", "trial_remaining")),
                    ("الحد اليومي", _pick(quota, "daily_limit_combined", "daily_limit")),
                    ("رصيد المحفظة USDT", _pick(me, "balance_usdt", "balance"))]
            spark = '<div class="kpis kpis--flat">' + "".join(
                f'<div class="kpi"><small>{label}</small><b dir="ltr">{esc(value if value is not None else "—")}</b></div>'
                for label, value in kpis) + "</div>"
            plan = _pick(me, "subscription")
            name = _pick(plan, "plan_name", "name", "plan", "plan_id") if isinstance(plan, dict) else plan
            ends = _pick(plan, "expires_at", "ends_at", "valid_until") if isinstance(plan, dict) else None
            access = _pick(me, "api_access")
            ends_api = _pick(access, "expires_at", "ends_at", "valid_until") if isinstance(access, dict) else None
            lines = []
            if name:
                lines.append(f"الخطة: <b dir=\"ltr\">{esc(name)}</b>" + (f' · تنتهي <bdi dir="ltr">{esc(ends)}</bdi>' if ends else ""))
            if access is not None:
                on = access.get("active", True) if isinstance(access, dict) else bool(access)
                lines.append("إضافة HTTP API: " + ("فعالة" if on else "<b>غير فعالة</b>")
                             + (f' · تنتهي <bdi dir="ltr">{esc(ends_api)}</bdi>' if ends_api else ""))
            spark += "".join(f'<p style="margin-top:8px">{line}</p>' for line in lines)
        spark += ('<p class="hint-box" style="margin-top:12px">المتجر يقرأ الحساب ويشحن الأكواد بس. ما يشتري اشتراكات '
                  "ولا يصرف من رصيد المحفظة أبداً.</p>")

        rows, review, people = await redeem.recent(50), [], {}
        table = []
        for r in rows:
            if r["user_hash"] not in people:
                people[r["user_hash"]] = await self.s.repo.get_user_by_hash(r["user_hash"]) if r["user_hash"] else None
            user = people[r["user_hash"]]
            who = (f'<a href="/admin/customers/{user.telegram_id}" dir="ltr">{user.telegram_id}</a>' if user else "—")
            css, word = STATES.get(r["state"], ("", r["state"]))
            result = f'<span class="state {css}" style="white-space:nowrap">{word}</span>'
            if r["state"] == "failed" and r.get("title"):
                result += f'<br><small class="muted">{esc(r["title"])}{" · " + esc(r["err"]) if r.get("err") else ""}</small>'
            player = (f'<b dir="auto">{esc(r["name"])}</b><br>' if r.get("name") else "") + f'<code dir="ltr"{NOWRAP}>{esc(r["player"])}</code>'
            line = [f'<bdi dir="ltr" style="white-space:nowrap">{when(r.get("at"))}</bdi>', who, player,
                    f'<code dir="ltr"{NOWRAP}>{esc(r["code"])}</code>', f'<div style="min-width:180px">{result}</div>',
                    (f'<bdi dir="ltr" style="white-space:nowrap">{esc(r["uc"])}</bdi>' if r.get("uc") else "")
                    + (f'<br><code dir="ltr"{NOWRAP}>{esc(r["order_no"])}</code>' if r.get("order_no") else "")
                    + (f'<br><small class="muted"{NOWRAP}>رسوم {esc(r["fee"])}{" · رجعت" if r.get("fee_back") else ""}</small>'
                       if r.get("fee") else "")]
            table.append(line)
            if r["state"] == "review":
                review.append(line[:4] + [
                    '<div style="display:flex;gap:6px;white-space:nowrap">'
                    + A.post(HOME, self.csrf, "انشحن ✓", fields={"do": "resolve", "rid": r["id"], "ok": "1"}, size="btn--xs")
                    + A.post(HOME, self.csrf, "ما انشحن ✗", fields={"do": "resolve", "rid": r["id"], "ok": "0"},
                             size="btn--xs") + "</div>"])
        review_note = ('<p class="hint-box" style="margin-top:10px">عمليات ما وصل فيها رد واضح من Midasbuy. تأكد من حساب '
                       "اللاعب أو من Spark، وبعدها اختر: «انشحن» يقفل الكود، «ما انشحن» يفكه والعميل يقدر يشحنه مرة ثانية.</p>")
        shop = self.s.app.bot_data.get("shop")
        money = shop.money if shop is not None else (lambda x: f"{x}")
        day = await redeem.today()
        today = ('<div class="kpis kpis--flat">' + "".join(
            f'<div class="kpi"><small>{label}</small><b>{esc(value)}</b></div>' for label, value in (
                ("أكواد اليوم", day["codes"]), ("انشحن", day["done"]), ("ما انشحن", day["failed"]),
                ("رسوم محصّلة", money(day["fees"])))) + "</div>"
            + f'<p class="hint-box" style="margin-top:10px">رجعت رسوم {esc(money(day["back"]))} للعملاء على أكواد ما انشحنت'
            + (f"، و{day['review']} تحت المراجعة" if day["review"] else "")
            + ". أكوادك أنت ما عليها رسوم. (اليوم بتوقيت UTC، يبدأ 3 الفجر بتوقيت الرياض)</p>")
        body = (A.panel("الإعدادات", settings)
                + A.panel("اليوم", today)
                + A.panel("حساب Spark", spark)
                + (A.panel(f"تحتاج مراجعتك ({len(review)})",
                           A.table(["الوقت", "العميل", "اللاعب", "الكود", ""], review) + review_note) if review else "")
                + A.panel("آخر العمليات", A.table(["الوقت", "العميل", "اللاعب", "الكود", "النتيجة", "UC"], table,
                                                  "ما انشحن أي كود للحين.")
                          + '<p class="hint-box" style="margin-top:10px">آخر 50 عملية. الكود يطلع مخفي، وما ينحفظ بعد ما '
                            "تخلص العملية. صفحة العملاء: <a href=\"/redeem\">/redeem</a></p>"))
        self.page("شحن أكواد UC", body)

    async def post(self) -> None:
        redeem = self.redeem
        if redeem is None:
            return self.back(HOME, "notfound")
        do = self.arg("do", 10)
        st = await redeem.settings(fresh=True)
        if do == "resolve":
            rid, ok = self.arg("rid", 32), self.arg("ok", 1) == "1"
            if not await redeem.resolve(rid, ok):
                return self.back(HOME, "notfound")
            await self.log("redeem_resolve", f"{rid[:8]} {'done' if ok else 'failed'}")
            return self.back(HOME)
        if do == "limits":
            try:
                values = {k: int(self.arg(k, 6)) for k in ("per_hour", "per_day", "store_day")}
            except ValueError:
                return self.back(HOME, "bad")
            fee = clean_fee(self.arg("fee", 8))
            if fee is None:
                return self.back(HOME, "bad")
            values["fee"] = fee
            await redeem.save_settings(st["on"], **values)
            await self.log("redeem_settings", " ".join(f"{k}={v}" for k, v in values.items()))
            return self.back(HOME)
        on = self.arg("on", 1) == "1"  # the switch
        await redeem.save_settings(on, st["per_hour"], st["per_day"], st["store_day"])
        await self.log("redeem_switch", "on" if on else "off")
        self.back(HOME, "on" if on else "off")


def redeem_routes(kw: dict) -> list:
    return [(rf"{HOME}/?", RedeemOwner, kw)]
