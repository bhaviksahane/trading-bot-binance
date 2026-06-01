#!/usr/bin/env python3
"""
cli.py — Command-line interface for the Binance Futures Testnet trading bot.

Usage examples:
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
  python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 2500
  python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 55000
  python cli.py account
  python cli.py open-orders --symbol BTCUSDT
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from bot.client import BinanceClient, BinanceAPIError
from bot.logging_config import setup_logging, get_logger
from bot.orders import OrderManager
from bot.validators import validate_order_params, ValidationError

# ------------------------------------------------------------------ #
#  Logger (set up before anything else)                               #
# ------------------------------------------------------------------ #
setup_logging("DEBUG")
logger = get_logger("cli")

# ------------------------------------------------------------------ #
#  Credential helpers                                                  #
# ------------------------------------------------------------------ #

def _get_credentials() -> tuple[str, str]:
    """Read API key and secret from env vars or prompt the user."""
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if not api_key:
        api_key = input("Enter your Binance Futures Testnet API Key: ").strip()
    if not api_secret:
        api_secret = input("Enter your Binance Futures Testnet API Secret: ").strip()

    if not api_key or not api_secret:
        print("ERROR: API key and secret are required.", file=sys.stderr)
        sys.exit(1)

    return api_key, api_secret


# ------------------------------------------------------------------ #
#  Pretty printers                                                     #
# ------------------------------------------------------------------ #

def _banner(text: str) -> None:
    width = 60
    print("\n" + "=" * width)
    print(f"  {text}")
    print("=" * width)


def _print_order_summary(args: argparse.Namespace) -> None:
    _banner("Order Request Summary")
    print(f"  Symbol     : {args.symbol.upper()}")
    print(f"  Side       : {args.side.upper()}")
    print(f"  Type       : {args.type.upper()}")
    print(f"  Quantity   : {args.quantity}")
    if hasattr(args, "price") and args.price:
        print(f"  Price      : {args.price}")
    if hasattr(args, "stop_price") and args.stop_price:
        print(f"  Stop Price : {args.stop_price}")
    print()


# ------------------------------------------------------------------ #
#  Sub-command handlers                                                #
# ------------------------------------------------------------------ #

def cmd_place(args: argparse.Namespace) -> None:
    """Handle the `place` sub-command."""
    logger.info(
        "CLI place | symbol=%s side=%s type=%s qty=%s price=%s stop_price=%s",
        args.symbol, args.side, args.type, args.quantity,
        getattr(args, "price", None), getattr(args, "stop_price", None),
    )

    # Validate inputs
    try:
        params = validate_order_params(
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=args.quantity,
            price=getattr(args, "price", None),
            stop_price=getattr(args, "stop_price", None),
        )
    except ValidationError as exc:
        print(f"\n  ✗ Validation Error: {exc}", file=sys.stderr)
        logger.warning("Validation failed: %s", exc)
        sys.exit(1)

    _print_order_summary(args)

    api_key, api_secret = _get_credentials()
    client = BinanceClient(api_key=api_key, api_secret=api_secret)
    manager = OrderManager(client)

    _banner("Placing Order …")
    result = manager.place_order(
        symbol=params["symbol"],
        side=params["side"],
        order_type=params["order_type"],
        quantity=params["quantity"],
        price=params.get("price"),
        stop_price=params.get("stop_price"),
        time_in_force=getattr(args, "tif", "GTC") or "GTC",
    )

    _banner("Order Response")
    print(result.display())

    if args.raw and result.raw:
        print("\n  Raw response:")
        print(json.dumps(result.raw, indent=4))

    print()
    if result.success:
        logger.info("Order submitted successfully | orderId=%s", result.order_id)
        sys.exit(0)
    else:
        logger.error("Order submission failed | error=%s", result.error)
        sys.exit(1)


def cmd_account(args: argparse.Namespace) -> None:
    """Handle the `account` sub-command."""
    api_key, api_secret = _get_credentials()
    client = BinanceClient(api_key=api_key, api_secret=api_secret)
    _banner("Account Information")
    try:
        info = client.get_account()
        print(f"  Total Wallet Balance : {info.get('totalWalletBalance', 'N/A')} USDT")
        print(f"  Available Balance    : {info.get('availableBalance', 'N/A')} USDT")
        print(f"  Total Unrealized PnL : {info.get('totalUnrealizedProfit', 'N/A')} USDT")
    except BinanceAPIError as exc:
        print(f"  ✗ API Error: {exc}", file=sys.stderr)
        sys.exit(1)
    print()


def cmd_open_orders(args: argparse.Namespace) -> None:
    """Handle the `open-orders` sub-command."""
    api_key, api_secret = _get_credentials()
    client = BinanceClient(api_key=api_key, api_secret=api_secret)
    symbol = args.symbol.upper() if args.symbol else None
    _banner(f"Open Orders{' — ' + symbol if symbol else ''}")
    try:
        orders = client.get_open_orders(symbol=symbol)
        if not orders:
            print("  No open orders found.")
        for o in orders:
            print(
                f"  [{o['orderId']}] {o['side']} {o['type']} | "
                f"qty={o['origQty']} price={o['price']} status={o['status']}"
            )
    except BinanceAPIError as exc:
        print(f"  ✗ API Error: {exc}", file=sys.stderr)
        sys.exit(1)
    print()


# ------------------------------------------------------------------ #
#  Argument parser                                                     #
# ------------------------------------------------------------------ #

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet — simplified trading bot CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Market buy:
    python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

  Limit sell:
    python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 2500

  Stop-market sell (bonus):
    python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 55000

  Account info:
    python cli.py account

  Open orders:
    python cli.py open-orders --symbol BTCUSDT
        """,
    )

    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    # -- place -----------------------------------------------------------
    place = sub.add_parser("place", help="Place a new order")
    place.add_argument("--symbol",     required=True,  help="Trading pair, e.g. BTCUSDT")
    place.add_argument("--side",       required=True,  choices=["BUY", "SELL", "buy", "sell"], help="BUY or SELL")
    place.add_argument("--type",       required=True,  choices=["MARKET", "LIMIT", "STOP_MARKET",
                                                                  "market", "limit", "stop_market"],
                       help="Order type")
    place.add_argument("--quantity",   required=True,  type=float, help="Order quantity")
    place.add_argument("--price",      required=False, type=float, default=None, help="Limit price (LIMIT orders)")
    place.add_argument("--stop-price", required=False, type=float, default=None, dest="stop_price",
                       help="Stop trigger price (STOP_MARKET orders)")
    place.add_argument("--tif",        required=False, default="GTC",
                       choices=["GTC", "IOC", "FOK"], help="Time-in-force for LIMIT orders (default: GTC)")
    place.add_argument("--raw",        action="store_true", help="Print raw JSON response")
    place.set_defaults(func=cmd_place)

    # -- account ---------------------------------------------------------
    acct = sub.add_parser("account", help="Show account balance")
    acct.set_defaults(func=cmd_account)

    # -- open-orders -----------------------------------------------------
    oo = sub.add_parser("open-orders", help="List open orders")
    oo.add_argument("--symbol", required=False, default=None, help="Filter by symbol")
    oo.set_defaults(func=cmd_open_orders)

    return parser


# ------------------------------------------------------------------ #
#  Entry point                                                         #
# ------------------------------------------------------------------ #

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
