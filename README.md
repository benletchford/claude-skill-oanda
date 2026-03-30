# claude-skill-oanda

A Claude Code skill for the [OANDA v20 REST API](https://developer.oanda.com/rest-live-v20/introduction/). Dependency-free Python 3 CLI — every endpoint maps 1:1 to a subcommand.

## Setup

1. Set your OANDA API credentials:

```sh
export OANDA_TOKEN="your-api-token"
export OANDA_ACCOUNT_ID="101-001-12345678-001"
```

2. Install the skill in Claude Code by adding this repo path to your skill configuration, or copy `SKILL.md` and `oanda.py` into your project.

## Usage

```sh
python3 oanda.py account summary --pretty
python3 oanda.py instrument candles EUR_USD --granularity H1 --count 10
python3 oanda.py pricing get --instruments EUR_USD,USD_JPY
python3 oanda.py labs book EURUSD --book-type order
```

See [SKILL.md](SKILL.md) for the full command reference.

## License

MIT
