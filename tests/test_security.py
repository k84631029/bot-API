"""Security fixes: a checkout id (also a receipt's link) belongs to the customer who used it
first; the address a sign-in returns to is always a path on this site; safe package versions."""
import json
import re
import uuid
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from bot.shop import RECEIPTS
from bot.shop_assets import APP_JS
from bot.tglogin import STATES, safe_next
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
