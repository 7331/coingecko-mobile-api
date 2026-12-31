# Architecture

An async Python client for the CoinGecko mobile API, with a command line called `cg`.

## Files

```
coingecko_mobile_api/
  client.py                  opens the HTTP client, and one method per endpoint
  models.py                  one Pydantic model per reply, with the API's own field names
  enums.py                   the values CoinGecko accepts
  coins/service.py           finds a coin, sums up its price, keeps only its own news
  coins/candlestick_chart.py draws a coin's prices as a PNG
  configuration.py           the COINGECKO_* settings, only for cg
  cli.py                     the eight cg commands
tests/
  test_coins.py              lookup, prices, news and charts with made-up replies
  test_command_line.py       help pages, settings and number formats
  test_documentation.py      README.md and docs/responses.md against the code
  test_lint_rules.py         every banned import and strict type rule still fires
e2e/
  run_flows.py               runs the real cg and the library against the live API
  README.md                  what each live flow checks
docs/responses.md            an example of what every method and command returns
assets/icon.svg              the icon in the README
pyproject.toml               dependencies, the cg command, and the settings of every check
.pre-commit-config.yaml      the checks that run on commit and push
.env.example                 every setting with its default
```

## What imports what

```mermaid
flowchart TD
    cli["cli.py: every cg command"] --> coins
    cli --> configuration["configuration.py: COINGECKO_* settings"]
    cli --> client
    cli --> models
    cli --> enums
    configuration --> client
    subgraph library["The library"]
        coins["coins/: lookup, price and news, chart"] --> client["client.py: one method per endpoint"]
        coins --> models["models.py: one model per reply"]
        client --> models
        client --> enums["enums.py: values CoinGecko accepts"]
    end
```

`lint-imports` checks two contracts:

- The order is `cli`, `coins`, `configuration`, `client`, `models`, `enums`. A file only imports from files later in that
  list.
- The library never imports `cli.py`, `configuration.py`, `pydantic_settings`, `rich`, `typer` or `uvloop`.

## The library

- `client.py`: `open_http_client()` returns the `httpx.AsyncClient`, and `CoinGeckoClient` has one method per endpoint.
  A failed request raises `httpx.HTTPError` and is not sent again.
- `models.py`: a reply that only wraps one value (`data`, `rates`) comes back as that value.
- `coins/service.py`: `CoinService` finds the coin you mean, sums up a coin's price in one currency and keeps only the
  news about the coin.
- `coins/candlestick_chart.py`: `CandlestickChart` writes the PNG. matplotlib comes with the `charts` extra.

The library reads no environment variables, stores nothing and logs nothing.

### How `find_coin` picks a coin

The first match wins, so `tac` is TAC and never OriginTrail (TRAC).

```mermaid
flowchart TD
    query["The text, trimmed and in lower case"] -->|empty| none["None"]
    query --> top{"Exact id, slug, symbol or name in top_coins?"}
    top -->|yes| found["That coin"]
    top -->|no| search{"Exact id, symbol or name from search?"}
    search -->|yes| found
    search -->|no| markets{"Exact id from coins/markets?"}
    markets -->|yes| found
    markets -->|no| start{"Symbol or name in top_coins starts with the text?"}
    start -->|yes| found
    start -->|no| similar{"Similar spelling in top_coins?"}
    similar -->|yes| found
    similar -->|no| first{"Any search result?"}
    first -->|yes, the first| found
    first -->|no| none
```

In the first step an id beats a slug, a slug beats a symbol and a symbol beats a name. When several coins match equally
well, the largest one wins. Only the search and `coins/markets` steps send a request.

## The command line

`cg btc` is short for `cg price btc`: `cli.py` adds the word when the first argument isn't a command.
It reports errors on stderr. Exit code 1 means a network or cache failure, 2 means invalid settings or an unexpected
reply, and 3 means an unknown coin, currency or price. The heavy packages are lazy
imports, so `cg --help` never loads HTTPX, Pydantic or matplotlib.

The other endpoints (tokenomics, rates, categories, real-world assets, derivatives) are library methods only.

`cli.py` keeps the 300 largest coins in `~/.cache/coingecko-mobile-api/top_coins.json` for an hour, so
most lookups need no extra request. The `COINGECKO_LOOKUP_*` settings change the folder, the hour and the 300.
The CLI checks these settings once before sending a request. A larger index refreshes a shorter cache. A smaller
index uses only the requested number of coins.

`cg global --vs eur` shows totals in euros. Only USD totals include the 24-hour percentage changes because the
API reports those changes in USD alone.

## Checks

Run these from the repository root.

| Command | What it does |
|---|---|
| `uvx prek run --all-files --stage pre-push` | Everything the hooks check: format, lint, types, tests, imports, dependencies, secrets |
| `uv run python -m unittest discover -s tests -t .` | The tests, without the network |
| `uv run --python 3.15 python ~/.agents/skills/python-house-style/scripts/check.py . --full` | The house style, by hand. It is on the owner's machine and not in the hooks |
| `uv run --project e2e python e2e/run_flows.py` | The real `cg` and library against the live API |

After changing a model or a method, update its example in `docs/responses.md`: `test_documentation.py` fails until they
match.
