from pydantic import BaseModel, ConfigDict, Field, JsonValue

type CurrencyMap = dict[str, float | None]


class CoinGeckoModel(BaseModel):
    model_config = ConfigDict(validate_by_name=True, extra="ignore")


class Coin(CoinGeckoModel):
    id: str
    symbol: str
    name: str


class ImageLinks(CoinGeckoModel):
    thumb: str
    small: str
    large: str


class CurrencyTriple(CoinGeckoModel):
    btc: float | None = None
    eth: float | None = None
    usd: float | None = None


class CoinLiteMarketData(CoinGeckoModel):
    current_price: CurrencyMap
    market_cap: CurrencyMap
    total_volume: CurrencyMap
    liquidity: CurrencyMap
    high_24h: CurrencyMap
    low_24h: CurrencyMap
    price_change_24h_in_currency: CurrencyMap
    price_change_percentage_1h_in_currency: CurrencyMap
    price_change_percentage_24h_in_currency: CurrencyMap
    price_change_percentage_7d_in_currency: CurrencyMap
    price_change_percentage_14d_in_currency: CurrencyMap
    price_change_percentage_30d_in_currency: CurrencyMap
    market_cap_change_24h_in_currency: CurrencyMap
    market_cap_change_percentage_24h_in_currency: CurrencyMap
    market_cap_rank: int
    market_cap_rank_with_rehypothecated: int


class CoinLite(Coin):
    web_slug: str
    image: ImageLinks
    market_data: CoinLiteMarketData
    localization: dict[str, str]


class FullCoin(Coin):
    asset_platform_id: int | None = None
    contract_address: str
    description: dict[str, str]
    image: ImageLinks
    last_updated: str
    localization: dict[str, str]
    market_data: FullCoinMarketData
    public_notice: str | None = None


class ROIData(CoinGeckoModel):
    times: float
    percentage: float
    currency: str


class MarketData(CoinGeckoModel):
    current_price: CurrencyMap
    roi: ROIData | None = None
    ath: CurrencyMap
    ath_change_percentage: CurrencyMap
    ath_date: dict[str, str]
    atl: CurrencyMap
    atl_change_percentage: CurrencyMap
    atl_date: dict[str, str]
    market_cap: CurrencyMap
    market_cap_rank: int | None = None
    fully_diluted_valuation: CurrencyMap
    total_volume: CurrencyMap
    high_24h: CurrencyMap
    low_24h: CurrencyMap
    total_supply: float | None = None
    circulating_supply: float | None = None


class CoinMarketData(MarketData):
    total_value_locked: CurrencyMap | float | None = None
    mcap_to_tvl_ratio: float | None = None
    fdv_to_tvl_ratio: float | None = None
    market_cap_fdv_ratio: float | None = None
    price_change_24h: float | None = None
    price_change_percentage_24h: float | None = None
    price_change_percentage_7d: float | None = None
    price_change_percentage_14d: float | None = None
    price_change_percentage_30d: float | None = None
    price_change_percentage_60d: float | None = None
    price_change_percentage_200d: float | None = None
    price_change_percentage_1y: float | None = None
    market_cap_change_24h: float | None = None
    market_cap_change_percentage_24h: float | None = None
    price_change_24h_in_currency: CurrencyMap | None = None
    price_change_percentage_1h_in_currency: CurrencyMap | None = None
    price_change_percentage_24h_in_currency: CurrencyMap | None = None
    price_change_percentage_7d_in_currency: CurrencyMap | None = None
    price_change_percentage_14d_in_currency: CurrencyMap | None = None
    price_change_percentage_30d_in_currency: CurrencyMap | None = None
    price_change_percentage_60d_in_currency: CurrencyMap | None = None
    price_change_percentage_200d_in_currency: CurrencyMap | None = None
    price_change_percentage_1y_in_currency: CurrencyMap | None = None
    market_cap_change_24h_in_currency: CurrencyMap | None = None
    market_cap_change_percentage_24h_in_currency: CurrencyMap | None = None
    max_supply: float | None = None
    max_supply_infinite: bool | None = None
    outstanding_supply: float | None = None
    outstanding_token_value: CurrencyMap | float | None = None
    last_updated: str | None = None
    sparkline_1h: dict[str, list[float]] | None = None
    sparkline_7d: dict[str, list[float]] | None = None


class FullCoinMarketData(MarketData):
    price_change_24h_in_currency: CurrencyMap
    price_change_percentage_1h_in_currency: CurrencyMap
    price_change_percentage_24h_in_currency: CurrencyMap
    price_change_percentage_7d_in_currency: CurrencyMap
    price_change_percentage_14d_in_currency: CurrencyMap
    price_change_percentage_30d_in_currency: CurrencyMap
    price_change_percentage_60d_in_currency: CurrencyMap
    price_change_percentage_200d_in_currency: CurrencyMap
    price_change_percentage_1y_in_currency: CurrencyMap
    market_cap_change_24h_in_currency: CurrencyMap
    market_cap_change_percentage_24h_in_currency: CurrencyMap
    market_cap_rank_with_rehypothecated: int | None = None


class CoinLinksRepos(CoinGeckoModel):
    github: list[str]
    bitbucket: list[str]


class CoinLinks(CoinGeckoModel):
    homepage: list[str]
    whitepaper: str | None = None
    blockchain_site: list[str]
    official_forum_url: list[str]
    chat_url: list[str]
    announcement_url: list[str]
    snapshot_url: str | None = None
    twitter_screen_name: str | None = None
    facebook_username: str | None = None
    bitcointalk_thread_identifier: int | None = None
    telegram_channel_identifier: str | None = None
    subreddit_url: str | None = None
    repos_url: CoinLinksRepos


class CommunityData(CoinGeckoModel):
    facebook_likes: int | None = None
    reddit_average_posts_48h: float | None = None
    reddit_average_comments_48h: float | None = None
    reddit_subscribers: int | None = None
    reddit_accounts_active_48h: int | None = None
    telegram_channel_user_count: int | None = None


class CodeAdditionsDeletions4Weeks(CoinGeckoModel):
    additions: int | None = None
    deletions: int | None = None


class DeveloperData(CoinGeckoModel):
    forks: int | None = None
    stars: int | None = None
    subscribers: int | None = None
    total_issues: int | None = None
    closed_issues: int | None = None
    pull_requests_merged: int | None = None
    pull_request_contributors: int | None = None
    code_additions_deletions_4_weeks: CodeAdditionsDeletions4Weeks | None = None
    commit_count_4_weeks: int | None = None
    last_4_weeks_commit_activity_series: list[int] | None = None


class ICOData(CoinGeckoModel):
    ico_start_date: str | None = None
    ico_end_date: str | None = None
    short_desc: str | None = None
    description: str | None = None
    links: dict[str, str] = {}
    softcap_currency: str | None = None
    hardcap_currency: str | None = None
    total_raised_currency: str | None = None
    softcap_amount: float | None = None
    hardcap_amount: float | None = None
    total_raised: float | None = None
    quote_pre_sale_currency: str | None = None
    base_pre_sale_amount: float | None = None
    quote_pre_sale_amount: float | None = None
    quote_public_sale_currency: str | None = None
    base_public_sale_amount: float | None = None
    quote_public_sale_amount: float | None = None
    accepting_currencies: str | None = None
    country_origin: str | None = None
    pre_sale_start_date: str | None = None
    pre_sale_end_date: str | None = None
    whitelist_url: str | None = None
    whitelist_start_date: str | None = None
    whitelist_end_date: str | None = None


class TickerMarket(CoinGeckoModel):
    name: str
    identifier: str
    has_trading_incentive: bool | None = None
    logo: str | None = None


class Ticker(CoinGeckoModel):
    base: str
    target: str
    market: TickerMarket
    last: float | None = None
    volume: float | None = None
    converted_last: CurrencyTriple
    converted_volume: CurrencyTriple
    trust_score: str | None = None
    bid_ask_spread_percentage: float | None = None
    timestamp: str
    last_traded_at: str
    last_fetch_at: str
    is_anomaly: bool
    is_stale: bool
    trade_url: str | None = None
    token_info_url: str | None = None
    coin_id: str | None = None
    target_coin_id: str | None = None
    coin_mcap_usd: float | None = None
    trust_rank: int | None = None


class CoinCategoryDetail(CoinGeckoModel):
    id: str
    name: str


class DetailPlatform(CoinGeckoModel):
    decimal_place: int | None = None
    contract_address: str | None = None
    logo: str | None = None


class MobileCoinDetail(Coin):
    web_slug: str
    asset_platform_id: str | None = None
    platforms: dict[str, str]
    detail_platforms: dict[str, DetailPlatform]
    block_time_in_minutes: int | None = None
    hashing_algorithm: str | None = None
    categories: list[str]
    categories_details: list[CoinCategoryDetail] | None = None
    preview_listing: bool
    public_notice: str | None = None
    additional_notices: list[str]
    localization: dict[str, str] | None = None
    description: dict[str, str]
    links: CoinLinks
    image: ImageLinks
    country_origin: str | None = None
    genesis_date: str | None = None
    listing_price: float | None = None
    listing_currency: str | None = None
    listing_timestamp: str | None = None
    listing_source: str | None = None
    listing_source_url: str | None = None
    has_supply_breakdown: bool
    sentiment_votes_up_percentage: float | None = None
    sentiment_votes_down_percentage: float | None = None
    watchlist_portfolio_users: int | None = None
    market_cap_rank: int | None = None
    market_data: CoinMarketData | None = None
    community_data: CommunityData | None = None
    developer_data: DeveloperData | None = None
    ico_data: ICOData | None = None
    status_updates: list[JsonValue]
    last_updated: str | None = None
    tickers: list[Ticker] | None = None
    rwas: list[JsonValue]
    total_treasury_holdings: float | None = None


class FearAndGreedIndex(CoinGeckoModel):
    value: int
    sentiment: str


class GlobalMarketData(CoinGeckoModel):
    active_cryptocurrencies: int
    upcoming_icos: int
    ongoing_icos: int
    ended_icos: int
    markets: int
    total_market_cap: CurrencyMap
    total_volume: CurrencyMap
    market_cap_percentage: CurrencyMap
    market_cap_change_percentage_24h_usd: float
    volume_change_percentage_24h_usd: float
    fear_and_greed_index: FearAndGreedIndex
    updated_at: int


class SearchCoinData(CoinGeckoModel):
    price: float | None = None
    price_btc: float | None = None
    price_change_percentage_24h: float | None = None
    coin_id: int | None = None


class SearchCoin(Coin):
    thumb: str
    market_cap_rank: int | None = None
    data: SearchCoinData


class SearchRWAData(CoinGeckoModel):
    benchmark_price: float | None = None
    spot_price: float | None = None
    price_change_percentage_24h: float | None = None


class SearchRWA(CoinGeckoModel):
    thumb: str
    name: str
    symbol: str
    market_cap_rank: int | None = None
    id: str
    data: SearchRWAData


class NFTContractSearchData(CoinGeckoModel):
    native_currency_symbol: str | None = None
    floor_price_in_native_currency: str | None = None
    floor_price_24h_percentage_change: str | None = None


class NFTContractSearchResult(CoinGeckoModel):
    thumb: str
    name: str
    symbol: str
    id: str
    data: NFTContractSearchData


class SearchMarket(CoinGeckoModel):
    thumb: str
    name: str
    id: str
    market_type: str


class SearchCategory(CoinGeckoModel):
    name: str
    id: int
    slug: str
    top_3_coins_images: list[str]


class MobileSearchResults(CoinGeckoModel):
    coins: list[SearchCoin]
    rwas: list[SearchRWA]
    nft_contracts: list[NFTContractSearchResult] = Field(alias="nftContracts")
    markets: list[SearchMarket]
    categories: list[SearchCategory]


class Candle(CoinGeckoModel):
    timestamp_unix_milliseconds: int
    open_price: float
    high_price: float
    low_price: float
    close_price: float


class TokenomicsSlice(CoinGeckoModel):
    name: str
    y: float


class TokenomicsAllocation(CoinGeckoModel):
    total_supply: float
    total_unlocked_amount: float
    total_locked_amount: float
    total_tbd_locked_amount: float
    last_updated_at: str
    allocations: list[TokenomicsSlice]


class EmissionsPoint(CoinGeckoModel):
    timestamp_unix_milliseconds: int
    supply_amount: float
    value_in_currency: float


class TokenomicsEmissionsSeries(CoinGeckoModel):
    name: str
    data: list[EmissionsPoint]


class FinancialsPoint(CoinGeckoModel):
    timestamp_unix_milliseconds: int
    value_in_currency: float


class TokenomicsFinancialsSeries(CoinGeckoModel):
    name: str
    data: list[FinancialsPoint]


class TickerPriceData(CoinGeckoModel):
    id: int
    converted_last: dict[str, str]
    bid_ask_spread: float | None = None
    upper_depth: float | None = None
    lower_depth: float | None = None
    converted_volume: dict[str, str]
    volume_percentage: float | None = None
    timestamp: str
    last_updated: str
    trust_score: str | None = None
    market_name: str
    last: str
    volume: str
    market_identifier: str
    centralized: bool


class CoinTickers(CoinGeckoModel):
    name: str
    tickers: list[Ticker]


class ExchangeRate(CoinGeckoModel):
    name: str
    unit: str
    value: float
    rate_type: str = Field(alias="type")


class NewsArticle(CoinGeckoModel):
    title: str
    authors: str
    thumb_1x: str | None = None
    thumb_2x: str | None = None
    news_site: str
    url: str
    updated_at: str
    crawled_at: str


class NewsFeedCoin(CoinGeckoModel):
    id: str
    crypto_symbol: str
    image: str
    price_change_percentage_24h: str | None = None


class NewsFeedArticle(CoinGeckoModel):
    id: int
    title: str
    description: str
    locale: str
    author: str
    url: str
    crawled_at: int
    created_at: int
    updated_at: int
    news_site: str
    thumb_2x: str | None = None
    coins: list[NewsFeedCoin] | None = None


class NewsFeed(CoinGeckoModel):
    data: list[NewsFeedArticle]
    count: int
    page: int


class CoinCategory(CoinGeckoModel):
    category_id: str
    name: str


class RWA(CoinGeckoModel):
    id: str
    symbol: str
    name: str
    asset_type: str
    image: dict[str, str | None]
    web_slug: str
    last_updated: str | None = None


class DerivativesTicker(CoinGeckoModel):
    symbol: str
    base: str
    target: str
    coin_id: str | None = None
    target_coin_id: str | None = None
    rwa_id: str | None = None
    trade_url: str | None = None
    contract_type: str
    last: float | None = None
    h24_percentage_change: float | None = None
    index: float | None = None
    index_basis_percentage: float | None = None
    bid_ask_spread: float | None = None
    funding_rate: float | None = None
    open_interest_usd: float | None = None
    h24_volume: float | None = None
    converted_volume: dict[str, str | None]
    converted_last: dict[str, str | None]
    last_traded: int | None = None
    expired_at: int | None = None
    base_image: dict[str, str | None]


class DerivativesExchange(CoinGeckoModel):
    name: str
    open_interest_btc: float | None = None
    trade_volume_24h_btc: str | None = None
    number_of_perpetual_pairs: int | None = None
    number_of_futures_pairs: int | None = None
    image: str | None = None
    year_established: int | None = None
    country: str | None = None
    description: str | None = None
    url: str | None = None
    tickers: list[DerivativesTicker] | None = None


class CoinPriceSummary(CoinGeckoModel):
    coin_id: str
    symbol: str
    name: str
    vs_currency: str
    current_price: float | None
    price_change_percentage_1h: float | None = None
    price_change_percentage_24h: float | None = None
    price_change_percentage_7d: float | None = None
    high_24h: float | None = None
    low_24h: float | None = None
    market_cap: float | None = None
    market_cap_rank: int | None = None
    total_volume: float | None = None
    fully_diluted_valuation: float | None = None
    ath: float | None = None
    ath_change_percentage: float | None = None
    atl: float | None = None
    total_supply: float | None = None
    max_supply: float | None = None
    circulating_supply: float | None = None
    last_updated: str | None = None
