from pathlib import Path
from tempfile import TemporaryDirectory
from typing import override
from unittest import IsolatedAsyncioTestCase

import httpx2
from pydantic import ValidationError
from pydantic_core import to_json

from coingecko_mobile_api.cli import load_top_coins
from coingecko_mobile_api.client import CoinGeckoClient
from coingecko_mobile_api.coins.candlestick_chart import CandlestickChart
from coingecko_mobile_api.coins.service import CoinService
from coingecko_mobile_api.configuration import CommandLineSettings
from coingecko_mobile_api.enums import ChartDays, TokenomicsDuration
from coingecko_mobile_api.models import Coin, CoinLite, CoinLiteMarketData, CoinMarketData, DeveloperData


class CoinsTest(IsolatedAsyncioTestCase):
    """Hand-built CoinGecko replies, so no test needs the network."""

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        self.requested_paths.append(request.url.path)
        status, reply = self.replies[request.url.path]
        return httpx2.Response(status, content=to_json(reply))

    @override
    async def asyncSetUp(self) -> None:
        self.requested_paths: list[str] = []
        self.empty_search = {"coins": [], "rwas": [], "nftContracts": [], "markets": [], "categories": []}
        self.replies: dict[str, tuple[int, object]] = {
            "/api/mobile/search": (200, self.empty_search),
            "/api/v3/coins/markets": (200, []),
        }
        http_client = httpx2.AsyncClient(
            base_url="https://coingecko.example", transport=httpx2.MockTransport(self.answer)
        )
        self.addAsyncCleanup(http_client.aclose)
        self.client = CoinGeckoClient(http_client)
        self.top_coins = [
            self.build_top_coin("origintrail", symbol="trac", name="OriginTrail", rank=200),
            self.build_top_coin("bitcoin", symbol="btc", name="Bitcoin", rank=1),
        ]

    async def test_cache_respects_a_changed_lookup_index_size(self) -> None:
        with TemporaryDirectory() as folder:
            directory = Path(folder)
            path = directory / "top_coins.json"
            path.write_bytes(to_json(self.top_coins))
            settings = CommandLineSettings(lookup_cache_directory=directory, lookup_index_size=1)
            self.assertEqual(await load_top_coins(self.client, settings=settings), self.top_coins[:1])
            self.assertEqual(self.requested_paths, [])
            path.write_bytes(to_json(self.top_coins[:1]))
            self.replies["/api/v3/coins_lite"] = (200, self.top_coins)
            settings.lookup_index_size = 2
            self.assertEqual(await load_top_coins(self.client, settings=settings), self.top_coins)
            self.assertEqual(self.requested_paths, ["/api/v3/coins_lite"])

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

    async def test_exact_id_beats_symbol_then_market_rank_breaks_ties(self) -> None:
        self.top_coins = [
            self.build_top_coin("other", symbol="BTC", name="Alt", rank=10),
            self.build_top_coin("bitcoin", symbol="BTC", name="Bitcoin", rank=1),
        ]
        self.assertEqual(await self.find_coin_id(" Btc "), "bitcoin")
        self.top_coins.append(self.build_top_coin("btc", symbol="test", name="Test", rank=300))
        self.assertEqual(await self.find_coin_id("btc"), "btc")
        self.assertEqual(self.requested_paths, [])

    async def test_lookup_does_not_take_an_unrelated_market_result(self) -> None:
        self.replies["/api/v3/coins/markets"] = (200, [{"id": "ether", "symbol": "eth", "name": "Ether"}])
        self.assertEqual(await self.client.fetch_coins_by_id(coin_ids=[]), [])
        self.assertEqual(self.requested_paths, [])
        self.assertIsNone(await self.find_coin_id("zzzzqqqq"))

    async def test_missing_and_null_prices_are_unavailable_but_zero_is_a_price(self) -> None:
        coin = self.top_coins[1]
        detail = {
            **coin.model_dump(),
            "platforms": {},
            "detail_platforms": {},
            "categories": [],
            "preview_listing": False,
            "additional_notices": [],
            "description": {},
            "has_supply_breakdown": False,
            "status_updates": [],
            "rwas": [],
            "links": {
                "homepage": [],
                "blockchain_site": [],
                "official_forum_url": [],
                "chat_url": [],
                "announcement_url": [],
                "repos_url": {"github": [], "bitbucket": []},
            },
            "market_data": {
                **{name: {} for name, field in CoinMarketData.model_fields.items() if field.is_required()},
                "current_price": {"eur": None, "usd": 0.0},
            },
        }
        self.replies["/api/mobile/coins/bitcoin"] = (200, detail)
        service = CoinService(self.client)
        self.assertIsNone(await service.fetch_price_summary(coin, vs_currency="eur"))
        self.assertIsNone(await service.fetch_price_summary(coin, vs_currency="gbp"))
        if (summary := await service.fetch_price_summary(coin, vs_currency="USD")) is None:
            self.fail("A zero price is available")
        self.assertEqual(summary.current_price, 0)

    async def test_an_exact_search_hit_beats_a_similar_top_coin(self) -> None:
        self.replies["/api/mobile/search"] = (
            200,
            {**self.empty_search, "coins": [{"id": "tac", "symbol": "TAC", "name": "TAC", "thumb": "", "data": {}}]},
        )
        self.assertEqual(await self.find_coin_id("tac"), "tac")

    async def test_a_typo_finds_the_top_coin(self) -> None:
        self.assertEqual(await self.find_coin_id("bitcvoin"), "bitcoin")

    async def test_an_unknown_or_empty_query_finds_nothing(self) -> None:
        self.assertIsNone(await self.find_coin_id("zzzzqqqq"))
        self.assertIsNone(await self.find_coin_id("  "))

    async def test_a_failed_request_raises_and_is_sent_once(self) -> None:
        self.replies["/api/mobile/search"] = (429, {})
        with self.assertRaises(httpx2.HTTPStatusError):
            await self.find_coin_id("tac")
        self.assertEqual(self.requested_paths, ["/api/mobile/search"])

    async def test_news_keeps_only_the_articles_about_the_coin(self) -> None:
        article = {"authors": "", "news_site": "Site", "updated_at": "2026-12-28", "crawled_at": "2026-12-28"}
        titles_by_url = {
            "https://example.org/tagged": "Markets today",
            "https://example.org/named": "TAC rises",
            "https://example.org/other": "How to attack a problem",
        }
        self.replies["/api/v3/news/tac"] = (
            200,
            [{**article, "url": url, "title": title} for url, title in titles_by_url.items()],
        )
        feed_article = {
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
        self.replies["/api/v3/news"] = (200, {"data": [feed_article], "count": 1, "page": 1})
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

    async def test_chart_labels_keep_small_nonzero_prices(self) -> None:
        self.replies["/api/mobile/coins/bitcoin/ohlc"] = (200, [[1000, 1e-8, 4e-8, 0.0, 2e-8]])
        candles = await self.client.fetch_candles(coin_id="bitcoin", vs_currency="usd", days=ChartDays.DAYS_1)
        chart = CandlestickChart(candles, coin_name="Bitcoin", days_label="24H", vs_currency="usd")
        self.assertEqual(chart.format_price(candles[0].close_price), "$2e-08")
        self.assertEqual(chart.format_price(1234.5), "$1,234.50")

    async def test_malformed_wrappers_and_rows_raise_validation_errors(self) -> None:
        self.replies["/api/v3/global"] = (200, None)
        with self.assertRaises(ValidationError):
            await self.client.fetch_global_market_data()
        self.replies["/api/mobile/coins/bitcoin/ohlc"] = (200, {})
        with self.assertRaises(ValidationError):
            await self.client.fetch_candles(coin_id="bitcoin", vs_currency="usd", days=ChartDays.DAYS_1)
        self.replies["/api/mobile/coins/bitcoin/tokenomics/financials"] = (200, [{"name": "Fees", "data": [None]}])
        with self.assertRaises(ValidationError):
            await self.client.fetch_tokenomics_financials(
                coin_id="bitcoin", duration=TokenomicsDuration.MONTH_1, vs_currency="usd"
            )

    async def test_tokenomics_series_keep_the_correct_columns(self) -> None:
        self.replies["/api/mobile/coins/bitcoin/tokenomics/financials"] = (200, [{"name": "Fees", "data": [[1, 2]]}])
        self.replies["/api/mobile/coins/bitcoin/tokenomics/emissions"] = (
            200,
            [{"name": "Rewards", "data": [[1, 3, 4]]}],
        )
        [fees] = await self.client.fetch_tokenomics_financials(
            coin_id="bitcoin", duration=TokenomicsDuration.MONTH_1, vs_currency="usd"
        )
        [rewards] = await self.client.fetch_tokenomics_emissions(coin_id="bitcoin", vs_currency="usd")
        self.assertEqual((fees.name, fees.data[0].value_in_currency), ("Fees", 2))
        self.assertEqual((rewards.data[0].supply_amount, rewards.data[0].value_in_currency), (3, 4))
