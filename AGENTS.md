# AGENTS.md

Read [`ARCHITECTURE.md`](ARCHITECTURE.md) first. This file lists where this client deliberately
differs from `7331/python-backend-template`.

- The importable package is `coingecko_mobile_api`, not the template's `app`: a library installed
  into another project cannot own the name `app`. The `cg`/`coingecko` console scripts
  are unchanged.
- This is a **client**, not a service: no FastAPI app, no uvicorn, no Docker, no deploy, no
  Postgres, no passkey accounts, no middlewares, no OpenAPI dump. The process entry points are the
  `cg` / `coingecko` console scripts (`run_command_line` in `backend/coingecko_mobile_api/cli.py`), which run each
  command on uvloop.
- The API is the contract. Every method in `coingecko_mobile_api/client.py` maps to one
  mobile-API endpoint and every model in `models.py` maps to one wire shape with the **exact
  wire field names** (`by_alias=True` round-trips; `rate_type` aliases the wire's `type`). Two exceptions: a reply that
  only wraps one value (`global`, `exchange_rates`, `tokenomics/allocation`) is unwrapped by the client (`cg global
  --json` wraps it again), and `coins/markets` keeps only the `Coin` fields, because the lookup reads nothing else. Fields the
  request flags drop (`tickers=false`) are optional and `None`; fields observed `null` on tail coins
  (`CurrencyMap` values) are typed nullable. No invented fields: `/api/v3/coin_insights` returned
  `[]` for every coin and locale tried on 2026-11-09, so its items stay plain JSON
  until the API ships one.
- Endpoint behaviour verified live on 2026-11-09, not assumed from the public docs: `coins_lite`
  needs `vs_currency` and `category_id` (422/404 without), `per_page` caps silently at 300, unknown
  `order` values fall back to `market_cap_desc`, tokenomics `duration` accepts `m1|m3|m6|y1`.
  Ticker `type` accepts `spot` and `perpetuals` on `/api/mobile/coins/{id}/tickers` (verified
  2026-11-14; the v3 `tickers_v2` path 301s to it). The mobile `/api/mobile/search` is not fuzzy (`bitcvoin` →
  `[]`), which is why `CoinService.find_coin` compares spellings with the top 300 coins itself and
  uses the search endpoint for coins outside them. `cg` keeps those 300 on disk (`COINGECKO_LOOKUP_*`).
- The ticker `type` and `order` enums in `enums.py` are the closed sets the API rejects on; extend
  them only after a live request proves a new value.
- Verified live on 2026-11-14: the mobile host also serves public v3 paths without a key.
  `/api/v3/coins/markets?ids=` takes several exact coin ids in one call, `/api/v3/rwas/{id}` gives a
  tokenized stock or ETF's name and `asset_type`, and
  `/api/v3/derivatives/exchanges/{id}?include_tickers=unexpired` lists every perpetual pair of a
  venue with CoinGecko's own `coin_id` or `rwa_id`, funding rate, open interest and index basis.
  A pair's `expired_at` is a Unix time in seconds, or `null` for a perpetual (verified 2026-12-28).
  `/api/v3/coins/top_gainers_losers` is 401 (paid plans only). About 60 requests in two minutes
  from one address starts returning 429.
- `/api/v3/news/{coin_id}` answers with the general feed when a coin has no news of its own, and
  `/api/v3/news` is that general feed with the coins each article is tagged with (20 articles a
  page, `per_page` ignored). `CoinService` keeps only the articles that are the coin's own: tagged with the coin in the
  feed, or naming the coin (its name, or its symbol of three letters or more in capitals) in the
  title. Comparing the two lists is not enough: the feed is a selection, not every article, and it
  lags the coin endpoint by minutes (measured 2026-11-14). A coin named after a common word still
  collects stray headlines, as CoinGecko's own tags do (`could`, `4`).
  `cg news <coin>` prints those; `fetch_news_feed` returns the feed.
- A coin's detail arrives with `null` for the price-change maps longer than its age, and with
  `null` links and `country_origin` on tokenized stocks, so those fields are optional, and so is a commit history
  (`null` for `tac`, 2026-12-28); 16 of 19
  young coins and stock tokens failed validation before 2026-11-14.
- The resolver prefers certainty over a guess: an exact id, symbol or name from the search endpoint,
  then an exact id through `coins/markets`, come before prefix and fuzzy hits on the top-300 index.
  Before 2026-11-14 `cg coin tac` returned OriginTrail (TRAC). A failing search request raises
  instead of falling back to a fuzzy guess.
- `requires-python` is `>=3.15`: the command line uses `lazy import` (PEP 810), and the one project known to
  install this library runs on 3.15. Only `cli.py` imports lazily; the library modules
  import what they need.
- Ruff runs with every rule except: `D` and `CPY` (no docstring or copyright header is demanded everywhere), `COM812` and
  `E501` (the formatter decides), `TRY003`, `EM101` and `EM102` (a message may stand in its `raise`), `PLR0913` (an
  endpoint has as many keyword parameters as the API), `PLR2004` (a named constant for `1000` explains nothing), and
  `TC001` to `TC003` (they want `if TYPE_CHECKING` blocks, which are banned here). Tests also skip `PT009`, `PT027` and
  `S603`, because they use `unittest` and start the linters.
- Charts are candlesticks from `/api/mobile/coins/{id}/ohlc` (the v3 path 301s to it). Its
  `days` parameter accepts only the values of `ChartDays` (anything else is a 400) and the candle
  step follows the range: 30 minutes for `1`, 4 hours for `7|14|30`, 4 days for `90|180|365|max`.
  A coin nobody trades has an empty list (`everycoin`, 2026-12-28), and `cg chart` says so with exit code 3.
  `coins/candlestick_chart.py` renders the PNG on matplotlib; there is no terminal chart.
- `backend/tests/` runs offline. The end-to-end flows (`uv run --project e2e python e2e/run_flows.py`) run against
  the live API: they need network access and cost about 30 requests.
- `scratch/` holds request captures, probes and scratch output; never committed.
