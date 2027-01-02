"""Security fixes: a checkout id (also a receipt's link) belongs to the customer who used it
first; the address a sign-in returns to is always a path on this site; safe package versions."""
import json
import re
import uuid
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from bot.shop import RECEIPTS
from bot.shop_assets import APP_JS
from bot.tglogin import STATES, safe_next
from tests.test_bot_flow import OWNER
from tests.test_tglogin import (  # noqa: F401  (env, _login_buttons_on: fixtures)
    CUSTOMER, _login_buttons_on, code_product, cookie_of, env, tapped)

THIEF = 333333333


async def _signed_in(site, who=CUSTOMER) -> str:
    return cookie_of(await site.get("/auth/tg/shop?" + tapped(who)), "trs")


async def _post(site, cookie, path, body):
    r = await site.client.fetch(site.url + path, method="POST", raise_error=False, body=json.dumps(body),
                                headers={"Cookie": cookie, "Content-Type": "application/json",
                                         "X-Requested-With": "tr"})
    return r.code, json.loads(r.body)


async def _bought(site, cookie, pid, cid):
    return await _post(site, cookie, "/api/checkout", {"items": [{"pid": pid, "qty": 1, "values": []}],
                                                       "expected_total": "10.00", "method": "wallet",
                                                       "checkout_id": cid})


async def _two_customers(site):
    h = site.h
    await h.text(THIEF, "/start")
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("50"), "owner_credit")
    await h.svc.repo.adjust_balance(THIEF, Decimal("50"), "owner_credit")
    pid = await code_product(h, "10")
    h.svc.runtime.invalidate()
    return pid, await _signed_in(site, CUSTOMER), await _signed_in(site, THIEF)


def _code_in(page: str) -> str:
    return re.search(r"TR-10-\d{4}", page).group(0)


async def test_another_customers_checkout_id_is_refused(env):  # noqa: F811
    site, _ = env
    h = site.h
    pid, victim, thief = await _two_customers(site)
    cid = str(uuid.uuid4())
    assert (await _bought(site, victim, pid, cid))[1]["state"] == "done"
    code = _code_in((await site.get(f"/receipt/{cid}", victim)).body.decode())

    # Someone who saw the victim's receipt link (/receipt/<cid>) uses its id for a cart of their own
    for method in ("wallet", "card"):
        status, d = await _post(site, thief, "/api/checkout", {
            "items": [{"pid": pid, "qty": 1, "values": []}], "expected_total": "10.00",
            "method": method, "checkout_id": cid})
        assert status == 400 and "طلب غير صالح" in d["error"]
    assert (await h.svc.repo.get_user(THIEF)).balance == Decimal("50")  # nothing taken, nothing placed
    assert (await site.get(f"/receipt/{cid}", thief)).code == 302
    assert (await h.svc.repo.store.get(RECEIPTS, cid))["user_hash"] == h.svc.repo.user_hash(CUSTOMER)
    page = (await site.get(f"/receipt/{cid}", victim)).body.decode()  # the victim's receipt is untouched
    assert code in page


async def test_the_same_customer_may_send_their_checkout_again(env):  # noqa: F811
    site, _ = env
    h = site.h
    pid, victim, _thief = await _two_customers(site)
    cid = str(uuid.uuid4())
    assert (await _bought(site, victim, pid, cid))[1]["state"] == "done"
    assert (await _bought(site, victim, pid, cid))[1]["state"] == "done"  # a second tap: no second charge
    assert (await h.svc.repo.get_user(CUSTOMER)).balance == Decimal("40")


async def test_a_receipt_shows_only_its_owners_orders(env):  # noqa: F811
    """Even a receipt record that names someone else never shows the other customer's orders,
    on the receipt page or on the public check (/v)."""
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    pid, victim, thief = await _two_customers(site)
    cid = str(uuid.uuid4())
    await _bought(site, victim, pid, cid)
    code = _code_in((await site.get(f"/receipt/{cid}", victim)).body.decode())
    number = (await h.svc.repo.store.get(RECEIPTS, cid))["receipt_no"]
    await h.svc.repo.store.merge(RECEIPTS, cid, {"user_hash": h.svc.repo.user_hash(THIEF)})  # an old overwrite
    page = (await site.get(f"/receipt/{cid}", thief)).body.decode()
    assert code not in page
    details = await shop.receipt_details(number)
    assert details["pay"] == "gone" and not details["lines"]


def test_safe_next_allows_only_this_sites_paths():
    for good in ("/", "/orders", "/v?n=123456789012&check=1", "/admin/customers/5", "/%09/x"):
        assert safe_next(good) == good
    for bad in ("/\t/evil.example", "/\n/evil.example", "/\r/evil.example", "/ /evil.example", "//evil.example",
                "/\\evil.example", "https://evil.example", "evil.example", "", "/" + "a" * 200):
        assert safe_next(bad) == "/", bad


async def test_sign_in_never_returns_to_another_site(env):  # noqa: F811
    site, _ = env
    page = (await site.get("/login?next=/%09/evil.example/x")).body.decode()
    assert 'data-next="/"' in page and "evil.example" not in page
    me = await _signed_in(site)
    for nxt in ("/%09/evil.example", "/%0a/evil.example", "//evil.example"):
        r = await site.get(f"/login?next={nxt}", me)
        assert r.code == 302 and r.headers["Location"] == "/", nxt  # not off the site, and never a 500
    # Log In With Telegram keeps only a safe address for after Telegram sends the person back
    location, _cookie = await site.start("?next=/%09/evil.example")
    state = parse_qs(urlparse(location).query)["state"][0]
    doc = await site.h.svc.repo.store.get(STATES, site.h.svc.repo.crypto.tag("tglogin", state))
    assert doc["next"] == "/"


def test_the_page_script_checks_the_address_the_same_way():
    assert '/^\\/(?![\\/\\\\])[!-~]*$/.test(n) && n.indexOf("\\\\") < 0' in APP_JS


def test_packages_with_known_holes_are_not_used():
    pins = dict(line.split("==") for line in Path("requirements.txt").read_text().split()
                if "==" in line and not line.startswith("python-telegram-bot"))
    major = lambda v: tuple(int(x) for x in v.split(".")[:2])  # noqa: E731
    assert major(pins["cryptography"]) >= (50, 0)  # CVE-2026-39892, CVE-2026-26007, its bundled OpenSSL
    assert major(pins["tornado"]) >= (6, 6)  # the 6.5 releases' denial-of-service and redirect fixes


# -- the second batch -----------------------------------------------------------------------------
async def _form(site, path, body: str, cookie: str = ""):
    return await site.client.fetch(site.url + path, method="POST", body=body, raise_error=False,
                                   follow_redirects=False,
                                   headers={"Cookie": cookie, "Content-Type": "application/x-www-form-urlencoded"})


async def test_a_bot_link_for_another_account_asks_before_switching(env):  # noqa: F811
    from urllib.parse import quote

    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    await h.text(THIEF, "/start")
    victim = await _signed_in(site, CUSTOMER)
    # Someone sends the customer their own sign-in link from the bot
    r = await site.get("/auth/tg/shop?" + tapped(THIEF, first_name="Nasser"), victim)
    page = r.body.decode()
    assert r.code == 200 and "تبي تبدّل الحساب؟" in page and "Nasser" in page and str(THIEF) in page
    assert not cookie_of(r, "trs")  # nothing switched yet
    assert (await shop.session_user(victim.split("=", 1)[1])).telegram_id == CUSTOMER
    token = re.search(r'name="t" value="([^"]+)"', page).group(1)

    # «ادخل باسم …» from another page or browser (no session cookie, or another one) does nothing
    assert (await _form(site, "/auth/tg/switch", "t=" + quote(token))).code == 400
    other = await _signed_in(site, CUSTOMER)
    assert (await _form(site, "/auth/tg/switch", "t=" + quote(token), other)).code == 400
    assert (await _form(site, "/auth/tg/switch", "t=x", victim)).code == 400

    # The customer chooses to switch: signed out of their account here, into the link's
    r = await _form(site, "/auth/tg/switch", "t=" + quote(token), victim)
    assert r.code == 302 and r.headers["Location"] == "/"
    now = cookie_of(r, "trs")
    assert (await shop.session_user(now.split("=", 1)[1])).telegram_id == THIEF
    assert await shop.session_user(victim.split("=", 1)[1]) is None


async def test_a_bot_link_still_signs_in_straight_away(env):  # noqa: F811
    site, _ = env
    r = await site.get("/auth/tg/wallet?" + tapped(CUSTOMER))  # not signed in here: no question
    assert r.code == 302 and r.headers["Location"] == "/wallet" and cookie_of(r, "trs")
    me = cookie_of(r, "trs")
    r = await site.get("/auth/tg/shop?" + tapped(CUSTOMER, auth_date=str(int(__import__("time").time()) - 1)), me)
    assert r.code == 302 and not cookie_of(r, "trs")  # the same account: nothing to ask


async def test_the_top_up_page_names_the_account(env):  # noqa: F811
    site, _ = env
    page = (await site.get("/wallet", await _signed_in(site))).body.decode()
    assert "تشحن حساب:" in page and str(CUSTOMER) in page


async def test_player_names_in_the_cart_only_for_signed_in_customers(env):  # noqa: F811
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    await h.svc.repo.set_products_visible([18, 19, 20, 365], True)
    h.svc.runtime.invalidate()
    cat, pack = next((c, p) for c in await shop.categories() for p in c["products"] if p.get("delivery") == "id")
    await h.svc.repo.toggle_name_check(cat["key"])
    h.svc.runtime.invalidate()
    shop.runtime.invalidate()
    me = await _signed_in(site)
    assert (await _post(site, me, "/api/name", {"pid": pack["id"], "id": "5398770941"}))[1]["state"] == "found"
    items = {"items": [{"pid": pack["id"], "qty": 1, "values": ["5398770941"]}], "names": 1}
    _, signed_out = await _post(site, "", "/api/quote", items)
    _, signed_in = await _post(site, me, "/api/quote", items)
    assert signed_out["lines"][0]["player_name"] == ""
    assert signed_in["lines"][0]["player_name"] == "بو゜خالد"


async def test_payment_pages_carry_the_sites_protection(env):  # noqa: F811
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    user = await h.svc.repo.get_user(CUSTOMER)
    url = (await shop.wallet_topup(user, "20"))["url"]
    tid = url.rsplit("/", 1)[1]
    for path in (f"/p/{tid}", "/terms", "/refund", "/privacy", f"/p/{tid}/done?r=fail"):
        r = await site.get(path)
        csp = r.headers.get("Content-Security-Policy", "")
        assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp, path
        assert r.headers.get("Strict-Transport-Security") == "max-age=31536000", path
        assert not re.search(r"<script(?![^>]*\bsrc=)", r.body.decode()), path  # no script written into a page
    page = (await site.get(f"/p/{tid}")).body.decode()
    assert 'data-left="' in page and '<script src="/s/pay.js?v=' in page
    js = await site.get("/s/pay.js")
    assert js.code == 200 and js.headers["Content-Type"].startswith("application/javascript")
    assert b'getElementById("timer")' in js.body and b'getAttribute("data-state")' in js.body


async def test_sign_in_answers_the_same_for_every_telegram_id(env):  # noqa: F811
    from bot.shop import CODES

    site, _ = env
    h = site.h
    await h.text(THIEF, "/start")
    await h.svc.repo.set_banned(THIEF, True)
    answers = []
    for tg in ("987654321", str(THIEF), str(CUSTOMER)):  # nobody, a banned customer, a customer
        answers.append(await _post(site, "", "/api/login/start", {"telegram_id": tg}))
    assert answers == [(200, {"ok": True})] * 3
    assert await h.svc.repo.store.get(CODES, h.svc.repo.user_hash(987654321)) is None  # nothing sent
    assert await h.svc.repo.store.get(CODES, h.svc.repo.user_hash(THIEF)) is None
    page = (await site.get("/login")).body.decode()
    assert "ما وصلك كود؟" in page


async def test_an_invoice_fills_in_details_only_for_its_own_customer(env):  # noqa: F811
    site, _ = env
    h = site.h
    shop = h.app.bot_data["shop"]
    await h.text(THIEF, "/start")
    await h.svc.repo.set_payer_by_hash(h.svc.repo.user_hash(CUSTOMER), "سارة العتيبي", "+966501234567",
                                       "sara@example.com")
    url = (await shop.wallet_topup(await h.svc.repo.get_user(CUSTOMER), "20"))["url"]
    path = "/p/" + url.rsplit("/", 1)[1]
    mine = (await site.get(path, await _signed_in(site, CUSTOMER))).body.decode()
    assert 'value="سارة العتيبي"' in mine and 'value="sara@example.com"' in mine
    for cookie in ("", await _signed_in(site, THIEF)):  # the link sent to someone else
        page = (await site.get(path, cookie)).body.decode()
        assert "سارة" not in page and "501234567" not in page and "sara@example.com" not in page
        assert "إتمام الدفع" in page  # they can still pay it, typing their own details


async def test_a_friend_who_pays_keeps_their_details_to_themselves(env):  # noqa: F811
    site, _ = env
    h = site.h
    await h.text(CUSTOMER, "/start")
    await h.text(THIEF, "/start")
    me, friend = await _signed_in(site, CUSTOMER), await _signed_in(site, THIEF)

    async def pays(cookie, name, phone):
        url = (await h.app.bot_data["shop"].wallet_topup(await h.svc.repo.get_user(CUSTOMER), "20"))["url"]
        form = {"name": name, "cc": "SA", "phone": phone, "email": "a@example.com", "agree_terms": "1", "agree_refund": "1"}
        r = await site.client.fetch(site.url + "/p/" + url.rsplit("/", 1)[1] + "/pay", method="POST", body=urlencode(form),
                                    headers={"Cookie": cookie}, follow_redirects=False, raise_error=False)
        assert r.code == 303

    for cookie in ("", friend):  # the link sent to someone: signed out, or in their own account
        await pays(cookie, "Friend Person", "0509998877")
    assert await h.svc.repo.get_payer(CUSTOMER) == ("", "", "") == await h.svc.repo.get_payer(THIEF)
    await pays(me, "Sara Ali", "0501234567")
    await pays(friend, "Friend Person", "0509998877")
    assert (await h.svc.repo.get_payer(CUSTOMER))[:2] == ("Sara Ali", "+966501234567")  # theirs, still


async def test_private_details_stay_out_of_the_server_log(env, caplog):  # noqa: F811
    """Player IDs, names, balances and notes: kept encrypted for the owner's log, not written to Render's."""
    import logging

    from tests.test_admin import Site as Panel

    site, _ = env
    h, repo = site.h, site.h.svc.repo
    caplog.set_level(logging.INFO)
    await h.text(CUSTOMER, "/start")
    await repo.ensure_user(CUSTOMER, "نورة", "noura")
    await repo.set_products_visible([18], True)
    h.svc.runtime.invalidate()
    await repo.adjust_balance(CUSTOMER, Decimal("77.25"), "owner_credit")
    await h.press(OWNER, "a:ba")
    await h.text(OWNER, "5998877665")
    await h.press(CUSTOMER, "p:18")
    await h.text(CUSTOMER, "5998877665")
    assert "محظور" in h.tg.last_text(OWNER) and "5998877665" in h.tg.last_text(OWNER)  # the owner is told
    await h.text(OWNER, f"/credit {CUSTOMER} 5 حوالة من أم خالد")
    panel = Panel(h)
    try:
        await panel.login()
        csrf = await panel.csrf("/admin/blocked")
        await panel.post("/admin/blocked", {"csrf": csrf, "player": "5776655443"})
        [tag] = [t for t, value, _ in await repo.blocked_players() if value == "5776655443"]
        await panel.post("/admin/blocked", {"csrf": csrf, "remove": tag})
        await panel.post("/admin/credit", {"csrf": csrf, "tg": str(CUSTOMER), "amount": "6", "note": "حوالة من أم سعد"})
        [action] = h.store.data["admin_actions"]
        await h.press(OWNER, f"a:wk:{action}")
    finally:
        panel.close()
    text = "\n".join(r.getMessage() for r in caplog.records)
    for private in ("5998877665", "5776655443", "نورة", "82.25", "أم خالد", "أم سعد"):
        assert private not in text, private
    assert f"web_credit {CUSTOMER} 6" in text and f"credit {CUSTOMER} 5" in text  # enough to follow what happened
    assert "blocked_player_attempt" in text and "player_block" in text
    kept = " ".join(d for _, _, _, d in await repo.owner_logs(limit=50))
    assert all(x in kept for x in ("5998877665", "5776655443", "أم خالد", "أم سعد"))  # the owner's own log


async def test_a_refused_bot_link_says_why_in_the_log(env, caplog):  # noqa: F811
    import logging
    import time

    site, _ = env
    caplog.set_level(logging.INFO, logger="bot.tglogin_web")
    fresh = tapped(CUSTOMER)
    cases = [("", "no_login_data"),  # Telegram opened it without the person's details
             (tapped(CUSTOMER, auth_date=str(int(time.time()) - 3600)), "too_old"),
             (fresh.replace("hash=", "hash=0"), "bad_signature")]
    for query, why in cases:
        caplog.clear()
        r = await site.get("/auth/tg/shop" + ("?" + query if query else ""))
        assert r.code == 302 and r.headers["Location"] == "/login"
        assert f"Bot sign-in link refused (shop): {why}" in caplog.text, why
    assert cookie_of(await site.get("/auth/tg/shop?" + fresh), "trs")  # the first time it signs in
    caplog.clear()
    r = await site.get("/auth/tg/shop?" + fresh)  # the same link again
    assert r.headers["Location"] == "/login" and "refused (shop): used_before" in caplog.text
    assert "hash" not in caplog.text and str(CUSTOMER) not in caplog.text  # never the link itself


def test_render_deploys_only_after_the_tests_pass():
    render = Path("render.yaml").read_text()
    assert "autoDeployTrigger: checksPass" in render and "autoDeploy: true" not in render
    flow = Path(".github/workflows/tests.yml").read_text()
    assert "branches: [main]" in flow and "python -m pytest -q" in flow and "requirements-dev.txt" in flow
