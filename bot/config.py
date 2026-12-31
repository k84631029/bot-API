"""Settings loaded from environment variables.

Secrets (tokens, keys, owner IDs) live only in the environment, never in the
database or the repository. A key is declared with _secret(): it is left out when
Settings is printed, and hidden from the log (bot/redact.py).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from decimal import Decimal, InvalidOperation


class ConfigError(RuntimeError):
    pass


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ConfigError(f"Missing required environment variable: {name}")
    return value


def _decimal(name: str, default: str) -> Decimal:
    raw = os.environ.get(name, default).strip()
    try:
        return Decimal(raw)
    except InvalidOperation:  # the value stays out of the error: a key may be pasted in the wrong box
        raise ConfigError(f"{name} must be a number") from None


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, str(default)).strip()
    try:
        return int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be an integer") from None


def _decimal_list(name: str, default: str) -> list[Decimal]:
    out = []
    for part in os.environ.get(name, default).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(Decimal(part))
        except InvalidOperation:
            raise ConfigError(f"{name} must be numbers separated by commas") from None
    return out[:6]


def _owner_ids(raw: str) -> frozenset[int]:
    ids = set()
    for part in raw.replace(" ", "").split(","):
        if not part:
            continue
        if not part.lstrip("-").isdigit():
            raise ConfigError("OWNER_IDS must be Telegram user IDs (numbers) separated by commas")
        ids.add(int(part))
    if not ids:
        raise ConfigError("OWNER_IDS must contain at least one Telegram user ID")
    return frozenset(ids)


def _secret(**kw):
    """A key's field. Its name is the variable's name in small letters."""
    return field(repr=False, **kw)


@dataclass(frozen=True)
class Settings:
    bot_token: str = _secret()
    g4s_api_token: str = _secret()
    owner_ids: frozenset[int]
    encryption_keys: str = _secret()
    hmac_key: str = _secret()

    g4s_base_url: str = "https://api.game4station.com"
    # Optional HTTP(S) proxy with a static IP, used only for game4station calls
    # (for IP allow-listing, error 123).
    g4s_proxy_url: str | None = _secret(default=None)

    webhook_base_url: str | None = None
    webhook_secret: str | None = _secret(default=None)
    port: int = 8080

    google_project_id: str | None = None
    firebase_credentials_json: str | None = _secret(default=None)

    default_margin_percent: Decimal = Decimal("10")
    currency_symbol: str = "$"
    low_provider_balance: Decimal = Decimal("20")
    log_retention_days: int = 180
    support_contact: str = ""
    support_whatsapp: str = ""   # SUPPORT_WHATSAPP: the store's WhatsApp number, for «الدعم» on the website
    spark_api_key: str = _secret(default="")  # SPARK_API_KEY: «شحن أكواد UC» through Spark (api.pubgredeemerbot.com); off without it

    # Anti-spam: per-user limits.
    actions_per_minute: int = 30
    orders_per_minute: int = 5

    # Customer-to-customer wallet transfers (each one waits for owner approval).
    transfer_min: Decimal = Decimal("4")
    transfer_max: Decimal = Decimal("200")
    transfers_per_day: int = 10

    order_poll_seconds: int = 60
    balance_check_seconds: int = 600

    # Online wallet top-up through EdfaPay (off unless the key, the webhook
    # secret and a public URL are all set). The wallet is in riyals and the
    # shop pays the gateway fee, so the customer pays exactly what they get.
    edfapay_api_key: str | None = _secret(default=None)
    edfapay_webhook_secret: str | None = _secret(default=None)
    edfapay_base_url: str = "https://app-api.edfapay.com"
    # Defaults; the owner can change the limits from the panel.
    topup_min: Decimal = Decimal("10")
    topup_max: Decimal = Decimal("150")
    topup_presets: tuple[Decimal, ...] = (Decimal("20"), Decimal("50"), Decimal("100"))
    topup_minutes: int = 30
    # EdfaPay needs an email for every payment. "me@gmail.com" becomes
    # me+<telegram id>@gmail.com; empty = an address on the bot's own host
    # that receives nothing.
    topup_email: str = ""
    # The website store (same accounts and wallet as the bot). Needs online
    # payments to be ready, since it is served by the same web server. The
    # owner opens / closes it from the web panel; WEB_STORE=0 removes it.
    web_store: bool = False
    # Log In With Telegram (BotFather > Bot Settings > Web Login > OpenID Connect).
    # Both set: the store and the owner panel get a "دخول عبر تيليجرام" button.
    tg_login_client_id: str = ""
    tg_login_client_secret: str = _secret(default="")
    # my.telegram.org > API development tools. Lets owner commands take a @username
    # of someone who never opened the bot (/ban @name). Optional.
    tg_api_id: int = 0
    tg_api_hash: str = _secret(default="")
    # The owner's own account signed in on the server (needs the two above):
    # "/pu <player ID> <UC>" in any chat charges at once from the owner's wallet.
    tg_user_session: str = _secret(default="")

    @property
    def use_webhook(self) -> bool:
        return bool(self.webhook_base_url)


SECRET_VARS = tuple(f.name.upper() for f in fields(Settings) if not f.repr)


def _whole_number(name: str) -> int:
    raw = os.environ.get(name, "").strip()
    return int(raw) if raw.isdigit() else 0


def load_settings() -> Settings:
    webhook_base = (
        os.environ.get("WEBHOOK_BASE_URL", "").strip()
        # Render sets this automatically for web services.
        or os.environ.get("RENDER_EXTERNAL_URL", "").strip()
        or None
    )
    webhook_secret = os.environ.get("WEBHOOK_SECRET", "").strip() or None
    if webhook_base and not webhook_secret:
        raise ConfigError("WEBHOOK_SECRET is required when running with a webhook")
    if webhook_secret and not all(c.isalnum() or c in "_-" for c in webhook_secret):
        raise ConfigError("WEBHOOK_SECRET may contain only A-Z, a-z, 0-9, _ and -")

    topup_min, topup_max = _decimal("TOPUP_MIN", "10"), _decimal("TOPUP_MAX", "150")
    if not Decimal("0") < topup_min <= topup_max:
        raise ConfigError("TOPUP_MIN must be above 0 and not above TOPUP_MAX")
    presets = tuple(_decimal_list("TOPUP_AMOUNTS", "20,50,100"))
    edfa_env = os.environ.get("EDFAPAY_ENV", "production").strip().lower()
    edfa_url = os.environ.get("EDFAPAY_BASE_URL", "").strip() or (
        "https://demo-api.edfapay.com" if edfa_env == "sandbox" else "https://app-api.edfapay.com")

    margin = _decimal("DEFAULT_MARGIN_PERCENT", "10")
    if margin < 0:
        raise ConfigError("DEFAULT_MARGIN_PERCENT cannot be negative")

    return Settings(
        bot_token=_required("BOT_TOKEN"),
        g4s_api_token=_required("G4S_API_TOKEN"),
        owner_ids=_owner_ids(_required("OWNER_IDS")),
        encryption_keys=_required("ENCRYPTION_KEYS"),
        hmac_key=_required("HMAC_KEY"),
        g4s_base_url=os.environ.get("G4S_BASE_URL", "https://api.game4station.com").rstrip("/"),
        g4s_proxy_url=os.environ.get("G4S_PROXY_URL", "").strip() or None,
        webhook_base_url=webhook_base.rstrip("/") if webhook_base else None,
        webhook_secret=webhook_secret,
        port=_int("PORT", 8080),
        google_project_id=os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip() or None,
        firebase_credentials_json=os.environ.get("FIREBASE_CREDENTIALS_JSON", "").strip() or None,
        default_margin_percent=margin,
        currency_symbol=os.environ.get("CURRENCY_SYMBOL", "$"),
        low_provider_balance=_decimal("LOW_PROVIDER_BALANCE", "20"),
        log_retention_days=_int("LOG_RETENTION_DAYS", 180),
        support_contact=os.environ.get("SUPPORT_CONTACT", "").strip(),
        support_whatsapp=os.environ.get("SUPPORT_WHATSAPP", "").strip(),
        spark_api_key=os.environ.get("SPARK_API_KEY", "").strip(),
        actions_per_minute=_int("ACTIONS_PER_MINUTE", 30),
        orders_per_minute=_int("ORDERS_PER_MINUTE", 5),
        transfer_min=_decimal("TRANSFER_MIN", "4"),
        transfer_max=_decimal("TRANSFER_MAX", "200"),
        transfers_per_day=_int("TRANSFERS_PER_DAY", 10),
        order_poll_seconds=_int("ORDER_POLL_SECONDS", 60),
        balance_check_seconds=_int("BALANCE_CHECK_SECONDS", 600),
        edfapay_api_key=os.environ.get("EDFAPAY_API_KEY", "").strip() or None,
        edfapay_webhook_secret=os.environ.get("EDFAPAY_WEBHOOK_SECRET", "").strip() or None,
        edfapay_base_url=edfa_url.rstrip("/"),
        topup_min=topup_min,
        topup_max=topup_max,
        topup_presets=tuple(p for p in presets if p > 0),
        topup_minutes=max(5, _int("TOPUP_MINUTES", 30)),
        topup_email=os.environ.get("TOPUP_EMAIL", "").strip(),
        web_store=os.environ.get("WEB_STORE", "1").strip().lower() not in ("0", "false", "no", "off"),
        tg_login_client_id=os.environ.get("TG_LOGIN_CLIENT_ID", "").strip(),
        tg_login_client_secret=os.environ.get("TG_LOGIN_CLIENT_SECRET", "").strip(),
        tg_api_id=_whole_number("TG_API_ID"),
        tg_api_hash=os.environ.get("TG_API_HASH", "").strip(),
        tg_user_session=os.environ.get("TG_USER_SESSION", "").strip(),
    )
