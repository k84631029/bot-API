"""Owner panel: 🗂️ the store's showcase. The games in the order customers see them,
each game's packs in order, how pack names show, where the quantity sits, a
description for every pack (its details sheet), and for a game of his own products how
it takes orders. Saved by showcase.Showcase."""
from __future__ import annotations

from . import admin_pages as A
from .admin_web import _Admin
from .own import is_own_id
from .shop_pages import _pack, app_icon, esc, rich
from .showcase import DEFAULT_MODE, FLOWS, MAX_DESC, MAX_MODE, NAME_MODES, NAME_SIZES, QTY_PLACES, Showcase, moved

HOME = "/admin/showcase"
QTY_NAMES = {
    "card": ("داخل خانة البيانات", "تحت آيدي اللاعب أو بيانات الطلب، في نفس الكرت."),
    "packs": ("تحت الباقات مباشرة", "أول ما يختار الباقة يلقى الكمية تحتها."),
    "step": ("خطوة لحالها", "خطوة «الكمية» بين الباقات والبيانات، برقم خاص فيها."),
}
MODE_NAMES = {"auto": ("تلقائي", "لو في الاسم رقم، يطلع الرقم كبير والباقي تحته (60 ثم شدة)."),
              "full": ("الاسم كامل", "الاسم مثل ما هو مكتوب، بدون تكبير الرقم.")}
SIZE_NAMES = {"s": "صغير", "m": "عادي", "l": "كبير"}
FLOW_NAMES = {
    "page": ("الخطوات في الصفحة", "مثل باقي منتجاتك: تختار المنتج وتعبّي خاناته تحته في نفس الصفحة."),
    "friend": ("مثل قسم المزود: التسليم داخل ببجي",
               "بطاقات، و«اطلب الآن» يفتح نافذة الخانات (خانة الآيدي أرقام بس)، وتحت المنتجات شرح «كذا يوصلك طلبك» "
               "بصورك من داخل ببجي. الطلب يوصلك في البوت مثل أي منتج يدوي: تضيفه داخل اللعبة، تدخلون الطور "
               "وترسل الهيبة، وبعدها تضغط «تم التسليم»."),
}
KIND_NAMES = {"id": "شحن المزود", "code": "كود", "service": "خدمة"}
MARKS_HINT = ('<div class="hint-box sc-marks"><p>طريقة الكتابة (لين ' + str(MAX_DESC) + ' حرف):</p><ul>'
              '<li><code dir="ltr"># </code>في أول السطر: عنوان صغير</li>'
              '<li><code dir="ltr">- </code>في أول السطر: نقطة في قائمة</li>'
              '<li><code dir="ltr">&gt; </code>في أول السطر: ملاحظة في مربع</li>'
              '<li><code dir="ltr">**كلمة**</code>: خط عريض</li>'
              '<li>سطر فاضي: فقرة جديدة</li></ul></div>')


def _choices(name: str, options: dict, current: str) -> str:
    """Radio cards: the option's name, and a line on what it does."""
    cells = ""
    for value, label in options.items():
        title, line = label if isinstance(label, tuple) else (label, "")
        cells += (f'<label class="opt"><input type="radio" name="{name}" value="{value}"'
                  f'{" checked" if value == current else ""}><span><b>{esc(title)}</b>'
                  + (f'<small>{esc(line)}</small>' if line else "") + "</span></label>")
    return f'<div class="opts">{cells}</div>'


def _moves(path: str, csrf: str, fields: dict, first: bool, last: bool) -> str:
    """Up one, down one, to the top. Each is its own small form (the panel runs no script)."""
    def btn(how: str, mark: str, words: str) -> str:
        return A.post(path, csrf, f'<span aria-hidden="true">{mark}</span><span class="sr">{words}</span>',
                      fields={**fields, "how": how}, style="sc-mv")
    out = (btn("top", "⤒", "للأول") + btn("up", "↑", "فوق")) if not first else ""
    out += btn("down", "↓", "تحت") if not last else ""
    return f'<div class="sc-moves">{out}</div>'


class _Showcase(_Admin):
    @property
    def showcase(self) -> Showcase:
        return Showcase(self.s.repo, self.s.runtime)

    async def store_cats(self) -> list[dict] | None:
        """The games as customers see them now (None: the web store is off)."""
        shop = self.s.app.bot_data.get("shop")
        if shop is None:
            return None
        self.s.runtime.invalidate()
        return await shop.categories()

    def store_off(self) -> None:
        self.page("ترتيب وعرض المتجر", A.panel("", '<p class="muted">المتجر على الموقع مو شغّال، '
                                                    "فما فيه شي يترتب.</p>"))


class ShowcasePage(_Showcase):
    async def get(self) -> None:
        cats = await self.store_cats()
        if cats is None:
            return self.store_off()
        sc, _ = await self.showcase.data(fresh=True)
        place = self.showcase.qty_place(sc)
        qty = A.form(HOME, self.csrf, '<input type="hidden" name="do" value="qty">'
                     + _choices("place", QTY_NAMES, place)
                     + '<p class="hint-box">لكل الألعاب. الخانة تطلع بس للباقات اللي فيها كمية '
                       "(منتجاتك اللي حطيت لها أعلى كمية، وباقات المزود بالكمية).</p>", "حفظ")
        items = ""
        for i, c in enumerate(cats):
            kinds = {}
            for p in c["products"]:
                kinds[p.get("delivery", "id")] = kinds.get(p.get("delivery", "id"), 0) + 1
            badges = " ".join(f'<span class="sc-kind sc-kind--{k}">{KIND_NAMES[k]} {n}</span>'
                              for k, n in kinds.items())
            items += (f'<li class="sc-pack" id="c-{c["key"]}"><div class="sc-pack__top">'
                      f'<span class="n sc-pos">{i + 1}</span>'
                      f'<a class="sc-game" href="{HOME}/{c["key"]}">{app_icon(c, "app-ic--sm")}'
                      f'<span><b dir="auto">{esc(c["name"])}</b><small>{badges}</small></span></a>'
                      + _moves(HOME, self.csrf, {"do": "move", "key": c["key"]}, i == 0, i == len(cats) - 1)
                      + "</div></li>")
        reset = ("" if not sc.get("cats") else
                 '<div class="row-actions" style="margin-top:12px">'
                 + A.post(HOME, self.csrf, "رجّع الترتيب التلقائي", fields={"do": "reset"}, style="btn--quiet",
                          size="btn--sm") + "</div>")
        games = ((f'<ol class="sc-packs" role="list">{items}</ol>' if items else '<p class="muted">ما فيه ألعاب معروضة.</p>')
                 + reset
                 + '<p class="hint-box" style="margin-top:12px">نفس الترتيب في الرئيسية وصفحة الألعاب. '
                   "اضغط على اللعبة عشان ترتّب باقاتها، وتكتب وصف كل باقة، وتختار شكل الأسماء.</p>")
        body = A.panel("الألعاب بالترتيب", games) + A.panel("مكان خانة الكمية", qty)
        self.page("ترتيب وعرض المتجر", body)

    async def post(self) -> None:
        do = self.arg("do", 10)
        if do == "qty":
            if self.arg("place", 10) not in QTY_PLACES:
                return self.back(HOME, "bad")
            await self.showcase.set_qty_place(self.arg("place", 10))
            await self.log("showcase_qty", self.arg("place", 10))
            return self.back(HOME)
        if do == "reset":
            await self.showcase.reset_games_order()
            await self.log("showcase_games_reset", "")
            return self.back(HOME, "order_reset")
        if do == "move":
            cats = await self.store_cats()
            key = self.arg("key", 20)
            if cats is None or key not in [c["key"] for c in cats]:
                return self.back(HOME, "notfound")
            await self.showcase.set_games_order(moved([c["key"] for c in cats], key, self.arg("how", 5)))
            await self.log("showcase_game_move", f"{key} {self.arg('how', 5)}")
            return self.redirect(f"{HOME}?m=moved#c-{key}")
        self.back(HOME, "bad")


class ShowcaseGame(_Showcase):
    async def _cat(self, key: str) -> dict | None:
        cats = await self.store_cats()
        if cats is None:
            self.store_off()
            return None
        cat = next((c for c in cats if c["key"] == key), None)
        if cat is None:
            self.back(HOME, "notfound")
        return cat

    async def get(self, key: str) -> None:
        cat = await self._cat(key)
        if cat is None:
            return
        path = f"{HOME}/{key}"
        mode, size = cat["name_mode"], cat["name_size"]
        preview = "".join(_pack(p, self.s.money, i == 0, mode, size) for i, p in enumerate(cat["products"][:3]))
        display = A.form(path, self.csrf, '<input type="hidden" name="do" value="display">'
                         + '<p class="sc-label">اسم الباقة</p>' + _choices("mode", MODE_NAMES, mode)
                         + '<p class="sc-label">حجم الخط</p>' + _choices("size", SIZE_NAMES, size), "حفظ")
        display += (f'<p class="sc-label">كذا تطلع للعملاء</p><div class="packs sc-preview" inert>{preview}</div>')
        items = ""
        products = cat["products"]
        opened = self.get_query_argument("p", "")
        for i, p in enumerate(products):
            kind = p.get("delivery", "id")
            state = ("نفد" if p.get("stock") == 0 else "معروضة")
            rename = (f'<a href="/admin/own/{p["id"]}">الاسم والسعر والكمية والأكواد ←</a>' if is_own_id(p["id"])
                      else f'<a href="/admin/products/{key}">الاسم والإظهار ←</a>')
            desc = p.get("desc", "")
            more = (f'<details class="sc-more"{" open" if opened == str(p["id"]) else ""}>'
                    f'<summary>الوصف{" ✓" if desc else ""}</summary>'
                    + A.form(path, self.csrf, f'<input type="hidden" name="do" value="desc">'
                             f'<input type="hidden" name="pid" value="{p["id"]}">'
                             f'<label class="field"><span>يطلع في نافذة تفاصيل الباقة (زر العين)</span>'
                             f'<textarea name="desc" rows="5" maxlength="{MAX_DESC}" dir="auto" '
                             f'placeholder="# وش تحصل&#10;- 60 شدة تنضاف لحسابك&#10;> تأكد من الآيدي">{esc(desc)}</textarea></label>'
                             + MARKS_HINT, "حفظ الوصف", style="btn--primary")
                    + (f'<p class="sc-label">كذا يطلع</p><div class="sc-desc rt">{rich(desc)}</div>' if desc else "")
                    + f'<p class="sc-link">{rename}</p></details>')
            items += (f'<li class="sc-pack" id="p-{p["id"]}"><div class="sc-pack__top">'
                      f'<span class="n sc-pos">{i + 1}</span>'
                      f'<div class="sc-pack__t"><b dir="auto">{esc(p["name"])}</b>'
                      f'<small><span class="sc-kind sc-kind--{kind}">{KIND_NAMES[kind]}</span> '
                      f'<bdi class="n">{esc(self.s.money(p["price"]))}</bdi> · {state}</small></div>'
                      + _moves(path, self.csrf, {"do": "move", "pid": str(p["id"])}, i == 0, i == len(products) - 1)
                      + f'</div>{more}</li>')
        saved, _ = await self.showcase.data(fresh=True)
        reset = ("" if key not in (saved.get("packs") or {}) else
                 '<div class="row-actions" style="margin-top:12px">'
                 + A.post(path, self.csrf, "رجّع الترتيب التلقائي (من الأرخص)", fields={"do": "reset"},
                          style="btn--quiet", size="btn--sm") + "</div>")
        body = (A.panel("الباقات بالترتيب", f'<ol class="sc-packs" role="list">{items}</ol>' + reset)
                + A.panel("شكل الباقات في هذي اللعبة", display))
        if any(is_own_id(p["id"]) for p in products) and not any(not is_own_id(p["id"]) for p in products):
            flow = cat.get("flow") or {}
            body += A.panel("طريقة الطلب في هذي اللعبة", A.form(
                path, self.csrf, '<input type="hidden" name="do" value="flow">'
                + _choices("kind", FLOW_NAMES, flow.get("kind", "page"))
                + f'<label class="field"><span>اسم الطور اللي ترسل فيه الطلب</span>'
                  f'<input name="mode" maxlength="{MAX_MODE}" dir="auto" value="{esc(flow.get("mode", DEFAULT_MODE))}" '
                  f'placeholder="{esc(DEFAULT_MODE)}"></label>'
                + '<p class="hint-box">لهذي اللعبة بس. الاسم يطلع في الشرح وفي ملاحظة النافذة. '
                  "الخانة اللي اسمها فيه «ايدي» (مثل «ايدي ببجي») تصير أرقام بس، وتطلع في الشرح مثل ما يعبيها العميل.</p>", "حفظ"))
        self.page(cat["name"], body, back=(HOME, "ترتيب وعرض المتجر"))

    async def post(self, key: str) -> None:
        cat = await self._cat(key)
        if cat is None:
            return
        path = f"{HOME}/{key}"
        do = self.arg("do", 10)
        pids = [str(p["id"]) for p in cat["products"]]
        if do == "display":
            mode, size = self.arg("mode", 5), self.arg("size", 2)
            if mode not in NAME_MODES or size not in NAME_SIZES:
                return self.back(path, "bad")
            await self.showcase.set_game(key, mode, size)
            await self.log("showcase_display", f"{key} {mode} {size}")
            return self.back(path)
        if do == "flow":
            kind = self.arg("kind", 10)
            if kind not in FLOWS or not any(is_own_id(p["id"]) for p in cat["products"]):
                return self.back(path, "bad")
            await self.showcase.set_flow(key, kind, self.arg("mode", 120))
            await self.log("showcase_flow", f"{key} {kind}")
            return self.back(path)
        if do == "reset":
            await self.showcase.reset_packs_order(key)
            await self.log("showcase_packs_reset", key)
            return self.back(path, "order_reset")
        pid = self.arg("pid", 12)
        if pid not in pids:
            return self.back(path, "notfound")
        if do == "move":
            await self.showcase.set_packs_order(key, moved(pids, pid, self.arg("how", 5)))
            await self.log("showcase_pack_move", f"{key} {pid} {self.arg('how', 5)}")
            return self.redirect(f"{path}?m=moved#p-{pid}")
        if do == "desc":
            await self.showcase.set_desc(int(pid), self.get_body_argument("desc", "") or "")
            await self.log("showcase_desc", pid)
            return self.redirect(f"{path}?m=desc_saved&p={pid}#p-{pid}")
        self.back(path, "bad")


def showcase_routes(kw: dict) -> list:
    return [(rf"{HOME}/?", ShowcasePage, kw), (rf"{HOME}/([0-9a-f]{{10}})", ShowcaseGame, kw)]
