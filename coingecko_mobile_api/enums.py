from enum import StrEnum


class CoinsOrder(StrEnum):
    MARKET_CAP_DESCENDING = "market_cap_desc"
    MARKET_CAP_ASCENDING = "market_cap_asc"
    H24_CHANGE_DESCENDING = "h24_change_desc"
    H24_CHANGE_ASCENDING = "h24_change_asc"
    VOLUME_DESCENDING = "volume_desc"
    RECENTLY_ADDED_DESCENDING = "recently_added_desc"


class CoinTickersOrder(StrEnum):
    TRUST_SCORE_DESCENDING = "trust_score_desc"
    TRUST_SCORE_ASCENDING = "trust_score_asc"
    VOLUME_DESCENDING = "volume_desc"
    VOLUME_ASCENDING = "volume_asc"


class TickersType(StrEnum):
    SPOT = "spot"
    PERPETUALS = "perpetuals"


class TokenomicsDuration(StrEnum):
    MONTH_1 = "m1"
    MONTH_3 = "m3"
    MONTH_6 = "m6"
    YEAR_1 = "y1"


class ChartDays(StrEnum):
    DAYS_1 = "1"
    DAYS_7 = "7"
    DAYS_14 = "14"
    DAYS_30 = "30"
    DAYS_90 = "90"
    DAYS_180 = "180"
    DAYS_365 = "365"
    MAXIMUM = "max"
