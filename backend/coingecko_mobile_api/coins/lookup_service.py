from difflib import SequenceMatcher
from typing import Final

from coingecko_mobile_api.client import CoinGeckoClient
from coingecko_mobile_api.models import Coin, CoinLite

MINIMUM_SIMILARITY: Final = 0.72


class CoinLookupService:
    """Finds the coin meant by an id, symbol or name, typos included. An exact hit always beats a similar name, so
    ``tac`` is TAC and never OriginTrail (TRAC)."""

    def __init__(self, *, client: CoinGeckoClient, top_coins: list[CoinLite]) -> None:
        self.client = client
        self.top_coins = sorted(top_coins, key=lambda coin: coin.market_data.market_cap_rank)

    async def find_coin(self, query: str) -> Coin | None:
        wanted = query.strip().lower()
        if not wanted:
            return None
        matches = self.select_exact_top_coins(wanted)
        if not matches:
            searched_coins = (await self.client.search(query=query, vs_currency="usd")).coins
            matches = (
                [coin for coin in searched_coins if wanted in {coin.id, coin.symbol.lower(), coin.name.lower()}]
                or await self.client.fetch_coins_by_id(coin_ids=[wanted])
                or self.select_similar_top_coins(wanted)
                or searched_coins
            )
        return Coin(id=matches[0].id, symbol=matches[0].symbol, name=matches[0].name) if matches else None

    def select_exact_top_coins(self, wanted: str) -> list[CoinLite]:
        return [
            *(coin for coin in self.top_coins if coin.id == wanted),
            *(coin for coin in self.top_coins if coin.web_slug == wanted),
            *(coin for coin in self.top_coins if coin.symbol == wanted),
            *(coin for coin in self.top_coins if coin.name.lower() == wanted),
        ]

    def select_similar_top_coins(self, wanted: str) -> list[CoinLite]:
        """Coins that start with the text, or else those spelled much like it, the closest first."""
        starting = [
            coin for coin in self.top_coins if coin.symbol.startswith(wanted) or coin.name.lower().startswith(wanted)
        ]
        by_similarity = sorted(self.top_coins, key=lambda coin: -self.measure_similarity(coin, wanted=wanted))
        return starting or [
            coin for coin in by_similarity if self.measure_similarity(coin, wanted=wanted) >= MINIMUM_SIMILARITY
        ]

    def measure_similarity(self, coin: CoinLite, *, wanted: str) -> float:
        return max(SequenceMatcher(None, wanted, name).ratio() for name in (coin.symbol, coin.name.lower()))
