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
        # Field priority wins. Market rank breaks ties between coins with the same symbol or name.
        exact_matches = (
            (priority, coin)
            for coin in top_coins
            for priority, value in enumerate((coin.id, coin.web_slug, coin.symbol, coin.name))
            if value.lower() == wanted
        )
        if match := min(exact_matches, key=lambda hit: (hit[0], hit[1].market_data.market_cap_rank), default=None):
            return match[1]
        searched_coins = (await self.client.search(query=wanted, vs_currency="usd")).coins
        for result in searched_coins:
            if wanted in {result.id.lower(), result.symbol.lower(), result.name.lower()}:
                return result
        for coin in await self.client.fetch_coins_by_id(coin_ids=[wanted]):
            if coin.id.lower() == wanted:
                return coin
        ranked_coins = sorted(top_coins, key=lambda coin: coin.market_data.market_cap_rank)
        if similar := self.select_similar_coins(ranked_coins, wanted=wanted):
            return similar[0]
        return searched_coins[0] if searched_coins else None

    def select_similar_coins(self, ranked_coins: list[CoinLite], *, wanted: str) -> list[CoinLite]:
        """Coins that start with the text, or else those spelled much like it, the closest first."""
        if starting_coins := [
            coin
            for coin in ranked_coins
            if coin.symbol.lower().startswith(wanted) or coin.name.lower().startswith(wanted)
        ]:
            return starting_coins
        similarities = [
            (max(SequenceMatcher(None, wanted, name.lower()).ratio() for name in (coin.symbol, coin.name)), coin)
            for coin in ranked_coins
        ]
        by_similarity = sorted(similarities, key=lambda pair: -pair[0])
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
        if (market_data := detail.market_data) is None:
            return None
        currency = vs_currency.lower()
        if (current_price := market_data.current_price.get(currency)) is None:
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
            current_price=current_price,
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
        if not (
            articles := await self.client.fetch_coin_news(coin_id=coin.id, page=page, per_page=per_page, locale=locale)
        ):
            return articles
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
