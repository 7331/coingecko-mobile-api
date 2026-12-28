from pydantic import BaseModel

from cli_runner import run_cg
from flow_report import FlowReport


def run_lookup_flow(report: FlowReport) -> None:
    btc = run_cg("btc", "--json")
    summary = LookupSummaryModel.model_validate_json(btc.stdout)
    report.record_check(
        "price btc resolves bitcoin",
        passed=btc.returncode == 0 and summary.coin_id == "bitcoin" and summary.symbol == "btc",
        detail=f"exit {btc.returncode}, coin_id {summary.coin_id}, price {summary.current_price}",
    )
    report.record_check(
        "price btc carries 24h change",
        passed=summary.price_change_percentage_24h is not None,
        detail=f"24h {summary.price_change_percentage_24h}",
    )

    fuzzy = run_cg("bitcvoin", "--json")
    fuzzy_summary = LookupSummaryModel.model_validate_json(fuzzy.stdout)
    report.record_check(
        "price bitcvoin fuzzy-resolves bitcoin",
        passed=fuzzy.returncode == 0 and fuzzy_summary.coin_id == "bitcoin",
        detail=f"exit {fuzzy.returncode}, coin_id {fuzzy_summary.coin_id}",
    )

    outside_index = run_cg("sandisk-bstocks-tokenized-stock", "--json")
    outside_index_summary = LookupSummaryModel.model_validate_json(outside_index.stdout)
    report.record_check(
        "price resolves an exact coin id outside the top-300 index",
        passed=outside_index.returncode == 0 and outside_index_summary.coin_id == "sandisk-bstocks-tokenized-stock",
        detail=f"exit {outside_index.returncode}, coin_id {outside_index_summary.coin_id}",
    )

    symbol = run_cg("eth", "--vs", "eur")
    report.record_check(
        "price eth --vs eur prints euros",
        passed=symbol.returncode == 0 and "€" in symbol.stdout,
        detail=f"exit {symbol.returncode}, stdout {symbol.stdout.splitlines()[0][:60]!r}",
    )

    unknown = run_cg("notacoin")
    report.record_check(
        "unknown coin exits 3 with a message and no traceback",
        passed=unknown.returncode == 3 and "no coin matches" in unknown.stdout + unknown.stderr,
        detail=f"exit {unknown.returncode}, output {unknown.stdout.strip()[:60]!r}",
    )

    bad_currency = run_cg("btc", "--vs", "not-a-currency")
    report.record_check(
        "unsupported currency fails cleanly",
        passed=bad_currency.returncode != 0 and "Traceback" not in bad_currency.stderr,
        detail=f"exit {bad_currency.returncode}",
    )


class LookupSummaryModel(BaseModel):
    coin_id: str
    symbol: str
    current_price: float | None
    price_change_percentage_24h: float | None
