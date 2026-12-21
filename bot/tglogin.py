"""Log In With Telegram (OpenID Connect, authorization code + PKCE).

The browser goes to oauth.telegram.org, the user approves, and Telegram sends
them back to /auth/telegram with a one-time code. The server swaps the code for
an id_token and trusts it only after checking Telegram's signature (JWKS), the
issuer, the audience (this bot), the expiry and the nonce. The state is bound to
the browser with a short cookie and can be used once, so a login link can't be
replayed or planted in someone else's browser.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from .repo import Repo, utcnow
from .store import Tx

log = logging.getLogger(__name__)

ISSUER = "https://oauth.telegram.org"
AUTH_URL = f"{ISSUER}/auth"
TOKEN_URL = f"{ISSUER}/token"
JWKS_URL = f"{ISSUER}/.well-known/jwks.json"
STATES = "tg_login_states"
STATE_TTL = timedelta(minutes=10)
JWKS_TTL = 3600
SKEW = 60
SCOPE = "openid profile telegram:bot_access"
PURPOSES = ("shop", "admin")


class TelegramLoginError(Exception):
    """Shown to the person in Arabic."""


@dataclass
class TelegramUser:
    telegram_id: int
    name: str
    username: str
    purpose: str
    next_url: str


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64url(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


BUTTON_MAX_AGE = 600
BUTTON_USED = "tg_button_logins"


def read_button(params: dict[str, str], bot_token: str, now: float | None = None) -> tuple[dict | None, str]:
    """The fields Telegram adds when someone taps a login_url button in the bot, if they are real
    (signed with this bot's token) and fresh: https://core.telegram.org/widgets/login#checking-authorization
    (the person, "") or (None, why the link was refused): no_login_data (Telegram opened the link
    without the person's details: «تسجيل الدخول» was left off in its question), bad_signature,
    bad_fields, or too_old (over 10 minutes). The reason is for the log; the link itself never is."""
    given = params.get("hash", "")
    if not given:
        return None, "no_login_data"
    if not bot_token or len(params) > 12:
        return None, "bad_fields"
    fields = {k: v for k, v in params.items() if k != "hash"}
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hashlib.sha256(bot_token.encode()).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, given.lower()):
        return None, "bad_signature"
    try:
        age = (time.time() if now is None else now) - int(fields.get("auth_date", ""))
        telegram_id = int(fields.get("id", ""))
    except ValueError:
        return None, "bad_fields"
    if telegram_id <= 0:
        return None, "bad_fields"
    if not -SKEW <= age <= BUTTON_MAX_AGE:
        return None, "too_old"
    return {"telegram_id": telegram_id, "hash": given.lower(),
            "name": " ".join(filter(None, (fields.get("first_name"), fields.get("last_name"))))[:64],
            "username": fields.get("username", "")[:32]}, ""


async def claim_button(repo: Repo, signed: str) -> bool:
    """Each tap works once: a copied link can't sign anyone in again."""
    key = repo.crypto.tag("tgbutton", signed)
    now = utcnow()

    async def fn(tx: Tx):
        if await tx.get(BUTTON_USED, key):
            return False
        tx.set(BUTTON_USED, key, {"at": now, "expire_at": now + timedelta(days=1)})
        return True

    return await repo.store.run_transaction(fn)


_SITE_PATH = re.compile(r"/(?![/\\])[!-~]*")  # printable ASCII only: no spaces, tabs or newlines


def safe_next(url: str, default: str = "/") -> str:
    """Only paths on this site: no //other.site, no backslashes, and no spaces or control
    characters (a browser drops a tab or a newline, so "/<tab>/other.site" would become //other.site)."""
    if not url or len(url) > 200 or "\\" in url or not _SITE_PATH.fullmatch(url):
        return default
    return url


class TelegramLogin:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str, repo: Repo,
                 bot_id: str = "", transport: httpx.AsyncBaseTransport | None = None):
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.repo = repo
        self.audiences = {a for a in (client_id, bot_id) if a}
        self._http = httpx.AsyncClient(transport=transport, timeout=15.0)
        self._jwks: dict[str, rsa.RSAPublicKey] = {}
        self._jwks_at = 0.0

    @property
    def ready(self) -> bool:
        return bool(self.client_id and self.client_secret and self.redirect_uri.startswith("https://"))

    async def aclose(self) -> None:
        await self._http.aclose()

    # -- step 1: send the browser to Telegram ------------------------------------------------
    async def start(self, purpose: str, next_url: str) -> tuple[str, str]:
        """(Telegram URL, state for the browser cookie)."""
        if purpose not in PURPOSES:
            purpose = "shop"
        state = secrets.token_urlsafe(24)
        verifier = secrets.token_urlsafe(48)
        nonce = secrets.token_urlsafe(16)
        now = utcnow()
        await self.repo.store.set(STATES, self.repo.crypto.tag("tglogin", state), {
            "verifier": verifier, "nonce": nonce, "purpose": purpose,
            "next": safe_next(next_url, "/admin" if purpose == "admin" else "/"),
            "expires_at": now + STATE_TTL, "expire_at": now + timedelta(days=1)})
        query = urlencode({
            "client_id": self.client_id, "redirect_uri": self.redirect_uri, "response_type": "code",
            "scope": SCOPE, "state": state, "nonce": nonce,
            "code_challenge": _b64url(hashlib.sha256(verifier.encode()).digest()),
            "code_challenge_method": "S256"})
        return f"{AUTH_URL}?{query}", state

    # -- step 2: Telegram sent the browser back ---------------------------------------------
    async def finish(self, code: str, state: str, cookie_state: str) -> TelegramUser:
        if not state or not cookie_state or len(state) > 100 or not hmac.compare_digest(state, cookie_state):
            raise TelegramLoginError("انتهت صلاحية رابط الدخول. ابدأ من جديد.")
        key = self.repo.crypto.tag("tglogin", state)
        now = utcnow()

        async def claim(tx: Tx):
            doc = await tx.get(STATES, key)
            if not doc or doc.get("used") or doc["expires_at"] < now:
                return None
            tx.merge(STATES, key, {"used": True})
            return doc

        saved = await self.repo.store.run_transaction(claim)
        if saved is None:
            raise TelegramLoginError("انتهت صلاحية رابط الدخول. ابدأ من جديد.")
        if not code or len(code) > 2000:
            raise TelegramLoginError("ما وصل تأكيد من تيليجرام.")
        id_token = await self._exchange(code, saved["verifier"])
        claims = await self.verify(id_token, saved["nonce"])
        raw_id = claims.get("id", claims.get("sub"))
        try:
            telegram_id = int(str(raw_id))
        except (TypeError, ValueError):
            raise TelegramLoginError("تيليجرام ما أرسل رقم حسابك.") from None
        name = str(claims.get("name") or "")[:64]
        username = str(claims.get("preferred_username") or "").lstrip("@")[:32]
        return TelegramUser(telegram_id, name, username, saved["purpose"], saved["next"])

    async def _exchange(self, code: str, verifier: str) -> str:
        basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        try:
            resp = await self._http.post(TOKEN_URL, headers={"Authorization": f"Basic {basic}"}, data={
                "grant_type": "authorization_code", "code": code, "redirect_uri": self.redirect_uri,
                "client_id": self.client_id, "code_verifier": verifier})
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("Telegram token exchange failed: %s", type(exc).__name__)
            raise TelegramLoginError("ما قدرنا نتواصل مع تيليجرام. جرّب مرة ثانية.") from exc
        if resp.status_code != 200 or not isinstance(data, dict) or not data.get("id_token"):
            log.warning("Telegram token exchange refused: HTTP %s %s", resp.status_code,
                        str(data.get("error") if isinstance(data, dict) else "")[:100])
            raise TelegramLoginError("تيليجرام رفض الدخول. ابدأ من جديد.")
        return str(data["id_token"])

    # -- the id_token -----------------------------------------------------------------------
    async def _keys(self, refresh: bool = False) -> dict[str, rsa.RSAPublicKey]:
        if self._jwks and not refresh and time.monotonic() - self._jwks_at < JWKS_TTL:
            return self._jwks
        try:
            resp = await self._http.get(JWKS_URL)
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise TelegramLoginError("ما قدرنا نتحقق من تيليجرام. جرّب مرة ثانية.") from exc
        keys = {}
        for k in data.get("keys", []) if isinstance(data, dict) else []:
            if k.get("kty") == "RSA" and k.get("kid") and k.get("n") and k.get("e"):
                n = int.from_bytes(_unb64url(k["n"]), "big")
                e = int.from_bytes(_unb64url(k["e"]), "big")
                keys[k["kid"]] = rsa.RSAPublicNumbers(e, n).public_key()
        if keys:
            self._jwks, self._jwks_at = keys, time.monotonic()
        return keys

    async def verify(self, token: str, nonce: str) -> dict:
        """Claims of a Telegram id_token, after checking everything that makes it real."""
        bad = TelegramLoginError("ما قدرنا نتأكد من دخولك. ابدأ من جديد.")
        parts = token.split(".")
        if len(parts) != 3:
            raise bad
        try:
            header = json.loads(_unb64url(parts[0]))
            claims = json.loads(_unb64url(parts[1]))
            signature = _unb64url(parts[2])
        except (ValueError, UnicodeDecodeError):
            raise bad from None
        if not isinstance(header, dict) or not isinstance(claims, dict) or header.get("alg") != "RS256":
            raise bad
        kid = header.get("kid", "")
        keys = await self._keys()
        if kid not in keys:
            keys = await self._keys(refresh=True)  # Telegram rotated its keys
        key = keys.get(kid)
        if key is None:
            raise bad
        try:
            key.verify(signature, f"{parts[0]}.{parts[1]}".encode(), padding.PKCS1v15(), hashes.SHA256())
        except InvalidSignature:
            raise bad from None
        audience = claims.get("aud")
        audiences = {str(a) for a in (audience if isinstance(audience, list) else [audience])}
        now = time.time()
        if (claims.get("iss") != ISSUER or not audiences & self.audiences
                or not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < now - SKEW
                or (isinstance(claims.get("iat"), (int, float)) and claims["iat"] > now + SKEW)
                or ("nonce" in claims and not hmac.compare_digest(str(claims["nonce"]), nonce))):
            raise bad
        return claims
