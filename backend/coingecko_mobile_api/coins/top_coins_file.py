from datetime import UTC, datetime
from pathlib import Path

from pydantic import TypeAdapter
from pydantic_core import to_json

from coingecko_mobile_api.models import CoinLite


class TopCoinsFile:
    """The largest coins as ``cg`` last fetched them, so most lookups need no extra request."""

    def __init__(self, path: Path, *, maximum_age_seconds: float) -> None:
        self.path = path
        self.maximum_age_seconds = maximum_age_seconds

    def find_top_coins(self) -> list[CoinLite] | None:
        """None means there is no usable file: it is missing, too old or damaged."""
        try:
            age_seconds = datetime.now(UTC).timestamp() - self.path.stat().st_mtime
            if age_seconds > self.maximum_age_seconds:
                return None
            return TypeAdapter(list[CoinLite]).validate_json(self.path.read_bytes())
        except FileNotFoundError, ValueError:
            return None

    def write(self, top_coins: list[CoinLite]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(to_json(top_coins))
