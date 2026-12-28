from typing import override
from unittest import IsolatedAsyncioTestCase

import httpx
from pydantic_core import to_json

from coingecko_mobile_api.client import BASE_URL, CoinGeckoClient
from coingecko_mobile_api.coins.service import CoinService
from coingecko_mobile_api.enums import ChartDays
from coingecko_mobile_api.models import Coin, CoinLite, CoinLiteMarketData, DeveloperData

EMPTY_SEARCH = {"coins": [], "rwas": [], "nftContracts": [], "markets": [], "categories": []}
TAC_SEARCH = {**EMPTY_SEARCH, "coins": [{"id": "tac", "symbol": "TAC", "name": "TAC", "thumb": "", "data": {}}]}
ARTICLE = {"authors": "", "news_site": "Site", "updated_at": "2026-12-28", "crawled_at": "2026-12-28"}
FEED_ARTICLE = {
    "id": 1,
    "title": "Markets today",
    "description": "",
    "locale": "en",
    "author": "",
    "url": "https://example.org/tagged",
    "crawled_at": 1,
    "created_at": 1,
    "updated_at": 1,
    "news_site": "Site",
    "thumb_2x": None,
    "coins": [{"id": "tac", "crypto_symbol": "TAC", "image": ""}],
}


class CoinsTest(IsolatedAsyncioTestCase):
    """Hand-built CoinGecko replies, so no test needs the network."""

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.requested_paths.append(request.url.path)
        status, reply = self.replies[request.url.path]
        return httpx.Response(status, content=to_json(reply))

    @override
    async def asyncSetUp(self) -> None:
        self.requested_paths: list[str] = []
        self.replies: dict[str, tuple[int, object]] = {
            "/api/mobile/search": (200, EMPTY_SEARCH),
            "/api/v3/coins/markets": (200, []),
        }
        http_client = httpx.AsyncClient(base_url=BASE_URL, transport=httpx.MockTransport(self.answer))
        self.addAsyncCleanup(http_client.aclose)
        self.client = CoinGeckoClient(http_client)
        self.top_coins = [
            self.build_top_coin("origintrail", symbol="trac", name="OriginTrail", rank=200),
            self.build_top_coin("bitcoin", symbol="btc", name="Bitcoin", rank=1),
        ]

    async def find_coin_id(self, query: str) -> str | None:
        coin = await CoinService(self.client).find_coin(query, top_coins=self.top_coins)
        return coin.id if coin else None

    def build_top_coin(self, coin_id: str, *, symbol: str, name: str, rank: int) -> CoinLite:
        market_data = {
            field: rank if field.startswith("market_cap_rank") else {} for field in CoinLiteMarketData.model_fields
        }
        return CoinLite.model_validate(
            {
                "id": coin_id,
                "web_slug": coin_id,
                "symbol": symbol,
                "name": name,
                "image": {"thumb": "", "small": "", "large": ""},
                "market_data": market_data,
                "localization": {},
            }
        )

    async def test_a_top_coin_needs_no_request(self) -> None:
        for query in ("bitcoin", " BTC ", "Bitcoin"):
            self.assertEqual(await self.find_coin_id(query), "bitcoin")
        self.assertEqual(self.requested_paths, [])

    async def test_an_exact_search_hit_beats_a_similar_top_coin(self) -> None:
        self.replies["/api/mobile/search"] = (200, TAC_SEARCH)
        self.assertEqual(await self.find_coin_id("tac"), "tac")

    async def test_a_typo_finds_the_top_coin(self) -> None:
        self.assertEqual(await self.find_coin_id("bitcvoin"), "bitcoin")

    async def test_an_unknown_or_empty_query_finds_nothing(self) -> None:
        self.assertIsNone(await self.find_coin_id("zzzzqqqq"))
        self.assertIsNone(await self.find_coin_id("  "))

    async def test_a_failed_request_raises_and_is_sent_once(self) -> None:
        self.replies["/api/mobile/search"] = (429, {})
        with self.assertRaises(httpx.HTTPStatusError):
            await self.find_coin_id("tac")
        self.assertEqual(self.requested_paths, ["/api/mobile/search"])

    async def test_news_keeps_only_the_articles_about_the_coin(self) -> None:
        titles_by_url = {
            "https://example.org/tagged": "Markets today",
            "https://example.org/named": "TAC rises",
            "https://example.org/other": "How to attack a problem",
        }
        self.replies["/api/v3/news/tac"] = (
            200,
            [{**ARTICLE, "url": url, "title": title} for url, title in titles_by_url.items()],
        )
        self.replies["/api/v3/news"] = (200, {"data": [FEED_ARTICLE], "count": 1, "page": 1})
        articles = await CoinService(self.client).fetch_news(Coin(id="tac", symbol="tac", name="TAC"))
        self.assertEqual(
            [article.url for article in articles], ["https://example.org/tagged", "https://example.org/named"]
        )

    async def test_a_coin_without_commit_history_still_opens(self) -> None:
        developer_data = DeveloperData.model_validate({"last_4_weeks_commit_activity_series": None})
        self.assertIsNone(developer_data.last_4_weeks_commit_activity_series)

    async def test_chart_rows_become_named_prices(self) -> None:
        self.replies["/api/mobile/coins/bitcoin/ohlc"] = (200, [[1000, 1.0, 4.0, 0.5, 2.0]])
        [candle] = await self.client.fetch_candles(coin_id="bitcoin", vs_currency="usd", days=ChartDays.DAYS_1)
        self.assertEqual(
            (candle.open_price, candle.high_price, candle.low_price, candle.close_price), (1.0, 4.0, 0.5, 2.0)
        )
