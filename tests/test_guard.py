"""What a stranger can't do to the server: fill its memory, hold its connections, run up the
database bill, get round the limits, or learn who has an account."""
import asyncio
import io
import json
import re
from datetime import timedelta
from pathlib import Path

import pytest
from PIL import Image

from bot import admin as admin_module
from bot import guard
from bot import shop as shop_module
from bot.guard import OWNER_BODY, VISITOR_BODY, Decoy, Limiter, visitor_key
from bot.images import BadImage, compress
from bot.repo import utcnow
from bot.shop_web import EVERYTHING
from tests.test_admin import CUSTOMER, OWNER, site  # noqa: F401  (site: fixture)
from tests.test_tglogin import _login_buttons_on, env, tapped  # noqa: F401  (fixtures)

STRANGER = 987654321
MB = 1024 * 1024
REAL_WAIT = guard.STEADY_SECONDS  # as it is on the server (tests/conftest.py takes it off)


async def _raw(url: str, head: str, body: bytes = b"", wait: float = 5) -> bytes:
    """Sends the bytes as they are and reads the first line of the answer (b"" if just dropped)."""
    reader, writer = await asyncio.open_connection("127.0.0.1", int(url.rsplit(":", 1)[1]))
    try:
        writer.write(head.replace("\n", "\r\n").encode() + b"\r\n\r\n" + body)
        await writer.drain()
        return (await asyncio.wait_for(reader.read(400), wait)).split(b"\r\n")[0]
    except ConnectionError:
        return b""
    finally:
        writer.close()


# -- how much, and how slowly --------------------------------------------------------------
async def test_a_visitor_cannot_send_much(site):  # noqa: F811
    for path, cookie in (("/api/quote", ""), ("/p/" + "0" * 32 + "/pay", ""), ("/admin/logo", ""),
                         ("/admin/logo", "\nCookie: tra=made-up"), ("/tg/tgsecret", ""), ("/admin/logo?/tg/tgsecret", "")):
        head = f"POST {path} HTTP/1.1\nHost: x\nContent-Length: {5 * MB}{cookie}"
        assert await _raw(site.url, head) in (b"HTTP/1.1 400 Bad Request", b""), path  # before a byte of it is read
    chunk = b"%x\r\n" % (VISITOR_BODY + 1) + b"x" * (VISITOR_BODY + 1) + b"\r\n0\r\n\r\n"
    head = "POST /api/quote HTTP/1.1\nHost: x\nTransfer-Encoding: chunked"
    assert await _raw(site.url, head, chunk) in (b"HTTP/1.1 400 Bad Request", b"")  # nor without saying how much
    small = b"x" * 70_000
    head = f"POST /tg/tgsecret HTTP/1.1\nHost: x\nContent-Length: {len(small)}"
    assert (await _raw(site.url, head, small)).startswith(b"HTTP/1.1 403")  # an ordinary size is read and answered


async def test_the_owner_still_sends_big_pictures(site):  # noqa: F811
    await site.login()
    admin = site.h.app.bot_data["admin"]
    token = site.cookie.split("=", 1)[1]
    csrf = await site.csrf("/admin/logo")
    assert admin.is_live(token) and not admin.is_live("made-up") and not admin.is_live("")
    raw = io.BytesIO()
    Image.effect_noise((1700, 1700), 90).convert("RGB").save(raw, "PNG")
    assert 4 * MB < len(raw.getvalue()) < 8 * MB
    body = (f'--XyZ\r\nContent-Disposition: form-data; name="csrf"\r\n\r\n{csrf}\r\n--XyZ\r\nContent-Disposition: form-data; '
            'name="image"; filename="a.png"\r\nContent-Type: image/png\r\n\r\n').encode() + raw.getvalue() + b"\r\n--XyZ--\r\n"
    r = await site.post("/admin/logo", {}, body=body, content_type="multipart/form-data; boundary=XyZ")
    assert r.code == 302 and await admin.runtime.store_logo()
    await admin.logout(token)
    assert not admin.is_live(token)  # signed out: a stranger again


async def test_an_unfinished_request_is_dropped(site, monkeypatch):  # noqa: F811
    monkeypatch.setattr(guard, "VISITOR_SECONDS", 0.2)
    head = "POST /tg/tgsecret HTTP/1.1\nHost: x\nContent-Length: 1000"
    assert await _raw(site.url, head, b"only this", wait=3) == b""  # closed, not held


def test_the_sizes_leave_room_for_what_is_real():
    assert 64 * 1024 < VISITOR_BODY <= 128 * 1024 and OWNER_BODY > 8 * MB and REAL_WAIT >= 0.5


# -- how often -----------------------------------------------------------------------------
async def test_made_up_sign_ins_stop_reaching_the_database(env, monkeypatch):  # noqa: F811
    site, _ = env  # noqa: F811
    store, reads = site.h.store, []
    real = store.get

    async def counted(collection, key):
        reads.append(collection)
        return await real(collection, key)

    monkeypatch.setattr(store, "get", counted)
    codes = [(await site.get("/account", f"trs=made-up-{i}")).code for i in range(EVERYTHING + 60)]
    assert codes[-1] == 429 and reads.count("web_sessions") <= EVERYTHING
    r = await site.client.fetch(site.url + "/api/quote", method="POST", body="{}", raise_error=False)
    assert r.code == 429 and "error" in json.loads(r.body)


def test_one_home_counts_as_one_visitor():
    class Request:
        remote_ip = "10.0.0.9"

        def __init__(self, ip):
            self.headers = {"CF-Connecting-IP": ip}

    def key(ip):
        return visitor_key(type("H", (), {"request": Request(ip)})())

    limit = Limiter(6)
    assert sum(limit.allow(key(f"2001:db8:1:1::{i:x}")) for i in range(200)) == 6
    assert limit.allow(key("2001:db8:1:2::1"))  # the neighbours are someone else
    assert key("203.0.113.7") == key("::ffff:203.0.113.7") == "203.0.113.7" != key("203.0.113.8")


def test_a_crowd_does_not_reset_the_limits(monkeypatch):
    monkeypatch.setattr(Limiter, "MANY", 50)
    monkeypatch.setattr(Limiter, "MOST", 400)
    limit = Limiter(3)
    assert [limit.allow("attacker") for _ in range(4)] == [True, True, True, False]
    for i in range(300):
        limit.allow(f"other-{i}")
    assert not limit.allow("attacker")  # still at the limit
    for i in range(2000):
        limit.allow(f"more-{i}")
    assert len(limit.hits) <= 400  # and the memory it takes is bounded


# -- what a sign-in tells ------------------------------------------------------------------
def _shape(text: str) -> str:
    return re.sub(r"\d+", "#", text)


async def test_asking_again_does_not_tell_who_is_a_customer(env):  # noqa: F811
    site, _ = env  # noqa: F811
    shop = site.h.app.bot_data["shop"]

    async def seen(tg_id):
        out = [await shop.send_code(tg_id) for _ in range(2)]
        out = ["ok" if s in ("sent", "no_account") else (s, 50 < n <= 60) for s, n in out]
        return out + [(await shop.verify_code(tg_id, "000000"))[1] for _ in range(7)]

    known, stranger = await seen(CUSTOMER), await seen(STRANGER)
    assert known == stranger and known[1] == ("wait", True) and len(set(known[2:])) == 2


async def test_asking_again_does_not_tell_who_the_owner_is(site):  # noqa: F811
    async def seen(tg_id):
        pages = [await site.post("/admin/login", {"tg": str(tg_id)}) for _ in range(2)]
        pages += [await site.post("/admin/login/verify", {"tg": str(tg_id), "code": "000000"}) for _ in range(6)]
        return [_shape(p.body.decode().replace(str(tg_id), "ID")) for p in pages]

    owner = await seen(OWNER)
    # the per-visitor limit counts both, so it starts again for the second
    for rule in site.server.request_callback.wildcard_router.rules:
        limits = (rule.target_kwargs or {}).get("limits")
        for limit in (limits or {}).values():
            limit.hits.clear()
    assert owner == await seen(CUSTOMER)


async def test_how_long_the_answer_takes_does_not_tell_either(site, monkeypatch):  # noqa: F811
    monkeypatch.setattr(guard, "STEADY_SECONDS", 0.3)
    loop = asyncio.get_running_loop()
    for path, form in (("/admin/login", {}), ("/admin/login/verify", {"code": "000000"})):
        for tg_id in (OWNER, CUSTOMER):  # a code sent (or checked) and none at all
            began = loop.time()
            await site.post(path, {"tg": str(tg_id), **form})
            assert loop.time() - began >= 0.29, (path, tg_id)


async def test_the_store_takes_as_long_with_no_code_to_send(env, monkeypatch):  # noqa: F811
    monkeypatch.setattr(guard, "STEADY_SECONDS", 0.3)
    site, _ = env  # noqa: F811
    loop = asyncio.get_running_loop()
    for tg_id in (CUSTOMER, STRANGER):
        began = loop.time()
        r = await site.client.fetch(site.url + "/api/login/start", method="POST", body=json.dumps({"telegram_id": str(tg_id)}),
                                    headers={"X-Requested-With": "tr", "Content-Type": "application/json"}, raise_error=False)
        assert r.code == 200 and loop.time() - began >= 0.29


def test_the_hourly_limit_is_the_same_without_an_account(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(guard.time, "monotonic", lambda: now[0])
    decoy = Decoy(60, 3, 300, 5)
    states = []
    for _ in range(4):
        states.append(decoy.ask(1)[0])
        now[0] += 61
    assert states == ["sent"] * 3 + ["limit"]
    now[0] += 3600
    assert decoy.ask(1) == ("sent", 0) and decoy.ask(1)[0] == "wait"
    assert [decoy.guess(1) for _ in range(6)] == ["wrong"] * 5 + ["too_many"] and decoy.guess(2) == "expired"
    now[0] += 301
    assert decoy.guess(1) == "expired"


async def test_fifteen_codes_a_day_for_an_account_or_none(env, monkeypatch):  # noqa: F811
    """Six an hour, all day, would be 720 guesses a day; and an ID with no account answers the same."""
    site, _ = env
    h = site.h
    now, clock = [utcnow()], [1000.0]
    await h.text(CUSTOMER, "/start")
    monkeypatch.setattr(guard.time, "monotonic", lambda: clock[0])
    for where in (shop_module, admin_module):
        monkeypatch.setattr(where, "utcnow", lambda: now[0])
    shop, admin = h.app.bot_data["shop"], h.app.bot_data["admin"]

    def later(seconds):
        now[0] += timedelta(seconds=seconds)
        clock[0] += seconds

    async def a_day(ask, telegram_id):
        states = []
        for _ in range(20):
            states.append((await ask(telegram_id))[0])
            later(601)
        later(86400)
        return states + [(await ask(telegram_id))[0]]

    sent = ["sent"] * guard.CODES_PER_DAY + ["day"] * 5 + ["sent"]
    assert await a_day(shop.send_code, CUSTOMER) == sent and await a_day(admin.send_code, OWNER) == sent
    assert await a_day(admin.send_code, CUSTOMER) == sent  # not an owner: nothing sent, the same answers
    assert await a_day(shop.send_code, STRANGER) == ["no_account"] * 15 + ["day"] * 5 + ["no_account"]


async def test_past_the_days_codes_the_bots_button_still_signs_in(env, monkeypatch):  # noqa: F811
    site, _ = env
    await site.h.text(CUSTOMER, "/start")
    monkeypatch.setattr(shop_module, "CODES_PER_DAY", 0)
    r = await site.client.fetch(site.url + "/api/login/start", method="POST", body=json.dumps({"telegram_id": str(CUSTOMER)}),
                                headers={"X-Requested-With": "tr", "Content-Type": "application/json"}, raise_error=False)
    assert r.code == 400 and "حد الأكواد اليوم" in json.loads(r.body)["error"]
    assert "trs=" in (await site.get("/auth/tg/shop?" + tapped(CUSTOMER))).headers["Set-Cookie"]


# -- pictures ------------------------------------------------------------------------------
async def test_made_up_picture_addresses_cost_no_database_reads(site, monkeypatch):  # noqa: F811
    admin, store = site.h.app.bot_data["admin"], site.h.store
    raw = io.BytesIO()
    Image.new("RGB", (60, 80), "red").save(raw, "PNG")
    kept = "0123456789"
    await admin.save_image(kept, raw.getvalue())
    await admin.save_pack_image(18, raw.getvalue())
    await admin.save_logo(raw.getvalue())
    bid = await admin.banners.save({"kind": "offer", "title": "عرض", "on": True})
    await admin.save_banner_image(bid, raw.getvalue())
    for key in (kept, "p18", "logo", bid):
        r = await site.get(f"/img/{key}")
        assert r.code == 200 and r.headers["Content-Type"] == "image/webp", key
    reads, real = [], store.get

    async def counted(coll, key):
        reads.append(coll)
        return await real(coll, key)

    monkeypatch.setattr(store, "get", counted)
    for i in range(40):
        for path in (f"/img/{i:010x}", f"/img/p{i + 100}", f"/img/b{i:08x}"):
            assert (await site.get(path)).code == 404
    assert "web_images" not in reads and len(reads) <= 1  # the settings, once
    await admin.delete_image(kept)
    assert (await site.get(f"/img/{kept}")).code == 404


async def test_pictures_have_a_limit_too(site, monkeypatch):  # noqa: F811
    monkeypatch.setattr(Limiter, "allow", lambda self, key: self.per_minute != 600)
    assert (await site.get("/img/logo")).code == 429


@pytest.mark.parametrize("kind", ["GIF", "TIFF", "BMP", "PPM"])
def test_only_three_picture_kinds_are_ever_opened(kind):
    raw = io.BytesIO()
    Image.new("RGB", (8, 8)).save(raw, kind)
    with pytest.raises(BadImage):
        compress(raw.getvalue())


def test_the_picture_package_is_not_an_old_one():
    text = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8")
    assert int(re.search(r"^pillow==(\d+)", text, re.MULTILINE).group(1)) >= 13  # 12.3 had 42 known holes
