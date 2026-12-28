from pydantic import BaseModel, TypeAdapter

from cli_runner import run_cg
from flow_report import FlowReport


class CoinLiteModel(BaseModel):
    id: str
    symbol: str
    name: str
    market_data: CoinLiteMarketModel


class CoinLiteMarketModel(BaseModel):
    current_price: dict[str, float | None]
    market_cap_rank: int


class GlobalModel(BaseModel):
    data: GlobalDataModel


class GlobalDataModel(BaseModel):
    active_cryptocurrencies: int
    total_market_cap: dict[str, float | None]
    fear_and_greed_index: FearAndGreedModel


class FearAndGreedModel(BaseModel):
    value: int
    sentiment: str


def run_markets_flow(report: FlowReport) -> None:
    coins = run_cg("coins", "--per-page", "10", "--json")
    coin_list = TypeAdapter(list[CoinLiteModel]).validate_json(coins.stdout)
    first = coin_list[0] if coin_list else None
    report.record_check(
        "coins lists ten items led by bitcoin",
        passed=coins.returncode == 0 and len(coin_list) == 10 and first is not None and first.id == "bitcoin",
        detail=f"exit {coins.returncode}, {len(coin_list)} coins, first {first.id if first else None}",
    )

    gainers = run_cg("coins", "--category", "100", "--order", "h24_change_desc", "--per-page", "5")
    report.record_check(
        "gainers list prints a table",
        passed=gainers.returncode == 0 and "Coins" in gainers.stdout,
        detail=f"exit {gainers.returncode}",
    )

    global_result = run_cg("global", "--json")
    global_data = GlobalModel.model_validate_json(global_result.stdout).data
    report.record_check(
        "global reports thousands of coins and a fear & greed index",
        passed=global_result.returncode == 0
        and global_data.active_cryptocurrencies > 1000
        and global_data.fear_and_greed_index.value > 0,
        detail=f"exit {global_result.returncode}, coins {global_data.active_cryptocurrencies}, "
        f"fear&greed {global_data.fear_and_greed_index.value} ({global_data.fear_and_greed_index.sentiment})",
    )

    rates = run_cg("rates", "eur")
    report.record_check(
        "rates filter eur shows the euro row",
        passed=rates.returncode == 0 and "EUR" in rates.stdout,
        detail=f"exit {rates.returncode}",
    )
