#!/usr/bin/env python3
"""
oanda-cli: A thin CLI wrapper around the OANDA v20 REST API.
Zero dependencies — uses only the Python 3 standard library.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PRACTICE_BASE = "https://api-fxpractice.oanda.com"
PRACTICE_STREAM = "https://stream-fxpractice.oanda.com"
LIVE_BASE = "https://api-fxtrade.oanda.com"
LIVE_STREAM = "https://stream-fxtrade.oanda.com"
LABS_GRAPHQL = "https://labs-api.oanda.com/graphql"


def resolve_config(args):
    token = args.token or os.environ.get("OANDA_TOKEN")
    account_id = args.account_id or os.environ.get("OANDA_ACCOUNT_ID")
    env = args.environment or os.environ.get("OANDA_ENVIRONMENT", "practice")
    if env not in ("practice", "live"):
        die(f"Invalid environment: {env}. Use 'practice' or 'live'")
    datetime_format = args.datetime_format or os.environ.get("OANDA_DATETIME_FORMAT")
    pretty = args.pretty
    if env == "live":
        base_url, stream_url = LIVE_BASE, LIVE_STREAM
    else:
        base_url, stream_url = PRACTICE_BASE, PRACTICE_STREAM
    return {
        "token": token,
        "account_id": account_id,
        "base_url": base_url,
        "stream_url": stream_url,
        "datetime_format": datetime_format,
        "pretty": pretty,
    }


def require_token(cfg):
    if not cfg["token"]:
        die("Token required: pass --token or set OANDA_TOKEN")
    return cfg["token"]


def require_account_id(cfg):
    if not cfg["account_id"]:
        die("Account ID required: pass --account-id or set OANDA_ACCOUNT_ID")
    return cfg["account_id"]


# ---------------------------------------------------------------------------
# HTTP helpers (stdlib only)
# ---------------------------------------------------------------------------

def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def print_json(data, pretty=False):
    if pretty:
        print(json.dumps(data, indent=2))
    else:
        print(json.dumps(data, separators=(",", ":")))


def read_body(body_str):
    if body_str is not None:
        try:
            return json.loads(body_str)
        except json.JSONDecodeError as e:
            die(f"Invalid JSON body: {e}")
    else:
        try:
            return json.load(sys.stdin)
        except json.JSONDecodeError as e:
            die(f"Failed to read JSON from stdin: {e}")


def build_url(base, path, query=None):
    url = base + path
    if query:
        params = [(k, v) for k, v in query if v is not None]
        if params:
            url += "?" + urllib.parse.urlencode(params)
    return url


def api_request(cfg, method, path, query=None, body=None, stream=False):
    token = require_token(cfg)
    base = cfg["stream_url"] if stream else cfg["base_url"]
    url = build_url(base, path, query)

    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")

    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    if cfg["datetime_format"]:
        req.add_header("Accept-Datetime-Format", cfg["datetime_format"])

    try:
        resp = urllib.request.urlopen(req)
    except urllib.error.HTTPError as e:
        try:
            err_body = json.loads(e.read().decode("utf-8"))
            print(json.dumps(err_body, indent=2), file=sys.stderr)
        except Exception:
            print(e.read().decode("utf-8", errors="replace"), file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as e:
        die(f"Request failed: {e}")

    if stream:
        stream_response(resp, cfg["pretty"])
    else:
        result = json.loads(resp.read().decode("utf-8"))
        print_json(result, cfg["pretty"])


def stream_response(resp, pretty):
    try:
        for line in resp:
            line = line.decode("utf-8").strip()
            if not line:
                continue
            if pretty:
                try:
                    val = json.loads(line)
                    print(json.dumps(val, indent=2), flush=True)
                except json.JSONDecodeError:
                    print(line, flush=True)
            else:
                print(line, flush=True)
    except KeyboardInterrupt:
        pass


def get(cfg, path, query=None):
    api_request(cfg, "GET", path, query=query)


def post(cfg, path, body):
    api_request(cfg, "POST", path, body=body)


def put(cfg, path, body=None):
    api_request(cfg, "PUT", path, body=body)


def patch(cfg, path, body):
    api_request(cfg, "PATCH", path, body=body)


def stream(cfg, path, query=None):
    api_request(cfg, "GET", path, query=query, stream=True)


# ---------------------------------------------------------------------------
# Commands: account
# ---------------------------------------------------------------------------

def cmd_account(cfg, args):
    sub = args.account_cmd
    if sub == "list":
        get(cfg, "/v3/accounts")
    elif sub == "get":
        aid = require_account_id(cfg)
        get(cfg, f"/v3/accounts/{aid}")
    elif sub == "summary":
        aid = require_account_id(cfg)
        get(cfg, f"/v3/accounts/{aid}/summary")
    elif sub == "instruments":
        aid = require_account_id(cfg)
        q = []
        if args.instruments:
            q.append(("instruments", args.instruments))
        get(cfg, f"/v3/accounts/{aid}/instruments", q or None)
    elif sub == "configure":
        aid = require_account_id(cfg)
        body = read_body(args.body)
        patch(cfg, f"/v3/accounts/{aid}/configuration", body)
    elif sub == "changes":
        aid = require_account_id(cfg)
        get(cfg, f"/v3/accounts/{aid}/changes", [("sinceTransactionID", args.since_transaction_id)])


# ---------------------------------------------------------------------------
# Commands: instrument
# ---------------------------------------------------------------------------

def cmd_instrument(cfg, args):
    sub = args.instrument_cmd
    if sub == "candles":
        q = []
        if args.price:
            q.append(("price", args.price))
        if args.granularity:
            q.append(("granularity", args.granularity))
        if args.count:
            q.append(("count", args.count))
        if getattr(args, "from_time", None):
            q.append(("from", args.from_time))
        if args.to:
            q.append(("to", args.to))
        if args.smooth:
            q.append(("smooth", "true"))
        if args.include_first:
            q.append(("includeFirst", args.include_first))
        if args.daily_alignment:
            q.append(("dailyAlignment", args.daily_alignment))
        if args.alignment_timezone:
            q.append(("alignmentTimezone", args.alignment_timezone))
        if args.weekly_alignment:
            q.append(("weeklyAlignment", args.weekly_alignment))
        get(cfg, f"/v3/instruments/{args.instrument}/candles", q or None)


# ---------------------------------------------------------------------------
# Commands: order
# ---------------------------------------------------------------------------

def cmd_order(cfg, args):
    aid = require_account_id(cfg)
    sub = args.order_cmd
    if sub == "create":
        body = read_body(args.body)
        post(cfg, f"/v3/accounts/{aid}/orders", body)
    elif sub == "list":
        q = []
        if args.ids:
            q.append(("ids", args.ids))
        if args.state:
            q.append(("state", args.state))
        if args.instrument:
            q.append(("instrument", args.instrument))
        if args.count:
            q.append(("count", args.count))
        if args.before_id:
            q.append(("beforeID", args.before_id))
        get(cfg, f"/v3/accounts/{aid}/orders", q or None)
    elif sub == "pending":
        get(cfg, f"/v3/accounts/{aid}/pendingOrders")
    elif sub == "get":
        get(cfg, f"/v3/accounts/{aid}/orders/{args.order_specifier}")
    elif sub == "replace":
        body = read_body(args.body)
        put(cfg, f"/v3/accounts/{aid}/orders/{args.order_specifier}", body)
    elif sub == "cancel":
        put(cfg, f"/v3/accounts/{aid}/orders/{args.order_specifier}/cancel")
    elif sub == "client-extensions":
        body = read_body(args.body)
        put(cfg, f"/v3/accounts/{aid}/orders/{args.order_specifier}/clientExtensions", body)


# ---------------------------------------------------------------------------
# Commands: trade
# ---------------------------------------------------------------------------

def cmd_trade(cfg, args):
    aid = require_account_id(cfg)
    sub = args.trade_cmd
    if sub == "list":
        q = []
        if args.ids:
            q.append(("ids", args.ids))
        if args.state:
            q.append(("state", args.state))
        if args.instrument:
            q.append(("instrument", args.instrument))
        if args.count:
            q.append(("count", args.count))
        if args.before_id:
            q.append(("beforeID", args.before_id))
        get(cfg, f"/v3/accounts/{aid}/trades", q or None)
    elif sub == "open":
        get(cfg, f"/v3/accounts/{aid}/openTrades")
    elif sub == "get":
        get(cfg, f"/v3/accounts/{aid}/trades/{args.trade_specifier}")
    elif sub == "close":
        body = None
        if args.body is not None:
            body = read_body(args.body)
        put(cfg, f"/v3/accounts/{aid}/trades/{args.trade_specifier}/close", body)
    elif sub == "client-extensions":
        body = read_body(args.body)
        put(cfg, f"/v3/accounts/{aid}/trades/{args.trade_specifier}/clientExtensions", body)
    elif sub == "orders":
        body = read_body(args.body)
        put(cfg, f"/v3/accounts/{aid}/trades/{args.trade_specifier}/orders", body)


# ---------------------------------------------------------------------------
# Commands: position
# ---------------------------------------------------------------------------

def cmd_position(cfg, args):
    aid = require_account_id(cfg)
    sub = args.position_cmd
    if sub == "list":
        get(cfg, f"/v3/accounts/{aid}/positions")
    elif sub == "open":
        get(cfg, f"/v3/accounts/{aid}/openPositions")
    elif sub == "get":
        get(cfg, f"/v3/accounts/{aid}/positions/{args.instrument}")
    elif sub == "close":
        body = read_body(args.body)
        put(cfg, f"/v3/accounts/{aid}/positions/{args.instrument}/close", body)


# ---------------------------------------------------------------------------
# Commands: pricing
# ---------------------------------------------------------------------------

def cmd_pricing(cfg, args):
    aid = require_account_id(cfg)
    sub = args.pricing_cmd
    if sub == "get":
        q = [("instruments", args.instruments)]
        if args.since:
            q.append(("since", args.since))
        if args.include_units_available:
            q.append(("includeUnitsAvailable", "true"))
        if args.include_home_conversions:
            q.append(("includeHomeConversions", "true"))
        get(cfg, f"/v3/accounts/{aid}/pricing", q)
    elif sub == "stream":
        q = [("instruments", args.instruments)]
        if args.snapshot:
            q.append(("snapshot", "true"))
        if args.include_home_conversions:
            q.append(("includeHomeConversions", "true"))
        stream(cfg, f"/v3/accounts/{aid}/pricing/stream", q)
    elif sub == "candles-latest":
        q = [("candleSpecifications", args.candle_specifications)]
        if args.units:
            q.append(("units", args.units))
        if args.smooth:
            q.append(("smooth", "true"))
        if args.daily_alignment:
            q.append(("dailyAlignment", args.daily_alignment))
        if args.alignment_timezone:
            q.append(("alignmentTimezone", args.alignment_timezone))
        if args.weekly_alignment:
            q.append(("weeklyAlignment", args.weekly_alignment))
        get(cfg, f"/v3/accounts/{aid}/candles/latest", q)
    elif sub == "candles":
        q = []
        if args.price:
            q.append(("price", args.price))
        if args.granularity:
            q.append(("granularity", args.granularity))
        if args.count:
            q.append(("count", args.count))
        if getattr(args, "from_time", None):
            q.append(("from", args.from_time))
        if args.to:
            q.append(("to", args.to))
        if args.smooth:
            q.append(("smooth", "true"))
        if args.include_first:
            q.append(("includeFirst", args.include_first))
        if args.daily_alignment:
            q.append(("dailyAlignment", args.daily_alignment))
        if args.alignment_timezone:
            q.append(("alignmentTimezone", args.alignment_timezone))
        if args.weekly_alignment:
            q.append(("weeklyAlignment", args.weekly_alignment))
        if args.units:
            q.append(("units", args.units))
        get(cfg, f"/v3/accounts/{aid}/instruments/{args.instrument}/candles", q or None)


# ---------------------------------------------------------------------------
# Commands: transaction
# ---------------------------------------------------------------------------

def cmd_transaction(cfg, args):
    aid = require_account_id(cfg)
    sub = args.transaction_cmd
    if sub == "list":
        q = []
        if getattr(args, "from_time", None):
            q.append(("from", args.from_time))
        if args.to:
            q.append(("to", args.to))
        if args.page_size:
            q.append(("pageSize", args.page_size))
        if args.type:
            q.append(("type", args.type))
        get(cfg, f"/v3/accounts/{aid}/transactions", q or None)
    elif sub == "get":
        get(cfg, f"/v3/accounts/{aid}/transactions/{args.transaction_id}")
    elif sub == "idrange":
        q = [("from", args.from_id), ("to", args.to_id)]
        if args.type:
            q.append(("type", args.type))
        get(cfg, f"/v3/accounts/{aid}/transactions/idrange", q)
    elif sub == "sinceid":
        q = [("id", args.id)]
        if args.type:
            q.append(("type", args.type))
        get(cfg, f"/v3/accounts/{aid}/transactions/sinceid", q)
    elif sub == "stream":
        stream(cfg, f"/v3/accounts/{aid}/transactions/stream")


# ---------------------------------------------------------------------------
# Commands: labs
# ---------------------------------------------------------------------------

LABS_INSTRUMENTS = [
    "AUDJPY", "AUDUSD", "EURAUD", "EURCHF", "EURGBP", "EURJPY", "EURUSD",
    "GBPCHF", "GBPJPY", "GBPUSD", "NZDUSD", "USDCAD", "USDCHF", "USDJPY",
]

BOOK_QUERY = (
    "query GetOrderPositionBook($instrument: String!, $bookType: BookType!, $recentHours: Int) {\n"
    "  orderPositionBook(\n"
    "    instrument: $instrument\n"
    "    bookType: $bookType\n"
    "    recentHours: $recentHours\n"
    "  ) {\n"
    "    bucketWidth\n"
    "    price\n"
    "    time\n"
    "    buckets {\n"
    "      price\n"
    "      longCountPercent\n"
    "      shortCountPercent\n"
    "      __typename\n"
    "    }\n"
    "    __typename\n"
    "  }\n"
    "}"
)


def cmd_labs(cfg, args):
    sub = args.labs_cmd
    if sub == "book":
        instrument = args.instrument.upper()
        if instrument not in LABS_INSTRUMENTS:
            die(f"Unsupported instrument: {instrument}. Supported: {', '.join(LABS_INSTRUMENTS)}")
        book_type = args.book_type.upper()
        if book_type not in ("ORDER", "POSITION"):
            die("Book type must be 'order' or 'position'")

        payload = json.dumps({
            "operationName": "GetOrderPositionBook",
            "variables": {
                "instrument": instrument,
                "bookType": book_type,
                "recentHours": args.recent_hours,
            },
            "query": BOOK_QUERY,
        }).encode("utf-8")

        req = urllib.request.Request(LABS_GRAPHQL, data=payload, method="POST")
        req.add_header("Accept", "*/*")
        req.add_header("Content-Type", "application/json")
        req.add_header("Sec-Fetch-Site", "same-site")
        req.add_header("Accept-Language", "en-AU,en;q=0.9")
        req.add_header("Sec-Fetch-Mode", "cors")
        req.add_header("Origin", "https://www.oanda.com")
        req.add_header("Referer", "https://www.oanda.com/")
        req.add_header(
            "User-Agent",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.4 Safari/605.1.15",
        )
        req.add_header("Sec-Fetch-Dest", "empty")
        req.add_header("Priority", "u=3, i")

        try:
            resp = urllib.request.urlopen(req)
        except urllib.error.HTTPError as e:
            try:
                err_body = json.loads(e.read().decode("utf-8"))
                print(json.dumps(err_body, indent=2), file=sys.stderr)
            except Exception:
                print(e.read().decode("utf-8", errors="replace"), file=sys.stderr)
            sys.exit(1)
        except urllib.error.URLError as e:
            die(f"Request failed: {e}")

        result = json.loads(resp.read().decode("utf-8"))
        print_json(result, cfg["pretty"])


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(prog="oanda", description="CLI for the OANDA v20 REST API")
    parser.add_argument("--token", help="Bearer token (or set OANDA_TOKEN)")
    parser.add_argument("--account-id", dest="account_id", help="Account ID (or set OANDA_ACCOUNT_ID)")
    parser.add_argument("--environment", help="'practice' or 'live' (default: practice)")
    parser.add_argument("--datetime-format", dest="datetime_format", help="'RFC3339' or 'UNIX'")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output")

    subs = parser.add_subparsers(dest="command", required=True)

    # --- account ---
    p_account = subs.add_parser("account", help="Account operations")
    a_subs = p_account.add_subparsers(dest="account_cmd", required=True)
    a_subs.add_parser("list", help="List all authorized accounts")
    a_subs.add_parser("get", help="Get account details")
    a_subs.add_parser("summary", help="Get account summary")
    p_ai = a_subs.add_parser("instruments", help="List tradeable instruments")
    p_ai.add_argument("--instruments", help="Comma-separated instruments to query")
    p_ac = a_subs.add_parser("configure", help="Modify account configuration")
    p_ac.add_argument("--body", help="JSON request body (reads stdin if omitted)")
    p_ach = a_subs.add_parser("changes", help="Poll account changes since transaction ID")
    p_ach.add_argument("--since-transaction-id", dest="since_transaction_id", required=True)

    # --- instrument ---
    p_instrument = subs.add_parser("instrument", help="Instrument operations")
    i_subs = p_instrument.add_subparsers(dest="instrument_cmd", required=True)
    p_ic = i_subs.add_parser("candles", help="Fetch candlestick data")
    p_ic.add_argument("instrument", help="Instrument name (e.g. EUR_USD)")
    p_ic.add_argument("--price", help="Bid/Ask/Mid pricing (e.g. M, BA, MBA)")
    p_ic.add_argument("--granularity", help="Candle granularity (e.g. S5, M1, H1, D)")
    p_ic.add_argument("--count", help="Number of candles (max 5000)")
    p_ic.add_argument("--from", dest="from_time", help="Start time (RFC3339 or Unix)")
    p_ic.add_argument("--to", help="End time (RFC3339 or Unix)")
    p_ic.add_argument("--smooth", action="store_true", help="Enable smoothing")
    p_ic.add_argument("--include-first", dest="include_first", help="Include first candle")
    p_ic.add_argument("--daily-alignment", dest="daily_alignment", help="Hour for daily alignment (0-23)")
    p_ic.add_argument("--alignment-timezone", dest="alignment_timezone", help="Timezone for daily alignment")
    p_ic.add_argument("--weekly-alignment", dest="weekly_alignment", help="Day of week for weekly alignment")

    # --- order ---
    p_order = subs.add_parser("order", help="Order operations")
    o_subs = p_order.add_subparsers(dest="order_cmd", required=True)
    p_oc = o_subs.add_parser("create", help="Create an order")
    p_oc.add_argument("--body", help="JSON request body (reads stdin if omitted)")
    p_ol = o_subs.add_parser("list", help="List orders")
    p_ol.add_argument("--ids", help="Comma-separated order IDs")
    p_ol.add_argument("--state", help="PENDING, FILLED, TRIGGERED, CANCELLED, ALL")
    p_ol.add_argument("--instrument", help="Instrument filter")
    p_ol.add_argument("--count", help="Max orders to return")
    p_ol.add_argument("--before-id", dest="before_id", help="Return orders before this ID")
    o_subs.add_parser("pending", help="List pending orders")
    p_og = o_subs.add_parser("get", help="Get order details")
    p_og.add_argument("order_specifier", help="Order ID or @client_order_id")
    p_or = o_subs.add_parser("replace", help="Replace an order")
    p_or.add_argument("order_specifier", help="Order ID to replace")
    p_or.add_argument("--body", help="JSON request body (reads stdin if omitted)")
    p_ocan = o_subs.add_parser("cancel", help="Cancel a pending order")
    p_ocan.add_argument("order_specifier", help="Order ID to cancel")
    p_oce = o_subs.add_parser("client-extensions", help="Update client extensions")
    p_oce.add_argument("order_specifier", help="Order ID")
    p_oce.add_argument("--body", help="JSON request body (reads stdin if omitted)")

    # --- trade ---
    p_trade = subs.add_parser("trade", help="Trade operations")
    t_subs = p_trade.add_subparsers(dest="trade_cmd", required=True)
    p_tl = t_subs.add_parser("list", help="List trades")
    p_tl.add_argument("--ids", help="Comma-separated trade IDs")
    p_tl.add_argument("--state", help="OPEN, CLOSED, CLOSE_WHEN_TRADEABLE, ALL")
    p_tl.add_argument("--instrument", help="Instrument filter")
    p_tl.add_argument("--count", help="Max trades to return")
    p_tl.add_argument("--before-id", dest="before_id", help="Return trades before this ID")
    t_subs.add_parser("open", help="List open trades")
    p_tg = t_subs.add_parser("get", help="Get trade details")
    p_tg.add_argument("trade_specifier", help="Trade ID or @client_trade_id")
    p_tc = t_subs.add_parser("close", help="Close a trade")
    p_tc.add_argument("trade_specifier", help="Trade ID to close")
    p_tc.add_argument("--body", help="JSON body for partial close (omit for full close)")
    p_tce = t_subs.add_parser("client-extensions", help="Update client extensions")
    p_tce.add_argument("trade_specifier", help="Trade ID")
    p_tce.add_argument("--body", help="JSON request body (reads stdin if omitted)")
    p_to = t_subs.add_parser("orders", help="Set dependent orders (TP/SL/TSL)")
    p_to.add_argument("trade_specifier", help="Trade ID")
    p_to.add_argument("--body", help="JSON request body (reads stdin if omitted)")

    # --- position ---
    p_position = subs.add_parser("position", help="Position operations")
    pos_subs = p_position.add_subparsers(dest="position_cmd", required=True)
    pos_subs.add_parser("list", help="List all positions")
    pos_subs.add_parser("open", help="List open positions")
    p_pg = pos_subs.add_parser("get", help="Get position for instrument")
    p_pg.add_argument("instrument", help="Instrument name (e.g. EUR_USD)")
    p_pc = pos_subs.add_parser("close", help="Close a position")
    p_pc.add_argument("instrument", help="Instrument name (e.g. EUR_USD)")
    p_pc.add_argument("--body", help="JSON request body (reads stdin if omitted)")

    # --- pricing ---
    p_pricing = subs.add_parser("pricing", help="Pricing operations")
    pr_subs = p_pricing.add_subparsers(dest="pricing_cmd", required=True)
    p_prg = pr_subs.add_parser("get", help="Get current pricing")
    p_prg.add_argument("--instruments", required=True, help="Comma-separated instruments")
    p_prg.add_argument("--since", help="Only prices since this time")
    p_prg.add_argument("--include-units-available", dest="include_units_available", action="store_true")
    p_prg.add_argument("--include-home-conversions", dest="include_home_conversions", action="store_true")
    p_prs = pr_subs.add_parser("stream", help="Stream live prices")
    p_prs.add_argument("--instruments", required=True, help="Comma-separated instruments")
    p_prs.add_argument("--snapshot", action="store_true", help="Include initial snapshot")
    p_prs.add_argument("--include-home-conversions", dest="include_home_conversions", action="store_true")
    p_prcl = pr_subs.add_parser("candles-latest", help="Get latest completed candles")
    p_prcl.add_argument("--candle-specifications", dest="candle_specifications", required=True, help="e.g. EUR_USD:S5:MBA")
    p_prcl.add_argument("--units", help="Units for volume calculation")
    p_prcl.add_argument("--smooth", action="store_true")
    p_prcl.add_argument("--daily-alignment", dest="daily_alignment")
    p_prcl.add_argument("--alignment-timezone", dest="alignment_timezone")
    p_prcl.add_argument("--weekly-alignment", dest="weekly_alignment")
    p_prc = pr_subs.add_parser("candles", help="Get candles (account-scoped)")
    p_prc.add_argument("instrument", help="Instrument name (e.g. EUR_USD)")
    p_prc.add_argument("--price", help="Bid/Ask/Mid pricing")
    p_prc.add_argument("--granularity", help="Candle granularity")
    p_prc.add_argument("--count", help="Number of candles")
    p_prc.add_argument("--from", dest="from_time", help="Start time")
    p_prc.add_argument("--to", help="End time")
    p_prc.add_argument("--smooth", action="store_true")
    p_prc.add_argument("--include-first", dest="include_first")
    p_prc.add_argument("--daily-alignment", dest="daily_alignment")
    p_prc.add_argument("--alignment-timezone", dest="alignment_timezone")
    p_prc.add_argument("--weekly-alignment", dest="weekly_alignment")
    p_prc.add_argument("--units", help="Units for volume calculation")

    # --- transaction ---
    p_transaction = subs.add_parser("transaction", help="Transaction operations")
    tx_subs = p_transaction.add_subparsers(dest="transaction_cmd", required=True)
    p_txl = tx_subs.add_parser("list", help="Get transactions (time-based)")
    p_txl.add_argument("--from", dest="from_time", help="Start time")
    p_txl.add_argument("--to", help="End time")
    p_txl.add_argument("--page-size", dest="page_size", help="Transactions per page")
    p_txl.add_argument("--type", help="Comma-separated type filter")
    p_txg = tx_subs.add_parser("get", help="Get single transaction")
    p_txg.add_argument("transaction_id", help="Transaction ID")
    p_txir = tx_subs.add_parser("idrange", help="Get transactions in ID range")
    p_txir.add_argument("--from", dest="from_id", required=True, help="Starting transaction ID")
    p_txir.add_argument("--to", dest="to_id", required=True, help="Ending transaction ID")
    p_txir.add_argument("--type", help="Comma-separated type filter")
    p_txsi = tx_subs.add_parser("sinceid", help="Get transactions since ID")
    p_txsi.add_argument("--id", required=True, help="Transaction ID to start from")
    p_txsi.add_argument("--type", help="Comma-separated type filter")
    tx_subs.add_parser("stream", help="Stream transactions in real-time")

    # --- labs ---
    p_labs = subs.add_parser("labs", help="Unofficial OANDA Labs API")
    l_subs = p_labs.add_subparsers(dest="labs_cmd", required=True)
    p_lb = l_subs.add_parser("book", help="Fetch order/position book")
    p_lb.add_argument("instrument", help="Instrument (e.g. EURUSD)")
    p_lb.add_argument("--book-type", dest="book_type", required=True, help="'order' or 'position'")
    p_lb.add_argument("--recent-hours", dest="recent_hours", type=int, default=1, help="Hours to query (default: 1)")

    return parser


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

DISPATCH = {
    "account": cmd_account,
    "instrument": cmd_instrument,
    "order": cmd_order,
    "trade": cmd_trade,
    "position": cmd_position,
    "pricing": cmd_pricing,
    "transaction": cmd_transaction,
    "labs": cmd_labs,
}


def main():
    parser = build_parser()
    args = parser.parse_args()
    cfg = resolve_config(args)
    handler = DISPATCH.get(args.command)
    if handler:
        handler(cfg, args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
