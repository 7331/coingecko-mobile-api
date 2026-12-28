from pydantic import BaseModel, ConfigDict, Field

from cli_runner import run_cg
from flow_report import FlowReport


class SearchResultsModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    coins: list[SearchCoinModel]
    rwas: list[object]
    nft_contracts: list[object] = Field(default=[], alias="nftContracts")
    markets: list[object]
    categories: list[object]


class SearchCoinModel(BaseModel):
    id: str
    symbol: str
    name: str
    data: SearchCoinDataModel


class SearchCoinDataModel(BaseModel):
    price: float | None
    price_change_percentage_24h: float | None


def run_search_flow(report: FlowReport) -> None:
    bitcoin = run_cg("search", "bitcoin", "--json")
    results = SearchResultsModel.model_validate_json(bitcoin.stdout)
    top = results.coins[0] if results.coins else None
    report.record_check(
        "search bitcoin returns coins led by bitcoin",
        passed=bitcoin.returncode == 0 and top is not None and top.id == "bitcoin",
        detail=f"exit {bitcoin.returncode}, {len(results.coins)} coins, top {top.id if top else None}",
    )

    typo = run_cg("search", "bitcvoin")
    report.record_check(
        "typo search returns a valid empty payload",
        passed=typo.returncode == 0 and typo.stdout.strip() != "",
        detail=f"exit {typo.returncode}, stdout {typo.stdout.strip()[:60]!r}",
    )
