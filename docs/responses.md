# Responses

What each library method returns and what each `cg` command prints with `--json`.

- These are examples. The fields come from the models in [models.py](../coingecko_mobile_api/models.py), the values are
  made up and the lists are cut short.
- You get a Pydantic model, so read `coin.market_data.current_price["usd"]`. The blocks show that model as JSON.
- A field CoinGecko left out is `null`, which is `None` in Python.
- A map of prices has one entry per currency. The examples show only one or two.

`tests/test_documentation.py` checks every block against the models and the real commands.

## CoinGeckoClient

### `fetch_market_coins`

Returns `list[CoinLite]`, one page of a category. Category `300` holds the largest coins.

```json
[
  {
    "id": "bitcoin",
    "symbol": "btc",
    "name": "Bitcoin",
    "web_slug": "bitcoin",
    "image": {
      "thumb": "https://example.org/bitcoin-thumb.png",
      "small": "https://example.org/bitcoin-small.png",
      "large": "https://example.org/bitcoin-large.png"
    },
    "market_data": {
      "current_price": {"usd": 95000.0},
      "market_cap": {"usd": 1900000000000.0},
      "total_volume": {"usd": 42000000000.0},
      "liquidity": {"usd": 850000000.0},
      "high_24h": {"usd": 95800.0},
      "low_24h": {"usd": 93100.0},
      "price_change_24h_in_currency": {"usd": 1400.0},
      "price_change_percentage_1h_in_currency": {"usd": 0.2},
      "price_change_percentage_24h_in_currency": {"usd": 1.5},
      "price_change_percentage_7d_in_currency": {"usd": -2.1},
      "price_change_percentage_14d_in_currency": {"usd": 3.4},
      "price_change_percentage_30d_in_currency": {"usd": 5.0},
      "market_cap_change_24h_in_currency": {"usd": 28000000000.0},
      "market_cap_change_percentage_24h_in_currency": {"usd": 1.5},
      "market_cap_rank": 1,
      "market_cap_rank_with_rehypothecated": 1
    },
    "localization": {"en": "Bitcoin", "ja": "ビットコイン"}
  }
]
```

### `fetch_global_market_data`

Returns `GlobalMarketData`. `market_cap_percentage` is each coin's share of the whole market.

```json
{
  "active_cryptocurrencies": 17500,
  "upcoming_icos": 0,
  "ongoing_icos": 49,
  "ended_icos": 3376,
  "markets": 1450,
  "total_market_cap": {"usd": 3200000000000.0, "eur": 2700000000000.0},
  "total_volume": {"usd": 110000000000.0, "eur": 94000000000.0},
  "market_cap_percentage": {"btc": 59.4, "eth": 11.6},
  "market_cap_change_percentage_24h_usd": 1.2,
  "volume_change_percentage_24h_usd": -3.5,
  "fear_and_greed_index": {"value": 28, "sentiment": "extreme_fear"},
  "updated_at": 1798450200
}
```

### `search`

Returns `MobileSearchResults`. The five lists are always there and can be empty. In Python `nftContracts` is `nft_contracts`.

```json
{
  "coins": [
    {
      "id": "bitcoin",
      "symbol": "BTC",
      "name": "Bitcoin",
      "thumb": "https://example.org/bitcoin.png",
      "market_cap_rank": 1,
      "data": {"price": 95000.0, "price_btc": 1.0, "price_change_percentage_24h": 1.5, "coin_id": 1}
    }
  ],
  "rwas": [
    {
      "thumb": "https://example.org/sandisk.png",
      "name": "Sandisk",
      "symbol": "SNDK",
      "id": "sandisk",
      "market_cap_rank": 900,
      "data": {"benchmark_price": 240.0, "spot_price": 240.5, "price_change_percentage_24h": 0.8}
    }
  ],
  "nftContracts": [
    {
      "thumb": "https://example.org/bitcoin-puppets.png",
      "name": "Bitcoin Puppets",
      "symbol": "PUPPETS",
      "id": "bitcoin-puppets",
      "data": {
        "native_currency_symbol": "btc",
        "floor_price_in_native_currency": "0.02",
        "floor_price_24h_percentage_change": "-1.4"
      }
    }
  ],
  "markets": [
    {
      "thumb": "https://example.org/exchange.png",
      "name": "Example Exchange",
      "id": "example_exchange",
      "market_type": "spot"
    }
  ],
  "categories": [
    {
      "name": "Bitcoin Ecosystem",
      "id": 250,
      "slug": "bitcoin-ecosystem",
      "top_3_coins_images": ["https://example.org/bitcoin.png"]
    }
  ]
}
```

### `fetch_coin`

Returns `MobileCoinDetail`, everything about one coin. This example has no tickers, which is what `cg coin` asks for. With
`tickers=True`, the default, `tickers` is a list like the one in [`fetch_coin_tickers`](#fetch_coin_tickers). A coin that
had a token sale can also have `ico_data`, see `ICOData` in `models.py`.

```json
{
  "id": "bitcoin",
  "symbol": "btc",
  "name": "Bitcoin",
  "web_slug": "bitcoin",
  "asset_platform_id": null,
  "platforms": {"": ""},
  "detail_platforms": {"": {"decimal_place": null, "contract_address": "", "logo": null}},
  "block_time_in_minutes": 10,
  "hashing_algorithm": "SHA-256",
  "categories": ["Layer 1 (L1)", "Proof of Work (PoW)"],
  "categories_details": [{"id": "layer-1", "name": "Layer 1 (L1)"}],
  "preview_listing": false,
  "public_notice": null,
  "additional_notices": [],
  "localization": {"en": "Bitcoin", "ja": "ビットコイン"},
  "description": {"en": "Bitcoin is the first cryptocurrency."},
  "links": {
    "homepage": ["http://www.bitcoin.org"],
    "whitepaper": "https://bitcoin.org/bitcoin.pdf",
    "blockchain_site": ["https://mempool.space/"],
    "official_forum_url": ["https://bitcointalk.org/"],
    "chat_url": [],
    "announcement_url": [],
    "snapshot_url": null,
    "twitter_screen_name": "bitcoin",
    "facebook_username": "bitcoins",
    "bitcointalk_thread_identifier": null,
    "telegram_channel_identifier": "",
    "subreddit_url": "https://www.reddit.com/r/Bitcoin/",
    "repos_url": {"github": ["https://github.com/bitcoin/bitcoin"], "bitbucket": []}
  },
  "image": {
    "thumb": "https://example.org/bitcoin-thumb.png",
    "small": "https://example.org/bitcoin-small.png",
    "large": "https://example.org/bitcoin-large.png"
  },
  "country_origin": "",
  "genesis_date": "2009-01-03",
  "listing_price": null,
  "listing_currency": null,
  "listing_timestamp": null,
  "listing_source": null,
  "listing_source_url": null,
  "has_supply_breakdown": false,
  "sentiment_votes_up_percentage": 82.0,
  "sentiment_votes_down_percentage": 18.0,
  "watchlist_portfolio_users": 2100000,
  "market_cap_rank": 1,
  "market_data": {
    "current_price": {"usd": 95000.0},
    "roi": null,
    "ath": {"usd": 126000.0},
    "ath_change_percentage": {"usd": -24.6},
    "ath_date": {"usd": "2025-10-06T18:57:42.558Z"},
    "atl": {"usd": 67.81},
    "atl_change_percentage": {"usd": 140000.0},
    "atl_date": {"usd": "2013-07-06T00:00:00.000Z"},
    "market_cap": {"usd": 1900000000000.0},
    "market_cap_rank": 1,
    "fully_diluted_valuation": {"usd": 1995000000000.0},
    "total_volume": {"usd": 42000000000.0},
    "high_24h": {"usd": 95800.0},
    "low_24h": {"usd": 93100.0},
    "total_supply": 20000000.0,
    "circulating_supply": 20000000.0,
    "total_value_locked": null,
    "mcap_to_tvl_ratio": null,
    "fdv_to_tvl_ratio": null,
    "market_cap_fdv_ratio": 0.95,
    "price_change_24h": 1400.0,
    "price_change_percentage_24h": 1.5,
    "price_change_percentage_7d": -2.1,
    "price_change_percentage_14d": 3.4,
    "price_change_percentage_30d": 5.0,
    "price_change_percentage_60d": -8.0,
    "price_change_percentage_200d": -10.2,
    "price_change_percentage_1y": 1.1,
    "market_cap_change_24h": 28000000000.0,
    "market_cap_change_percentage_24h": 1.5,
    "price_change_24h_in_currency": {"usd": 1400.0},
    "price_change_percentage_1h_in_currency": {"usd": 0.2},
    "price_change_percentage_24h_in_currency": {"usd": 1.5},
    "price_change_percentage_7d_in_currency": {"usd": -2.1},
    "price_change_percentage_14d_in_currency": {"usd": 3.4},
    "price_change_percentage_30d_in_currency": {"usd": 5.0},
    "price_change_percentage_60d_in_currency": {"usd": -8.0},
    "price_change_percentage_200d_in_currency": {"usd": -10.2},
    "price_change_percentage_1y_in_currency": {"usd": 1.1},
    "market_cap_change_24h_in_currency": {"usd": 28000000000.0},
    "market_cap_change_percentage_24h_in_currency": {"usd": 1.5},
    "max_supply": 21000000.0,
    "max_supply_infinite": false,
    "outstanding_supply": null,
    "outstanding_token_value": null,
    "last_updated": "2026-12-28T09:30:00.000Z",
    "sparkline_1h": null,
    "sparkline_7d": null
  },
  "community_data": {
    "facebook_likes": null,
    "reddit_average_posts_48h": null,
    "reddit_average_comments_48h": null,
    "reddit_subscribers": 0,
    "reddit_accounts_active_48h": null,
    "telegram_channel_user_count": null
  },
  "developer_data": {
    "forks": 38000,
    "stars": 87000,
    "subscribers": 4000,
    "total_issues": 8200,
    "closed_issues": 7600,
    "pull_requests_merged": 12000,
    "pull_request_contributors": 900,
    "code_additions_deletions_4_weeks": {"additions": 1500, "deletions": -950},
    "commit_count_4_weeks": 110,
    "last_4_weeks_commit_activity_series": [4, 6, 0, 9]
  },
  "ico_data": null,
  "status_updates": [],
  "last_updated": "2026-12-28T09:30:00.000Z",
  "tickers": null,
  "rwas": [],
  "total_treasury_holdings": null
}
```

### `fetch_candles`

Returns `list[Candle]`, in the order CoinGecko sends them. Empty when CoinGecko has no prices for the coin.

```json
[
  {
    "timestamp_unix_milliseconds": 1798416000000,
    "open_price": 94200.0,
    "high_price": 95100.0,
    "low_price": 94050.0,
    "close_price": 95000.0
  }
]
```

### `fetch_coin_tickers`

Returns `CoinTickers`, one page of the pairs that trade the coin.

```json
{
  "name": "Bitcoin",
  "tickers": [
    {
      "base": "BTC",
      "target": "USDT",
      "market": {
        "name": "Example Exchange",
        "identifier": "example_exchange",
        "has_trading_incentive": false,
        "logo": "https://example.org/exchange.png"
      },
      "last": 95010.0,
      "volume": 12000.0,
      "converted_last": {"btc": 1.0, "eth": 29.5, "usd": 95000.0},
      "converted_volume": {"btc": 12000.0, "eth": 354000.0, "usd": 1140000000.0},
      "trust_score": null,
      "bid_ask_spread_percentage": 0.01,
      "timestamp": "2026-12-28T09:29:00+00:00",
      "last_traded_at": "2026-12-28T09:29:00+00:00",
      "last_fetch_at": "2026-12-28T09:29:30+00:00",
      "is_anomaly": false,
      "is_stale": false,
      "trade_url": "https://example.org/trade/BTC_USDT",
      "token_info_url": null,
      "coin_id": "bitcoin",
      "target_coin_id": "tether",
      "coin_mcap_usd": 1900000000000.0,
      "trust_rank": 1
    }
  ]
}
```

### `fetch_coin_news`

Returns `list[NewsArticle]`. CoinGecko sends general news when a coin has none of its own, like the second article here.
[`fetch_news`](#fetch_news) leaves that out.

```json
[
  {
    "title": "Bitcoin climbs above $95,000",
    "authors": "Example Author",
    "thumb_1x": null,
    "thumb_2x": "https://example.org/bitcoin-climbs.png",
    "news_site": "Example News",
    "url": "https://example.org/bitcoin-climbs",
    "updated_at": "2026-12-28T09:30:00.000Z",
    "crawled_at": "2026-12-28T09:30:00.000Z"
  },
  {
    "title": "Stocks open higher",
    "authors": "Example Author",
    "thumb_1x": null,
    "thumb_2x": "https://example.org/stocks-open.png",
    "news_site": "Example News",
    "url": "https://example.org/stocks-open",
    "updated_at": "2026-12-28T09:30:00.000Z",
    "crawled_at": "2026-12-28T09:30:00.000Z"
  }
]
```

### `fetch_news_feed`

Returns `NewsFeed`, the general news with the coins each article is about.

```json
{
  "data": [
    {
      "id": 1,
      "title": "Bitcoin climbs above $95,000",
      "description": "The price rose for a third day.",
      "locale": "en",
      "author": "Example Author",
      "url": "https://example.org/bitcoin-climbs",
      "crawled_at": 1798450200,
      "created_at": 1798450200,
      "updated_at": 1798450200,
      "news_site": "Example News",
      "thumb_2x": "https://example.org/bitcoin-climbs.png",
      "coins": [
        {
          "id": "bitcoin",
          "crypto_symbol": "BTC",
          "image": "https://example.org/bitcoin.png",
          "price_change_percentage_24h": "1.5"
        }
      ]
    }
  ],
  "count": 1,
  "page": 1
}
```

### `fetch_coins_by_id`

Returns `list[Coin]`. An id CoinGecko doesn't know is left out.

```json
[
  {"id": "bitcoin", "symbol": "btc", "name": "Bitcoin"}
]
```

### `fetch_exchange_rates`

Returns `dict[str, ExchangeRate]`, the value of one bitcoin in each currency. In Python `type` is `rate_type`.

```json
{
  "usd": {"name": "US Dollar", "unit": "$", "value": 95000.0, "type": "fiat"},
  "eth": {"name": "Ether", "unit": "ETH", "value": 29.5, "type": "crypto"}
}
```

### `fetch_coin_categories`

Returns `list[CoinCategory]`.

```json
[
  {"category_id": "layer-1", "name": "Layer 1 (L1)"}
]
```

### `fetch_tokenomics_allocation`

Returns `TokenomicsAllocation`. `y` is the size of the slice.

```json
{
  "total_supply": 1000000000.0,
  "total_unlocked_amount": 600000000.0,
  "total_locked_amount": 400000000.0,
  "total_tbd_locked_amount": 0.0,
  "last_updated_at": "2026-12-28T09:30:00.000Z",
  "allocations": [{"name": "Community", "y": 60.0}, {"name": "Team", "y": 40.0}]
}
```

### `fetch_tokenomics_emissions`

Returns `list[TokenomicsEmissionsSeries]`, one series per kind of emission.

```json
[
  {
    "name": "Mining Rewards",
    "data": [
      {
        "timestamp_unix_milliseconds": 1798416000000,
        "supply_amount": 450.0,
        "value_in_currency": 42750000.0
      }
    ]
  }
]
```

### `fetch_tokenomics_financials`

Returns `list[TokenomicsFinancialsSeries]`, one series per figure.

```json
[
  {"name": "Fees", "data": [{"timestamp_unix_milliseconds": 1798416000000, "value_in_currency": 510000.0}]}
]
```

### `fetch_rwa`

Returns `RWA`, a real-world asset such as a stock.

```json
{
  "id": "sandisk",
  "symbol": "sndk",
  "name": "Sandisk",
  "asset_type": "stock",
  "image": {"thumb": "https://example.org/sandisk.png"},
  "web_slug": "sandisk",
  "last_updated": "2026-12-28T09:30:00.000Z"
}
```

### `fetch_derivatives_exchange`

Returns `DerivativesExchange`. `tickers` is only asked for with `include_tickers="unexpired"`.

```json
{
  "name": "Aster",
  "open_interest_btc": 25000.0,
  "trade_volume_24h_btc": "60000.0",
  "number_of_perpetual_pairs": 300,
  "number_of_futures_pairs": 0,
  "image": "https://example.org/aster.png",
  "year_established": null,
  "country": null,
  "description": "",
  "url": "https://example.org/aster",
  "tickers": [
    {
      "symbol": "BTCUSDT",
      "base": "BTC",
      "target": "USDT",
      "coin_id": "bitcoin",
      "target_coin_id": "tether",
      "rwa_id": null,
      "trade_url": "https://example.org/aster/BTCUSDT",
      "contract_type": "perpetual",
      "last": 95020.0,
      "h24_percentage_change": 1.5,
      "index": 95000.0,
      "index_basis_percentage": 0.02,
      "bid_ask_spread": 0.01,
      "funding_rate": 0.01,
      "open_interest_usd": 900000000.0,
      "h24_volume": 21000.0,
      "converted_volume": {"btc": "21000.0", "usd": "1995000000.0"},
      "converted_last": {"btc": "1.0", "usd": "95000.0"},
      "last_traded": 1798450200,
      "expired_at": null,
      "base_image": {"thumb": "https://example.org/bitcoin.png"}
    }
  ]
}
```

## CoinService

### `find_coin`

Returns `Coin`, or `None` when nothing fits. A coin found in `top_coins` or by the search endpoint also has the fields of
`CoinLite` or `SearchCoin`.

```json
{
  "id": "bitcoin",
  "symbol": "btc",
  "name": "Bitcoin"
}
```

### `fetch_price_summary`

Returns `CoinPriceSummary`, or `None` when CoinGecko has no price in that currency.

```json
{
  "coin_id": "bitcoin",
  "symbol": "btc",
  "name": "Bitcoin",
  "vs_currency": "usd",
  "current_price": 95000.0,
  "price_change_percentage_1h": 0.2,
  "price_change_percentage_24h": 1.5,
  "price_change_percentage_7d": -2.1,
  "high_24h": 95800.0,
  "low_24h": 93100.0,
  "market_cap": 1900000000000.0,
  "market_cap_rank": 1,
  "total_volume": 42000000000.0,
  "fully_diluted_valuation": 1995000000000.0,
  "ath": 126000.0,
  "ath_change_percentage": -24.6,
  "atl": 67.81,
  "total_supply": 20000000.0,
  "max_supply": 21000000.0,
  "circulating_supply": 20000000.0,
  "last_updated": "2026-12-28T09:30:00.000Z"
}
```

### `fetch_news`

Returns `list[NewsArticle]`, only the articles about the coin.

```json
[
  {
    "title": "Bitcoin climbs above $95,000",
    "authors": "Example Author",
    "thumb_1x": null,
    "thumb_2x": "https://example.org/bitcoin-climbs.png",
    "news_site": "Example News",
    "url": "https://example.org/bitcoin-climbs",
    "updated_at": "2026-12-28T09:30:00.000Z",
    "crawled_at": "2026-12-28T09:30:00.000Z"
  }
]
```

### `names_coin`

Returns `bool`: whether a title names the coin.

```json
true
```

## Methods that return the same as another one

| Method | Same as | What it is |
|---|---|---|
| `select_similar_coins` | [`fetch_market_coins`](#fetch_market_coins) | The step of `find_coin` that handles typos |
| `select_own_articles` | [`fetch_news`](#fetch_news) | The step of `fetch_news` that drops other news |

`fetch_reply` returns the raw bytes of a reply. The other client methods build on it.

## Commands

With `--json` a command prints the JSON of one method. `cg btc` is short for `cg price btc`.

| Command | Prints |
|---|---|
| `cg price btc --json` | [`fetch_price_summary`](#fetch_price_summary) |
| `cg coins --json` | [`fetch_market_coins`](#fetch_market_coins) |
| `cg coin btc --json` | [`fetch_coin`](#fetch_coin) |
| `cg chart btc --json` | [`fetch_candles`](#fetch_candles) |
| `cg markets btc --json` | [`fetch_coin_tickers`](#fetch_coin_tickers) |
| `cg news btc --json` | [`fetch_news`](#fetch_news) |
| `cg search bitcoin --json` | [`search`](#search) |
| `cg global --json` | [`cg global`](#cg-global), the only one with something around it |

### `cg global`

Prints [`fetch_global_market_data`](#fetch_global_market_data) inside `data`.

```json
{
  "data": {
    "active_cryptocurrencies": 17500,
    "upcoming_icos": 0,
    "ongoing_icos": 49,
    "ended_icos": 3376,
    "markets": 1450,
    "total_market_cap": {"usd": 3200000000000.0, "eur": 2700000000000.0},
    "total_volume": {"usd": 110000000000.0, "eur": 94000000000.0},
    "market_cap_percentage": {"btc": 59.4, "eth": 11.6},
    "market_cap_change_percentage_24h_usd": 1.2,
    "volume_change_percentage_24h_usd": -3.5,
    "fear_and_greed_index": {"value": 28, "sentiment": "extreme_fear"},
    "updated_at": 1798450200
  }
}
```
