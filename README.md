# Binance Futures Testnet — Trading Bot

A clean, structured Python CLI trading bot for Binance Futures Testnet (USDT-M).  
Supports **MARKET**, **LIMIT**, and **STOP_MARKET** orders with full validation, structured logging, and proper error handling.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client (signing, HTTP, error handling)
│   ├── orders.py          # Order placement logic + OrderResult dataclass
│   ├── validators.py      # Input validation (raises ValidationError)
│   └── logging_config.py  # Rotating file + console logging setup
├── cli.py                 # CLI entry point (argparse)
├── logs/
│   └── trading_bot.log    # Auto-created on first run
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Prerequisites

- Python 3.8+
- A [Binance Futures Testnet](https://testnet.binancefuture.com) account with API credentials

### 2. Clone / unzip

```bash
cd trading_bot
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set API credentials

**Option A — Environment variables (recommended):**

```bash
export BINANCE_API_KEY="your_testnet_api_key"
export BINANCE_API_SECRET="your_testnet_api_secret"
```

**Option B — Interactive prompt:**  
If the env vars are not set, the CLI will prompt you at runtime.

---

## How to Run

### Place a MARKET order

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Place a LIMIT order

```bash
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 2500
```

### Place a STOP_MARKET order *(bonus)*

```bash
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 55000
```

### View account balance

```bash
python cli.py account
```

### List open orders

```bash
python cli.py open-orders --symbol BTCUSDT
```

### Print raw JSON response

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --raw
```

---

## CLI Reference

```
usage: trading_bot COMMAND ...

Commands:
  place         Place a new order
  account       Show account balance
  open-orders   List open orders

place arguments:
  --symbol      Trading pair (e.g. BTCUSDT)         [required]
  --side        BUY or SELL                          [required]
  --type        MARKET | LIMIT | STOP_MARKET         [required]
  --quantity    Order quantity                       [required]
  --price       Limit price (LIMIT orders only)
  --stop-price  Stop trigger price (STOP_MARKET only)
  --tif         Time-in-force: GTC | IOC | FOK       [default: GTC]
  --raw         Print raw JSON response
```

---

## Logging

- Log file: `logs/trading_bot.log` (auto-created, rotating, max 5 MB × 3 files)
- Console: INFO level and above
- File: DEBUG level and above (includes raw request params and response bodies)

Log format:
```
2025-12-24 10:23:01 | INFO     | trading_bot.orders | MARKET order placed | orderId=4751823 status=FILLED executedQty=0.001
```

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Invalid symbol / side / type | `ValidationError` printed, exit code 1 |
| Missing price for LIMIT | `ValidationError` printed, exit code 1 |
| Binance API error (e.g. -2019) | Error logged and printed, exit code 1 |
| Network timeout / connection error | Exception logged and printed, exit code 1 |
| Non-JSON API response | Logged, HTTP status raised |

---

## Assumptions

1. Uses only the standard `requests` library (no `python-binance` SDK) for full transparency over signing and request flow.
2. Testnet base URL is hardcoded as `https://testnet.binancefuture.com` — change `BASE_URL` in `bot/client.py` to switch environments.
3. `STOP_MARKET` is included as the bonus third order type (no `closePosition` flag by default — quantity is always required).
4. Quantity and price are passed as strings to the API to avoid float precision issues (uses `Decimal` internally).
5. Credentials are never written to disk or logs.

---

## Running the Validator Tests (no API key needed)

```bash
python -c "
from bot.validators import validate_order_params, ValidationError
p = validate_order_params('BTCUSDT','BUY','MARKET',0.001)
print('MARKET ok:', p)
"
```
