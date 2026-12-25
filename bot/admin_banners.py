"""Owner panel: 🪧 «لافتات الرئيسية»: the offers above the games on the website's home page,
and the notice bar on its pages (banners.py holds the rules). Plain forms, no scripts, like the
rest of the panel; the preview is drawn with the store's own stylesheet, which the panel loads."""
from __future__ import annotations

from . import admin_pages as A
from .admin_web import _Admin
from .banners import (BUTTON_MAX, ID_RE, KINDS, MAX_SHOWN, MAX_STORED, TEXT_MAX, TITLE_MAX, as_time, clean_link,
                      clean_text, home_offers, is_outside, local_input, parse_when, showable, state)
from .g4s import G4SError, G4SUnavailable
from .repo import utcnow
from .shop_pages import esc, nice_when, notice_bar, promo_strip

PATH = "/admin/banners"
KIND_NAMES = {"offer": "🖼️ عرض بصورة، فوق الألعاب في الرئيسية", "notice": "📢 تنبيه، شريط نص في صفحات الموقع"}
EMPTY = {"id": "", "kind": "offer", "title": "", "text": "", "button": "", "link": "", "start": "", "end": "",
         "on": True, "img": ""}
HINT = (f'<p class="hint-box">العروض تطلع فوق الألعاب في الرئيسية، لين {MAX_SHOWN} بنفس الوقت وبالترتيب اللي هنا. '
        'على الجوال يسحبها العميل بنفسه، وعلى الكمبيوتر تطلع جنب بعض. ما تتحرك لحالها.</p>'
        '<p class="hint-box">التنبيه شريط نص تحت أعلى الموقع، في كل الصفحات ما عدا السلة وخطوات الدفع. '
        'لو فيه أكثر من تنبيه شغّال، يطلع الأول بس.</p>'
        '<p class="hint-box">الصورة عريضة 2:1، مثل 1600×800، PNG أو JPG أو WebP لين 8 ميجا. اكتب الكلام في خانات '
        'العنوان والنص مو داخل الصورة، وخلّ المهم في وسطها لأن أطرافها ممكن تنقص على بعض الشاشات.</p>'
        '<p class="hint-box">الأوقات بتوقيت الرياض، واللافتة تختفي بنفسها بعد نهايتها.</p>')


def _select(name: str, label: str, options: list[tuple[str, str]], current: str) -> str:
    opts = "".join(f'<option value="{esc(v)}"{" selected" if v == current else ""}>{esc(t)}</option>' for v, t in options)
    return f'<label class="field"><span>{esc(label)}</span><select name="{name}">{opts}</select></label>'


def _state_cell(b: dict, now, shown: set[str]) -> str:
    st = state(b, now)
    start, end = as_time(b["start"]), as_time(b["end"])
    if st == "live":
        pill = '<span class="state state--on">🟢 شغّالة الحين</span>'
    elif st == "soon":
        pill = f'<span class="state state--wait">⏳ تبدأ {esc(nice_when(start, now))}</span>'
    elif st == "off":
        pill = '<span class="state state--off">⏸️ متوقفة</span>'
    else:
        pill = f'<span class="state state--off">⌛ انتهت {esc(nice_when(end, now))}</span>'
    lines = []
    if end and st != "ended":
        lines.append(f"تنتهي {nice_when(end, now)}")
    if not showable(b):
        lines.append("ما تطلع: " + ("التنبيه يحتاج عنوان" if b["kind"] == "notice" else "العرض يحتاج صورة أو عنوان"))
    elif st == "live" and b["kind"] == "offer" and b["id"] not in shown:
        lines.append(f"شغّالة بس ما تطلع: فيه {MAX_SHOWN} عروض قبلها")
    notes = "".join(f'<span class="bn-note">{esc(x)}</span>' for x in lines)
    return f'<span class="bn-state">{pill}{notes}</span>'


class BannersPage(_Admin):
    async def _presets(self) -> list[tuple[str, str]]:
        """Where a banner can send customers: each game on the site, then the store's own pages."""
        s = self.s
        out: list[tuple[str, str]] = []
        try:
            for c in await s.catalog.categories(await s.runtime.visible_products()):
                out.append((f"/c/{c.key}", f"🎮 {await s.runtime.category_name(c)}"))
        except (G4SError, G4SUnavailable):
            pass
        return out + [("/games", "🗂️ كل الألعاب"), ("/redeem", "🎟️ شحن أكواد UC"),
                      ("/battle", "⚔️ حاسبة معركة الشعبية"), ("/wallet", "💳 شحن المحفظة")]

    def _form(self, b: dict, presets: list[tuple[str, str]], full: bool) -> str:
        editing = bool(b["id"])
        if full and not editing:
            return f'<p class="muted">وصلت الحد: {MAX_STORED} لافتات. احذف وحدة قديمة عشان تضيف جديدة.</p>'
        in_list = any(v == b["link"] for v, _ in presets)
        img_note = (f'<div class="bn-now"><img class="bn-thumb" src="{esc(b["img"])}" alt=""><span class="hint-box">'
                    'الصورة الحالية. ارفع وحدة ثانية لو تبي تغيّرها.</span></div>' if b["img"] else "")
        inner = (
            '<input type="hidden" name="op" value="save">'
            + (f'<input type="hidden" name="id" value="{esc(b["id"])}">' if editing else "")
            + _select("kind", "النوع", list(KIND_NAMES.items()), b["kind"])
            + A.field("title", f"العنوان (لين {TITLE_MAX} حرف)", value=b["title"], required=False,
                      placeholder="مثلاً: عروض رمضان على الشدات")
            + A.field("text", f"سطر تحت العنوان (اختياري، لين {TEXT_MAX} حرف)", value=b["text"], required=False)
            + A.field("button", f"نص الزر (اختياري، لين {BUTTON_MAX} حرف)", value=b["button"], required=False,
                      placeholder="تسوّق الحين")
            + _select("link_pick", "وين يودّي الضغط", [("", "بدون رابط")] + presets, b["link"] if in_list else "")
            + A.field("link_custom", "أو رابط ثاني: صفحة من المتجر تبدأ بـ / أو رابط يبدأ بـ https://",
                      value="" if in_list else b["link"], required=False, ltr=True, placeholder="https://")
            + A.field("start", "تبدأ، بتوقيت الرياض (فاضي = على طول)", value=local_input(b["start"]), type_="datetime-local",
                      required=False, ltr=True)
            + A.field("end", "تنتهي، بتوقيت الرياض (فاضي = لين توقفها)", value=local_input(b["end"]), type_="datetime-local",
                      required=False, ltr=True)
            + img_note
            + '<label class="field"><span>صورة العرض (التنبيه ما له صورة)</span>'
              '<input type="file" name="image" accept="image/png,image/jpeg,image/webp"></label>'
            + _select("on", "الحالة", [("1", "🟢 شغّالة"), ("0", "⏸️ متوقفة")], "1" if b["on"] else "0")
        )
        form = A.form(PATH, self.csrf, inner, "حفظ التعديل" if editing else "إضافة اللافتة", multipart=True)
        cancel = f'<a class="btn btn--sm" href="{PATH}">إلغاء التعديل</a>' if editing else ""
        return form + cancel

    def _item(self, b: dict, i: int, last: int, now, shown: set[str], clicks: dict[str, int]) -> str:
        """One banner as a card (a table squeezes the words to a word a line on a phone)."""
        bid = b["id"]
        thumb = (f'<img class="bn-thumb" src="{esc(b["img"])}" alt="">' if b["img"]
                 else f'<span class="bn-thumb bn-thumb--none">{"📢" if b["kind"] == "notice" else "🖼️"}</span>')
        title = esc(b["title"]) if b["title"] else '<span class="muted">بدون عنوان</span>'
        text = f'<span class="bn-sub">{esc(b["text"])}</span>' if b["text"] else ""
        where = (f'<span class="bn-link" dir="ltr">{esc(b["link"])}{" ↗" if is_outside(b["link"]) else ""}</span>'
                 if b["link"] else '<span class="bn-sub muted">بدون رابط</span>')
        kind = "عرض" if b["kind"] == "offer" else "تنبيه"
        taps = f'<span class="bn-taps">الضغطات: <b>{clicks.get(bid, 0)}</b></span>' if b["link"] else ""
        acts = [
            A.post(PATH, self.csrf, "↑", fields={"op": "move", "id": bid, "dir": "up"}) if i > 0 else "",
            A.post(PATH, self.csrf, "↓", fields={"op": "move", "id": bid, "dir": "down"}) if i < last else "",
            f'<a class="btn btn--xs" href="{PATH}?edit={bid}">تعديل</a>',
            A.post(PATH, self.csrf, "إيقاف" if b["on"] else "تشغيل",
                   fields={"op": "switch", "id": bid, "on": "0" if b["on"] else "1"}),
            A.post(PATH, self.csrf, "حذف الصورة", fields={"op": "image_delete", "id": bid}) if b["img"] else "",
            A.post(PATH, self.csrf, "حذف", fields={"op": "delete", "id": bid}, style="btn--danger"),
        ]
        return (f'<li class="bn-item"><div class="bn-item__top">{thumb}<div class="bn-item__what">'
                f'<span class="bn-kind">{kind}</span><b>{title}</b>{text}{where}</div></div>'
                f'<div class="bn-item__meta">{_state_cell(b, now, shown)}{taps}</div>'
                f'<div class="bn-acts">{"".join(acts)}</div></li>')

    async def _show(self, editing: dict | None = None, flash: str = "", status: int = 200) -> None:
        s = self.s
        now = utcnow()
        items = await s.banners.all(fresh=True)
        clicks = await s.banners.clicks([b["id"] for b in items])
        shown = {b["id"] for b in home_offers(items, now)}
        presets = await self._presets()
        # what customers see, drawn with the store's stylesheet; every offer that hasn't ended, with its state
        offers = home_offers(items, now, preview=True)
        notices = [{**b, "state": state(b, now)} for b in items if b["kind"] == "notice" and showable(b)]
        notices = [n for n in notices if n["state"] != "ended"]
        preview = (promo_strip(offers, True, now) or '<p class="muted">ما فيه عروض للحين.</p>') + "".join(
            notice_bar(n, True, now) for n in notices)
        open_site = ('<p class="hint-box bn-open"><a href="/?preview=1" target="_blank" rel="noopener">'
                     'افتح المعاينة في الموقع</a> تشتغل لو كنت داخل الموقع بحسابك، وتطلع لك أنت بس.</p>')
        cards = "".join(self._item(b, i, len(items) - 1, now, shown, clicks) for i, b in enumerate(items))
        listing = f'<ul class="bn-list" role="list">{cards}</ul>' if cards else '<p class="muted">ما فيه لافتات للحين.</p>'
        form_title = "تعديل اللافتة" if editing and editing.get("id") else "لافتة جديدة"
        body = (A.panel("", HINT)
                + A.panel("المعاينة", f'<div class="bn-preview">{preview}</div>' + open_site)
                + A.panel(form_title, self._form(editing or EMPTY, presets, len(items) >= MAX_STORED))
                + A.panel(f"اللافتات ({len(items)} من {MAX_STORED})", listing))
        self.set_status(status)
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.finish(A.shell("لافتات الرئيسية", body, csrf=self.csrf, flash=flash or self.flash()))

    async def get(self) -> None:
        edit = self.get_query_argument("edit", "")
        editing = await self.s.banners.get(edit) if ID_RE.fullmatch(edit or "") else None
        await self._show(editing)

    async def post(self) -> None:
        op, bid = self.arg("op", 20), self.arg("id", 12)
        if op == "save":
            return await self._save(bid)
        if not ID_RE.fullmatch(bid):
            return self.back(PATH, "bad")
        s = self.s
        if op == "delete":
            found = await s.banners.get(bid)
            if found is None:
                return self.back(PATH, "notfound")
            if found["img"]:
                await s.delete_banner_image(bid)
            await s.banners.delete(bid)
            await self.log("banner_delete", bid)
            return self.back(PATH, "banner_deleted")
        if op == "move":
            await s.banners.move(bid, 1 if self.arg("dir", 4) == "down" else -1)
            await self.log("banner_move", bid)
            return self.back(PATH, "moved")
        if op == "switch":
            on = self.arg("on", 1) == "1"
            await s.banners.switch(bid, on)
            await self.log("banner_on" if on else "banner_off", bid)
            return self.back(PATH, "on" if on else "off")
        if op == "image_delete":
            await s.delete_banner_image(bid)
            await self.log("banner_image_delete", bid)
            return self.back(PATH, "image_del")
        self.back(PATH, "bad")

    async def _save(self, bid: str) -> None:
        s = self.s
        if bid and not ID_RE.fullmatch(bid):
            return self.back(PATH, "bad")
        old = await s.banners.get(bid) if bid else None
        if bid and old is None:
            return self.back(PATH, "notfound")
        kind = self.arg("kind", 10)
        if kind not in KINDS:
            return self.back(PATH, "bad")
        # what was typed, kept for the form if something needs fixing
        typed = {**EMPTY, "id": bid, "kind": kind, "img": old["img"] if old else "",
                 "title": clean_text(self.arg("title", 400), TITLE_MAX),
                 "text": clean_text(self.arg("text", 600), TEXT_MAX),
                 "button": clean_text(self.arg("button", 200), BUTTON_MAX),
                 "link": self.arg("link_custom", 400) or self.arg("link_pick", 400),
                 "on": self.arg("on", 1) != "0"}
        start_raw, end_raw = self.arg("start", 20), self.arg("end", 20)
        try:
            typed["link"] = clean_link(typed["link"])
        except ValueError:
            return await self._show(typed, "banner_link", 400)
        try:
            typed["start"], typed["end"] = parse_when(start_raw), parse_when(end_raw)
        except ValueError:
            return await self._show(typed, "banner_dates", 400)
        if typed["start"] and typed["end"] and as_time(typed["end"]) <= as_time(typed["start"]):
            return await self._show(typed, "banner_dates", 400)
        files = self.request.files.get("image") or []
        upload = files[0]["body"] if files and files[0].get("body") else b""
        if kind == "notice" and not typed["title"]:
            return await self._show(typed, "banner_empty", 400)
        if kind == "offer" and not (typed["title"] or upload or typed["img"]):
            return await self._show(typed, "banner_empty", 400)
        picture = b""
        if kind == "offer" and upload:
            try:  # checked before anything is saved
                picture = await s.banner_image(upload)
            except ValueError:
                return await self._show(typed, "image_bad", 400)
        try:
            new_id = await s.banners.save(typed, bid)
        except ValueError as exc:
            return self.back(PATH, "banner_full" if str(exc) == "full" else "notfound")
        if picture:
            await s.save_banner_image(new_id, picture, ready=True)
        elif kind == "notice" and old and old["img"]:
            await s.delete_banner_image(new_id)  # a notice has no picture
        await self.log("banner_edit" if bid else "banner_add", f"{new_id} {kind}")
        self.back(PATH, "banner_saved")


def banner_routes(kw: dict) -> list:
    return [(rf"{PATH}/?", BannersPage, kw)]
