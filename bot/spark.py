"""Spark (api.pubgredeemerbot.com): puts a customer's own PUBG Mobile UC code on their
player ID, for «شحن أكواد UC» on the website (redeem.py).

Only what that page needs: a player's name, sending one code, a job's result (waiting
for it on Spark's side), the recent jobs (to never send a code twice after a lost
connection), the order-details picture, and the account's quota and balance for the
owner. Nothing here buys anything: the key could spend the account's USDT wallet
(/v1/subscription/...), so those routes are never called.

https://api.pubgredeemerbot.com/docs
"""
from __future__ import annotations

import logging
import re
from typing import Any

import httpx

log = logging.getLogger(__name__)

BASE_URL = "https://api.pubgredeemerbot.com"  # fixed: never taken from settings or a request
CODE = re.compile(r"[A-Za-z0-9]{18}")
# what a pasted code may carry that is not part of it: spaces, line breaks, dashes, dots,
# underscores and invisible direction marks. Nothing else is changed: Midasbuy's codes mix
# upper and lower case, and the same letters in another case are another (invalid) code.
NOT_CODE = re.compile(r"[\s\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\-_.\u2010-\u2015]")
PLAYER_ID = re.compile(r"\d{5,20}")


class SparkError(Exception):
    """Spark answered and refused: code is its detail.error (INVALID_CODE, PLAYER_NOT_FOUND,
    quota_exhausted, AUTH for a missing or wrong key, NO_PLAN without an active plan…)."""

    def __init__(self, code: str, status: int = 0, message: str = ""):
        super().__init__(f"{code} (HTTP {status}) {message}".strip())
        self.code, self.status = code, status


class SparkDown(Exception):
    """No answer from Spark itself: a lost connection, a gateway page (502-524), a non-JSON
    reply. A job may or may not have been made: check recent_jobs() before sending again."""


def clean_code(raw: str) -> str:
    """The code exactly as the customer wrote it, without spaces and dashes (NOT_CODE), or ""."""
    code = NOT_CODE.sub("", str(raw or ""))
    return code if CODE.fullmatch(code) else ""


def mask(code: str) -> str:
    """What the customer and the owner see of a code once it is sent: ABCD••••••••••WXYZ."""
    return f"{code[:4]}{'•' * max(0, len(code) - 8)}{code[-4:]}" if len(code) >= 8 else "•" * len(code)


class Spark:
    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None, timeout: float = 20.0):
        self._http = httpx.AsyncClient(
            base_url=BASE_URL, transport=transport, timeout=httpx.Timeout(timeout, connect=8.0),
            headers={"X-API-Key": api_key, "Accept": "application/json"})

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _call(self, method: str, path: str, *, params: dict | None = None, body: dict | None = None,
                    timeout: float | None = None, raw: bool = False) -> Any:
        try:
            resp = await self._http.request(method, path, params=params, json=body,
                                            timeout=timeout if timeout is not None else httpx.USE_CLIENT_DEFAULT)
        except httpx.HTTPError as exc:
            raise SparkDown(type(exc).__name__) from exc
        if raw and resp.status_code == 200:
            return resp.content
        try:
            data = resp.json()
        except ValueError:
            if resp.status_code >= 500 or resp.status_code == 429:
                raise SparkDown(f"HTTP {resp.status_code}") from None
            raise SparkDown(f"non-JSON HTTP {resp.status_code}") from None
        if resp.status_code < 400:
            return data
        detail = data.get("detail") if isinstance(data, dict) else None
        if isinstance(detail, dict):
            code = str(detail.get("error") or detail.get("code") or "")
        elif isinstance(detail, str):
            code = detail
        else:
            code = ""
        if resp.status_code == 401:
            code = "AUTH"  # a missing, wrong or revoked key
        elif resp.status_code == 403 and code not in ("PLAYER_BANNED", "CHECK_CODE_SUBSCRIPTION_ONLY"):
            code = "NO_PLAN"  # no active plan with the HTTP API add-on
        elif resp.status_code == 429 and not code:
            code = "RATE_LIMIT"
        elif resp.status_code >= 500 and code not in ("LOOKUP_FAILED", "SERVICE_UNAVAILABLE", "SERVICE_DRAINING"):
            raise SparkDown(f"HTTP {resp.status_code}")
        if code == "lookup_failed":  # the page shows it both ways
            code = "LOOKUP_FAILED"
        raise SparkError(code or "ERROR", resp.status_code)

    # -- the customer's page ---------------------------------------------------------------
    async def lookup(self, player_id: str) -> str:
        """The character's name. SparkError PLAYER_NOT_FOUND / PLAYER_BANNED when there is none or
        it can't get UC; LOOKUP_FAILED / SERVICE_UNAVAILABLE (502/503) or SparkDown: no answer now.
        0.25 of a request, taken only when a name comes back."""
        data = await self._call("GET", "/v1/player/lookup", params={"player_id": player_id})
        name = str((data or {}).get("player_name") or "").strip() if isinstance(data, dict) else ""
        if not name:
            raise SparkError("PLAYER_NOT_FOUND", 200)
        return name[:64]

    async def redeem(self, player_id: str, code: str) -> str:
        """Sends one code for one player: the job's id. Each call makes a new job (Spark has no
        idempotency key), so after SparkDown look in recent_jobs() before calling again."""
        data = await self._call("POST", "/v1/jobs/instant-redeem", body={"player_id": player_id, "codes": [code]})
        job = str((data or {}).get("job_id") or (data or {}).get("id") or "") if isinstance(data, dict) else ""
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", job):
            raise SparkDown("no job id")
        return job

    async def job(self, job_id: str, wait: float = 0) -> dict:
        """A job: {status: pending|running|done|failed, result, error}. wait (0-60 s): Spark answers
        as soon as the job ends, or with its status when the time is up."""
        wait = max(0.0, min(float(wait), 55.0))
        data = await self._call("GET", f"/v1/jobs/{job_id}", params={"wait": int(wait)} if wait else None,
                                timeout=wait + 15.0)
        if not isinstance(data, dict):
            raise SparkDown("job is not an object")
        return data

    async def recent_jobs(self, limit: int = 10) -> list[dict]:
        data = await self._call("GET", "/v1/jobs", params={"limit": max(1, min(int(limit), 50))})
        if isinstance(data, dict):
            data = data.get("jobs") or data.get("items") or data.get("results") or []
        return [j for j in data if isinstance(j, dict)] if isinstance(data, list) else []

    async def screenshot(self, job_id: str) -> bytes:
        """The ORDER DETAILS picture of a successful job (WebP bytes)."""
        data = await self._call("POST", "/api/v1/order/screenshot",
                                body={"job_id": job_id, "result_index": 0, "webp_quality": 85}, raw=True, timeout=30.0)
        if not isinstance(data, (bytes, bytearray)) or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
            raise SparkDown("not a WebP picture")
        return bytes(data)

    # -- the owner's panel -----------------------------------------------------------------
    async def quota(self) -> dict:
        data = await self._call("GET", "/v1/quota")
        return data if isinstance(data, dict) else {}

    async def me(self) -> dict:
        data = await self._call("GET", "/v1/me")
        return data if isinstance(data, dict) else {}


def job_code_results(job: dict) -> list[dict]:
    """The per-code rows of a finished redeem job, in the order the codes were sent. Spark's
    page shows both a results[] list and, for one code, a flat object: both are read."""
    result = job.get("result")
    if not isinstance(result, dict):
        return []
    rows = result.get("results")
    if isinstance(rows, list):
        return [r for r in rows if isinstance(r, dict)]
    if "success" in result and ("code" in result or "err_code" in result or "order_details" in result):
        return [result]
    return []


def job_payload(job: dict) -> tuple[str, list[str]]:
    """(player_id, codes) a job was made for, to find ours among the recent jobs."""
    payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    codes = payload.get("codes") or ([payload["code"]] if payload.get("code") else [])
    return str(payload.get("player_id") or ""), [str(c) for c in codes if c]
