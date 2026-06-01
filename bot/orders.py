"""
orders.py — Order placement logic, separate from the CLI and the HTTP client.

Translates validated domain parameters into Binance API calls and
returns a clean OrderResult dataclass.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from bot.client import BinanceClient, BinanceAPIError
from bot.logging_config import get_logger

logger = get_logger("orders")


@dataclass
class OrderResult:
    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    raw: dict = field(default_factory=dict)
    error: Optional[str] = None

    def display(self) -> str:
        """Return a human-readable summary string."""
        if not self.success:
            return f"  ✗ Order FAILED: {self.error}"
        lines = [
            f"  ✓ Order placed successfully!",
            f"    Order ID     : {self.order_id}",
            f"    Client OID   : {self.client_order_id}",
            f"    Symbol       : {self.symbol}",
            f"    Side         : {self.side}",
            f"    Type         : {self.order_type}",
            f"    Status       : {self.status}",
            f"    Orig Qty     : {self.orig_qty}",
            f"    Executed Qty : {self.executed_qty}",
            f"    Avg Price    : {self.avg_price or 'N/A'}",
            f"    Price        : {self.price or 'N/A'}",
        ]
        return "\n".join(lines)


def _parse_result(data: dict, success: bool = True, error: str | None = None) -> OrderResult:
    return OrderResult(
        success=success,
        order_id=data.get("orderId"),
        client_order_id=data.get("clientOrderId"),
        symbol=data.get("symbol"),
        side=data.get("side"),
        order_type=data.get("type"),
        status=data.get("status"),
        orig_qty=data.get("origQty"),
        executed_qty=data.get("executedQty"),
        avg_price=data.get("avgPrice"),
        price=data.get("price"),
        raw=data,
        error=error,
    )


class OrderManager:
    def __init__(self, client: BinanceClient):
        self.client = client

    # ------------------------------------------------------------------ #
    #  Core placement                                                      #
    # ------------------------------------------------------------------ #

    def place_market_order(
        self, symbol: str, side: str, quantity: Decimal
    ) -> OrderResult:
        logger.info(
            "Placing MARKET %s order | symbol=%s qty=%s", side, symbol, quantity
        )
        try:
            data = self.client.place_order(
                symbol=symbol,
                side=side,
                type="MARKET",
                quantity=str(quantity),
            )
            result = _parse_result(data)
            logger.info(
                "MARKET order placed | orderId=%s status=%s executedQty=%s",
                result.order_id, result.status, result.executed_qty,
            )
            return result
        except BinanceAPIError as exc:
            logger.error("MARKET order failed | %s", exc)
            return _parse_result({}, success=False, error=str(exc))
        except Exception as exc:
            logger.error("Unexpected error placing MARKET order: %s", exc, exc_info=True)
            return _parse_result({}, success=False, error=str(exc))

    def place_limit_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        logger.info(
            "Placing LIMIT %s order | symbol=%s qty=%s price=%s tif=%s",
            side, symbol, quantity, price, time_in_force,
        )
        try:
            data = self.client.place_order(
                symbol=symbol,
                side=side,
                type="LIMIT",
                quantity=str(quantity),
                price=str(price),
                timeInForce=time_in_force,
            )
            result = _parse_result(data)
            logger.info(
                "LIMIT order placed | orderId=%s status=%s price=%s",
                result.order_id, result.status, result.price,
            )
            return result
        except BinanceAPIError as exc:
            logger.error("LIMIT order failed | %s", exc)
            return _parse_result({}, success=False, error=str(exc))
        except Exception as exc:
            logger.error("Unexpected error placing LIMIT order: %s", exc, exc_info=True)
            return _parse_result({}, success=False, error=str(exc))

    def place_stop_market_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        stop_price: Decimal,
    ) -> OrderResult:
        """Bonus: STOP_MARKET order type."""
        logger.info(
            "Placing STOP_MARKET %s order | symbol=%s qty=%s stopPrice=%s",
            side, symbol, quantity, stop_price,
        )
        try:
            data = self.client.place_order(
                symbol=symbol,
                side=side,
                type="STOP_MARKET",
                quantity=str(quantity),
                stopPrice=str(stop_price),
            )
            result = _parse_result(data)
            logger.info(
                "STOP_MARKET order placed | orderId=%s status=%s",
                result.order_id, result.status,
            )
            return result
        except BinanceAPIError as exc:
            logger.error("STOP_MARKET order failed | %s", exc)
            return _parse_result({}, success=False, error=str(exc))
        except Exception as exc:
            logger.error("Unexpected error placing STOP_MARKET order: %s", exc, exc_info=True)
            return _parse_result({}, success=False, error=str(exc))

    # ------------------------------------------------------------------ #
    #  Unified entry point                                                 #
    # ------------------------------------------------------------------ #

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: Decimal,
        price: Decimal | None = None,
        stop_price: Decimal | None = None,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        """Route to the correct placement method based on order_type."""
        if order_type == "MARKET":
            return self.place_market_order(symbol, side, quantity)
        elif order_type == "LIMIT":
            return self.place_limit_order(symbol, side, quantity, price, time_in_force)
        elif order_type == "STOP_MARKET":
            return self.place_stop_market_order(symbol, side, quantity, stop_price)
        else:
            err = f"Unsupported order type: {order_type}"
            logger.error(err)
            return _parse_result({}, success=False, error=err)
