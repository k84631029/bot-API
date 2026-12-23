"""«شحن أكواد UC» on the website: a signed-in customer puts their own PUBG Mobile UC code on
a player ID through Spark (spark.py), for a small fee from the wallet (the owner sets it; 0: free).

    1. name(): the player's name for the ID (Spark, kept 24 hours), shown before anything is sent.
    2. start(): one code for one ID, after the customer confirms. The code is locked first, so
       it is never sent twice (a second tap, two tabs, a lost connection); then sent.
    3. state(): the result, waiting for it on Spark's side; follow() finishes what nobody waits for.

What each answer means, and what is done about it, is in OUTCOMES. A code that was never used
(a wrong ID, a limited account, the service down) is unlocked, so it can be tried again;
a used or expired one stays locked, so it costs nothing next time. An answer that can't be
read never says "done": it waits for the owner (state "review").

The fee is taken from the wallet when the customer confirms, in the same step that locks the code
(no code is sent unpaid, none is paid twice), and comes back by itself if the code is not
redeemed. A code under review keeps it until the owner decides. The owner pays nothing.

Limits, as the owner sets them: codes an hour and a day for each account, and a day for the
whole store (each code costs one request of the owner's Spark plan). The code itself is
kept encrypted only until the result, never logged; after that only its mask (ABCD…WXYZ).
"""
from __future__ import annotations

import logging
import secrets
import time
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from .money import CENT, ZERO, to_decimal
from .repo import LEDGER, SETTINGS, USERS, utcnow
from .spark import PLAYER_ID, Spark, SparkDown, SparkError, clean_code, job_code_results, job_payload, mask
from .store import Tx, new_id

log = logging.getLogger(__name__)

REDEEMS, LOCKS, PEOPLE, NAMES, PROOFS, DAYS = (
    "redeems", "redeem_codes", "redeem_users", "redeem_names", "redeem_proofs", "redeem_days")

DEFAULTS = {"on": True, "per_hour": 10, "per_day": 30, "store_day": 200, "fee": Decimal("0.25")}
FEE_MAX = Decimal("10")  # a fee per code, in the wallet's currency (riyals)
BOUNDS = {"per_hour": (1, 100), "per_day": (1, 500), "store_day": (1, 20000)}
LOOKUPS_PER_HOUR = 30          # names asked of Spark for one account (a kept name costs nothing)
NAME_KEEP = timedelta(hours=24)
MISS_KEEP = timedelta(minutes=30)
WAIT = 20                      # seconds one look at a running job waits on Spark's side
STALE = timedelta(minutes=15)  # a job still running after this goes to the owner
MAX_SENDS = 4                  # tries to hand a code to Spark before giving up
RECENT = 20                    # «شحناتي»

# Spark's err_code (per code) and job error → (title, what to do, what happens to the code)
#   dead: the code is spent or broken; it stays locked.   free: never used; it is unlocked.
#   retry: tried again once after N seconds, then "free".
OUTCOMES = {
    "REDEEM_CODE_ALREADY_USED": ("الكود مستخدم من قبل", "هذا الكود انشحن قبل كذا، وما ينقبل مرة ثانية", "dead"),
    "CODE_EXPIRED": ("الكود منتهي", "انتهت صلاحية الكود. تواصل مع المكان اللي اشتريته منه", "dead"),
    "CDKEY_STATUS_INVALID": ("الكود غير صالح أو منتهي", "تأكد من الحروف الكبيرة والصغيرة في الكود", "dead"),
    "INVALID_OR_EXPIRED_CODE": ("الكود غير صالح أو منتهي", "تأكد من الحروف الكبيرة والصغيرة في الكود", "dead"),
    "PLAYER_NOT_FOUND": ("ما لقينا اللاعب", "تأكد من الآيدي. الكود ما انستخدم، وتقدر تشحنه مرة ثانية", "free"),
    "INVALID_PLAYER_ID": ("ما لقينا اللاعب", "تأكد من الآيدي. الكود ما انستخدم، وتقدر تشحنه مرة ثانية", "free"),
    "ROLE_INACTIVE_LONG_TIME": ("الحساب غير نشط", "ادخل اللعبة مرة وارجع جرّب. الكود ما انستخدم", "free"),
    "PLAYER_BANNED": ("الحساب مقيّد", "هذا الحساب ما يقدر يستقبل UC. الكود ما انستخدم", "free"),
    "PLAYER_RECHARGE_LIMITED": ("الحساب موقوف عن الشحن 24 ساعة",
                                "الكود ما انستخدم، وتقدر تشحنه على نفس الحساب بعد 24 ساعة", "free"),
    "PLAYER_RISK_LIMITED": ("الحساب مقيّد مؤقتاً", "جرّب بعد شوي، أو تواصل مع دعم ببجي. الكود ما انستخدم", 120),
    "MISSING_PRODUCT_INFO": ("ما تم الشحن", "صار خطأ عند Midasbuy. الكود ما انستخدم، جرّب بعد شوي", 15),
    "REDEEM_FAILED": ("ما تم الشحن", "صار خطأ عند Midasbuy. الكود ما انستخدم، جرّب بعد شوي", 60),
    "": ("ما تم الشحن", "صار خطأ عند Midasbuy. الكود ما انستخدم، جرّب بعد شوي", 60),
    "quota_exhausted": ("الخدمة متوقفة مؤقتاً", "الكود ما انستخدم. جرّب بعد شوي", "free"),
    "SERVICE": ("الخدمة غير متاحة الحين", "الكود ما انستخدم. جرّب بعد شوي", "free"),
    "INVALID_CODE": ("الكود غير صالح", "الكود لازم يكون 18 حرف ورقم", "free"),
    "REVIEW": ("نراجع العملية", "ما وصلنا رد واضح من Midasbuy. نتأكد منها، والنتيجة تطلع هنا", None),
    "OWNER_DONE": ("تم الشحن", "", None),
    "OWNER_FAILED": ("ما تم الشحن", "الكود ما انستخدم. تقدر تشحنه مرة ثانية", "free"),
}
OPEN = ("sending", "running", "retry")


class RedeemError(Exception):
    """A refusal to show the customer as it is."""


class NeedBalance(RedeemError):
    """The wallet can't pay the fee: the page offers «شحن الرصيد»."""


def clean_fee(raw) -> Decimal | None:
    """The owner's fee: 0 to FEE_MAX, to the halala (cent), or None if it isn't a number."""
    try:
        fee = Decimal(str(raw).strip().replace("٫", ".").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))
    except (InvalidOperation, ValueError):
        return None
    if not fee.is_finite():
        return None
    return max(ZERO, min(FEE_MAX, fee)).quantize(CENT)


def clean_player(raw) -> str:
    pid = "".join(ch for ch in str(raw or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")) if ch.isdigit())
    return pid if PLAYER_ID.fullmatch(pid) else ""


class RedeemService:
    def __init__(self, repo, runtime=None, spark: Spark | None = None, alert=None, money=None):
        self.repo = repo
        self.runtime = runtime
        self.spark = spark
        self.alert = alert
        self.money = money or (lambda amount: f"{amount} ر.س")
        self._alerted: dict[str, float] = {}

    @property
    def store(self):
        return self.repo.store

    @property
    def ready(self) -> bool:
        return self.spark is not None

    async def aclose(self) -> None:
        if self.spark is not None:
            await self.spark.aclose()

    # -- the owner's settings -------------------------------------------------------------
    async def settings(self, fresh: bool = False) -> dict:
        doc = await self.repo.get_settings() if fresh or self.runtime is None else await self.runtime.raw()
        saved = doc.get("redeem") or {}
        out = dict(DEFAULTS, on=bool(saved.get("on", DEFAULTS["on"])))
        for key, (low, high) in BOUNDS.items():
            try:
                out[key] = max(low, min(high, int(saved.get(key, DEFAULTS[key]))))
            except (TypeError, ValueError):
                pass
        fee = clean_fee(saved["fee"]) if saved.get("fee") is not None else None
        out["fee"] = DEFAULTS["fee"] if fee is None else fee
        return out

    async def save_settings(self, on: bool, per_hour: int, per_day: int, store_day: int,
                            fee: Decimal | None = None) -> None:
        """fee None: keep the one set."""
        if fee is None:
            fee = (await self.settings(fresh=True))["fee"]
        values = {"on": bool(on), "fee": str(clean_fee(fee) if clean_fee(fee) is not None else DEFAULTS["fee"])}
        for key, raw in (("per_hour", per_hour), ("per_day", per_day), ("store_day", store_day)):
            low, high = BOUNDS[key]
            values[key] = max(low, min(high, int(raw)))
        await self.store.merge(SETTINGS, "global", {"redeem": values})
        if self.runtime is not None:
            self.runtime.invalidate()

    async def enabled(self) -> bool:
        return self.ready and (await self.settings())["on"]

    # -- 1. the player's name -------------------------------------------------------------
    def _name_key(self, player_id: str) -> str:
        return self.repo.crypto.tag("redeem_player", player_id)

    async def _kept_name(self, player_id: str) -> tuple[str, str] | None:
        key = self._name_key(player_id)
        doc = await self.store.get(NAMES, key)
        if not doc or (doc.get("expire_at") and doc["expire_at"] <= utcnow()):
            return None
        return doc.get("state", ""), self.repo._dec(NAMES, key, "name", doc.get("name_enc"))

    async def _keep_name(self, player_id: str, state: str, name: str = "") -> None:
        key, now = self._name_key(player_id), utcnow()
        await self.store.set(NAMES, key, {
            "state": state, "name_enc": self.repo._enc(NAMES, key, "name", name) if name else "",
            "at": now, "expire_at": now + (NAME_KEEP if state == "found" else MISS_KEEP)})

    async def name(self, user, raw_player) -> dict:
        """{state: found | not_found | banned | down | limit | bad | off, name}."""
        player_id = clean_player(raw_player)
        if not player_id:
            return {"state": "bad", "name": ""}
        if not await self.enabled():
            return {"state": "off", "name": ""}
        kept = await self._kept_name(player_id)
        if kept is not None:
            return {"state": kept[0], "name": kept[1]}
        wait = await self._take_lookup(user.hash)
        if wait:
            return {"state": "limit", "name": "", "wait": wait}
        try:
            name = await self.spark.lookup(player_id)
        except SparkError as exc:
            if exc.code in ("PLAYER_NOT_FOUND", "PLAYER_BANNED"):
                state = "not_found" if exc.code == "PLAYER_NOT_FOUND" else "banned"
                await self._keep_name(player_id, state)
                return {"state": state, "name": ""}
            await self._give_lookup(user.hash)
            if exc.code in ("AUTH", "NO_PLAN"):
                await self._tell_owner(exc.code, self._key_problem(exc.code))
            return {"state": "down", "name": ""}
        except SparkDown:
            await self._give_lookup(user.hash)
            return {"state": "down", "name": ""}
        await self._keep_name(player_id, "found", name)
        return {"state": "found", "name": name}

    async def _take_lookup(self, user_hash: str) -> int:
        """Minutes to wait when the account asked too many names this hour, else 0 (and counted)."""
        now = utcnow()

        async def fn(tx: Tx):
            doc = await tx.get(PEOPLE, user_hash) or {}
            start, count = doc.get("l_start"), int(doc.get("l_count") or 0)
            if not start or now - start >= timedelta(hours=1):
                start, count = now, 0
            if count >= LOOKUPS_PER_HOUR:
                return max(1, int((start + timedelta(hours=1) - now).total_seconds() // 60) + 1)
            tx.merge(PEOPLE, user_hash, {"l_start": start, "l_count": count + 1})
            return 0

        return await self.store.run_transaction(fn)

    async def _give_lookup(self, user_hash: str) -> None:
        async def fn(tx: Tx):
            doc = await tx.get(PEOPLE, user_hash) or {}
            if int(doc.get("l_count") or 0) > 0:
                tx.merge(PEOPLE, user_hash, {"l_count": int(doc["l_count"]) - 1})

        await self.store.run_transaction(fn)

    # -- 2. sending a code ----------------------------------------------------------------
    async def start(self, user, raw_player, raw_code, owner: bool = False) -> dict:
        if not self.ready:
            raise RedeemError("الخدمة غير متاحة الحين")
        st = await self.settings()
        if not st["on"]:
            raise RedeemError("الخدمة متوقفة مؤقتاً")
        player_id = clean_player(raw_player)
        if not player_id:
            raise RedeemError("اكتب آيدي اللاعب صحيح")
        code = clean_code(raw_code)
        if not code:
            raise RedeemError("الكود لازم يكون 18 حرف ورقم")
        kept = await self._kept_name(player_id)
        if kept and kept[0] in ("not_found", "banned"):
            raise RedeemError(OUTCOMES["PLAYER_NOT_FOUND" if kept[0] == "not_found" else "PLAYER_BANNED"][0])
        name = kept[1] if kept and kept[0] == "found" else ""

        lock, now, rid = self.repo.crypto.tag("redeem_code", code), utcnow(), secrets.token_hex(16)
        today = now.strftime("%Y-%m-%d")
        fee = ZERO if owner else st["fee"]
        entry = new_id()

        async def fn(tx: Tx):
            have = await tx.get(LOCKS, lock)
            person = await tx.get(PEOPLE, user.hash) or {}
            day = await tx.get(DAYS, today) or {}
            wallet = await tx.get(USERS, user.hash) if fee > ZERO else None  # reads before writes
            if have and have.get("state") != "free":  # free: tried before and never used
                if have.get("state") == "busy" and have.get("user_hash") == user.hash:
                    return "same", have.get("rid", "")  # a second tap: the same code, already on its way
                return {"used": "used", "dead": "dead"}.get(have.get("state"), "busy"), ""
            h_start, h_count = person.get("h_start"), int(person.get("h_count") or 0)
            d_start, d_count = person.get("d_start"), int(person.get("d_count") or 0)
            if not h_start or now - h_start >= timedelta(hours=1):
                h_start, h_count = now, 0
            if not d_start or now - d_start >= timedelta(days=1):
                d_start, d_count = now, 0
            if not owner:
                if h_count >= st["per_hour"]:
                    return "hour", max(1, int((h_start + timedelta(hours=1) - now).total_seconds() // 60) + 1)
                if d_count >= st["per_day"]:
                    return "day", max(1, int((d_start + timedelta(days=1) - now).total_seconds() // 3600) + 1)
            if int(day.get("count") or 0) >= st["store_day"]:
                return "store", ""
            if fee > ZERO:  # the fee, paid now; it comes back if the code isn't redeemed (_finish)
                if wallet is None:
                    return "money", ""
                balance = to_decimal(self.repo._dec(USERS, user.hash, "balance", wallet.get("balance_enc"), "0"))
                if balance < fee:
                    return "money", ""
                tx.merge(USERS, user.hash, {"balance_enc": self.repo._enc(USERS, user.hash, "balance", str(balance - fee))})
                tx.set(LEDGER, entry, self.repo._ledger_doc(entry, user.hash, "uc_fee", -fee, balance - fee, rid,
                                                            mask(code), None))
            recent = [r for r in (person.get("recent") or []) if r != rid][: RECENT - 1]
            tx.set(LOCKS, lock, {"state": "busy", "rid": rid, "user_hash": user.hash, "at": now})
            tx.set(REDEEMS, rid, {
                "user_hash": user.hash, "player_enc": self.repo._enc(REDEEMS, rid, "player", player_id),
                "name_enc": self.repo._enc(REDEEMS, rid, "name", name) if name else "",
                "code_enc": self.repo._enc(REDEEMS, rid, "code", code), "masked": mask(code), "lock": lock,
                "state": "sending", "sends": 0, "retries": 0, "unsure": False, "day": today,
                "fee": str(fee) if fee > ZERO else "", "fee_entry": entry if fee > ZERO else "", "fee_back": False,
                "created_at": now, "updated_at": now})
            tx.merge(PEOPLE, user.hash, {"h_start": h_start, "h_count": h_count + 1, "d_start": d_start,
                                         "d_count": d_count + 1, "recent": [rid] + recent})
            tx.merge(DAYS, today, {"count": int(day.get("count") or 0) + 1, "at": now})
            return "new", rid

        what, info = await self.store.run_transaction(fn)
        if what == "same" and info:
            return await self.public(info)
        refusals = {
            "used": "هذا الكود انشحن من قبل",
            "dead": "هذا الكود مستخدم أو منتهي",
            "busy": "هذا الكود قيد الشحن الحين",
            "hour": f"وصلت حد الشحن بالساعة ({st['per_hour']} أكواد). جرّب بعد {info} دقيقة",
            "day": f"وصلت حد الشحن اليومي ({st['per_day']} كود). جرّب بعد {info} ساعة",
            "store": "الخدمة وصلت حدها اليومي. جرّب بكرة",
        }
        if what == "money":
            raise NeedBalance(f"رصيدك ما يكفي لرسوم الشحن ({self.money(fee)}). اشحن رصيدك وارجع")
        if what in refusals:
            raise RedeemError(refusals[what])
        await self.repo.log_user(user.telegram_id, "redeem_start", rid[:8])
        await self._send(rid)
        return await self.public(rid)

    async def _send(self, rid: str) -> None:
        """Hands the code to Spark, once per call (the page's next look, or follow(), calls again).
        After a lost connection (unsure), Spark's recent jobs are read first: a job already made for
        this code is taken instead of making another; if they can't be read, nothing is sent."""
        rec = await self.store.get(REDEEMS, rid)
        if not rec or rec.get("state") not in ("sending", "retry") or not rec.get("code_enc"):
            return
        player_id = self.repo._dec(REDEEMS, rid, "player", rec.get("player_enc"))
        code = self.repo._dec(REDEEMS, rid, "code", rec.get("code_enc"))
        if rec.get("unsure"):
            job = await self._find_job(player_id, code, rec.get("sent_at") or rec.get("created_at"))
            if job is None:
                return await self._later(rid, 15, unsure=True)
            if job:
                return await self._running(rid, job)
        sends = int(rec.get("sends") or 0)
        if sends >= MAX_SENDS:
            return await self._finish(rid, "SERVICE", "free")
        await self.store.merge(REDEEMS, rid, {"sends": sends + 1, "sent_at": utcnow(), "updated_at": utcnow()})
        try:
            job = await self.spark.redeem(player_id, code)
        except SparkDown:
            return await self._later(rid, 10, unsure=True)
        except SparkError as exc:
            if exc.code in ("RATE_LIMIT", "SERVICE_DRAINING", "SERVICE_UNAVAILABLE"):
                return await self._later(rid, 60, unsure=False)
            if exc.code in ("AUTH", "NO_PLAN", "CHECK_CODE_SUBSCRIPTION_ONLY"):
                await self._tell_owner(exc.code, self._key_problem(exc.code))
                return await self._finish(rid, "SERVICE", "free")
            if exc.code == "quota_exhausted":
                await self._tell_owner("quota", "⚠️ شحن أكواد UC: خلص رصيد الطلبات اليومي في Spark. "
                                                "الخدمة توقف لين يتجدد أو تشترك بخطة أكبر")
                return await self._finish(rid, "quota_exhausted", "free")
            key = exc.code if exc.code in OUTCOMES else "SERVICE"
            return await self._finish(rid, key, OUTCOMES[key][2] if isinstance(OUTCOMES[key][2], str) else "free")
        await self._running(rid, job)

    async def _find_job(self, player_id: str, code: str, since) -> str | None:
        """Our job among Spark's recent ones: its id, "" when there is none, None when they
        could not be read (then nothing may be sent)."""
        try:
            jobs = await self.spark.recent_jobs(10)
        except (SparkDown, SparkError):
            return None
        floor = (since.timestamp() if hasattr(since, "timestamp") else 0) - 120
        for job in jobs:
            pid, codes = job_payload(job)
            made = job.get("created_at_stamp") or 0
            if pid == player_id and code in codes and (not made or float(made) >= floor):
                return str(job.get("id") or job.get("job_id") or job.get("_id") or "")
        return ""

    async def _running(self, rid: str, job_id: str) -> None:
        await self.store.merge(REDEEMS, rid, {"state": "running", "job_id": job_id, "unsure": False,
                                              "updated_at": utcnow()})

    async def _later(self, rid: str, seconds: int, unsure: bool) -> None:
        await self.store.merge(REDEEMS, rid, {"state": "retry", "retry_at": utcnow() + timedelta(seconds=seconds),
                                              "unsure": unsure, "updated_at": utcnow()})

    # -- 3. the result --------------------------------------------------------------------
    async def state(self, user, rid: str, wait: float = WAIT) -> dict | None:
        rec = await self.store.get(REDEEMS, rid)
        if not rec or rec.get("user_hash") != user.hash:
            return None
        if rec.get("state") == "running" and rec.get("job_id"):
            await self._look(rid, rec, wait)
        elif rec.get("state") == "retry" and rec.get("retry_at") and rec["retry_at"] <= utcnow():
            await self._send(rid)
        return await self.public(rid)

    async def _look(self, rid: str, rec: dict, wait: float) -> None:
        try:
            job = await self.spark.job(rec["job_id"], wait)
        except (SparkDown, SparkError):
            return
        await self._apply(rid, rec["job_id"], job)

    async def _apply(self, rid: str, job_id: str, job: dict) -> None:
        status = str(job.get("status") or "")
        if status in ("pending", "running", "queued"):
            rec = await self.store.get(REDEEMS, rid) or {}
            sent = rec.get("sent_at") or rec.get("created_at")
            if sent and utcnow() - sent > STALE:
                await self._finish(rid, "REVIEW", None, job_id=job_id)
            return
        if status == "failed":
            error = str(job.get("error") or "")
            if error == "quota_exhausted":
                await self._tell_owner("quota", "⚠️ شحن أكواد UC: خلص رصيد الطلبات اليومي في Spark")
                return await self._finish(rid, "quota_exhausted", "free", job_id=job_id)
            if error in ("invalid_player_id",):
                return await self._finish(rid, "INVALID_PLAYER_ID", "free", job_id=job_id)
            return await self._finish(rid, "REVIEW", None, job_id=job_id)
        if status != "done":
            return await self._finish(rid, "REVIEW", None, job_id=job_id)
        rows = job_code_results(job)
        if not rows:
            return await self._finish(rid, "REVIEW", None, job_id=job_id)
        row = rows[0]
        if row.get("success") is True:
            details = row.get("order_details") if isinstance(row.get("order_details"), dict) else {}
            uc = str(row.get("cdkey_name") or (f'{row["denomination"]} UC' if row.get("denomination") else ""))[:40]
            return await self._finish(rid, "", "used", job_id=job_id, uc=uc,
                                      order_no=str(details.get("cart_order_number") or "")[:60])
        if row.get("success") is not False:
            return await self._finish(rid, "REVIEW", None, job_id=job_id)
        err = str(row.get("err_code") or "")
        key = err if err in OUTCOMES else ""
        fate = OUTCOMES[key][2]
        if isinstance(fate, int):  # tried again once, after a while
            rec = await self.store.get(REDEEMS, rid) or {}
            if int(rec.get("retries") or 0) < 1:
                async def again(tx: Tx):
                    now_rec = await tx.get(REDEEMS, rid)
                    if not now_rec or now_rec.get("state") != "running" or now_rec.get("job_id") != job_id:
                        return
                    tx.merge(REDEEMS, rid, {"state": "retry", "retries": 1, "last_err": err, "unsure": False,
                                            "retry_at": utcnow() + timedelta(seconds=fate), "updated_at": utcnow()})
                return await self.store.run_transaction(again)
            fate = "free"
        if key in ("PLAYER_NOT_FOUND", "PLAYER_BANNED"):
            player_id = self.repo._dec(REDEEMS, rid, "player", (await self.store.get(REDEEMS, rid) or {}).get("player_enc"))
            if player_id:
                await self._keep_name(player_id, "not_found" if key == "PLAYER_NOT_FOUND" else "banned")
        await self._finish(rid, key or "REDEEM_FAILED", fate, job_id=job_id, err=err)

    async def _finish(self, rid: str, key: str, fate, job_id: str = "", uc: str = "", order_no: str = "",
                      err: str = "") -> None:
        """The end: done (key ""), failed, or review (the owner decides). fate: what happens to
        the code's lock ("used" | "dead" | "free" | None to keep it busy). Only the first ending
        counts: the page and follow() may see the same answer."""
        now = utcnow()
        state = "done" if key in ("", "OWNER_DONE") else ("review" if key == "REVIEW" else "failed")

        async def fn(tx: Tx):
            rec = await tx.get(REDEEMS, rid)
            if not rec or (rec.get("state") not in OPEN and not (rec.get("state") == "review" and key.startswith("OWNER"))):
                return None
            if job_id and rec.get("job_id") and rec["job_id"] != job_id:
                return None
            lock = rec.get("lock")
            have = await tx.get(LOCKS, lock) if lock and fate == "free" else None  # reads before writes
            fee = to_decimal(rec.get("fee") or "0")
            give_back = state == "failed" and fee > ZERO and not rec.get("fee_back")
            wallet = await tx.get(USERS, rec["user_hash"]) if give_back else None
            change = {"state": state, "outcome": key, "updated_at": now}
            if give_back and wallet is not None:  # not redeemed: the fee goes back to the wallet
                uh, back = rec["user_hash"], new_id()
                balance = to_decimal(self.repo._dec(USERS, uh, "balance", wallet.get("balance_enc"), "0")) + fee
                tx.merge(USERS, uh, {"balance_enc": self.repo._enc(USERS, uh, "balance", str(balance))})
                tx.set(LEDGER, back, self.repo._ledger_doc(back, uh, "uc_fee_back", fee, balance, rid,
                                                           rec.get("masked", ""), None))
                change["fee_back"] = True
            if err:
                change["err"] = err
            if uc:
                change["uc"] = uc
            if order_no:
                change["order_no"] = order_no
            if state != "review":
                change["done_at"] = now
                change["code_enc"] = ""  # the code itself goes; its mask stays
            tx.merge(REDEEMS, rid, change)
            if lock and fate == "free":
                if have and have.get("rid") == rid:
                    tx.set(LOCKS, lock, {"state": "free", "rid": rid, "at": now})
            elif lock and fate in ("used", "dead"):
                tx.set(LOCKS, lock, {"state": fate, "rid": rid, "at": now})
            return rec

        rec = await self.store.run_transaction(fn)
        if rec is not None and state == "review":
            await self._tell_owner(f"review:{rid}", f"🎟️ شحن أكواد UC: عملية تحتاج مراجعتك ({rec.get('masked', '')}). "
                                                    "افتح لوحة المالك ← شحن أكواد UC")

    async def follow(self) -> int:
        """Every half minute: results nobody waited for, the tries again that are due, and codes
        Spark never got (a restart between the lock and the send)."""
        if not self.ready:
            return 0
        rows = await self.store.query(REDEEMS, [("state", "in", list(OPEN))], limit=50)
        now, done = utcnow(), 0
        for rid, rec in rows:
            try:
                if rec.get("state") == "running" and rec.get("job_id"):
                    await self._look(rid, rec, 0)
                elif rec.get("state") == "retry" and (not rec.get("retry_at") or rec["retry_at"] <= now):
                    await self._send(rid)
                elif rec.get("state") == "sending" and now - (rec.get("updated_at") or now) > timedelta(minutes=2):
                    await self.store.merge(REDEEMS, rid, {"unsure": True})
                    await self._send(rid)
                done += 1
            except Exception:
                log.exception("Redeem follow-up failed for %s", rid[:8])
        return done

    # -- what pages show ------------------------------------------------------------------
    async def public(self, rid: str) -> dict:
        rec = await self.store.get(REDEEMS, rid) or {}
        return self._public(rid, rec)

    def _public(self, rid: str, rec: dict) -> dict:
        state = rec.get("state", "")
        title, hint = "", ""
        if state in ("failed", "review") or rec.get("outcome", "").startswith("OWNER"):
            title, hint, _ = OUTCOMES.get(rec.get("outcome") or "", OUTCOMES["REDEEM_FAILED"])
        elif state == "retry":
            title, hint = "جاري المحاولة مرة ثانية", "Midasbuy ما رد للحين، نعيد المحاولة تلقائياً"
        return {
            "id": rid, "state": "wait" if state in OPEN else state,
            "player": self.repo._dec(REDEEMS, rid, "player", rec.get("player_enc")),
            "name": self.repo._dec(REDEEMS, rid, "name", rec.get("name_enc")),
            "code": rec.get("masked", ""), "uc": rec.get("uc", ""), "order_no": rec.get("order_no", ""),
            "title": title, "hint": hint, "at": rec.get("created_at"),
            # never used: the same code can be tried again (a used or expired one can't)
            "again": state == "failed" and OUTCOMES.get(rec.get("outcome") or "", OUTCOMES[""])[2] != "dead",
            "fee": to_decimal(rec.get("fee") or "0"), "fee_back": bool(rec.get("fee_back")),
            "proof": state == "done" and bool(rec.get("job_id")),
        }

    async def history(self, user_hash: str) -> list[dict]:
        person = await self.store.get(PEOPLE, user_hash) or {}
        out = []
        for rid in (person.get("recent") or [])[:RECENT]:
            rec = await self.store.get(REDEEMS, rid)
            if rec and rec.get("user_hash") == user_hash:
                out.append(self._public(rid, rec))
        return out

    async def proof(self, user, rid: str) -> bytes | None:
        """The ORDER DETAILS picture of the customer's own successful code (kept after the first time)."""
        rec = await self.store.get(REDEEMS, rid)
        if not rec or rec.get("user_hash") != user.hash or rec.get("state") != "done" or not rec.get("job_id"):
            return None
        kept = await self.store.get(PROOFS, rid)
        if kept and kept.get("webp"):
            return bytes(kept["webp"])
        try:
            picture = await self.spark.screenshot(rec["job_id"])
        except (SparkDown, SparkError):
            return None
        if len(picture) < 900_000:
            await self.store.set(PROOFS, rid, {"webp": picture, "at": utcnow()})
        return picture

    # -- the owner ------------------------------------------------------------------------
    async def recent(self, limit: int = 50) -> list[dict]:
        rows = await self.store.query(REDEEMS, [], order_by="created_at", descending=True, limit=limit)
        return [dict(self._public(rid, rec), user_hash=rec.get("user_hash", ""), raw_state=rec.get("state", ""),
                     err=rec.get("err", "")) for rid, rec in rows]

    async def today(self) -> dict:
        """The owner's day so far (Riyadh's day is a few hours ahead of UTC; counted by UTC day):
        codes, redeemed, not redeemed, under review, the fees kept and those given back."""
        day = utcnow().strftime("%Y-%m-%d")
        rows = await self.store.query(REDEEMS, [("day", "==", day)], limit=2000)
        out = {"codes": len(rows), "done": 0, "failed": 0, "review": 0, "fees": ZERO, "back": ZERO}
        for _, rec in rows:
            state = rec.get("state", "")
            fee = to_decimal(rec.get("fee") or "0")
            if state in ("done", "failed", "review"):
                out[state] += 1
            if rec.get("fee_back"):
                out["back"] += fee
            elif state == "done":
                out["fees"] += fee
        return out

    async def resolve(self, rid: str, delivered: bool) -> bool:
        """The owner's answer for a code under review: it arrived, or it didn't (unlocked)."""
        rec = await self.store.get(REDEEMS, rid)
        if not rec or rec.get("state") != "review":
            return False
        await self._finish(rid, "OWNER_DONE" if delivered else "OWNER_FAILED", "used" if delivered else "free")
        return True

    async def account(self) -> dict:
        """The owner's Spark account: {quota, me} or {error}."""
        if not self.ready:
            return {"error": "no_key"}
        try:
            return {"quota": await self.spark.quota(), "me": await self.spark.me()}
        except SparkError as exc:
            return {"error": exc.code}
        except SparkDown:
            return {"error": "down"}

    @staticmethod
    def _key_problem(code: str) -> str:
        if code == "AUTH":
            return "⚠️ شحن أكواد UC: مفتاح Spark غلط أو انلغى. حدّث SPARK_API_KEY في Render"
        return "⚠️ شحن أكواد UC: حساب Spark ما عنده خطة فعالة مع إضافة HTTP API. الخدمة متوقفة لين تجددها"

    async def _tell_owner(self, key: str, text: str) -> None:
        """At most once an hour for the same thing."""
        if self.alert is None or time.monotonic() - self._alerted.get(key, -1e9) < 3600:
            return
        self._alerted[key] = time.monotonic()
        try:
            await self.alert(text)
        except Exception:
            log.exception("Could not tell the owner about redeem %s", key.split(":")[0])
