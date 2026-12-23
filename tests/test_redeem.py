"""«شحن أكواد UC»: a customer's own code onto a player ID through Spark, against a fake Spark.
A code is sent once however often it is tapped, or the connection lost; one that was never
used is unlocked; the code itself is kept only until the result and never logged; nothing
ever calls Spark's subscription routes (the key could spend the owner's wallet)."""
from __future__ import annotations

import asyncio
import dataclasses
import json
import re
from decimal import Decimal

import httpx
import pytest

from bot.g4s import G4SClient
from bot.main import build_app
from bot.redeem import LOCKS, REDEEMS
from bot.repo import utcnow
from tests.test_tglogin import (  # noqa: F401  (env pieces, _login_buttons_on: fixture)
    CUSTOMER, OWNER, FakeTelegram, Site, StoreHarness, _login_buttons_on, cookie_of, tapped)

KEY = "spark-test-key"
PID, NAME = "5123456789", "TR•Sara"
GOOD = "ABCD1234EFGH5678JK"
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 24
REAL = "Nem3DsVa2D2e46H1h2"  # Midasbuy's codes mix cases: the same letters in another case are invalid


class FakeSpark:
    def __init__(self):
        self.players = {PID: NAME, "5000000001": "Other"}
        self.banned = {"5999999999"}
        self.jobs: dict[str, dict] = {}
        self.received: list[str] = []  # the codes exactly as Spark got them
        self.calls: list[str] = []
        self.forbidden: list[str] = []
        self.drop_after_job = False  # the connection is lost after Spark made the job
        self.lookup_down = False

    @staticmethod
    def row(code: str) -> dict:
        if code != REAL and code.upper() == REAL.upper():
            return {"success": False, "code": code, "err_code": "INVALID_OR_EXPIRED_CODE", "msg": "invalid"}
        if code.startswith("USED"):
            return {"success": False, "code": code, "err_code": "REDEEM_CODE_ALREADY_USED", "msg": "used"}
        if code.startswith("RISK"):
            return {"success": False, "code": code, "err_code": "PLAYER_RISK_LIMITED", "msg": "risk"}
        if code.startswith("IDLE"):
            return {"success": False, "code": code, "err_code": "ROLE_INACTIVE_LONG_TIME", "msg": "inactive"}
        return {"success": True, "code": code, "denomination": 60, "cdkey_name": "60 UC",
                "order_details": {"cart_order_number": "MB-778899"}}

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.calls.append(f"{request.method} {path}")
        if "subscription" in path:
            self.forbidden.append(path)
            return httpx.Response(500, json={"detail": "never"})
        if request.headers.get("x-api-key") != KEY:
            return httpx.Response(401, json={"detail": {"error": "INVALID_API_KEY"}})
        if path == "/v1/player/lookup":
            pid = request.url.params.get("player_id", "")
            if self.lookup_down:
                return httpx.Response(502, text="<html>bad gateway</html>")
            if pid in self.banned:
                return httpx.Response(403, json={"detail": {"error": "PLAYER_BANNED"}})
            if pid not in self.players:
                return httpx.Response(404, json={"detail": {"error": "PLAYER_NOT_FOUND"}})
            return httpx.Response(200, json={"player_id": pid, "player_name": self.players[pid], "openid": "x"})
        if path == "/v1/jobs/instant-redeem":
            body = json.loads(request.content)
            self.received += body["codes"]
            job_id = f"job{len(self.jobs) + 1}"
            self.jobs[job_id] = {"id": job_id, "payload": {"player_id": body["player_id"], "codes": body["codes"]},
                                 "status": "running", "created_at_stamp": utcnow().timestamp()}
            if self.drop_after_job:
                self.drop_after_job = False
                raise httpx.ReadTimeout("lost", request=request)
            return httpx.Response(202, json={"job_id": job_id, "status": "pending"})
        if path == "/v1/jobs":
            return httpx.Response(200, json={"jobs": list(reversed(self.jobs.values()))})
        if path.startswith("/v1/jobs/"):
            job = self.jobs.get(path.rsplit("/", 1)[1])
            if job is None:
                return httpx.Response(404, json={"detail": {"error": "JOB_NOT_FOUND"}})
            code = job["payload"]["codes"][0]
            if code.startswith("WAIT"):
                return httpx.Response(200, json={"id": job["id"], "status": "running"})
            if code.startswith("ODD"):
                return httpx.Response(200, json={"id": job["id"], "status": "failed", "error": "worker_crashed"})
            row = self.row(code)
            return httpx.Response(200, json={"id": job["id"], "status": "done", "result": {
                "player_id": job["payload"]["player_id"], "ok_count": int(row["success"]),
                "fail_count": int(not row["success"]), "success": row["success"], "results": [row]}})
        if path == "/api/v1/order/screenshot":
            return httpx.Response(200, content=WEBP, headers={"Content-Type": "image/webp"})
        if path == "/v1/quota":
            return httpx.Response(200, json={"usage_today": 3, "daily_limit_combined": 25,
                                             "daily_left_subscription": 22, "trial_remaining": 0})
        if path == "/v1/me":
            return httpx.Response(200, json={"balance_usdt": "4.50", "subscription": {"plan_id": "p1"},
                                             "api_access": {"active": True}})
        return httpx.Response(404, json={"detail": "nope"})

    def sends(self) -> int:
        return sum(1 for c in self.calls if c == "POST /v1/jobs/instant-redeem")


class RedeemHarness(StoreHarness):
    def __init__(self, key: str = KEY):
        super().__init__()
        self.spark = FakeSpark()
        self.settings = dataclasses.replace(self.settings, spark_api_key=key, currency_symbol="ر.س")
        self.app = build_app(self.settings, store=self.store,
                             api=G4SClient("test-token", transport=self.g4s.transport()),
                             request=self.tg, pay_transport=self.edfa.transport(),
                             spark_transport=httpx.MockTransport(self.spark.handler))


async def _site(h, balance: str = "100"):
    await h.app.initialize()
    await h.text(CUSTOMER, "/start")
    await h.text(OWNER, "/start")
    if Decimal(balance):
        await h.svc.repo.adjust_balance(CUSTOMER, Decimal(balance), "owner_credit")
    return Site(h, FakeTelegram())


@pytest.fixture
async def rd():
    h = RedeemHarness()
    site = await _site(h)
    yield site
    site.server.stop()
    await site.login.aclose()
    await h.app.shutdown()


async def _me(site, who=CUSTOMER) -> str:
    return cookie_of(await site.get("/auth/tg/shop?" + tapped(who)), "trs")


async def _post(site, cookie, path, body):
    r = await site.client.fetch(site.url + path, method="POST", raise_error=False, body=json.dumps(body),
                                headers={"Cookie": cookie, "Content-Type": "application/json",
                                         "X-Requested-With": "tr", "Origin": site.url})
    return r.code, json.loads(r.body)


def _service(site):
    return site.h.app.bot_data["redeem"]


async def _until_done(site, me, rid):
    for _ in range(5):
        code, d = await _post(site, me, "/api/redeem/state", {"id": rid})
        assert code == 200
        if d["state"] != "wait":
            return d
    raise AssertionError("still waiting")


async def test_a_code_from_the_page_to_the_stamped_result(rd, caplog):
    site, h = rd, rd.h
    assert (await site.get("/redeem")).headers["Location"] == "/login?next=/redeem"
    assert (await _post(site, "", "/api/redeem/name", {"player_id": PID}))[0] == 401
    me = await _me(site)
    page = (await site.get("/redeem", me)).body.decode()
    assert "شحن أكواد UC" in page and "data-redeem" in page and "ما شحنت أكواد للحين" in page
    assert 'href="/redeem"' in (await site.get("/", me)).body.decode()  # the side menu and the header

    assert (await _post(site, me, "/api/redeem/name", {"player_id": "١٢٣"}))[1]["state"] == "bad"
    assert (await _post(site, me, "/api/redeem/name", {"player_id": "5000000999"}))[1]["state"] == "not_found"
    assert (await _post(site, me, "/api/redeem/name", {"player_id": "5999999999"}))[1]["state"] == "banned"
    code, d = await _post(site, me, "/api/redeem/name", {"player_id": PID})
    assert code == 200 and d == {"state": "found", "name": NAME, "fee": "0.25 ر.س", "after": "99.75 ر.س", "short": False}
    lookups = len([c for c in h.spark.calls if "lookup" in c])
    await _post(site, me, "/api/redeem/name", {"player_id": PID})
    assert len([c for c in h.spark.calls if "lookup" in c]) == lookups  # kept for a day

    # a refused ID or code never reaches Spark
    assert (await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "SHORT"}))[0] == 400
    assert (await _post(site, me, "/api/redeem/start", {"player_id": "5000000999", "code": GOOD}))[1]["error"] \
        == "ما لقينا اللاعب"
    assert h.spark.sends() == 0

    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "ABCD-1234 EFGH-5678 JK"})
    assert code == 200 and d["state"] == "wait" and h.spark.sends() == 1
    assert "ABCD••••••••••78JK" in d["row"] and GOOD not in json.dumps(d)
    done = await _until_done(site, me, d["id"])
    assert done["state"] == "done" and done["tone"] == "is-ok"
    assert "60 UC" in done["card"] and "MB-778899" in done["card"] and NAME in done["card"]
    assert f'/redeem/{d["id"]}/proof.webp' in done["card"]

    # the code itself is gone once it ended; only its mask is kept
    rec = await h.store.get(REDEEMS, d["id"])
    assert rec["code_enc"] == "" and rec["masked"] == "ABCD••••••••••78JK" and rec["state"] == "done"
    for doc in list(h.store.data.get(REDEEMS, {}).values()) + list(h.store.data.get(LOCKS, {}).values()):
        assert GOOD not in json.dumps(doc, default=str)
    assert GOOD not in caplog.text and PID not in caplog.text and KEY not in caplog.text

    # the same code again: refused without asking Spark
    assert (await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": GOOD}))[1]["error"] \
        == "هذا الكود انشحن من قبل"
    assert h.spark.sends() == 1

    shot = await site.get(f"/redeem/{d['id']}/proof.webp", me)
    assert shot.code == 200 and shot.headers["Content-Type"] == "image/webp" and shot.body == WEBP
    other = await _me(site, OWNER)
    assert (await site.get(f"/redeem/{d['id']}/proof.webp", other)).code == 404
    assert (await _post(site, other, "/api/redeem/state", {"id": d["id"]}))[0] == 404

    page = (await site.get("/redeem", me)).body.decode()
    assert "ABCD••••••••••78JK" in page and "60 UC" in page and "صورة الإثبات" in page
    assert h.spark.forbidden == []


async def test_a_code_is_sent_once_however_it_is_tapped(rd):
    site, h = rd, rd.h
    me = await _me(site)
    await _post(site, me, "/api/redeem/name", {"player_id": PID})
    codes = await asyncio.gather(*[_post(site, me, "/api/redeem/start", {"player_id": PID, "code": "WAIT1234EFGH5678JK"})
                                   for _ in range(5)])
    assert h.spark.sends() == 1
    assert len({d["id"] for c, d in codes if c == 200}) == 1  # the other taps get the same one
    other = await _me(site, OWNER)
    assert (await _post(site, other, "/api/redeem/start", {"player_id": PID, "code": "WAIT1234EFGH5678JK"}))[1]["error"] \
        == "هذا الكود قيد الشحن الحين"

    # the connection is lost after Spark made the job: the job is found, not made again
    h.spark.drop_after_job = True
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": GOOD})
    assert code == 200 and d["state"] == "wait" and h.spark.sends() == 2
    rec = await h.store.get(REDEEMS, d["id"])
    assert rec["state"] == "retry" and rec["unsure"]
    await h.store.merge(REDEEMS, d["id"], {"retry_at": utcnow()})
    await _service(site).follow()
    assert h.spark.sends() == 2 and (await h.store.get(REDEEMS, d["id"]))["state"] == "running"
    assert (await _until_done(site, me, d["id"]))["state"] == "done"


async def test_a_code_that_was_never_used_can_be_tried_again(rd):
    site, h = rd, rd.h
    me = await _me(site)
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "IDLE1234EFGH5678JK"})
    end = await _until_done(site, me, d["id"])
    assert end["state"] == "failed" and "الحساب غير نشط" in end["card"] and "جرّب مرة ثانية" in end["card"]
    code, again = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "IDLE1234EFGH5678JK"})
    assert code == 200 and again["id"] != d["id"] and h.spark.sends() == 2

    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "USED1234EFGH5678JK"})
    used = await _until_done(site, me, d["id"])
    assert used["state"] == "failed" and "data-rd-edit" not in used["card"]  # spent: only «اشحن كود ثاني»
    assert (await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "USED1234EFGH5678JK"}))[1]["error"] \
        == "هذا الكود مستخدم أو منتهي"
    assert h.spark.sends() == 3


async def test_a_limited_account_is_tried_once_more_later(rd):
    site, h = rd, rd.h
    me = await _me(site)
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "RISK1234EFGH5678JK"})
    first = await _post(site, me, "/api/redeem/state", {"id": d["id"]})
    assert first[1]["state"] == "wait" and (await h.store.get(REDEEMS, d["id"]))["state"] == "retry"
    await h.store.merge(REDEEMS, d["id"], {"retry_at": utcnow()})
    await _service(site).follow()  # sent again
    assert h.spark.sends() == 2
    await _service(site).follow()  # and the second answer ends it, the code unlocked
    rec = await h.store.get(REDEEMS, d["id"])
    assert rec["state"] == "failed" and rec["outcome"] == "PLAYER_RISK_LIMITED"
    assert (await h.store.get(LOCKS, rec["lock"]))["state"] == "free"


async def test_limits_an_hour_for_customers_not_the_owner(rd):
    site, h = rd, rd.h
    redeem = _service(site)
    await redeem.save_settings(True, 2, 30, 200)
    me = await _me(site)
    for i in range(2):
        assert (await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": f"WAIT{i}234EFGH5678JK"}))[0] == 200
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "WAIT9234EFGH5678JK"})
    assert code == 400 and "حد الشحن بالساعة (2 أكواد)" in d["error"]
    owner = await _me(site, OWNER)
    for i in range(3):
        assert (await _post(site, owner, "/api/redeem/start", {"player_id": PID, "code": f"WAIT{i}234OWNR5678JK"}))[0] == 200
    await redeem.save_settings(True, 50, 50, 5)
    assert (await _post(site, owner, "/api/redeem/start", {"player_id": PID, "code": "WAIT7234OWNR5678JK"}))[1]["error"] \
        == "الخدمة وصلت حدها اليومي. جرّب بكرة"
    assert h.spark.sends() == 5


async def test_an_unclear_answer_waits_for_the_owner(rd):
    site, h = rd, rd.h
    me = await _me(site)
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "ODD11234EFGH5678JK"})
    end = await _until_done(site, me, d["id"])
    assert end["state"] == "review" and "نراجع العملية" in end["card"]
    assert "تحتاج مراجعتك" in h.tg.last_text(OWNER)
    panel = cookie_of(await site.get("/auth/tg/admin?" + tapped(OWNER)), "tra")
    page = (await site.get("/admin/redeem", panel)).body.decode()
    assert "تحتاج مراجعتك (1)" in page and "ODD1••••••••••78JK" in page and "22" in page  # Spark's requests left
    assert "/admin/redeem" in (await site.get("/admin", panel)).body.decode()
    assert await _service(site).resolve(d["id"], False)
    rec = await h.store.get(REDEEMS, d["id"])
    assert rec["state"] == "failed" and (await h.store.get(LOCKS, rec["lock"]))["state"] == "free"
    assert not await _service(site).resolve(d["id"], True)  # once
    assert h.spark.forbidden == []


async def test_switched_off_or_without_a_key():
    h = RedeemHarness(key="")
    site = await _site(h)
    try:
        me = await _me(site)
        page = (await site.get("/redeem", me)).body.decode()
        assert "الخدمة متوقفة الحين" in page and 'href="/redeem"' not in (await site.get("/", me)).body.decode()
        code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": GOOD})
        assert code == 400 and d["error"] == "الخدمة غير متاحة الحين"
        panel = cookie_of(await site.get("/auth/tg/admin?" + tapped(OWNER)), "tra")
        assert "SPARK_API_KEY" in (await site.get("/admin/redeem", panel)).body.decode()
        assert h.spark.calls == []
    finally:
        site.server.stop()
        await site.login.aclose()
        await h.app.shutdown()


async def test_the_owner_turns_it_off(rd):
    site = rd
    await _service(site).save_settings(False, 10, 30, 200)
    me = await _me(site)
    assert 'href="/redeem"' not in (await site.get("/", me)).body.decode()
    assert (await _post(site, me, "/api/redeem/name", {"player_id": PID}))[1]["state"] == "off"
    assert (await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": GOOD}))[1]["error"] \
        == "الخدمة متوقفة مؤقتاً"


async def test_a_wrong_key_tells_the_owner_once(rd):
    site, h = rd, rd.h
    h.spark.players = {}
    me = await _me(site)
    await _service(site).spark.aclose()
    from bot.spark import Spark
    _service(site).spark = Spark("wrong", transport=httpx.MockTransport(h.spark.handler))
    for pid in ("5100000001", "5100000002"):
        assert (await _post(site, me, "/api/redeem/name", {"player_id": pid}))[1]["state"] == "down"
    texts = [t for t in h.tg.sent(OWNER) if "SPARK_API_KEY" in str(t)]
    assert len(texts) == 1


def test_nothing_in_the_client_buys():
    src = open("bot/spark.py", encoding="utf-8").read()
    calls = re.findall(r'self\._call\("(GET|POST)", f?"([^"]+)"', src)
    assert calls and all("subscription" not in path for _, path in calls)


async def test_the_code_goes_exactly_as_the_customer_wrote_it(rd):
    """Only spaces, dashes and invisible marks are taken out; the letters keep their case."""
    from bot.spark import clean_code
    assert clean_code(" Nem3-DsVa 2D2e\u200b46H1_h2\n") == REAL
    assert clean_code("Nem3DsVa2D2e46H1h") == "" and clean_code("Nem3DsVa2D2e46H1h٢") == ""
    site, h = rd, rd.h
    me = await _me(site)
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "Nem3 DsVa-2D2e 46H1 h2"})
    assert code == 200 and h.spark.received == [REAL]
    assert (await _until_done(site, me, d["id"]))["state"] == "done"
    assert (await h.store.get(REDEEMS, d["id"]))["masked"] == "Nem3••••••••••H1h2"

    # the same letters in capitals are another code: Midasbuy says invalid, the customer is told
    # to check the case, and it is not sent again by itself
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": REAL.upper()})
    end = await _until_done(site, me, d["id"])
    assert end["state"] == "failed" and "الكود غير صالح أو منتهي" in end["card"]
    assert "الحروف الكبيرة والصغيرة" in end["card"] and "data-rd-edit" not in end["card"]
    await h.store.merge(REDEEMS, d["id"], {"retry_at": utcnow()})
    await _service(site).follow()
    assert h.spark.received == [REAL, REAL.upper()]
    page = (await site.get("/redeem", me)).body.decode()
    assert 'autocapitalize="off"' in page and "XXXX" not in page
    js = (await site.get("/s/app.js")).body.decode()
    assert "toUpperCase" not in js[js.index("var rdForm"):js.index("// waiting for a card checkout")]


async def _balance(h, who=CUSTOMER) -> Decimal:
    return (await h.svc.repo.get_user(who)).balance


async def test_the_fee_is_paid_on_confirm_and_comes_back_if_not_redeemed(rd):
    """0.25 from the wallet when the customer confirms, with the code's lock; back by itself when the
    code isn't redeemed; held while the owner reviews; never twice; never for the owner."""
    site, h = rd, rd.h
    me = await _me(site)
    assert await _balance(h) == Decimal("100")

    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": GOOD})
    assert code == 200 and await _balance(h) == Decimal("99.75") and d["balance"] == "99.75 ر.س"
    assert (await _until_done(site, me, d["id"]))["state"] == "done"
    assert await _balance(h) == Decimal("99.75")  # redeemed: the fee stays paid
    done = await _post(site, me, "/api/redeem/state", {"id": d["id"]})
    assert "رسوم الشحن" in done[1]["card"] and "0.25 ر.س" in done[1]["card"]

    # a used code: the fee comes back
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "USED1234EFGH5678JK"})
    assert await _balance(h) == Decimal("99.50")
    end = await _until_done(site, me, d["id"])
    assert end["state"] == "failed" and "رجعت رسوم الشحن" in end["card"] and await _balance(h) == Decimal("99.75")
    await _service(site).follow()
    assert await _balance(h) == Decimal("99.75")  # once

    # five taps of the same code: paid once
    codes = await asyncio.gather(*[_post(site, me, "/api/redeem/start", {"player_id": PID, "code": "WAIT1234FEES5678JK"})
                                   for _ in range(5)])
    assert len({d["id"] for c, d in codes if c == 200}) == 1 and await _balance(h) == Decimal("99.50")

    # under review: held; the owner's «ما انشحن» gives it back, «انشحن» keeps it
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "ODD11234EFGH5678JK"})
    assert (await _until_done(site, me, d["id"]))["state"] == "review" and await _balance(h) == Decimal("99.25")
    assert await _service(site).resolve(d["id"], False) and await _balance(h) == Decimal("99.50")
    code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": "ODD21234EFGH5678JK"})
    await _until_done(site, me, d["id"])
    assert await _service(site).resolve(d["id"], True) and await _balance(h) == Decimal("99.25")

    statement = (await site.get("/statement", me)).body.decode()
    assert "رسوم شحن كود UC" in statement and "رجعت رسوم كود UC" in statement and "USED••••••••••78JK" in statement

    owner = await _me(site, OWNER)
    before = await _balance(h, OWNER)
    assert (await _post(site, owner, "/api/redeem/start", {"player_id": PID, "code": "PUBG1234OWNR5678JK"}))[0] == 200
    assert await _balance(h, OWNER) == before  # the owner pays nothing, and is told so
    d = (await _post(site, owner, "/api/redeem/name", {"player_id": PID}))[1]
    assert "fee" not in d and d["owner"] is True
    assert "أنت المالك، فما ينخصم من رصيدك شي" in (await site.get("/redeem", owner)).body.decode()
    assert "أنت المالك، فما ينخصم" not in (await site.get("/redeem", me)).body.decode()

    day = await _service(site).today()
    assert day["codes"] == 6 and day["fees"] == Decimal("0.50") and day["back"] == Decimal("0.50")
    panel = cookie_of(await site.get("/auth/tg/admin?" + tapped(OWNER, age=1)), "tra")  # each link signs in once
    page = (await site.get("/admin/redeem", panel)).body.decode()
    assert "رسوم محصّلة" in page and "0.50 ر.س" in page


async def test_a_wallet_too_short_for_the_fee():
    h = RedeemHarness()
    site = await _site(h, balance="0.10")
    try:
        me = await _me(site)
        d = (await _post(site, me, "/api/redeem/name", {"player_id": PID}))[1]
        assert d["short"] is True and d["fee"] == "0.25 ر.س"
        code, d = await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": GOOD})
        assert code == 400 and d["topup"] is True and "رصيدك ما يكفي لرسوم الشحن (0.25 ر.س)" in d["error"]
        assert h.spark.sends() == 0 and await _balance(h) == Decimal("0.10")
        assert (await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": GOOD}))[1]["topup"]  # not locked

        await _service(site).save_settings(True, 10, 30, 200, fee=Decimal("0"))  # free
        page = (await site.get("/redeem", me)).body.decode()
        assert "الخدمة مجانية" in page
        assert "fee" not in (await _post(site, me, "/api/redeem/name", {"player_id": PID}))[1]
        assert (await _post(site, me, "/api/redeem/start", {"player_id": PID, "code": GOOD}))[0] == 200
        assert await _balance(h) == Decimal("0.10")
        await _service(site).save_settings(False, 10, 30, 200)  # the switch keeps the fee set
        assert (await _service(site).settings(fresh=True))["fee"] == Decimal("0")
    finally:
        site.server.stop()
        await site.login.aclose()
        await h.app.shutdown()


async def test_the_terms_show_the_uc_fee_only_while_the_service_runs(rd):
    site = rd
    terms = (await site.get("/terms")).body.decode()
    assert "شحن أكواد UC" in terms and "0.25" in terms and "ترجع تلقائياً إذا ما انشحن الكود" in terms
    assert "Spark" in (await site.get("/privacy")).body.decode()
    assert "رسوم شحن أكواد UC" in (await site.get("/refund")).body.decode()
    await _service(site).save_settings(False, 10, 30, 200)
    for path, gone in (("/terms", "شحن أكواد UC"), ("/privacy", "Spark"), ("/refund", "رسوم شحن أكواد UC")):
        assert gone not in (await site.get(path)).body.decode(), path
