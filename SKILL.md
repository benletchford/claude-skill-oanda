---
name: oanda
description: Interact with the OANDA v20 REST API for forex trading — manage accounts, orders, trades, positions, pricing, transactions, and labs data. Use when the user wants to check forex prices, place trades, manage orders, view account info, or fetch candlestick data from OANDA.
---

# OANDA v20 API Skill

You have access to `oanda.py`, a dependency-free Python 3 CLI that wraps the OANDA v20 REST API. Every endpoint maps 1:1 to a subcommand. Output is always raw JSON.

## Location

The CLI is at: `claude-skill-oanda/oanda.py`

Run it with: `python3 claude-skill-oanda/oanda.py <command> [options]`

## Prerequisites

The user must have these environment variables set (or pass them as flags):

| Flag | Env var | Description |
|---|---|---|
| `--token` | `OANDA_TOKEN` | API bearer token (required for v20 endpoints) |
| `--account-id` | `OANDA_ACCOUNT_ID` | Account ID (required for most endpoints) |
| `--environment` | `OANDA_ENVIRONMENT` | `practice` (default) or `live` |
| `--datetime-format` | `OANDA_DATETIME_FORMAT` | `RFC3339` or `UNIX` |

Add `--pretty` to any command for formatted JSON.

If the user hasn't set these, prompt them to generate an API token at OANDA fxTrade under My Services > Manage API Access.

## Commands Reference

### Account

```sh
python3 oanda.py account list                          # all authorized accounts
python3 oanda.py account get                           # account details
python3 oanda.py account summary                       # account summary
python3 oanda.py account instruments                   # tradeable instruments
python3 oanda.py account instruments --instruments EUR_USD,USD_JPY
python3 oanda.py account configure --body '{"alias":"Primary"}'
python3 oanda.py account changes --since-transaction-id 6356
```

### Instrument (candlestick data)

```sh
python3 oanda.py instrument candles EUR_USD
python3 oanda.py instrument candles EUR_USD --granularity H1 --count 10
python3 oanda.py instrument candles EUR_USD --granularity D --from 2024-01-01T00:00:00Z --to 2024-02-01T00:00:00Z
```

Options: `--price`, `--granularity`, `--count`, `--from`, `--to`, `--smooth`, `--include-first`, `--daily-alignment`, `--alignment-timezone`, `--weekly-alignment`

### Order

```sh
python3 oanda.py order list
python3 oanda.py order pending
python3 oanda.py order get 6357

# Create a market order
python3 oanda.py order create --body '{"order":{"type":"MARKET","instrument":"EUR_USD","units":"100","timeInForce":"FOK","positionFill":"DEFAULT"}}'

# Pipe from file
cat order.json | python3 oanda.py order create

python3 oanda.py order replace 6357 --body '{"order":{"type":"LIMIT","instrument":"EUR_USD","units":"100","price":"1.1000","timeInForce":"GTC"}}'
python3 oanda.py order cancel 6357
python3 oanda.py order client-extensions 6357 --body '{"clientExtensions":{"comment":"my order"}}'
```

### Trade

```sh
python3 oanda.py trade list
python3 oanda.py trade open                            # open trades only
python3 oanda.py trade get 6357
python3 oanda.py trade close 6357                      # full close
python3 oanda.py trade close 6357 --body '{"units":"50"}'  # partial close
python3 oanda.py trade client-extensions 6357 --body '{"clientExtensions":{"comment":"my trade"}}'
python3 oanda.py trade orders 6357 --body '{"takeProfit":{"price":"1.1500"},"stopLoss":{"price":"1.0500"}}'
```

### Position

```sh
python3 oanda.py position list
python3 oanda.py position open
python3 oanda.py position get EUR_USD
python3 oanda.py position close EUR_USD --body '{"longUnits":"ALL"}'
```

### Pricing

```sh
python3 oanda.py pricing get --instruments EUR_USD,USD_JPY
python3 oanda.py pricing get --instruments EUR_USD --include-units-available
python3 oanda.py pricing candles EUR_USD --granularity M5 --count 20
python3 oanda.py pricing candles-latest --candle-specifications EUR_USD:S5:MBA

# Stream live prices (newline-delimited JSON, Ctrl+C to stop)
python3 oanda.py pricing stream --instruments EUR_USD,USD_JPY
```

### Transaction

```sh
python3 oanda.py transaction list --from 2024-01-01T00:00:00Z --to 2024-02-01T00:00:00Z
python3 oanda.py transaction get 6357
python3 oanda.py transaction idrange --from 6356 --to 6358
python3 oanda.py transaction sinceid --id 6356
python3 oanda.py transaction sinceid --id 6356 --type ORDER,TRADE

# Stream transactions in real-time
python3 oanda.py transaction stream
```

### Labs (unofficial, no auth required)

Fetches order/position book data from OANDA's public Labs GraphQL API.

```sh
python3 oanda.py labs book EURUSD --book-type order
python3 oanda.py labs book USDJPY --book-type position
python3 oanda.py labs book EURUSD --book-type order --recent-hours 6
```

Supported instruments: `AUDJPY`, `AUDUSD`, `EURAUD`, `EURCHF`, `EURGBP`, `EURJPY`, `EURUSD`, `GBPCHF`, `GBPJPY`, `GBPUSD`, `NZDUSD`, `USDCAD`, `USDCHF`, `USDJPY`.

## Working with JSON output

All output is raw JSON. Use `jq` for extraction or pipe into other tools:

```sh
# Current bid price for EUR/USD
python3 oanda.py pricing get --instruments EUR_USD | jq '.prices[0].bids[0].price'

# All open trade IDs
python3 oanda.py trade open | jq '.trades[].id'

# Save candle data
python3 oanda.py instrument candles EUR_USD --granularity D --count 365 > candles.json
```

## Important notes

- All request bodies are passed as JSON via `--body` flag or piped from stdin
- The `--from` flag uses `--from` on the command line (argparse handles the Python keyword conflict)
- Streaming endpoints (`pricing stream`, `transaction stream`) run until Ctrl+C
- The `labs` command does NOT require authentication — it uses OANDA's public GraphQL API
- For order/trade specifiers, use numeric IDs or `@client_id` prefix for client IDs
- Units are always strings in order bodies (e.g. `"units":"100"` not `"units":100`)
- This CLI has zero external dependencies — only Python 3 stdlib
