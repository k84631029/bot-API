"""Owner panel: 📦 my products (the owner's own products, beside the provider's)."""
from __future__ import annotations

from . import admin_pages as A
from .admin_web import _Admin, _who
from .money import InvalidAmount, parse_user_amount
from .own import KINDS, MAX_CODES_AT_ONCE, MAX_FIELDS, MAX_QTY, OwnCatalog, clean_max_qty, is_own_id
from .shop_pages import esc, when

KIND_NAMES = {"instant": "⚡ تسليم فوري (أكواد)", "manual": "✋ تسليم يدوي"}


def _textarea(name: str, label: str, value: str = "", rows: int = 4, placeholder: str = "",
              required: bool = False, ltr: bool = False) -> str:
    return (f'<label class="field"><span>{esc(label)}</span><textarea name="{name}" rows="{rows}" '
            f'placeholder="{esc(placeholder)}"{" required" if required else ""} dir="{"ltr" if ltr else "auto"}" '
            f'autocomplete="off">{esc(value)}</textarea></label>')


def _max_qty(value: int = 1) -> str:
    return A.field("max_qty", f"أعلى كمية في الطلب الواحد (1 = حبة وحدة، لين {MAX_QTY})", value=str(value),
                   inputmode="numeric", ltr=True, required=False)


def _kind_select(current: str = "instant") -> str:
    options = "".join(f'<option value="{k}"{" selected" if k == current else ""}>{esc(v)}</option>'
                      for k, v in KIND_NAMES.items())
    return f'<label class="field"><span>نوع التسليم</span><select name="kind">{options}</select></label>'


class _Own(_Admin):
    @property
    def own(self) -> OwnCatalog:
        return self.s.catalog.own

    def read_product_form(self) -> tuple[dict | None, str]:
        name = self.arg("name", 61)
        category = self.arg("category", 41)
        if not name or len(name) > 60 or not category or len(category) > 40:
            return None, "bad"
        try:
            price = parse_user_amount(self.arg("price", 12))
            cost_raw = self.arg("cost", 12)
            cost = parse_user_amount(cost_raw) if cost_raw else None
        except InvalidAmount:
            return None, "bad"
        fields = [f.strip()[:40] for f in (self.get_body_argument("fields", "") or "").splitlines() if f.strip()]
        return {"name": name, "category": category, "price": price, "cost": cost,
                "fields": fields[:MAX_FIELDS], "max_qty": clean_max_qty(self.arg("max_qty", 4) or 1)}, ""


class OwnProducts(_Own):
    async def get(self) -> None:
        items = sorted((await self.own.items(fresh=True)).values(), key=lambda p: (p.category, p.name))
        rows = []
        for p in items:
            stock = (f"{p.stock} كود" if p.kind == "instant" else "يدوي") + (f" · لين {p.max_qty} بالطلب" if p.max_qty > 1 else "")
            state = "🟢" if p.available else ("🔴 نفد" if p.active else "⚪ متوقف")
            rows.append([f'<a href="/admin/own/{p.id}"><b>{esc(p.name)}</b></a>', esc(p.category),
                         esc(KIND_NAMES[p.kind].split(" ", 1)[1]), f"{p.price}", stock, state])
        categories = sorted({p.category for p in items})
        datalist = "".join(f'<option value="{esc(c)}">' for c in categories)
        add = A.form("/admin/own", self.csrf,
                     A.field("name", "اسم المنتج", placeholder="بطاقة آيتونز 50$")
                     + A.field("category", "القسم (ينعرض بجنب أقسام المزود)", placeholder="بطاقات آيتونز")
                     .replace('autocomplete="off">', 'autocomplete="off" list="own-cats">')
                     + f'<datalist id="own-cats">{datalist}</datalist>'
                     + A.field("price", "سعر البيع (ر.س)", inputmode="decimal", ltr=True)
                     + A.field("cost", "كم يكلّفك (اختياري، للربح)", inputmode="decimal", ltr=True, required=False)
                     + _kind_select()
                     + _max_qty()
                     + _textarea("fields", "للتسليم اليدوي: وش تطلب من العميل؟ كل سطر خانة (لين 3)",
                                 placeholder="الإيميل"),
                     "إضافة المنتج")
        body = (A.panel("منتجاتي", A.table(["المنتج", "القسم", "التسليم", "السعر", "المخزون", ""], rows,
                                           "ما أضفت منتجات للحين."))
                + A.panel("منتج جديد", '<p class="hint-box" style="margin-bottom:12px">'
                          "⚡ الفوري: تضيف الأكواد بعد ما تحفظ المنتج، وكل مشتري ياخذ كود على طول.<br>"
                          "🔢 الكمية: لو حطيت أعلى من 1، العميل يختار كم يبي. في الأكواد ياخذ كل الأكواد في طلب واحد، "
                          "وما يقدر يطلب أكثر من المتوفر.<br>"
                          "✋ اليدوي: الطلب يوصلك في البوت بزرين: تم التسليم (ومعه نص للعميل) أو استرجاع.<br>"
                          "🖼️ صورة لكل منتج ترفعها من صفحته بعد ما تحفظه، وصورة القسم من «المتجر على الموقع» "
                          "بعد ما يكون فيه منتج متوفر.</p>" + add))
        self.page("منتجاتي", body)

    async def post(self) -> None:
        data, error = self.read_product_form()
        kind = self.arg("kind", 10)
        if data is None or kind not in KINDS:
            return self.back("/admin/own", error or "bad")
        pid = await self.own.create(data["name"], data["category"], data["price"], data["cost"] or 0,
                                    kind, data["fields"], data["max_qty"])
        await self.log("own_add", f"{pid} {data['name']}")
        self.back(f"/admin/own/{pid}", "own_added")


class OwnProductPage(_Own):
    async def _item(self, pid: str):
        item = await self.own.get(int(pid), fresh=True) if is_own_id(int(pid)) else None
        if item is None:
            self.back("/admin/own", "notfound")
        return item

    async def get(self, pid: str) -> None:
        p = await self._item(pid)
        if p is None:
            return
        edit = A.form(f"/admin/own/{p.id}", self.csrf,
                      '<input type="hidden" name="do" value="edit">'
                      + A.field("name", "اسم المنتج", value=p.name)
                      + A.field("category", "القسم", value=p.category)
                      + A.field("price", "سعر البيع (ر.س)", value=str(p.price), inputmode="decimal", ltr=True)
                      + A.field("cost", "كم يكلّفك (اختياري)", value=str(p.cost) if p.cost else "",
                                inputmode="decimal", ltr=True, required=False)
                      + _max_qty(p.max_qty)
                      + (_textarea("fields", "وش تطلب من العميل؟ كل سطر خانة", "\n".join(p.fields))
                         if p.kind == "manual" else ""),
                      "حفظ")
        switch = A.switch(f"/admin/own/{p.id}?do=active", self.csrf, p.active, "عرض المنتج للعملاء")
        parts = [A.panel(p.name, f'<p class="muted" style="margin-bottom:12px">{esc(KIND_NAMES[p.kind])} · '
                                 f'القسم: {esc(p.category)}</p>' + switch), A.panel("التعديل", edit),
                 await self._picture_panel(p)]
        if p.kind == "instant":
            sold = await self.own.sold(p.id)
            parts.append(A.panel(
                "الأكواد",
                f'<p style="margin-bottom:12px">المتبقي: <b>{p.stock}</b> · انباع: <b>{sold}</b></p>'
                + A.form(f"/admin/own/{p.id}", self.csrf,
                         '<input type="hidden" name="do" value="codes">'
                         + _textarea("codes", f"أكواد جديدة: كل كود في سطر (لين {MAX_CODES_AT_ONCE})", rows=8,
                                     required=True, ltr=True),
                         "إضافة الأكواد")
                + '<p class="hint-box" style="margin-top:12px">الأكواد تنحفظ مشفّرة، والكود المكرر ما ينضاف مرتين. '
                  "يوصلك تنبيه في البوت لما يبقى 3 أكواد، ولما تخلص.</p>"))
        if p.kind == "instant":
            parts.append(await self._codes_panel(p))
        parts.append(A.panel("حذف المنتج", '<p class="muted" style="margin-bottom:12px">ينحذف المنتج وأكواده '
                                           "اللي ما انباعت. الطلبات القديمة تبقى في السجل.</p>"
                             + A.post(f"/admin/own/{p.id}", self.csrf, "حذف المنتج نهائياً",
                                      fields={"do": "delete"}, style="btn--danger", size="btn--sm")))
        self.page(p.name, "".join(parts))

    async def _picture_panel(self, p) -> str:
        """🖼️ The product's picture on the site: its card's tile (the whole name under it) and the cart."""
        url = (await self.s.runtime.product_images()).get(p.id, "")
        now = ""
        if url:
            now = (f'<div class="row" style="gap:12px;align-items:center;margin-bottom:12px">'
                   f'<img class="thumb" src="{esc(url)}" alt="صورة {esc(p.name)}" style="width:96px;height:96px">'
                   + A.post(f"/admin/own/{p.id}", self.csrf, "حذف الصورة", fields={"do": "delimage"},
                            style="btn--danger", size="btn--sm") + "</div>")
        upload = (f'<form method="post" action="/admin/own/{p.id}" enctype="multipart/form-data" class="row" '
                  f'style="gap:8px;align-items:center">'
                  f'<input type="hidden" name="csrf" value="{esc(self.csrf)}"><input type="hidden" name="do" value="image">'
                  f'<input type="file" name="image" accept="image/png,image/jpeg,image/webp" required '
                  f'aria-label="صورة المنتج" style="flex:1;min-width:0">'
                  f'<button class="btn btn--sm btn--primary" type="submit">{"تغيير الصورة" if url else "رفع الصورة"}</button></form>')
        return A.panel("🖼️ صورة المنتج", now + upload
                       + '<p class="hint-box" style="margin-top:12px">تطلع في كرت المنتج في الموقع بدل الرقم، واسمه كامل '
                         "تحتها، وفي السلة. المربع في الكرت مربع: صورة 600×600 تعبّيه كله، والطولية أو العرضية ينقص من "
                         "أطرافها. PNG أو JPG أو WebP لين 8 ميجا، وتنضغط لحالها.</p>")

    async def _codes_panel(self, p) -> str:
        """📋 Every code: hidden until tapped, who bought it and when, delete the unused."""
        query = self.get_query_argument("q", "").strip()[:100]
        codes = await self.own.codes(p.id)
        if query:
            codes = [c for c in codes if query.lower() in c["code"].lower()]
        shown = codes[:100]
        rows = []
        for c in shown:
            code = c["code"]
            masked = (code[:4] + "••••" + code[-2:]) if len(code) > 8 else "••••"
            cell = (f'<details><summary dir="ltr">{esc(masked)}</summary>'
                    f'<code dir="ltr" style="word-break:break-all">{esc(code)}</code></details>')
            if c["used"]:
                order = await self.s.repo.get_order(c["order_uuid"]) if c["order_uuid"] else None
                user = await self.s.repo.get_user_by_hash(order.user_hash) if order else None
                buyer = (_who(user) + (f'<br><a class="muted n" href="/admin/order?q={order.uuid}">الطلب</a>'
                                       if order else ""))
                rows.append([cell, "✅ انباع", buyer, f'<span class="n" dir="ltr">{esc(when(c["used_at"]))}</span>'])
            else:
                remove = A.post(f"/admin/own/{p.id}", self.csrf, "حذف", fields={"do": "delcode", "code": c["id"]},
                                style="btn--quiet", size="btn--xs")
                rows.append([cell, "🟢 متوفر", remove, f'<span class="n" dir="ltr">{esc(when(c["added_at"]))}</span>'])
        search = (f'<form method="get" action="/admin/own/{p.id}" class="row" style="gap:8px;margin-bottom:12px">'
                  f'<input name="q" value="{esc(query)}" placeholder="ابحث عن كود" dir="ltr" '
                  f'style="flex:1;min-width:0;height:44px;padding:0 12px;border:1px solid var(--line);border-radius:12px">'
                  f'<button class="btn btn--sm" type="submit">بحث</button></form>')
        note = (f'<p class="muted" style="margin-top:8px">يظهر أول 100 من {len(codes)}.</p>'
                if len(codes) > len(shown) else "")
        return A.panel("📋 الأكواد", search + A.table(["الكود (اضغط للعرض)", "الحالة", "المشتري", "التاريخ"], rows,
                                                    "ما فيه أكواد." if not query else "ما لقيت كود بهذا البحث.")
                       + note)

    async def post(self, pid: str) -> None:
        p = await self._item(pid)
        if p is None:
            return
        url = f"/admin/own/{p.id}"
        do = self.get_query_argument("do", "") or self.arg("do", 10)
        if do == "active":
            on = self.arg("on") == "1"
            await self.own.update(p.id, active=on)
            await self.log("own_active", f"{p.id} {'on' if on else 'off'}")
            return self.back(url, "on" if on else "off")
        if do == "edit":
            data, error = self.read_product_form()
            if data is None:
                return self.back(url, error or "bad")
            changes = {"name": data["name"], "category": data["category"], "price": data["price"],
                       "cost": data["cost"] or 0, "max_qty": data["max_qty"]}
            if p.kind == "manual":
                changes["fields"] = data["fields"]
            await self.own.update(p.id, **changes)
            await self.log("own_edit", str(p.id))
            return self.back(url, "saved")
        if do == "codes" and p.kind == "instant":
            text = (self.get_body_argument("codes", "") or "")[:MAX_CODES_AT_ONCE * 520]
            added, skipped = await self.own.add_codes(p.id, text)
            await self.log("own_codes", f"{p.id} +{added} skipped={skipped}")
            return self.back(url, "codes" if added else "codes_none")
        if do == "delcode" and p.kind == "instant":
            removed = await self.own.delete_code(p.id, self.arg("code", 100))
            await self.log("own_code_delete", f"{p.id} {'ok' if removed else 'refused'}")
            return self.back(url, "code_deleted" if removed else "code_used")
        if do == "image":
            files = self.request.files.get("image") or []
            if not files:
                return self.back(url, "image_bad")
            try:
                await self.s.save_pack_image(p.id, files[0]["body"])
            except ValueError:  # not a picture, too big, or unreadable
                return self.back(url, "image_bad")
            await self.log("own_image", str(p.id))
            return self.back(url, "image")
        if do == "delimage":
            await self.s.delete_pack_image(p.id)
            await self.log("own_image_delete", str(p.id))
            return self.back(url, "image_del")
        if do == "delete":
            await self.s.delete_pack_image(p.id)
            removed = await self.own.delete(p.id)
            await self.log("own_delete", f"{p.id} codes={removed}")
            return self.back("/admin/own", "own_deleted")
        self.back(url, "bad")


def own_routes(kw: dict) -> list:
    return [(r"/admin/own/?", OwnProducts, kw), (r"/admin/own/(\d{9,12})", OwnProductPage, kw)]

