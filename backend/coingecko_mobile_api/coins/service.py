from difflib import SequenceMatcher
import re

from coingecko_mobile_api.client import CoinGeckoClient
from coingecko_mobile_api.models import Coin, CoinLite, CoinPriceSummary, NewsArticle, NewsFeed


class CoinService:
    """Finds the coin you mean, its price in one currency, and the news that is really about it."""

    def __init__(self, client: CoinGeckoClient) -> None:
        self.client = client

    async def find_coin(self, query: str, *, top_coins: list[CoinLite]) -> Coin | None:
        """Takes an id, symbol or name, typos included. An exact hit always beats a similar name, so ``tac`` is TAC and
        never OriginTrail (TRAC)."""
        if not (wanted := query.strip().lower()):
            return None
        ranked_coins = sorted(top_coins, key=lambda coin: coin.market_data.market_cap_rank)
        if exact_coins := [
            *(coin for coin in ranked_coins if coin.id == wanted),
            *(coin for coin in ranked_coins if coin.web_slug == wanted),
            *(coin for coin in ranked_coins if coin.symbol == wanted),
            *(coin for coin in ranked_coins if coin.name.lower() == wanted),
        ]:
            return exact_coins[0]
        searched_coins = (await self.client.search(query=query, vs_currency="usd")).coins
        matches = (
            [coin for coin in searched_coins if wanted in {coin.id, coin.symbol.lower(), coin.name.lower()}]
            or await self.client.fetch_coins_by_id(coin_ids=[wanted])
            or self.select_similar_coins(ranked_coins, wanted=wanted)
            or searched_coins
        )
        return matches[0] if matches else None

    def select_similar_coins(self, ranked_coins: list[CoinLite], *, wanted: str) -> list[CoinLite]:
        """Coins that start with the text, or else those spelled much like it, the closest first."""
        if starting_coins := [
            coin for coin in ranked_coins if coin.symbol.startswith(wanted) or coin.name.lower().startswith(wanted)
        ]:
            return starting_coins
        similarities = [
            max(SequenceMatcher(None, wanted, name).ratio() for name in (coin.symbol, coin.name.lower()))
            for coin in ranked_coins
        ]
        by_similarity = sorted(zip(similarities, ranked_coins, strict=True), key=lambda pair: -pair[0])
        return [coin for similarity, coin in by_similarity if similarity >= 0.72]

    async def fetch_price_summary(self, coin: Coin, *, vs_currency: str = "usd") -> CoinPriceSummary | None:
        """None means CoinGecko has no price for the coin in that currency."""
        detail = await self.client.fetch_coin(
            coin_id=coin.id,
            localization=False,
            tickers=False,
            community_data=False,
            developer_data=False,
            include_exchange_logo=False,
            include_categories_details=False,
            include_chain_logo=False,
        )
        currency = vs_currency.lower()
        if (market_data := detail.market_data) is None or currency not in market_data.current_price:
            return None
        change_1h, change_24h, change_7d = (
            None if changes is None else changes.get(currency)
            for changes in (
                market_data.price_change_percentage_1h_in_currency,
                market_data.price_change_percentage_24h_in_currency,
                market_data.price_change_percentage_7d_in_currency,
            )
        )
        return CoinPriceSummary(
            coin_id=coin.id,
            symbol=coin.symbol,
            name=coin.name,
            vs_currency=currency,
            current_price=market_data.current_price[currency],
            price_change_percentage_1h=change_1h,
            price_change_percentage_24h=change_24h,
            price_change_percentage_7d=change_7d,
            high_24h=market_data.high_24h.get(currency),
            low_24h=market_data.low_24h.get(currency),
            market_cap=market_data.market_cap.get(currency),
            market_cap_rank=market_data.market_cap_rank,
            total_volume=market_data.total_volume.get(currency),
            fully_diluted_valuation=market_data.fully_diluted_valuation.get(currency),
            ath=market_data.ath.get(currency),
            ath_change_percentage=market_data.ath_change_percentage.get(currency),
            atl=market_data.atl.get(currency),
            total_supply=market_data.total_supply,
            max_supply=market_data.max_supply,
            circulating_supply=market_data.circulating_supply,
            last_updated=market_data.last_updated,
        )

    async def fetch_news(
        self, coin: Coin, *, page: int = 1, per_page: int = 10, locale: str = "en"
    ) -> list[NewsArticle]:
        articles = await self.client.fetch_coin_news(coin_id=coin.id, page=page, per_page=per_page, locale=locale)
        if not articles:
            return []
        return self.select_own_articles(articles, coin=coin, feed=await self.client.fetch_news_feed(locale=locale))

    def select_own_articles(self, articles: list[NewsArticle], *, coin: Coin, feed: NewsFeed) -> list[NewsArticle]:
        """Keeps an article when the feed tags it with the coin, or when its title names the coin."""
        tagged_urls = {
            article.url for article in feed.data if article.coins and any(tag.id == coin.id for tag in article.coins)
        }
        return [
            article for article in articles if article.url in tagged_urls or self.names_coin(article.title, coin=coin)
        ]

    def names_coin(self, title: str, *, coin: Coin) -> bool:
        if re.search(rf"\b{re.escape(coin.name)}\b", title, flags=re.IGNORECASE):
            return True
        return len(coin.symbol) >= 3 and bool(re.search(rf"\b{re.escape(coin.symbol.upper())}\b", title))
