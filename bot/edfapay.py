"""EdfaPay hosted checkout for accounts with an API key (docs.edfapay.com).

Three things are needed from the gateway: open a payment page for a top-up
(initiate), check that a payment notice really came from EdfaPay (HMAC-SHA256
of the raw body with the merchant's webhook secret, sent in the
X-EdfaPay-Signature header), and ask EdfaPay itself whether an order was paid
(status), so a late or lost notice never leaves a paid customer waiting. The
docs and the live API disagree on the initiate path, so each known path is
tried in turn.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import logging
from decimal import Decimal
from urllib.parse import urlparse

import httpx

from .money import CENT, InvalidAmount, to_decimal

log = logging.getLogger(__name__)

INITIATE_PATHS = ("/api/v1/payment/initiate", "/api/v1/payment-gateway/initiate")
STATUS_PATH = "/api/v1/payment/status"
_NOT_THERE = (404, 405)
# Transaction kinds that must never add money to a wallet. The docs list Purchase,
# Authorization, Capture, Refund and Void; we always pay at once (auth "N"), so
# only a Purchase is money in (a Capture would follow an Authorization we never ask for).
NOT_A_PAYMENT = {"Refund", "Void", "Authorization", "Capture", "Reversal", "Chargeback"}
# What EdfaPay's status answers mean (checkout status: PAID / FAILED / ACTIVE; the
# transaction search: paymentStatus APPROVED / DECLINED, transactionStatus SUCCESS / FAILED).
_PAID = {"PAID", "APPROVED", "SUCCESS"}
_FAILED = {"FAILED", "DECLINED"}


class EdfaPayError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class EdfaPay:
    def __init__(self, api_key: str, webhook_secret: str,
                 base_url: str = "https://app-api.edfapay.com",
                 transport: httpx.AsyncBaseTransport | None = None, timeout: float = 20.0):
        self._secret = webhook_secret.encode()
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"), transport=transport, timeout=timeout,
            headers={"X-API-KEY": api_key, "accept": "application/json"})

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _post(self, path: str, body: dict) -> dict:
        try:
            resp = await self._http.post(path, json=body)
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise EdfaPayError(f"no usable answer from EdfaPay: {type(exc).__name__}") from exc
        if not isinstance(data, dict) or resp.status_code != 200 or data.get("code") not in (200, "200"):
            message = data.get("message") if isinstance(data, dict) else ""
            raise EdfaPayError(f"HTTP {resp.status_code}: {str(message)[:300]}", resp.status_code)
        return data.get("data") or {}

    async def status(self, order_id: str) -> dict | None:
        """What EdfaPay says about one order: {"status": PAID | FAILED | ACTIVE,
        "amount", "txn", "reason"}; None if it does not know the order."""
        try:
            resp = await self._http.get(STATUS_PATH, params={"orderId": order_id})
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise EdfaPayError(f"no usable answer from EdfaPay: {type(exc).__name__}") from exc
        if resp.status_code == 404 or (isinstance(data, dict) and data.get("code") in (404, "404")):
            return None
        if not isinstance(data, dict) or resp.status_code != 200 or data.get("code") not in (200, "200"):
            message = data.get("message") if isinstance(data, dict) else ""
            raise EdfaPayError(f"HTTP {resp.status_code}: {str(message)[:300]}", resp.status_code)
        info = data.get("data") if isinstance(data.get("data"), dict) else {}
        content = info.get("content")
        if isinstance(content, list):  # the transaction-search shape: our order among the results
            mine = [c for c in content if isinstance(c, dict) and str(c.get("orderId") or "") == order_id]
            if not mine:
                return None
            item = mine[0]
            pay = str(item.get("paymentStatus") or "").upper()
            txn_state = str(item.get("transactionStatus") or "").upper()
            status = ("PAID" if pay == "APPROVED" and txn_state in ("SUCCESS", "") else
                      "FAILED" if pay in _FAILED or txn_state in _FAILED else "ACTIVE")
            raw_amount, txn, reason = item.get("amount"), item.get("transactionId"), item.get("declineReason")
        else:
            order = info.get("order") if isinstance(info.get("order"), dict) else {}
            word = str(info.get("status") or "").strip().upper()
            status = "PAID" if word in _PAID else "FAILED" if word in _FAILED else (word or "ACTIVE")
            raw_amount, txn, reason = order.get("amount"), info.get("transactionId"), info.get("reason")
        try:
            amount = to_decimal(raw_amount).quantize(CENT) if raw_amount is not None else None
        except (InvalidAmount, ArithmeticError, ValueError, TypeError):
            amount = None
        return {"status": status[:20], "amount": amount, "txn": str(txn or "").strip()[:64],
                "reason": str(reason or "")[:200]}

    async def _first(self, body: dict) -> dict:
        for path in INITIATE_PATHS:
            try:
                return await self._post(path, body)
            except EdfaPayError as exc:
                if exc.status not in _NOT_THERE or path == INITIATE_PATHS[-1]:
                    raise
        return {}

    async def initiate(self, order_id: str, amount: Decimal, name: str, email: str, phone: str,
                       success_url: str, failure_url: str, item: str = "", store: str = "",
                       lines: list[dict] | None = None, back_url: str = "") -> str:
        """Open a checkout page for `amount` riyals; returns its URL. With `item`
        the page shows one line ("بطاقة رصيد 50") the way TRTTT lists products;
        with `lines` ({"title", "subtitle", "unit", "qty", "total"}) it lists a
        website order line by line, the wallet's share as a discount. If EdfaPay
        refuses the list, the payment opens without it."""
        body = {
            "orderId": order_id,
            "currency": "SAR",
            "amount": float(amount.quantize(CENT)),
            "customerDetails": {"name": name, "email": email, "phone": phone},
            "auth": "N",
            "successUrl": success_url,
            "failureUrl": failure_url,
        }
        if back_url:  # "back" on the payment page: the customer gave up, nothing was taken
            body["backButtonUrl"] = back_url
        extra: dict = {}
        if lines:
            total = float(amount.quantize(CENT))
            items = [{"sku": li["title"][:60], "description": (li.get("subtitle") or store)[:120],
                      "unitCost": float(li["unit"]), "quantity": int(li["qty"]),
                      "netTotal": float(li["total"]), "discountRate": 0, "discountAmount": 0,
                      "taxRate": 0, "taxTotal": 0, "total": float(li["total"])} for li in lines]
            listed = sum((Decimal(str(li["total"])) for li in lines), Decimal(0))
            wallet = max(Decimal(0), (listed - amount).quantize(CENT))  # never more than the cart (shop.card_share)
            extra["description"] = "، ".join(li["title"] for li in lines)[:120]
            extra["invoice"] = {"shippingCharges": 0, "extraCharges": 0,
                                "extraDiscount": float(wallet),  # paid from the wallet
                                "total": total, "lineItems": items}
        elif item:
            total = float(amount.quantize(CENT))
            # EdfaPay shows `sku` as the line's title and `description` under it.
            extra["description"] = item[:120]
            extra["invoice"] = {
                "shippingCharges": 0, "extraCharges": 0, "extraDiscount": 0, "total": total,
                "lineItems": [{"sku": item[:60], "description": (store or item)[:120],
                               "unitCost": total, "quantity": 1, "netTotal": total,
                               "discountRate": 0, "discountAmount": 0, "taxRate": 0,
                               "taxTotal": 0, "total": total}],
            }
        try:
            data = await self._first({**body, **extra})
        except EdfaPayError as exc:
            if not extra or exc.status != 400:
                raise
            log.warning("EdfaPay refused the item list (%s); opening the payment without it", exc)
            data = await self._first(body)
        url = str(data.get("redirectUrl") or "")
        parts = urlparse(url)
        host = parts.hostname or ""
        if parts.scheme != "https" or not (host == "edfapay.com" or host.endswith(".edfapay.com")):
            raise EdfaPayError("EdfaPay returned an unexpected payment URL")
        return url

    def verify(self, raw_body: bytes, signature: str | None) -> bool:
        """The hex HMAC-SHA256 of the raw body (either letter case, optional
        "sha256=" prefix), or the same digest in base64."""
        given = (signature or "").strip()
        if given.lower().startswith("sha256="):
            given = given[7:]
        if not given or not self._secret:
            return False
        digest = hmac.new(self._secret, raw_body, hashlib.sha256).digest()
        if hmac.compare_digest(digest.hex(), given.lower()):
            return True
        try:
            sent = base64.b64decode(given, validate=True)
        except (binascii.Error, ValueError):
            return False
        return hmac.compare_digest(digest, sent)


def parse_notice(raw_body: bytes) -> dict | None:
    """The fields of a payment notice the shop relies on, or None if unreadable."""
    try:
        data = json.loads(raw_body)
        if isinstance(data, dict) and "orderId" not in data and isinstance(data.get("data"), dict):
            data = data["data"]  # the same notice wrapped in {"data": ...}
        if not isinstance(data, dict):
            return None
        details = data.get("pgDetails")
        return {
            "order_id": str(data.get("orderId") or "").strip()[:64],
            "txn": str(data.get("transactionId") or "").strip()[:64],
            "status": str(data.get("status") or "").strip().capitalize()[:20],  # APPROVED -> Approved
            "type": str(data.get("type") or "").strip().capitalize()[:20],
            "amount": to_decimal(data.get("amount") or 0).quantize(CENT),
            "reason": str((details.get("reason") if isinstance(details, dict) else "") or "")[:200],
        }
    except (ValueError, TypeError, AttributeError, ArithmeticError, InvalidAmount):
        return None
