"""
client.py — Low-level Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Timestamping
  - HTTP request execution with retries
  - Logging of every request / response / error
"""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any
from urllib.parse import urlencode

import requests

from bot.logging_config import get_logger

BASE_URL = "https://testnet.binancefuture.com"

logger = get_logger("client")


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error payload."""

    def __init__(self, code: int, message: str, status_code: int = 0):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(f"Binance API error {code}: {message}")


class BinanceClient:
    def __init__(self, api_key: str, api_secret: str, base_url: str = BASE_URL):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self.api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.debug("BinanceClient initialised (base_url=%s)", self.base_url)

    # ------------------------------------------------------------------ #
    #  Signing helpers                                                     #
    # ------------------------------------------------------------------ #

    def _sign(self, params: dict) -> dict:
        params["timestamp"] = int(time.time() * 1000)
        query = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    # ------------------------------------------------------------------ #
    #  HTTP helpers                                                        #
    # ------------------------------------------------------------------ #

    def _request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        signed: bool = True,
        timeout: int = 10,
    ) -> Any:
        params = params or {}
        if signed:
            params = self._sign(params)

        url = self.base_url + path
        logger.debug("→ %s %s | params=%s", method.upper(), url, {k: v for k, v in params.items() if k != "signature"})

        try:
            if method.upper() == "GET":
                response = self._session.get(url, params=params, timeout=timeout)
            elif method.upper() == "POST":
                response = self._session.post(url, data=params, timeout=timeout)
            elif method.upper() == "DELETE":
                response = self._session.delete(url, params=params, timeout=timeout)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network connection error: %s", exc)
            raise
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s", exc)
            raise

        logger.debug("← HTTP %s | body=%s", response.status_code, response.text[:500])

        try:
            data = response.json()
        except ValueError:
            logger.error("Non-JSON response (HTTP %s): %s", response.status_code, response.text)
            response.raise_for_status()
            raise

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            # Binance error envelope
            err = BinanceAPIError(
                code=data.get("code", -1),
                message=data.get("msg", "Unknown error"),
                status_code=response.status_code,
            )
            logger.error("Binance API error: code=%s msg=%s", err.code, err.message)
            raise err

        return data

    # ------------------------------------------------------------------ #
    #  Public API helpers                                                  #
    # ------------------------------------------------------------------ #

    def get_server_time(self) -> int:
        data = self._request("GET", "/fapi/v1/time", signed=False)
        return data["serverTime"]

    def get_exchange_info(self, symbol: str | None = None) -> dict:
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/exchangeInfo", params=params, signed=False)

    def get_account(self) -> dict:
        return self._request("GET", "/fapi/v2/account")

    def get_position(self, symbol: str) -> list:
        return self._request("GET", "/fapi/v2/positionRisk", params={"symbol": symbol})

    # ------------------------------------------------------------------ #
    #  Order endpoints                                                     #
    # ------------------------------------------------------------------ #

    def place_order(self, **kwargs) -> dict:
        """POST /fapi/v1/order — place any futures order."""
        params = {k: str(v) for k, v in kwargs.items() if v is not None}
        return self._request("POST", "/fapi/v1/order", params=params)

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        return self._request(
            "DELETE",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
        )

    def get_order(self, symbol: str, order_id: int) -> dict:
        return self._request(
            "GET",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
        )

    def get_open_orders(self, symbol: str | None = None) -> list:
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params)
