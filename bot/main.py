"""Entry point: `python -m bot.main`.

Runs with a webhook when WEBHOOK_BASE_URL (or Render's RENDER_EXTERNAL_URL) is
set, otherwise with long polling (local development).
"""
from __future__ import annotations

import asyncio
import functools
import logging
from datetime import time as dtime

import httpx
from telegram import BotCommand, Update
from telegram.request import BaseRequest
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, TypeHandler, filters)

from .catalog import Catalog, RuntimeSettings
from .config import Settings, load_settings
from .edfapay import EdfaPay
from .g4s import G4SClient
from .handlers import manual, owner, rate, user
from .handlers.common import BTN_ADMIN, Services
from .jobs import (cleanup_job, daily_report_job, delivery_times_job, make_notifiers,
                   missed_payments_job, payment_status_job, price_guard_job, provider_balance_job,
                   reconcile_job, redeem_follow_job, verify_log_job)
from .stats import RIYADH
from .orders import OrderService
from . import activity
from .names import NameBook
from .own import OwnCatalog
from .payments import PaymentService
from .ratelimit import RateLimiter
from .redact import FORMAT, protect_log
from .repo import Repo
from .security import Crypto, webhook_path
from .store import FirestoreStore, Store

log = logging.getLogger("bot")


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Unhandled error", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text("صار خطأ غير متوقع، جرّب مرة ثانية.")
        except Exception:
            pass


async def start_userbot(app: Application, settings: Settings) -> None:
    """The owner's account on the server, for /pu quick charges and /بحث. Never stops the bot."""
    from .lookup import Lookup
    from .quick import QuickCharge
    from .userbot import UserBot

    userbot = UserBot(settings.tg_api_id, settings.tg_api_hash, settings.tg_user_session,
                      settings.owner_ids)

    def make_quick(chat, owner_id: int) -> QuickCharge:
        quick = QuickCharge(app.bot_data["svc"], app.bot, chat, owner_id)
        app.bot_data["quick"] = quick
        return quick

    def make_lookup(finder, chat, owner_id: int) -> Lookup:
        lookup = Lookup(app.bot_data["svc"], finder, chat, owner_id)
        app.bot_data["lookup"] = lookup  # /بحث in the store bot uses the account too
        return lookup

    try:
        why = await userbot.start(make_quick, make_lookup)
    except Exception as exc:
        log.exception("Owner account could not start")
        why = f"ما قدرت أتصل بحسابك ({type(exc).__name__})."
    app.bot_data["userbot_why"] = why
    if why:
        app.bot_data.pop("lookup", None)
        for owner_id in settings.owner_ids:
            try:
                await app.bot.send_message(owner_id, f"⚠️ الشحن السريع (/pu) والبحث (/بحث) متوقفة: {why}")
            except Exception:
                pass
        return
    app.bot_data["userbot"] = userbot


def build_app(settings: Settings, store: Store | None = None, api: G4SClient | None = None,
              request: BaseRequest | None = None,
              pay_transport: httpx.AsyncBaseTransport | None = None,
              spark_transport: httpx.AsyncBaseTransport | None = None) -> Application:
    """store/api/request/pay_transport/spark_transport are injectable for tests; production builds them here."""
    crypto = Crypto(settings.encryption_keys, settings.hmac_key)
    if store is None:
        store = FirestoreStore.connect(settings.firebase_credentials_json, settings.google_project_id)
    repo = Repo(store, crypto, settings.log_retention_days)
    if api is None:
        api = G4SClient(settings.g4s_api_token, settings.g4s_base_url, proxy=settings.g4s_proxy_url)
    catalog = Catalog(api)
    runtime = RuntimeSettings(repo, settings.default_margin_percent)
    gateway = None
    if settings.edfapay_api_key and settings.edfapay_webhook_secret:
        gateway = EdfaPay(settings.edfapay_api_key, settings.edfapay_webhook_secret,
                          settings.edfapay_base_url, transport=pay_transport)

    async def post_shutdown(app: Application) -> None:
        await app.bot_data["svc"].orders.aclose()
        await api.aclose()
        if "tglogin" in app.bot_data:
            await app.bot_data["tglogin"].aclose()
        if "resolver" in app.bot_data:
            await app.bot_data["resolver"].aclose()
        if "userbot" in app.bot_data:
            await app.bot_data["userbot"].stop()
        if gateway is not None:
            await gateway.aclose()
        if "redeem" in app.bot_data:
            await app.bot_data["redeem"].aclose()

    async def post_init(app: Application) -> None:
        # The blue "Menu" button next to the text box opens /start.
        try:
            await app.bot.set_my_commands([BotCommand("start", "القائمة الرئيسية")])
        except Exception as exc:  # not critical: the bot works without it
            log.warning("Could not set bot commands: %s", exc)
        if settings.tg_api_id and settings.tg_api_hash and settings.tg_user_session:
            await start_userbot(app, settings)
        else:
            app.bot_data["userbot_why"] = "ما فيه TG_API_ID و TG_API_HASH و TG_USER_SESSION كلها في Render"

    builder = Application.builder().token(settings.bot_token)
    if request is not None:
        builder = builder.request(request).get_updates_request(request)
    app = (builder
           .post_init(post_init)
           .post_shutdown(post_shutdown)
           # One slow provider call must not block other customers. Wallet
           # safety comes from Firestore transactions, not from serial updates.
           .concurrent_updates(32)
           .build())
    notify_user, alert_owner = make_notifiers(app)
    orders = OrderService(repo, api, catalog, runtime, notify_user, alert_owner)
    own = OwnCatalog(repo)  # the owner's own products, beside the provider's
    catalog.own = runtime.own = orders.own = own
    orders.notify_manual = functools.partial(owner.send_manual_order, app)
    app.bot_data["svc"] = Services(
        settings=settings, repo=repo, api=api, catalog=catalog, runtime=runtime, orders=orders,
        action_limiter=RateLimiter(settings.actions_per_minute),
        order_limiter=RateLimiter(settings.orders_per_minute),
        payments=PaymentService(settings, repo, runtime, gateway, app),
        names=NameBook(repo, api, alert=alert_owner),
    )
    payments = app.bot_data["svc"].payments
    if payments.ready:  # the web server runs: the owner panel lives there too
        from .admin import AdminService

        admin = AdminService(settings, repo, catalog, runtime, orders, api, app, payments)
        admin.forget_user = app.bot_data["svc"].forget_user
        app.bot_data["admin"] = admin
    if settings.web_store and payments.ready:
        from .shop import ShopService

        shop = ShopService(settings, repo, catalog, runtime, orders, payments, api, app,
                           names=app.bot_data["svc"].names)
        payments.after_paid = shop.after_paid
        payments.web_return = shop.return_url
        payments.invoice_lines = shop.invoice_lines
        payments.is_cart = shop.is_web_checkout
        app.bot_data["shop"] = shop
        # «شحن أكواد UC»: the page exists with the store; it sends codes only with SPARK_API_KEY
        from .redeem import RedeemService
        from .spark import Spark

        spark = Spark(settings.spark_api_key, transport=spark_transport) if settings.spark_api_key else None
        shop.redeem = RedeemService(repo, runtime, spark, alert=alert_owner, money=shop.money)
        app.bot_data["redeem"] = shop.redeem
    if settings.tg_api_id and settings.tg_api_hash:
        from .tgresolve import UsernameResolver

        app.bot_data["resolver"] = UsernameResolver(settings.tg_api_id, settings.tg_api_hash,
                                                    settings.bot_token)
    if payments.ready and settings.tg_login_client_id and settings.tg_login_client_secret:
        from .tglogin import TelegramLogin

        login = TelegramLogin(settings.tg_login_client_id, settings.tg_login_client_secret,
                              f"{settings.webhook_base_url}/auth/telegram", repo,
                              bot_id=settings.bot_token.split(":", 1)[0])
        if login.ready:
            app.bot_data["tglogin"] = login
            for service in ("shop", "admin"):
                if service in app.bot_data:
                    app.bot_data[service].tg_login = True

    app.add_handler(TypeHandler(Update, activity.bot_update), group=-2)  # the log line, before the gate
    app.add_handler(TypeHandler(Update, user.gate), group=-1)
    app.bot_data["menu_labels"] = frozenset({user.BTN_PRODUCTS, user.BTN_BALANCE, user.BTN_ORDERS,
                                             user.BTN_LEDGER, user.BTN_TOPUP, user.BTN_ACCOUNT})

    app.add_handler(CommandHandler("start", user.start))
    app.add_handler(CommandHandler("admin", owner.panel))
    app.add_handler(CommandHandler("credit", owner.credit))
    app.add_handler(CommandHandler("debit", owner.debit))
    app.add_handler(CommandHandler("user", owner.user_info))
    app.add_handler(CommandHandler("ban", owner.ban))
    app.add_handler(CommandHandler("unban", owner.unban))
    app.add_handler(CommandHandler("products", owner.products_cmd))
    app.add_handler(CommandHandler("margin", owner.margin))
    app.add_handler(CommandHandler("maintenance", owner.maintenance))
    app.add_handler(CommandHandler("order", owner.order_info))
    app.add_handler(CommandHandler("refund", owner.refund))
    app.add_handler(CommandHandler("recheck", owner.recheck))
    app.add_handler(CommandHandler("logs", owner.logs))
    app.add_handler(CommandHandler("stats", owner.stats_cmd))

    app.add_handler(CallbackQueryHandler(user.menu, pattern=r"^m:(home|shop|bal|top|acc|ord|led|xfer|code)$"))
    app.add_handler(CallbackQueryHandler(user.pay_button,
                                         pattern=r"^y:(o|m|x|a:\d{1,6}(\.\d{1,2})?)$"))
    app.add_handler(CallbackQueryHandler(user.transfer_button, pattern=r"^t:(x|ok:[0-9a-f]{8})$"))
    app.add_handler(CallbackQueryHandler(user.web_sign_out, pattern=r"^w:out$"))
    app.add_handler(CallbackQueryHandler(user.categories, pattern=r"^c:\d+$"))
    app.add_handler(CallbackQueryHandler(user.category, pattern=r"^k:[0-9a-f]{10}:\d+$"))
    app.add_handler(CallbackQueryHandler(user.product, pattern=r"^p:\d+$"))
    app.add_handler(CallbackQueryHandler(user.choose_qty, pattern=r"^q:\d+$"))
    app.add_handler(CallbackQueryHandler(user.confirm_order, pattern=r"^o:[0-9a-f-]{36}$"))
    app.add_handler(CallbackQueryHandler(user.cancel, pattern=r"^x$"))
    app.add_handler(CallbackQueryHandler(user.order_detail, pattern=r"^od:[0-9a-f-]{36}$"))
    app.add_handler(CallbackQueryHandler(rate.rate_pick, pattern=r"^rt:[0-9a-f-]{36}:[1-5]$"))
    app.add_handler(CallbackQueryHandler(rate.rate_back, pattern=r"^rb:[0-9a-f-]{36}$"))
    app.add_handler(CallbackQueryHandler(rate.rate_send, pattern=r"^rs:[0-9a-f-]{36}:[1-5]$"))
    app.add_handler(CallbackQueryHandler(rate.rate_view, pattern=r"^rv:[1-5]$"))
    app.add_handler(CallbackQueryHandler(rate.rate_note, pattern=r"^rn:[0-9a-f-]{36}$"))
    app.add_handler(CallbackQueryHandler(manual.decide, pattern=r"^mp:[ar]:[0-9a-f]{32}$"))
    app.add_handler(CallbackQueryHandler(owner.panel_button, pattern=r"^a:"))

    app.add_handler(MessageHandler(filters.Text([BTN_ADMIN]), owner.panel))
    from .lookup import TRIGGER

    app.add_handler(MessageHandler(filters.Regex(TRIGGER) & filters.User(list(settings.owner_ids)), owner.lookup_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, user.text_input))
    app.add_error_handler(on_error)

    jq = app.job_queue
    jq.run_repeating(reconcile_job, interval=settings.order_poll_seconds, first=15)
    jq.run_repeating(provider_balance_job, interval=settings.balance_check_seconds, first=30)
    jq.run_repeating(cleanup_job, interval=600, first=600)
    jq.run_repeating(payment_status_job, interval=60, first=45)
    jq.run_repeating(missed_payments_job, interval=6 * 3600, first=20)
    jq.run_repeating(price_guard_job, interval=300, first=90)
    jq.run_repeating(verify_log_job, interval=6 * 3600, first=300)
    jq.run_repeating(delivery_times_job, interval=3600, first=60)
    if "redeem" in app.bot_data:
        jq.run_repeating(redeem_follow_job, interval=30, first=40)
    jq.run_daily(daily_report_job, time=dtime(0, 1, tzinfo=RIYADH), name="daily_report")
    return app


def main() -> None:
    logging.basicConfig(format=FORMAT, level=logging.INFO)
    protect_log()
    # httpx logs full request URLs at INFO, which include the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    # Access logs would print the webhook's address and sign-in links.
    logging.getLogger("tornado.access").setLevel(logging.WARNING)
    # The scheduler logs two lines per job run (every minute); job errors are still logged.
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    # The owner's session hears every group and channel they are in ("Got difference
    # for channel …" all day long); only its problems belong in the log.
    logging.getLogger("telethon").setLevel(logging.WARNING)

    settings = load_settings()
    app = build_app(settings)
    updates = ["message", "callback_query"]
    payments = app.bot_data["svc"].payments
    if settings.use_webhook and payments.ready:
        # Own server: Telegram's webhook plus EdfaPay's payment notices.
        from .web import serve

        asyncio.run(serve(app, payments, port=settings.port, base_url=settings.webhook_base_url,
                          secret=settings.webhook_secret, allowed_updates=updates,
                          shop=app.bot_data.get("shop"), admin=app.bot_data.get("admin"),
                          tglogin=app.bot_data.get("tglogin")))
    elif settings.use_webhook:
        path = webhook_path(settings.webhook_secret)
        log.info("Starting webhook on port %s", settings.port)
        app.run_webhook(
            listen="0.0.0.0",
            port=settings.port,
            url_path=path,
            webhook_url=f"{settings.webhook_base_url}/{path}",
            secret_token=settings.webhook_secret,
            allowed_updates=updates,
            drop_pending_updates=False,
        )
    else:
        log.info("Starting long polling (no WEBHOOK_BASE_URL)")
        app.run_polling(allowed_updates=updates)


if __name__ == "__main__":
    main()
