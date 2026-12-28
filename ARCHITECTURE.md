# Architecture

An async Python client for the CoinGecko mobile API, with a command line called `cg`.

```mermaid
flowchart TD
    cli["cli.py: every cg command"] --> services["coins/: lookup, price and news, chart"]
    cli --> configuration["configuration.py: COINGECKO_* settings"]
    services --> client["client.py: one method per endpoint"]
    cli --> client
    client --> models["models.py, enums.py"]
```

`lint-imports` enforces this order, and that the library part never imports the command line.

## The library

- `client.py`: `open_http_client()` returns the `httpx.AsyncClient`, and `CoinGeckoClient` has one method per endpoint.
  A failed request raises `httpx.HTTPError` and is not sent again.
- `models.py`: one Pydantic model per reply. A reply that only wraps one value (`data`, `rates`) comes back as that
  value. `enums.py`: the values CoinGecko accepts.
- `coins/service.py`: `CoinService` finds the coin you mean among the largest coins you pass, sums up a coin's price in
  one currency and keeps only the news about the coin. `find_coin` tries, in order: an exact id, slug, symbol or name
  among the largest coins, an exact hit from the search endpoint, an exact id from `coins/markets`, a coin that starts
  with the text, a similar spelling, and last the best search result. `None` when nothing fits.
- `coins/candlestick_chart.py`: `CandlestickChart` writes the PNG.

The library reads no environment variables, stores nothing and logs nothing.

## The command line

`cg btc` is short for `cg price btc`: `cli.py` adds the word when the first argument isn't a command.
It turns failures into a red line on stderr and an exit code: 1 for the network, 2 for an error or an unexpected reply
from CoinGecko, 3 for an unknown coin or currency, or a coin without prices to draw. The heavy packages are lazy
imports, so `cg --help` never loads HTTPX, Pydantic or matplotlib.

`cli.py` keeps the 300 largest coins in `~/.cache/coingecko-mobile-api/top_coins.json` for an hour, so
most lookups need no extra request. The `COINGECKO_LOOKUP_*` settings change the folder, the hour and the 300.

## Tests

`backend/tests/` checks the coin lookup, the news selection, the help pages and the lint rules without the
network.
`uv run --project e2e python e2e/run_flows.py` runs the real `cg` against the live API and checks its output and exit
codes.
