from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class CommandLineSettings(BaseSettings):
    """What ``cg`` reads from the environment. The library itself reads nothing."""

    model_config = SettingsConfigDict(
        env_prefix="COINGECKO_", extra="ignore", allow_inf_nan=False, hide_input_in_errors=True
    )

    api_base_url: str = "https://mobile-api.coingecko.com"
    api_request_timeout_seconds: float = 15.0
    lookup_cache_directory: Path = Path("~/.cache/coingecko-mobile-api")
    lookup_cache_maximum_age_seconds: float = 3600.0
    lookup_index_size: int = 300
