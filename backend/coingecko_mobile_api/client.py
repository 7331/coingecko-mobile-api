from typing import Final, Literal

import httpx
from pydantic import JsonValue, TypeAdapter
from pydantic_core import from_json

from coingecko_mobile_api.enums import (
    ChartDays,
    CoinsOrder,
    CoinTickersOrder,
    TickersType,
    TokenomicsDuration,
)
from coingecko_mobile_api.models import (
    RWA,
    Candle,
    Coin,
    CoinCategory,
    CoinLite,
    CoinTickers,
    DerivativesExchange,
    EmissionsPoint,
    ExchangeRate,
    FinancialsPoint,
    FullCoin,
    GlobalMarketData,
    MobileCoinDetail,
    MobileSearchResults,
    NewsArticle,
    NewsFeed,
    TickerPriceData,
    TokenomicsAllocation,
    TokenomicsEmissionsSeries,
    TokenomicsFinancialsSeries,
)

BASE_URL: Final = "https://mobile-api.coingecko.com"
REQUEST_TIMEOUT_SECONDS: Final = 15.0
COIN_MARKETS_PAGE_SIZE: Final = 250


def open_http_client(
    *, base_url: str = BASE_URL, timeout_seconds: float = REQUEST_TIMEOUT_SECONDS
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=base_url,
        headers={
            "User-Agent": "CoinGecko/3.29.1.437 CFNetwork/1331.0.7 Darwin/21.4.0 (iPad iPadOS/15.4)",
            "Accept": "application/json",
        },
        timeout=timeout_seconds,
        follow_redirects=True,
    )


class CoinGeckoClient:
    """One method per CoinGecko endpoint. A failed request raises ``httpx.HTTPError`` and is not sent again."""

    def __init__(self, http_client: httpx.AsyncClient) -> None:
        self.http_client = http_client

    async def send_request(self, path: str, **query: str | float | None) -> httpx.Response:
        http_response = await self.http_client.get(
            path, params={name: value for name, value in query.items() if value is not None}
        )
        return http_response.raise_for_status()

    async def fetch_market_coins(
        self,
        *,
        vs_currency: str,
        category_id: str,
        page: int = 1,
        per_page: int = 50,
        locale: str = "en",
        order: CoinsOrder = CoinsOrder.MARKET_CAP_DESC,
        multiple_currencies: bool = False,
    ) -> list[CoinLite]:
        http_response = await self.send_request(
            "/api/v3/coins_lite",
            vs_currency=vs_currency,
            category_id=category_id,
            page=page,
            per_page=per_page,
            locale=locale,
            order=order,
            multiple_currencies=multiple_currencies,
            mobile_optimised=True,
        )
        return TypeAdapter(list[CoinLite]).validate_json(http_response.content)

    async def fetch_market_coins_full(
        self,
        *,
        vs_currency: str,
        category_id: str,
        page: int = 1,
        per_page: int = 50,
        locale: str = "en",
        order: CoinsOrder = CoinsOrder.MARKET_CAP_DESC,
        multiple_currencies: bool = False,
    ) -> list[FullCoin]:
        http_response = await self.send_request(
            "/api/v3/coins_lite",
            vs_currency=vs_currency,
            category_id=category_id,
            page=page,
            per_page=per_page,
            locale=locale,
            order=order,
            multiple_currencies=multiple_currencies,
        )
        return TypeAdapter(list[FullCoin]).validate_json(http_response.content)

    async def fetch_global_market_data(self, *, vs_currency: str | None = None) -> GlobalMarketData:
        http_response = await self.send_request("/api/v3/global", vs_currency=vs_currency)
        return GlobalMarketData.model_validate(from_json(http_response.content)["data"])

    async def search(self, *, query: str, vs_currency: str, locale: str = "en") -> MobileSearchResults:
        http_response = await self.send_request(
            "/api/mobile/search", query=query, vs_currency=vs_currency, locale=locale
        )
        return MobileSearchResults.model_validate_json(http_response.content)

    async def fetch_coin(
        self,
        *,
        coin_id: str,
        localization: bool = True,
        tickers: bool = True,
        market_data: bool = True,
        community_data: bool = True,
        developer_data: bool = True,
        sparkline: bool = False,
        include_exchange_logo: bool = True,
        include_categories_details: bool = True,
        include_chain_logo: bool = True,
    ) -> MobileCoinDetail:
        http_response = await self.send_request(
            f"/api/mobile/coins/{coin_id}",
            localization=localization,
            tickers=tickers,
            market_data=market_data,
            community_data=community_data,
            developer_data=developer_data,
            sparkline=sparkline,
            include_exchange_logo=include_exchange_logo,
            include_categories_details=include_categories_details,
            include_chain_logo=include_chain_logo,
        )
        return MobileCoinDetail.model_validate_json(http_response.content)

    async def fetch_candles(self, *, coin_id: str, vs_currency: str, days: ChartDays) -> list[Candle]:
        http_response = await self.send_request(f"/api/mobile/coins/{coin_id}/ohlc", vs_currency=vs_currency, days=days)
        return [
            Candle(
                timestamp_unix_milliseconds=timestamp,
                open_price=open_price,
                high_price=high_price,
                low_price=low_price,
                close_price=close_price,
            )
            for timestamp, open_price, high_price, low_price, close_price in from_json(http_response.content)
        ]

    async def fetch_tokenomics_allocation(self, *, coin_id: str) -> TokenomicsAllocation:
        http_response = await self.send_request(f"/api/mobile/coins/{coin_id}/tokenomics/allocation")
        return TokenomicsAllocation.model_validate(from_json(http_response.content)["data"])

    async def fetch_tokenomics_emissions(self, *, coin_id: str, vs_currency: str) -> list[TokenomicsEmissionsSeries]:
        http_response = await self.send_request(
            f"/api/mobile/coins/{coin_id}/tokenomics/emissions", vs_currency=vs_currency
        )
        return [
            TokenomicsEmissionsSeries(
                name=series["name"],
                data=[
                    EmissionsPoint(
                        timestamp_unix_milliseconds=timestamp,
                        supply_amount=supply_amount,
                        value_in_currency=value_in_currency,
                    )
                    for timestamp, supply_amount, value_in_currency in series["data"]
                ],
            )
            for series in from_json(http_response.content)
        ]

    async def fetch_tokenomics_financials(
        self, *, coin_id: str, duration: TokenomicsDuration, vs_currency: str
    ) -> list[TokenomicsFinancialsSeries]:
        http_response = await self.send_request(
            f"/api/mobile/coins/{coin_id}/tokenomics/financials", duration=duration, vs_currency=vs_currency
        )
        return [
            TokenomicsFinancialsSeries(
                name=series["name"],
                data=[
                    FinancialsPoint(timestamp_unix_milliseconds=timestamp, value_in_currency=value_in_currency)
                    for timestamp, value_in_currency in series["data"]
                ],
            )
            for series in from_json(http_response.content)
        ]

    async def fetch_ticker_price_data(
        self, *, ticker_id: int, total_volume_btc: float | None = None
    ) -> TickerPriceData:
        http_response = await self.send_request(
            f"/api/v3/tickers/{ticker_id}/price_data", total_volume_btc=total_volume_btc
        )
        return TickerPriceData.model_validate_json(http_response.content)

    async def fetch_coin_tickers(
        self,
        *,
        coin_id: str,
        exchanges_ids: str = "",
        include_exchange_logo: bool = True,
        order: CoinTickersOrder = CoinTickersOrder.TRUST_SCORE_DESC,
        page: int = 1,
        tickers_type: TickersType = TickersType.SPOT,
    ) -> CoinTickers:
        http_response = await self.send_request(
            f"/api/mobile/coins/{coin_id}/tickers",
            exchanges_ids=exchanges_ids,
            include_exchange_logo=include_exchange_logo,
            order=order,
            page=page,
            type=tickers_type,
        )
        return CoinTickers.model_validate_json(http_response.content)

    async def fetch_exchange_rates(self) -> dict[str, ExchangeRate]:
        http_response = await self.send_request("/api/v3/exchange_rates")
        return TypeAdapter(dict[str, ExchangeRate]).validate_python(from_json(http_response.content)["rates"])

    async def fetch_coin_insights(
        self, *, api_symbol: str, locale: str = "en", page: int = 1, per_page: int = 10
    ) -> list[dict[str, JsonValue]]:
        """The endpoint has answered with an empty list for every coin so far, so its items have no model yet."""
        http_response = await self.send_request(
            "/api/v3/coin_insights", api_symbol=api_symbol, locale=locale, page=page, per_page=per_page
        )
        return TypeAdapter(list[dict[str, JsonValue]]).validate_json(http_response.content)

    async def fetch_coin_news(
        self, *, coin_id: str, page: int = 1, per_page: int = 10, locale: str = "en"
    ) -> list[NewsArticle]:
        """CoinGecko sends general news when a coin has none of its own. ``CoinService`` keeps only the coin's."""
        http_response = await self.send_request(f"/api/v3/news/{coin_id}", page=page, per_page=per_page, locale=locale)
        return TypeAdapter(list[NewsArticle]).validate_json(http_response.content)

    async def fetch_news_feed(self, *, page: int = 1, locale: str = "en") -> NewsFeed:
        http_response = await self.send_request("/api/v3/news", page=page, locale=locale)
        return NewsFeed.model_validate_json(http_response.content)

    async def fetch_coins_by_id(self, *, coin_ids: list[str]) -> list[Coin]:
        """An id CoinGecko doesn't know is left out of the answer. The endpoint insists on a currency."""
        http_response = await self.send_request(
            "/api/v3/coins/markets", vs_currency="usd", ids=",".join(coin_ids), per_page=COIN_MARKETS_PAGE_SIZE
        )
        return TypeAdapter(list[Coin]).validate_json(http_response.content)

    async def fetch_rwa(self, *, rwa_id: str) -> RWA:
        http_response = await self.send_request(f"/api/v3/rwas/{rwa_id}")
        return RWA.model_validate_json(http_response.content)

    async def fetch_derivatives_exchange(
        self, *, exchange_id: str, include_tickers: Literal["unexpired"] | None = None
    ) -> DerivativesExchange:
        http_response = await self.send_request(
            f"/api/v3/derivatives/exchanges/{exchange_id}", include_tickers=include_tickers
        )
        return DerivativesExchange.model_validate_json(http_response.content)

    async def fetch_coin_categories(self) -> list[CoinCategory]:
        http_response = await self.send_request("/api/v3/coins/categories/list")
        return TypeAdapter(list[CoinCategory]).validate_json(http_response.content)
