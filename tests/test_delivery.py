"""How long each pack really takes: from paying to completion, over its last completed orders, shown
beside its price and in its details; a pack with too few orders shows none, and a slow one isn't
called instant."""
from __future__ import annotations

import json
import re
from datetime import timedelta
from decimal import Decimal

from bot import delivery
from bot.catalog import category_key
from bot.delivery import DOC, KEEP, TIMES, typical, within
from bot.jobs import delivery_times_job
from bot.repo import ORDERS, utcnow
from tests.test_ratings import _bought, h  # noqa: F401  (h: fixture)
from tests.test_tglogin import CUSTOMER, env  # noqa: F401  (env: fixture)


async def _orders(har, took: list[int], pid: int = 18, status: str = "accept", ago: timedelta = timedelta(hours=1)) -> None:
    """Orders of a pack that took so many seconds, the last one completed `ago`."""
    end = utcnow() - ago
    for i, secs in enumerate(took):
        done = end - timedelta(minutes=len(took) - 1 - i)
        await har.store.set(ORDERS, f"{status}-{pid}-{done.timestamp()}-{i}", {
            "user_hash": "someone", "status": status, "product_id": pid, "product_name": "x", "qty": 1,
            "created_at": done - timedelta(seconds=secs), "updated_at": done})


def test_the_words_never_promise_less_than_it_takes():
    said = {0: "ثواني", 10: "ثواني", 11: "30 ثانية", 31: "دقيقة", 60: "دقيقة", 61: "دقيقتين", 121: "3 دقائق",
            600: "10 دقائق", 601: "15 دقيقة", 3300: "55 دقيقة", 3301: "ساعة", 3600: "ساعة", 3601: "ساعتين",
            7201: "3 ساعات", 39601: "12 ساعة", 82801: "يوم", 86401: "يومين", 259201: "4 أيام"}
    assert {s: within(s) for s in said} == {s: f"خلال {w}" for s, w in said.items()}


def test_it_covers_four_orders_out_of_five():
    assert typical([5, 5, 5, 5]) is None  # too few to say
    assert typical([9, 7, 900, 8, 6]) == 9  # one that went wrong doesn't speak for the rest
    assert typical([9, 7, 900, 800, 6]) == 800  # two of five do
    assert typical(list(range(1, 21))) == 16


async def test_only_completed_recent_orders_count(h, monkeypatch):  # noqa: F811
    times = h.svc.orders.times
    assert await times.secs(18) is None
    await _orders(h, [20] * 4)
    await _orders(h, [5000] * 9, status="reject")
    await _orders(h, [5000] * 9, status="wait")
    await _orders(h, [5000] * 9, ago=timedelta(days=31))
    assert await times.refresh() == 4 and await times.secs(18) is None  # four aren't enough
    await _orders(h, [20], ago=timedelta(minutes=-30))  # an hour later, one more
    monkeypatch.setattr(delivery, "utcnow", lambda: utcnow() + timedelta(hours=1))
    assert await times.refresh() == 1 and await times.secs(18) == 20
    assert await times.secs(365) is None  # each pack its own


async def test_a_real_order_is_measured_from_paying_to_completion(h, monkeypatch):  # noqa: F811
    order = await _bought(h, result="wait")
    doc = await h.store.get(ORDERS, order)
    await h.store.merge(ORDERS, order, {"created_at": doc["created_at"] - timedelta(seconds=90)})
    await h.svc.repo.finalize(order, "accept")
    await h.svc.orders.ratings.rate(order, h.svc.repo.user_hash(CUSTOMER), 5)  # later changes don't move it
    monkeypatch.setattr(delivery, "SETTLE", timedelta(0))
    assert await h.svc.orders.times.refresh() == 1
    [(_, took)] = json.loads((await h.store.get(TIMES, DOC))["rows"])["18"]
    assert 90 <= took <= 92


async def test_each_order_is_read_once_and_nothing_private_is_kept(h, monkeypatch):  # noqa: F811
    times, reads = h.svc.orders.times, []
    monkeypatch.setattr(delivery, "PAGE", 7)
    real = h.store.query

    async def counted(collection, *a, **kw):
        rows = await real(collection, *a, **kw)
        reads.extend(rows if collection == ORDERS else [])
        return rows

    monkeypatch.setattr(h.store, "query", counted)
    await _orders(h, list(range(1, 31)))
    before = {k: dict(v) for k, v in h.store.data[ORDERS].items()}
    assert await times.refresh() == 30 and len(reads) <= 30 + 5  # a page's last one starts the next page
    kept = await h.store.get(TIMES, DOC)
    assert set(kept) == {"upto", "rows"} and [s for _, s in json.loads(kept["rows"])["18"]] == list(range(11, 31))
    assert len(json.loads(kept["rows"])["18"]) == KEEP and h.store.data[ORDERS] == before  # no order is touched
    reads.clear()
    assert await times.refresh() == 0 and not reads  # an hour with no orders costs nothing
    fresh = delivery.DeliveryTimes(h.svc.repo)  # after a restart: what was kept
    assert await fresh.secs(18) == await times.secs(18) == 26


async def test_orders_of_the_same_moment_are_all_counted(h, monkeypatch):  # noqa: F811
    monkeypatch.setattr(delivery, "PAGE", 3)
    done = utcnow() - timedelta(hours=1)
    for i in range(3):
        await h.store.set(ORDERS, f"same-{i}", {"status": "accept", "product_id": 18, "created_at": done, "updated_at": done})
    await _orders(h, [4] * 5, ago=timedelta(minutes=20))
    assert await h.svc.orders.times.refresh() == 8


async def test_the_page_opens_when_the_times_cannot_be_read(env, monkeypatch):  # noqa: F811
    site, _ = env
    real = site.h.store.get

    async def broken(collection, key):
        if collection == TIMES:
            raise ConnectionError
        return await real(collection, key)

    monkeypatch.setattr(site.h.store, "get", broken)
    page = await _page(site)
    assert "data-sel-time" not in page and "شحن فوري" in page
    await delivery_times_job(type("C", (), {"application": site.h.app})())  # and the job doesn't fall


# -- the page ------------------------------------------------------------------------------
async def _page(site, path: str = "/i/18") -> str:
    await site.h.svc.repo.set_products_visible([18, 365], True)
    site.h.svc.runtime.invalidate()
    r = await site.get(path)
    assert r.code == 200
    return r.body.decode()


async def test_beside_the_price_and_in_the_details(env):  # noqa: F811
    site, _ = env
    page = await _page(site)
    assert "data-sel-time" not in page and "وقت التوصيل" not in page and 'data-time=""' in page  # nothing known yet
    await _orders(site.h, [40, 41, 42, 43, 44])
    await delivery_times_job(type("C", (), {"application": site.h.app})())
    page = await _page(site)
    bar = page.split('class="buybar__sum"', 1)[1].split("</div>", 1)[0]
    assert "<span>غالباً يوصل خلال دقيقة</span>" in bar and "data-sel-time>" in bar
    assert page.count('data-time="غالباً يوصل خلال دقيقة"') == 1  # the others have none of their own yet
    sheet = page.split('<template data-sheet-for="18">', 1)[1].split("</template>", 1)[0]
    assert "وقت التوصيل" in sheet and "غالباً يوصل خلال دقيقة. محسوب" in sheet and "شحن فوري" in sheet
    assert page.count("وقت التوصيل") == 1


async def test_each_pack_of_a_game_speaks_for_itself(env):  # noqa: F811
    site, _ = env
    own = site.h.svc.catalog.own
    a, b, c = [await own.create(n, "بطاقات", Decimal(p), Decimal(1), "instant", []) for n, p in (("أ", 10), ("ب", 20), ("ج", 30))]
    for pid in (a, b, c):
        await own.add_codes(pid, f"CODE-{pid}-1")
    await _orders(site.h, [3] * 5, pid=a)
    await _orders(site.h, [2400] * 5, pid=b)
    await site.h.svc.orders.times.refresh()

    def shown(page: str) -> tuple[list[str], str]:
        head = page.split('class="ghero__meta"', 1)[1].split("</p>", 1)[0]
        tags = [t for hidden, t in re.findall(r'<span class="tag"[^>]*?( hidden)?><svg.*?</svg>([^<]+)</span>', head) if not hidden]
        bar = re.search(r"data-sel-time( hidden)?>.*?<span>([^<]*)</span>", page.split('class="buybar__sum"', 1)[1])
        return tags, "" if bar.group(1) else bar.group(2)

    assert shown(await _page(site, f"/i/{a}")) == (["تسليم فوري"], "غالباً يوصل خلال ثواني")
    page = await _page(site, f"/i/{b}")
    assert shown(page) == (["تسليم تلقائي"], "غالباً يوصل خلال 40 دقيقة") and page.count('data-slow="1"') == 1
    assert shown(await _page(site, f"/i/{c}")) == (["تسليم فوري"], "")  # no time of its own yet: hidden until one is picked


async def test_a_slow_pack_is_not_called_instant(env):  # noqa: F811
    site, _ = env
    assert "شحن فوري" in await _page(site)
    await _orders(site.h, [2400] * 5)
    await site.h.svc.orders.times.refresh()
    page = await _page(site)
    assert "غالباً يوصل خلال 40 دقيقة" in page and "شحن تلقائي" in page
    sheet = page.split('<template data-sheet-for="18">', 1)[1].split("</template>", 1)[0]
    assert "شحن فوري" not in sheet and "شحن تلقائي" in sheet
    assert "الشحن فوري" not in page and "يوصلك فوراً" not in page
    key = category_key((await site.h.svc.catalog.product(18)).category_name)
    assert "غالباً يوصل خلال 40 دقيقة" in await _page(site, f"/c/{key}")
