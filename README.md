<img src="assets/icon.svg" width="64" height="64" alt="">

# coingecko-mobile-api

A Python client for the CoinGecko **mobile** API (`mobile-api.coingecko.com`): pydantic models one-to-one with every endpoint, a Typer CLI (`cg`), and a fuzzy coin resolver that turns `BTC`, `bitcvoin` or `Bitcoin` into `bitcoin`.

Built for quick price lookups and as a library for bots. Requires Python 3.15+.

## Run

```
cd backend && uv sync
uv run cg btc                      # price for BTC / bitcoin / any fuzzy query
uv run cg eth --vs eur --json
uv run cg chart sol --days 7       # candlestick PNG, -o to choose the path
uv run cg markets btc              # top exchanges
uv run cg global                   # total market cap, fear & greed, dominance
uv run cg news btc --per-page 5        # only news tagged to the coin
uv run cg news-feed                    # the general feed with each article's coins
uv run cg markets tac --type perpetuals # every perp venue of a coin
uv run cg derivatives aster --base TAC # a venue's perps: funding, open interest, basis
uv run cg rwa sandisk                  # a tokenized stock or ETF
uv run cg --help                   # every endpoint command
```

## Use as a library

```python
from coingecko_mobile_api.client import CoinGeckoClient, open_http_client
from coingecko_mobile_api.coins.lookup_service import CoinLookupService
from coingecko_mobile_api.coins.service import CoinService

async with open_http_client() as http_client:
    client = CoinGeckoClient(http_client)
    top_coins = await client.fetch_market_coins(vs_currency="usd", category_id="300", per_page=300)
    coin = await CoinLookupService(client=client, top_coins=top_coins).find_coin("bitcvoin")
    if coin is not None:
        price = await CoinService(client).fetch_price_summary(coin, vs_currency="eur")
```

A failed request raises `httpx.HTTPError` and is not sent again: your application decides about retries. A coin or a price that doesn't exist is `None`. Keep `top_coins` for as long as you like; the library stores nothing.

## Layout

- `client.py` has one method per endpoint, and `models.py` one Pydantic model per reply, with the API's own field names.
- `coins/` finds a coin, sums up its price, picks out its own news and draws its candlestick chart.
- `market/` holds the commands that are not about one coin.
- `e2e/` runs the built `cg` against the live API.

See [ARCHITECTURE.md](ARCHITECTURE.md).
