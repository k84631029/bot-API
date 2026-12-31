"""The keys stay on the server: never in the log, an error, a page or the repository. Render
deploys only when these pass, so a change that lets a key out never reaches the live store."""
import asyncio
import io
import json
import logging
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from bot import config, web
from bot.config import SECRET_VARS, Settings, load_settings
from bot.redact import Redactor, SafeFormatter
from bot.security import Crypto, generate_key, webhook_path
from tests.test_redeem import CUSTOMER, OWNER, cookie_of, rd, tapped  # noqa: F401  (rd: fixture)
from tests.test_tglogin import _login_buttons_on  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]
PEM_LINES = ["Mk" + "fakeline" * 7 + str(n) for n in range(3)]
# Values of the right shape, made here so that nothing in the repository looks like a real key.
FAKE = {
    "BOT_TOKEN": "7770001112:" + "AAfake_" * 5,
    "G4S_API_TOKEN": "g4s-" + "fake" * 6,
    "ENCRYPTION_KEYS": f"v2:{generate_key()},v1:{generate_key()}",
    "HMAC_KEY": generate_key(),
    "G4S_PROXY_URL": "http://shopuser:" + "proxyfakepass" + "@10.0.0.1:8080",
    "WEBHOOK_SECRET": "hook" + "fake" * 6,
    "FIREBASE_CREDENTIALS_JSON": json.dumps({
        "type": "service_account", "project_id": "shop", "private_key_id": "ab12" * 10,
        "private_key": "\n".join(["-----BEGIN PRIVATE KEY-----", *PEM_LINES, "-----END PRIVATE KEY-----", ""])}),
    "EDFAPAY_API_KEY": "edfa-" + "fake" * 6,
    "EDFAPAY_WEBHOOK_SECRET": "edfahook-" + "fake" * 6,
    "SPARK_API_KEY": "spark-" + "fake" * 6,
    "TG_LOGIN_CLIENT_SECRET": "login-" + "fake" * 6,
    "TG_API_HASH": "cd34" * 8,
    "TG_USER_SESSION": "1Afake" + "session" * 20,
}


def _parts() -> list[str]:
    """Each fake key, and the parts of it that open something alone."""
    keys = [e.partition(":")[2] for e in FAKE["ENCRYPTION_KEYS"].split(",")]
    return [*FAKE.values(), FAKE["BOT_TOKEN"].partition(":")[2], *keys, "proxyfakepass", *PEM_LINES, "ab12" * 10]


def _assert_clean(text: str) -> None:
    shown = [name for name, value in FAKE.items() if value in text]
    assert not shown and not any(part in text for part in _parts()), f"a key came out: {shown or 'part of one'}"


# -- the settings --------------------------------------------------------------------------
def test_every_key_is_declared_as_a_secret(monkeypatch):
    looks_secret = re.compile(r"token|secret|key|hash|session|password|credential|proxy", re.IGNORECASE)
    for name, spec in Settings.__dataclass_fields__.items():
        assert not (looks_secret.search(name) and spec.repr), f"{name}: declare it with _secret() in bot/config.py"
    assert set(FAKE) == set(SECRET_VARS)  # a new key: add a fake one above, and it is checked everywhere here

    for name, value in {**FAKE, "OWNER_IDS": "1"}.items():
        monkeypatch.setenv(name, value)
    settings = load_settings()
    for name in SECRET_VARS:  # the variable and its field share a name, or the log filter would miss it
        assert getattr(settings, name.lower()) == FAKE[name]
    _assert_clean(repr(settings) + str(settings) + f"{settings}")


def test_the_environment_is_read_in_one_place():
    readers = {p.name for p in (ROOT / "bot").rglob("*.py")
               if re.search(r"os\.environ|getenv", p.read_text(encoding="utf-8"))}
    assert readers == {"config.py", "redact.py"}, "read new variables in bot/config.py, so their keys stay hidden"


@pytest.mark.parametrize("box", ["OWNER_IDS", "PORT", "TOPUP_MIN", "TOPUP_AMOUNTS"])
def test_a_key_pasted_in_the_wrong_box_is_not_repeated(monkeypatch, box):
    for name, value in {**FAKE, "OWNER_IDS": "1", box: "pasted-by-mistake"}.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(config.ConfigError) as err:
        load_settings()
    assert box in str(err.value) and "pasted" not in str(err.value)
    assert err.value.__suppress_context__ or err.value.__context__ is None


def test_a_bad_encryption_key_is_not_repeated():
    with pytest.raises(ValueError) as err:
        Crypto("pasted-key:v1", generate_key())
    assert "pasted" not in str(err.value)


# -- the log -------------------------------------------------------------------------------
def test_the_filter_hides_keys_and_links_and_nothing_else():
    hide = Redactor(FAKE.values())
    for part in _parts():
        assert hide(f"before {part} after") == "before *** after"
    assert hide(FAKE["G4S_PROXY_URL"] + " refused") == "*** refused"
    assert hide("GET /auth/tg/shop?id=5&hash=abcdef (1.2.3.4)") == "GET /auth/tg/shop?*** (1.2.3.4)"
    assert hide("uri='/auth/telegram?code=abc&state=x', v") == "uri='/auth/telegram?***', v"
    assert hide("POST /tg/0123456789abcdef (1.2.3.4)") == "POST /tg/*** (1.2.3.4)"
    for line in ("web 200 GET /auth/tg/wallet 14ms user=123456789 ip=1.2.3.4", "order 1a2b3c4d accept 60 UC 1.25",
                 "Server error? try again", "bot user=7770001112 command /start", ""):
        assert hide(line) == line
    assert Redactor(["", " ", "ab"])("ab cd") == "ab cd"  # nothing set, or too short to be a key

    import base64
    packed = base64.b64encode(FAKE["FIREBASE_CREDENTIALS_JSON"].encode()).decode()  # it may be kept as base64
    hide = Redactor([packed])
    assert all(part not in hide(f"x {part}") for part in (packed, *PEM_LINES))


RUN = """
import sys, threading
from telegram.request import HTTPXRequest
from bot import main, store
store.FirestoreStore.connect = classmethod(lambda cls, *a: store.MemoryStore())
async def refused(self, *a, **k):
    return 401, b'{"ok":false,"error_code":401,"description":"Unauthorized"}'
HTTPXRequest.do_request = refused
if "thread" in sys.argv:
    def build(settings):
        def fail():
            raise RuntimeError(settings.g4s_api_token)
        t = threading.Thread(target=fail); t.start(); t.join()
        raise RuntimeError(settings.firebase_credentials_json + settings.tg_user_session)
    main.build_app = build
main.main()
"""


def _run(*args: str, **env: str) -> str:
    base = {k: v for k, v in os.environ.items() if k not in ("RENDER_EXTERNAL_URL", "WEBHOOK_BASE_URL")}
    keys = {k: v for k, v in FAKE.items() if not k.startswith(("TG_", "EDFAPAY"))}
    done = subprocess.run([sys.executable, "-c", RUN, *args], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
                          env={**base, **keys, "OWNER_IDS": "1", "PYTHONPATH": str(ROOT), **env})
    assert done.returncode == 1, done.stderr[-2000:]
    return done.stdout + done.stderr


def test_a_refused_bot_token_is_not_printed_when_the_bot_stops():
    out = _run()
    assert "InvalidToken" in out and "Stopped by an error" in out  # the reason is still there to read
    _assert_clean(out)


def test_an_error_carrying_keys_is_printed_without_them():
    out = _run("thread", TG_USER_SESSION=FAKE["TG_USER_SESSION"])
    assert "Error in a background thread" in out and out.count("RuntimeError") >= 2
    _assert_clean(out)


@pytest.fixture
def lines(rd):  # noqa: F811
    """What the server log would say while the site runs."""
    out, root = io.StringIO(), logging.getLogger()
    settings = rd.h.settings
    handler = logging.StreamHandler(out)
    handler.setFormatter(SafeFormatter(Redactor(getattr(settings, n.lower()) or "" for n in SECRET_VARS)))
    level = root.level
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    yield out
    root.removeHandler(handler)
    root.setLevel(level)


async def test_a_fault_in_a_request_logs_no_secret_link(rd, lines, monkeypatch):  # noqa: F811
    def fault(*a, **k):
        raise RuntimeError("fault on purpose")

    monkeypatch.setattr(web.Update, "de_json", fault)
    r = await rd.client.fetch(f"{rd.url}/tg/tgsecret", method="POST", body='{"update_id":1}', raise_error=False,
                              headers={"X-Telegram-Bot-Api-Secret-Token": "tgsecret"})
    monkeypatch.setattr("bot.tglogin_web.read_button", fault)
    link = tapped(CUSTOMER)
    assert r.code == 500 and (await rd.get("/auth/tg/shop?" + link)).code == 500
    out = lines.getvalue()
    assert out.count("RuntimeError: fault on purpose") == 2 and "/auth/tg/shop?***" in out and "/tg/***" in out
    assert "tgsecret" not in out and link not in out and link.split("hash=")[1] not in out


# -- Telegram's address --------------------------------------------------------------------
def test_the_webhook_address_does_not_give_the_secret_away():
    path = webhook_path("tgsecret")
    assert re.fullmatch(r"tg/[0-9a-f]{40}", path) and "tgsecret" not in path
    assert path == webhook_path("tgsecret") != webhook_path("tgsecret2")


async def test_the_server_registers_the_address_and_sends_the_secret_apart(rd):  # noqa: F811
    from tornado.httpclient import AsyncHTTPClient
    from tornado.testing import bind_unused_port

    h = rd.h
    sock, port = bind_unused_port()
    sock.close()

    task = asyncio.create_task(web.serve(h.app, h.pay, port=port, base_url="https://shop.example",
                                         secret="tgsecret", allowed_updates=["message"]))
    try:
        for _ in range(100):
            hooks = [p for name, p in h.tg.calls if name == "setWebhook"]
            if hooks and h.app.running:
                break
            await asyncio.sleep(0.02)
        assert hooks[0]["url"] == f"https://shop.example/{webhook_path('tgsecret')}"
        assert hooks[0]["secret_token"] == "tgsecret"

        async def update(path, secret):
            r = await AsyncHTTPClient().fetch(f"http://127.0.0.1:{port}/{path}", method="POST", raise_error=False,
                                              body="{}", headers={"X-Telegram-Bot-Api-Secret-Token": secret})
            return r.code

        path = webhook_path("tgsecret")
        assert await update(path, "tgsecret") in (200, 400)  # an empty update, but let in
        assert await update(path, "") == 403 and await update(path, path.split("/")[1]) == 403  # the address alone
        assert await update("tg/tgsecret", "tgsecret") == 404
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


# -- the pages -----------------------------------------------------------------------------
async def test_no_page_or_script_holds_a_key(rd, lines):  # noqa: F811
    settings = rd.h.settings
    keys = {n: v for n in SECRET_VARS if len(v := getattr(settings, n.lower()) or "") > 5}
    assert {"BOT_TOKEN", "WEBHOOK_SECRET", "SPARK_API_KEY", "HMAC_KEY", "ENCRYPTION_KEYS"} <= set(keys)
    me = cookie_of(await rd.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")
    owner = cookie_of(await rd.get("/auth/tg/admin?" + tapped(OWNER)), "tra")
    assert me and owner
    for cookie, pages in (
            ("", "/ /games /cart /login /support /privacy /v /battle /s/app.js /s/app.css /s/phone3d.js /s/pay.js "
                 "/robots.txt /healthz /nope /.env /bot/config.py"),
            (me, "/account /wallet /orders /statement /ids /security /transfer /redeem"),
            (owner, "/admin /admin/store /admin/payments /admin/provider /admin/logs /admin/redeem /admin/margin")):
        for path in pages.split():
            r = await rd.get(path, cookie)
            assert r.code < 500, path
            seen = r.body.decode(errors="ignore") + str(r.headers)
            assert not [n for n, v in keys.items() if v in seen], f"a key is shown on {path}"
    assert not [n for n, v in keys.items() if v in lines.getvalue()]


# -- the repository ------------------------------------------------------------------------
_NAMES = "|".join(SECRET_VARS)
REAL_KEYS = {
    "Telegram bot token": r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----\s*(?:\\n)?[A-Za-z0-9+/=]{20}",
    "Google key": r"\bAIza[0-9A-Za-z_-]{35}\b",
    "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{60,}",
    "Render key": r"\brnd_[A-Za-z0-9]{20,}",
    "address with a password": r"https?://[^/\s:@\"'{}]+:[^/\s:@\"'{}]+@[a-z0-9.-]+",
    "Telegram session": r"\b1[A-Za-z0-9_-]{300,}={0,2}",
    "key given a value": (rf"\b(?:{_NAMES})\s*[:=]\s*(?=\S*\d)[A-Za-z0-9+/_:-]{{20,}}"
                         rf"|\b(?i:{_NAMES})[\"']?\s*[:=]\s*[\"'][^\"'\s{{}}]{{20,}}[\"']"),
    "key written in render.yaml": rf"\bkey:\s*(?:{_NAMES})\s+value:",
}


def test_no_real_key_is_in_the_repository():
    names = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                           capture_output=True, check=True).stdout.decode().split("\0")  # not .env: Git ignores it
    found, looked = [], 0
    for path in (ROOT / name for name in names if name):
        if not path.is_file() or b"\0" in path.read_bytes()[:4000]:  # deleted, or a picture
            continue
        looked += 1
        text = path.read_text(encoding="utf-8", errors="ignore")
        for kind, pattern in REAL_KEYS.items():
            for hit in re.finditer(pattern, text):
                found.append(f"{kind}: {path.relative_to(ROOT)} line {text.count(chr(10), 0, hit.start()) + 1}")
    assert looked > 60 and not found, found  # names the place, never the value
    for kind, sample in (("Telegram bot token", "12345678:" + "a" * 35),  # the patterns do catch one
                         ("key given a value", "SPARK_" + "API_KEY=" + "b1" * 16),
                         ("key given a value", "spark_" + "api_key = '" + "bc" * 16 + "'"),
                         ("key written in render.yaml", "- key: " + "HMAC_KEY\n        value: x")):
        assert re.search(REAL_KEYS[kind], sample), kind
    assert not re.search(REAL_KEYS["key given a value"], "webhook_secret=settings.webhook_secret, port=1")
