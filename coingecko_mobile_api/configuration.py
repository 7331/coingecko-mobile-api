from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from coingecko_mobile_api.client import BASE_URL, REQUEST_TIMEOUT_SECONDS


class CommandLineSettings(BaseSettings):
    """What ``cg`` reads from the environment. The library itself reads nothing."""

    model_config = SettingsConfigDict(
        env_prefix="COINGECKO_", extra="ignore", allow_inf_nan=False, hide_input_in_errors=True
    )

    api_base_url: str = BASE_URL
    api_request_timeout_seconds: float = REQUEST_TIMEOUT_SECONDS
    lookup_cache_directory: Path = Path("~/.cache/coingecko-mobile-api")
    lookup_cache_maximum_age_seconds: float = 3600.0
    lookup_index_size: int = 300
