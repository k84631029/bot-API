"""Topping up by a transfer (برق, STC Bank): the customer says what they sent, the owner sees the
picture in the bot, and only the owner's «قبول» adds the amount, exactly once."""
from __future__ import annotations

import asyncio
import io
import json
import logging
import re
import time
from decimal import Decimal

import pytest
from PIL import Image

from bot import guard, manualpay
from bot.manualpay import MAX_OPEN, REQUESTS, clean_number
from tests.test_bot_flow import CUSTOMER, OWNER
from tests.test_guard import _raw
from tests.test_security import _signed_in
from tests.test_tglogin import env  # noqa: F401  (fixture)

NUMBER, HOLDER, SENDER = "0512345678", "صاحب المتجر", "سارة القحطاني"
RID = "ab" * 16


def picture(color: str = "white", size: tuple[int, int] = (90, 190), kind: str = "PNG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, kind)
    return out.getvalue()


@pytest.fixture
async def shop(env):  # noqa: F811
    """(site, the customer's sign-in), with برق on."""
    site, _ = env
    assert await manual(site).save_way("barq", True, NUMBER, HOLDER)
    return site, await _signed_in(site)


def manual(site):
    return site.h.app.bot_data["shop"].manual


async def balance(site, who: int = CUSTOMER) -> Decimal:
    return (await site.h.svc.repo.get_user(who)).balance


async def send(site, cookie: str, rid: str = RID, proof: bytes | None = None, headers: dict | None = None, **form):
    fields = {"rid": rid, "way": "barq", "amount": "50", "sender": SENDER, **form}
    parts = [f'--XyZ\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()]
    parts.append(b'--XyZ\r\nContent-Disposition: form-data; name="proof"; filename="p.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'
                 + (picture() if proof is None else proof) + b"\r\n--XyZ--\r\n")
    head = {"Cookie": cookie, "Content-Type": "multipart/form-data; boundary=XyZ", "X-Requested-With": "tr"}
    r = await site.client.fetch(site.url + "/api/wallet/manual", method="POST", body=b"".join(parts),
                                headers={**head, **(headers or {})}, raise_error=False)
    return r.code, json.loads(r.body or b"{}")


def photos(site, who: int = OWNER) -> list[dict]:
    return [p for n, p in site.h.tg.calls if n == "sendPhoto" and p.get("chat_id") == who]


# -- the page --------------------------------------------------------------------------------
async def test_the_ways_come_first_and_the_amount_only_with_the_card(shop):
    site, me = shop
    await manual(site).save_way("stc", True, "SA" + "0" * 20 + "12", HOLDER)
    page = (await site.get("/wallet", me)).body.decode()
    at = [page.index(x) for x in ("طريقة الشحن", 'value="barq" checked', 'value="stc"', 'value="card"', "اكتب المبلغ")]
    assert at == sorted(at) and "اختر المبلغ" not in page and "packs--amounts" not in page
    assert re.search(r"data-amt hidden>", page) and "متوقف مؤقتاً" not in page
    await site.h.svc.repo.update_settings(payments_enabled=False)  # EdfaPay stopped: only the transfers
    site.h.svc.runtime.invalidate()
    page = (await site.get("/wallet", me)).body.decode()
    assert re.search(r'value="card" disabled', page) and "متوقف مؤقتاً" in page and 'value="barq" checked' in page


async def test_without_an_account_written_there_is_only_the_card(env):  # noqa: F811
    site, _ = env
    me = await _signed_in(site)
    page = (await site.get("/wallet", me)).body.decode()
    assert 'value="card" checked' in page and "data-amt>" in page and "برق" not in page
    assert (await site.get("/wallet/barq", me)).headers["Location"] == "/wallet"
    await site.h.svc.repo.update_settings(payments_enabled=False)
    site.h.svc.runtime.invalidate()
    page = (await site.get("/wallet", me)).body.decode()
    assert "متوقف حالياً" in page and "data-topup" not in page


async def test_the_account_shows_to_signed_in_customers_only(shop):
    site, me = shop
    page = (await site.get("/wallet/barq", me)).body.decode()
    assert "حوّل عن طريق <span class=\"nw\">برق</span>" in page and "051 234 5678" in page and HOLDER in page and f'data-copy="{NUMBER}"' in page
    r = await site.get("/wallet/barq")
    assert r.code == 302 and r.headers["Location"].startswith("/login")
    assert NUMBER not in json.dumps(site.h.store.data, default=str, ensure_ascii=False)  # kept encrypted


@pytest.mark.parametrize(("typed", "kept"), [
    ("0512345678", NUMBER), ("+966 51 234 5678", NUMBER), ("٠٥١٢٣٤٥٦٧٨", NUMBER), ("512345678", NUMBER),
    ("sa03 8000 0000 6080 1016 7519", "SA0380000000608010167519"), ("SA123", ""), ("0112345678", ""), ("", ""), ("05123", "")])
def test_numbers(typed, kept):
    assert clean_number(typed) == kept


# -- sending, and the owner's answer -----------------------------------------------------------
async def test_accepted_adds_the_amount_once(shop, caplog):
    site, me = shop
    caplog.set_level(logging.INFO)
    before = await balance(site)
    code, d = await send(site, me)
    assert (code, d) == (200, {"url": f"/wallet/transfer/{RID}"}) and await balance(site) == before  # nothing yet
    [sent] = photos(site)
    assert "50.00" in sent["caption"] and SENDER in sent["caption"] and str(CUSTOMER) in sent["caption"]
    assert [b["callback_data"] for b in sent["reply_markup"]["inline_keyboard"][0]] == [f"mp:a:{RID}", f"mp:r:{RID}"]
    page = (await site.get(d["url"], me)).body.decode()
    assert "نراجع تحويلك" in page and "50.00" in page
    assert f'href="{d["url"]}"' in (await site.get("/wallet", me)).body.decode()
    await asyncio.gather(*[site.h.press(OWNER, f"mp:a:{RID}") for _ in range(6)])  # pressed again and again
    await site.h.press(OWNER, f"mp:r:{RID}")  # and then the other one
    assert await balance(site) == before + 50
    assert "انضاف رصيدك" in site.h.tg.last_text(CUSTOMER)
    page = (await site.get(d["url"], me)).body.decode()
    assert "انضاف الرصيد لمحفظتك" in page and "نراجع" not in page
    assert d["url"] not in (await site.get("/wallet", me)).body.decode()
    [entry] = [e for e in await site.h.svc.repo.ledger_for_user(CUSTOMER) if e.ref == RID]
    assert entry.type == "owner_credit" and entry.amount == 50 and "برق" in entry.note
    assert "تحويل عن طريق برق" in (await site.get(f"/statement/manual_{RID}", me)).body.decode()
    stored = json.dumps(site.h.store.data, default=str, ensure_ascii=False)
    assert SENDER not in stored and SENDER not in caplog.text and NUMBER not in caplog.text


async def test_refused_adds_nothing_and_says_so(shop):
    site, me = shop
    before = await balance(site)
    _, d = await send(site, me)
    await site.h.press(OWNER, f"mp:r:{RID}")
    await site.h.press(OWNER, f"mp:a:{RID}")
    assert await balance(site) == before and "ما قدرنا نأكد تحويلك" in site.h.tg.last_text(CUSTOMER)
    assert "ما وصلنا المبلغ" in (await site.get(d["url"], me)).body.decode()


async def test_only_an_owner_decides(shop):
    site, me = shop
    before = await balance(site)
    await send(site, me)
    await site.h.press(CUSTOMER, f"mp:a:{RID}")
    assert await balance(site) == before and len(await manual(site).waiting()) == 1
    assert await manual(site).decide("0" * 32, True, OWNER) is None


async def test_another_customer_cannot_see_or_use_it(shop):
    site, me = shop
    _, d = await send(site, me)
    await site.h.text(444, "/start")
    other = await _signed_in(site, 444)
    assert (await site.get(d["url"], other)).headers["Location"] == "/wallet"
    code, answer = await send(site, other)  # the same page id, someone else
    assert code == 400 and "url" not in answer
    assert (await manual(site).get(RID)).user_hash == site.h.svc.repo.user_hash(CUSTOMER)


async def test_sent_twice_is_one_request(shop):
    site, me = shop
    answers = await asyncio.gather(*[send(site, me) for _ in range(3)])
    assert (200, {"url": f"/wallet/transfer/{RID}"}) in answers and len(photos(site)) == 1
    assert (await send(site, me))[0] == 200 and len(photos(site)) == 1


@pytest.mark.parametrize(("kind", "size"), [("PNG", (6300, 6300)), ("JPEG", (3000, 2000)), ("WEBP", (6300, 700))])
async def test_a_small_file_of_a_huge_picture_is_never_opened(shop, monkeypatch, kind, size):
    """125 KB can open into 460 MB, more than the server has."""
    site, me = shop
    await site.get("/wallet/barq", me)
    proof = picture("red", size, kind)
    monkeypatch.setattr(Image.Image, "convert", lambda *a, **kw: pytest.fail("opened"))
    code, d = await send(site, me, proof=proof)
    assert code == 400 and "أبعاد الصورة كبيرة" in d["error"] and not photos(site)


async def test_pictures_are_opened_one_at_a_time(shop, monkeypatch):
    site, me = shop
    cookies = [me]
    for who in (444444441, 444444442, 444444443):
        await site.h.text(who, "/start")
        cookies.append(await _signed_in(site, who))
    inside, most, real = [0], [0], manualpay.compress

    def slow(*a, **kw):
        inside[0] += 1
        most[0] = max(most[0], inside[0])
        time.sleep(0.05)
        inside[0] -= 1
        return real(*a, **kw)

    monkeypatch.setattr(manualpay, "compress", slow)
    answers = await asyncio.gather(*[send(site, c, rid=f"{i}" * 32, proof=picture(size=(90 + i, 190)))
                                     for i, c in enumerate(cookies)])
    assert [code for code, _ in answers] == [200] * 4 and most == [1]
    largest = picture(size=manualpay.PROOF_SIZE)  # what the page sends at most
    assert (await send(site, me, rid="e" * 32, proof=largest))[0] == 200


async def test_the_same_picture_again_is_pointed_out(shop):
    site, me = shop
    await send(site, me)
    await site.h.press(OWNER, f"mp:a:{RID}")
    await send(site, me, rid="cd" * 16)
    await send(site, me, rid="ef" * 16, proof=picture("red"))
    assert ["نفس الصورة" in p["caption"] for p in photos(site)] == [False, True, False]


@pytest.mark.parametrize(("form", "why"), [
    ({"amount": ""}, "اكتب المبلغ"), ({"amount": "-5"}, "اكتب المبلغ"), ({"amount": "0"}, "اكتب المبلغ"),
    ({"amount": "NaN"}, "اكتب المبلغ"), ({"amount": "1e3"}, ""), ({"amount": "5000.01"}, "لازم يكون"), ({"amount": "0.5"}, "لازم يكون"),
    ({"sender": " "}, "الاسم"), ({"way": "stc"}, "متوقفة"), ({"way": "card"}, "متوقفة"), ({"rid": "../x"}, "حدّث الصفحة"),
    ({"proof": b""}, "صورة"), ({"proof": b"<svg onload=alert(1)>"}, "الصورة")])
async def test_what_is_refused(shop, form, why):
    site, me = shop
    code, d = await send(site, me, **form)
    if not why:  # 1e3 is a number too: 1000, and the owner sees it written out
        assert code == 200 and "1000.00" in photos(site)[0]["caption"]
        return
    assert code == 400 and why in d["error"] and not photos(site) and not site.h.store.data.get(REQUESTS)


async def test_who_may_send(shop):
    site, me = shop
    assert (await send(site, ""))[0] == 401
    assert (await send(site, me, headers={"X-Requested-With": ""}))[0] == 403  # another site's form
    for i in range(MAX_OPEN):
        assert (await send(site, me, rid=f"{i}" * 32, proof=picture("red" if i else "blue")))[0] == 200
    code, d = await send(site, me, rid="9" * 32, proof=picture("green"))
    assert code == 400 and "قيد المراجعة" in d["error"]
    assert [(await send(site, me, rid="8" * 32))[0] for _ in range(2)] == [400, 429]  # six a minute, these included


async def test_a_picture_that_did_not_reach_the_owner_is_not_kept(shop, monkeypatch):
    site, me = shop

    async def broken(*a, **kw):
        raise ConnectionError

    monkeypatch.setattr(type(site.h.app.bot), "send_photo", broken)
    code, d = await send(site, me)
    assert code == 400 and "حاول مرة ثانية" in d["error"] and not site.h.store.data.get(REQUESTS)


async def test_a_late_reply_from_telegram_cannot_add_it_twice(shop, monkeypatch):
    """The owner got the picture and accepted it while the site was still waiting for Telegram."""
    site, me = shop
    before, real = await balance(site), type(site.h.app.bot).send_photo

    async def late(self, *a, **kw):
        await real(self, *a, **kw)
        await site.h.press(OWNER, f"mp:a:{RID}")
        raise TimeoutError

    monkeypatch.setattr(type(site.h.app.bot), "send_photo", late)
    assert (await send(site, me))[0] == 200 and await balance(site) == before + 50
    assert (await send(site, me))[0] == 200 and len(photos(site)) == 1  # pressed again: the same request
    assert await balance(site) == before + 50


async def test_many_at_once_are_still_two(shop):
    site, me = shop
    await asyncio.gather(*[send(site, me, rid=f"{i}" * 32, proof=picture(c)) for i, c in enumerate(["red", "blue", "green", "white"])])
    await send(site, me, rid="a" * 32)
    assert len(await manual(site).waiting()) <= MAX_OPEN


async def test_markup_in_the_sender_name_stays_text(shop):
    site, me = shop
    await send(site, me, sender="<b>x</b><script>")
    assert "&lt;b&gt;x" in photos(site)[0]["caption"] and "<script>" not in photos(site)[0]["caption"]


# -- how big a picture may be ---------------------------------------------------------------------
async def test_a_bigger_body_only_after_opening_the_page(shop):
    site, me = shop
    big = f"POST {guard.PROOF_PATH} HTTP/1.1\nHost: x\nContent-Length: {1024 * 1024}\nCookie: "
    assert await _raw(site.url, big + "trs=made-up") in (b"HTTP/1.1 400 Bad Request", b"")
    assert await _raw(site.url, big + me) in (b"HTTP/1.1 400 Bad Request", b"")
    noise = io.BytesIO()
    Image.effect_noise((1100, 1100), 90).convert("RGB").save(noise, "JPEG", quality=95)
    assert guard.VISITOR_BODY < len(noise.getvalue()) < guard.PROOF_BODY
    await site.get("/wallet/barq", me)
    assert (await send(site, me, proof=noise.getvalue()))[0] == 200
    too_big = big.replace(str(1024 * 1024), str(guard.PROOF_BODY + 1))
    assert await _raw(site.url, too_big + me) in (b"HTTP/1.1 400 Bad Request", b"")
    elsewhere = big.replace(guard.PROOF_PATH, "/api/quote")
    assert await _raw(site.url, elsewhere + me) in (b"HTTP/1.1 400 Bad Request", b"")


def test_the_open_pages_it_remembers_are_bounded(monkeypatch):
    monkeypatch.setattr(manualpay, "ARMED_MOST", 3)
    m = manualpay.ManualTopups(None, None, None, None, None)
    for i in range(10):
        m.arm(f"t{i}")
    assert len(m._armed) == 3 and m.may_upload("t9") and not m.may_upload("t0") and not m.may_upload("")


# -- the owner panel and the bot ---------------------------------------------------------------------
@pytest.fixture
async def panel(env):  # noqa: F811
    """(site, the owner signed in to the panel, a filled-in form for STC Bank)."""
    from tests.test_admin import Site

    site, _ = env
    p = Site(site.h)
    await p.login()
    yield site, p, {"csrf": await p.csrf("/admin/payments"), "way": "stc", "number": NUMBER, "holder": HOLDER, "on": "1"}
    p.close()


def asked(site) -> tuple[str, dict]:
    """The last message to the owner, and its buttons by their first word."""
    last = [p for n, p in site.h.tg.calls if n == "sendMessage" and p.get("chat_id") == OWNER][-1]
    rows = (last.get("reply_markup") or {}).get("inline_keyboard", [])
    return last["text"], {b["text"].split()[0]: b["callback_data"] for row in rows for b in row if "callback_data" in b}


async def test_the_owner_writes_the_account_and_turns_it_on(panel, caplog):
    site, owner, form = panel
    caplog.set_level(logging.INFO)
    for wrong in ({"number": "123"}, {"holder": ""}, {"way": "card"}):
        assert (await owner.post("/admin/payments/ways", {**form, **wrong})).headers["Location"].endswith("way_bad")
    r = await owner.post("/admin/payments/ways", form)
    assert r.headers["Location"].startswith("/admin/act/") and not await manual(site).open_ways()  # not before the bot
    text, buttons = asked(site)
    assert "051 234 5678" in text and HOLDER in text and "STC Bank" in text and buttons["🚪"] == "a:wl"
    status = (await owner.get(r.headers["Location"])).body.decode()
    stored = json.dumps(site.h.store.data, default=str, ensure_ascii=False)
    assert "بانتظار تأكيدك" in status and "051 234" not in status and NUMBER not in stored and "051 234" not in stored
    await site.h.press(OWNER, buttons["✅"])
    assert [(w.key, w.number, w.holder) for w in await manual(site).open_ways()] == [("stc", NUMBER, HOLDER)]
    assert (await owner.post("/admin/payments/ways", form)).headers["Location"] == "/admin/payments?m=saved"  # nothing new
    await send(site, await _signed_in(site), way="stc")
    page = (await owner.get("/admin/payments")).body.decode()
    assert SENDER in page and "تنتظر قرارك (1)" in page
    await owner.post("/admin/payments/resend", {"csrf": form["csrf"], "id": RID})
    assert len(photos(site)) == 2 and photos(site)[1]["photo"] == "proof-1"
    del form["on"]
    await owner.post("/admin/payments/ways", form)  # hiding it is at once
    assert not await manual(site).open_ways() and (await manual(site).ways())["stc"].number == NUMBER  # off, not forgotten
    assert NUMBER not in caplog.text and "051 234" not in caplog.text and HOLDER not in caplog.text


async def test_a_stranger_in_the_panel_cannot_move_the_money(panel):
    site, owner, form = panel
    await manual(site).save_way("stc", True, NUMBER, HOLDER)

    async def account():
        w = (await manual(site).ways())["stc"]
        return w.number, w.holder, w.on

    mine = (NUMBER, HOLDER, True)
    for change in ({"number": "0599999999"}, {"holder": "حرامي"}, {"number": "0599999999", "on": "0"}):
        await owner.post("/admin/payments/ways", {**form, **change})
        text, buttons = asked(site)
        assert await account() == mine and "بدل: 051 234 5678" in text  # the owner sees both
        await site.h.press(CUSTOMER, buttons["✅"])  # not the owner
        assert await account() == mine
        await site.h.press(OWNER, buttons["❌"])
        await site.h.press(OWNER, buttons["✅"])  # refused is refused
        assert await account() == mine
    await owner.post("/admin/payments/ways", {**form, "number": "0599999999"})
    _, buttons = asked(site)
    for doc in site.h.store.data["admin_actions"].values():
        doc["expires_at"] = doc["created_at"]
    await site.h.press(OWNER, buttons["✅"])  # too late
    assert await account() == mine


async def test_the_bot_sends_to_the_site_even_with_the_card_stopped(shop):
    site, _ = shop
    await site.h.press(CUSTOMER, "m:top")
    text = site.h.tg.last_text(CUSTOMER)
    assert "مدى" in text and "عن طريق برق" in text
    await site.h.svc.repo.update_settings(payments_enabled=False)
    site.h.svc.runtime.invalidate()
    await site.h.press(CUSTOMER, "m:top")
    text = site.h.tg.last_text(CUSTOMER)
    assert "مدى" not in text and "عن طريق برق" in text and "login_url" in site.h.tg.last_buttons(CUSTOMER)[0]
