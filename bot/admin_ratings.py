"""Owner panel: ⭐ «التقييمات»: what customers gave their completed orders (ratings.py), by game and
by product, and the newest ratings with the notes left after 3 stars or less (only the owner reads
those). Plain page, no scripts, like the rest of the panel."""
from __future__ import annotations

from . import admin_pages as A
from .admin_web import _Admin
from .catalog import Category, category_key
from .g4s import G4SError, G4SUnavailable
from .ratings import NOTE_UPTO, SHOW_FROM, TELL_UPTO, stars_text
from .repo import utcnow
from .shop_pages import esc, nice_when, ratings_word

PATH = "/admin/ratings"


def stars_word(n: int) -> str:
    """"نجمة", "نجمتين", "3 نجوم"."""
    return {1: "نجمة", 2: "نجمتين"}.get(n) or f"{n} نجوم"


HINT = ('<p class="hint-box">العميل يقيّم الطلب بعد ما يكتمل، من البوت أو من صفحة الطلب في الموقع، مرة وحدة '
        'وما يقدر يغيّرها. التقييم ينحسب للباقة اللي اشتراها.</p>'
        '<p class="hint-box">تحت اسم كل لعبة في الموقع يطلع تقييمها: كل تقييمات باقاتها مع بعض، بعد ما توصل '
        f'{ratings_word(SHOW_FROM)}. في الرئيسية ما يطلع شي.</p>'
        f'<p class="hint-box">لو قيّم العميل {stars_word(NOTE_UPTO)} أو أقل يقدر يكتب لك ملاحظة، وما يشوفها أحد غيرك. '
        f'توصلك رسالة في البوت مع كل تقييم {stars_word(TELL_UPTO)} أو أقل، ومع كل ملاحظة.</p>')


def _avg(n: int, total: int) -> str:
    return f"{total / n:.1f}" if n else "-"


def _stars(n: int) -> str:
    return f'<span class="rt-stars" aria-label="{n} من 5">{stars_text(n)}</span>'


class RatingsPage(_Admin):
    async def _names(self, pids, latest: list[dict]) -> dict[int, tuple[str, str]]:
        """product id -> (its name, its game's name), as the store shows them."""
        fallback = {r["pid"]: r["product_name"] for r in reversed(latest)}
        out = {}
        for pid in pids:
            name, game = fallback.get(pid) or f"#{pid}", "-"
            try:
                p = await self.s.catalog.product(pid)
            except (G4SError, G4SUnavailable):
                p = None
            if p is not None:
                name = await self.s.runtime.product_name(p)
                game = await self.s.runtime.category_name(Category(category_key(p.category_name), p.category_name, []))
            out[pid] = (name, game)
        return out

    async def get(self) -> None:
        ratings = self.s.orders.ratings
        totals = await ratings.totals(fresh=True)
        latest = await ratings.latest(80)
        names = await self._names(sorted(totals), latest)
        n_all = sum(int(t.get("n") or 0) for t in totals.values())
        sum_all = sum(int(t.get("sum") or 0) for t in totals.values())
        each = [sum(int(t.get(f"s{k}") or 0) for t in totals.values()) for k in range(1, 6)]
        low = each[0] + each[1]
        notes = sum(1 for r in latest if r["note"])
        kpis = "".join(f'<div class="kpi"><small>{a}</small><b>{b}</b></div>' for a, b in [
            ("المتوسط", f"{_avg(n_all, sum_all)} من 5" if n_all else "-"), ("عدد التقييمات", f"{n_all:,}"),
            ("نجمة ونجمتين", f"{low:,}"), ("ملاحظات (آخر 80)", f"{notes:,}")])
        bars = ""
        if n_all:
            for k in range(5, 0, -1):
                share = each[k - 1] / n_all * 100
                bars += (f'<div class="rt-bar"><span>{k}★</span><i><b style="width:{share:.0f}%"></b></i>'
                         f'<small>{each[k - 1]:,}</small></div>')
        body = f'<div class="kpis">{kpis}</div>'
        if bars:
            body += A.panel("توزيع النجوم", f'<div class="rt-bars">{bars}</div>')

        games: dict[str, list[int]] = {}
        for pid in totals:
            games.setdefault(names[pid][1], []).append(pid)
        rows = []
        for game, pids in sorted(games.items(), key=lambda g: -sum(int(totals[p].get("n") or 0) for p in g[1])):
            n = sum(int(totals[p].get("n") or 0) for p in pids)
            total = sum(int(totals[p].get("sum") or 0) for p in pids)
            shown = ('<span class="state state--on">ظاهر</span>' if n >= SHOW_FROM
                     else f'<span class="state state--wait">بعد {ratings_word(SHOW_FROM - n)}</span>')
            rows.append([esc(game), f'<b class="n">{_avg(n, total)}</b>', f'<span class="n">{n:,}</span>', shown])
        body += A.panel("حسب اللعبة", A.table(["اللعبة", "المتوسط", "التقييمات", "تحت اسم اللعبة"], rows,
                                              "ما فيه تقييمات للحين."))
        rows = []
        for pid in sorted(totals, key=lambda p: (names[p][1], -int(totals[p].get("n") or 0))):
            t = totals[pid]
            n, total = int(t.get("n") or 0), int(t.get("sum") or 0)
            bad = int(t.get("s1") or 0) + int(t.get("s2") or 0)
            rows.append([f'{esc(names[pid][0])}<span class="bn-sub">{esc(names[pid][1])}</span>',
                         f'<b class="n">{_avg(n, total)}</b>', f'<span class="n">{n:,}</span>',
                         f'<span class="n{" rt-low" if bad else ""}">{bad:,}</span>'])
        body += A.panel("حسب المنتج", A.table(["المنتج", "المتوسط", "التقييمات", "نجمة ونجمتين"], rows,
                                              "ما فيه تقييمات للحين."))

        now = utcnow()
        items = ""
        for r in latest:
            name, game = names.get(r["pid"], (r["product_name"], "-"))
            flag = ('<span class="state state--off">منخفض</span>' if r["stars"] <= TELL_UPTO else "")
            note = (f'<blockquote class="rt-note" dir="auto">{esc(r["note"])}</blockquote>' if r["note"] else "")
            items += (f'<li class="bn-item rt-item{" rt-item--low" if r["stars"] <= TELL_UPTO else ""}">'
                      f'<div class="bn-item__top"><div class="bn-item__what">{_stars(r["stars"])}'
                      f'<b dir="auto">{esc(name)}</b><span class="bn-sub">{esc(game)} · {esc(nice_when(r["at"], now))}</span>'
                      f'</div>{flag}</div>{note}'
                      f'<a class="rt-open" href="/admin/order?q={esc(r["order"])}">تفاصيل الطلب</a></li>')
        listed = (f'<ul class="bn-list">{items}</ul>' if items else '<p class="muted">ما فيه تقييمات للحين.</p>')
        body += A.panel("آخر التقييمات", listed) + A.panel("", HINT)
        self.page("⭐ التقييمات", body)


def rating_routes(kw: dict) -> list:
    return [(rf"{PATH}/?", RatingsPage, kw)]
