<img src="assets/icon.svg" width="64" height="64" alt="">

# coingecko-mobile-api

A Python client for the CoinGecko **mobile** API (`mobile-api.coingecko.com`): one Pydantic model per reply, a command
line called `cg`, and a coin lookup that turns `BTC`, `bitcvoin` or `Bitcoin` into `bitcoin`.

Built for quick price lookups and as a library for bots. Requires Python 3.15+. No account or key needed.

- [docs/responses.md](docs/responses.md): an example of what every method and command returns
- [ARCHITECTURE.md](ARCHITECTURE.md): which file does what, and how to run the checks

## Command line

```
uv tool install "coingecko-mobile-api[charts] @ git+https://github.com/7331/coingecko-mobile-api"
```

Without `[charts]` everything works except drawing the picture of `cg chart`: matplotlib stays out.

```
cg btc                             # price for BTC / bitcoin / any fuzzy query
cg eth --vs eur --json
cg coins --per-page 10             # largest coins
cg coin btc                        # profile, supply, links
cg chart sol --days 7              # candlestick PNG, -o to choose the path
cg markets btc                     # top exchanges
cg markets tac --type perpetuals   # every perp venue of a coin
cg news btc --per-page 5           # only news about the coin
cg global                          # total market cap, fear & greed, dominance
cg global --vs eur                 # market cap and volume in euros
cg search bitcoin                  # coins, stocks, NFTs, exchanges, categories
cg --help
```

Every command takes `--json`. From a checkout, run `uv sync` once and put `uv run` in front: `uv run cg btc`.

## Use as a library

```
uv add git+https://github.com/7331/coingecko-mobile-api
```

`CandlestickChart` needs matplotlib, which comes with the `charts` extra:
`uv add "coingecko-mobile-api[charts] @ git+https://github.com/7331/coingecko-mobile-api"`.

The package used to live in `backend/`. If your `pyproject.toml` still has `subdirectory = "backend"`, it works for as long
as your lock file stays on an old commit. To update, remove `subdirectory` and run
`uv lock --upgrade-package coingecko-mobile-api`.

```python
from coingecko_mobile_api.client import CoinGeckoClient, open_http_client
from coingecko_mobile_api.coins.service import CoinService
import uvloop


async def main() -> None:
    async with open_http_client() as http_client:
        client = CoinGeckoClient(http_client)
        service = CoinService(client)
        top_coins = await client.fetch_market_coins(vs_currency="usd", category_id="300", per_page=300)
        if (coin := await service.find_coin("bitcvoin", top_coins=top_coins)) is None:
            print("No coin matches")
            return
        if (price := await service.fetch_price_summary(coin, vs_currency="eur")) is None:
            print(f"No {coin.name} price in euros")
            return
        print(f"{price.name}: €{price.current_price:,.2f}")


uvloop.run(main())
```

A failed request raises `httpx2.HTTPError` and is not sent again: your application decides about retries. A coin or a price
that doesn't exist is `None`. Keep `top_coins` for as long as you like; the library stores nothing.

## Every method

Click a method for an example of what it returns. Arguments with a default are left out here.

`open_http_client()` returns the `httpx2.AsyncClient` that `CoinGeckoClient` needs.

### `CoinGeckoClient(http_client)`

| Method | Returns | What it is |
|---|---|---|
| [`fetch_market_coins(vs_currency, category_id)`](docs/responses.md#fetch_market_coins) | `list[CoinLite]` | A page of coins with prices |
| [`fetch_coin(coin_id)`](docs/responses.md#fetch_coin) | `MobileCoinDetail` | Everything about one coin |
| [`fetch_coins_by_id(coin_ids)`](docs/responses.md#fetch_coins_by_id) | `list[Coin]` | Id, symbol and name of known ids |
| [`fetch_candles(coin_id, vs_currency, days)`](docs/responses.md#fetch_candles) | `list[Candle]` | Prices for a chart |
| [`fetch_coin_tickers(coin_id)`](docs/responses.md#fetch_coin_tickers) | `CoinTickers` | Where the coin trades |
| [`fetch_coin_news(coin_id)`](docs/responses.md#fetch_coin_news) | `list[NewsArticle]` | News, also articles about something else |
| [`fetch_news_feed()`](docs/responses.md#fetch_news_feed) | `NewsFeed` | General news with coin tags |
| [`search(query, vs_currency)`](docs/responses.md#search) | `MobileSearchResults` | Coins, real-world assets, NFTs, exchanges, categories |
| [`fetch_global_market_data()`](docs/responses.md#fetch_global_market_data) | `GlobalMarketData` | Market totals, dominance, fear & greed |
| [`fetch_exchange_rates()`](docs/responses.md#fetch_exchange_rates) | `dict[str, ExchangeRate]` | The value of one bitcoin in each currency |
| [`fetch_coin_categories()`](docs/responses.md#fetch_coin_categories) | `list[CoinCategory]` | Category ids and names |
| [`fetch_tokenomics_allocation(coin_id)`](docs/responses.md#fetch_tokenomics_allocation) | `TokenomicsAllocation` | Who holds the supply, locked and unlocked |
| [`fetch_tokenomics_emissions(coin_id, vs_currency)`](docs/responses.md#fetch_tokenomics_emissions) | `list[TokenomicsEmissionsSeries]` | New supply over time |
| [`fetch_tokenomics_financials(coin_id, duration, vs_currency)`](docs/responses.md#fetch_tokenomics_financials) | `list[TokenomicsFinancialsSeries]` | Figures such as fees over time |
| [`fetch_rwa(rwa_id)`](docs/responses.md#fetch_rwa) | `RWA` | A real-world asset such as a stock |
| [`fetch_derivatives_exchange(exchange_id)`](docs/responses.md#fetch_derivatives_exchange) | `DerivativesExchange` | A derivatives exchange and, if asked, its pairs |
| `fetch_reply(path)` | `bytes` | The raw reply of any path |

### `CoinService(client)`

| Method | Returns | What it is |
|---|---|---|
| [`find_coin(query, top_coins)`](docs/responses.md#find_coin) | `Coin \| None` | The coin you mean, typos included |
| [`fetch_price_summary(coin)`](docs/responses.md#fetch_price_summary) | `CoinPriceSummary \| None` | The price and its changes in one currency |
| [`fetch_news(coin)`](docs/responses.md#fetch_news) | `list[NewsArticle]` | Only the news about the coin |
| [`select_similar_coins(ranked_coins, wanted)`](docs/responses.md#methods-that-return-the-same-as-another-one) | `list[CoinLite]` | A step of `find_coin` |
| [`select_own_articles(articles, coin, feed)`](docs/responses.md#methods-that-return-the-same-as-another-one) | `list[NewsArticle]` | A step of `fetch_news` |
| [`names_coin(title, coin)`](docs/responses.md#names_coin) | `bool` | A step of `fetch_news` |

### `CandlestickChart(candles, coin_name, days_label, vs_currency)`

Needs at least one candle, and the `charts` extra.

| Method | Returns | What it is |
|---|---|---|
| `save(output_path)` | `None` | Writes the picture |
| `format_price(price)` | `str` | A price as the chart shows it |
| `style_axes(axes)` | `None` | A step of `save` |
| `draw_candles(axes)` | `None` | A step of `save` |
| `label_prices(axes)` | `None` | A step of `save` |
