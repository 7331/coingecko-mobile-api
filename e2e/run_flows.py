from pathlib import Path
import subprocess
import tempfile

from coingecko_mobile_api.client import CoinGeckoClient, open_http_client
from coingecko_mobile_api.enums import TokenomicsDuration
from pydantic_core import from_json
import uvloop


def run_cg(*arguments: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["uv", "run", "--directory", str(Path(__file__).resolve().parents[1] / "backend"), "cg", *arguments],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if "--json" in arguments:
        result.check_returncode()
    return result


class FlowReport:
    def __init__(self) -> None:
        self.passed_check_count = 0
        self.failed_check_count = 0

    def record_check(self, check_name: str, *, passed: bool, detail: str) -> None:
        print(f"{'PASS' if passed else 'FAIL'} {check_name}: {detail}", flush=True)
        if passed:
            self.passed_check_count += 1
        else:
            self.failed_check_count += 1


def run_lookup_flow(report: FlowReport) -> None:
    btc = run_cg("btc", "--json")
    summary = from_json(btc.stdout)
    report.record_check(
        "price btc resolves bitcoin",
        passed=btc.returncode == 0 and summary["coin_id"] == "bitcoin" and summary["symbol"] == "btc",
        detail=f"exit {btc.returncode}, coin_id {summary['coin_id']}, price {summary['current_price']}",
    )
    report.record_check(
        "price btc carries 24h change",
        passed=summary["price_change_percentage_24h"] is not None,
        detail=f"24h {summary['price_change_percentage_24h']}",
    )

    fuzzy = run_cg("bitcvoin", "--json")
    fuzzy_summary = from_json(fuzzy.stdout)
    report.record_check(
        "price bitcvoin fuzzy-resolves bitcoin",
        passed=fuzzy.returncode == 0 and fuzzy_summary["coin_id"] == "bitcoin",
        detail=f"exit {fuzzy.returncode}, coin_id {fuzzy_summary['coin_id']}",
    )

    outside_index = run_cg("sandisk-bstocks-tokenized-stock", "--json")
    outside_index_summary = from_json(outside_index.stdout)
    report.record_check(
        "price resolves an exact coin id outside the top-300 index",
        passed=outside_index.returncode == 0 and outside_index_summary["coin_id"] == "sandisk-bstocks-tokenized-stock",
        detail=f"exit {outside_index.returncode}, coin_id {outside_index_summary['coin_id']}",
    )

    symbol = run_cg("eth", "--vs", "eur")
    report.record_check(
        "price eth --vs eur prints euros",
        passed=symbol.returncode == 0 and "€" in symbol.stdout,
        detail=f"exit {symbol.returncode}, stdout {symbol.stdout[:60]!r}",
    )

    unknown = run_cg("notacoin")
    report.record_check(
        "unknown coin exits 3 with a message and no traceback",
        passed=unknown.returncode == 3 and "no coin matches" in unknown.stderr and "Traceback" not in unknown.stderr,
        detail=f"exit {unknown.returncode}, output {unknown.stderr.strip()[:60]!r}",
    )

    bad_currency = run_cg("btc", "--vs", "not-a-currency")
    report.record_check(
        "unsupported currency fails cleanly",
        passed=bad_currency.returncode != 0 and "Traceback" not in bad_currency.stderr,
        detail=f"exit {bad_currency.returncode}",
    )


def run_markets_flow(report: FlowReport) -> None:
    coins = run_cg("coins", "--per-page", "10", "--json")
    coin_list = from_json(coins.stdout)
    first_id = coin_list[0]["id"] if coin_list else None
    report.record_check(
        "coins lists ten items led by bitcoin",
        passed=coins.returncode == 0 and len(coin_list) == 10 and first_id == "bitcoin",
        detail=f"exit {coins.returncode}, {len(coin_list)} coins, first {first_id}",
    )

    gainers = run_cg("coins", "--category", "100", "--order", "h24_change_desc", "--per-page", "5")
    report.record_check(
        "gainers list prints a table",
        passed=gainers.returncode == 0 and "Coins" in gainers.stdout,
        detail=f"exit {gainers.returncode}",
    )

    global_result = run_cg("global", "--json")
    global_data = from_json(global_result.stdout)["data"]
    fear_and_greed = global_data["fear_and_greed_index"]
    report.record_check(
        "global reports thousands of coins and a fear & greed index",
        passed=global_result.returncode == 0
        and global_data["active_cryptocurrencies"] > 1000
        and fear_and_greed["value"] > 0,
        detail=f"exit {global_result.returncode}, coins {global_data['active_cryptocurrencies']}, "
        f"fear&greed {fear_and_greed['value']} ({fear_and_greed['sentiment']})",
    )
    euros = run_cg("global", "--vs", "eur")
    report.record_check(
        "global --vs eur prints both totals in euros",
        passed=euros.returncode == 0 and euros.stdout.count("€") == 2 and "$" not in euros.stdout,
        detail=f"exit {euros.returncode}, euro amounts {euros.stdout.count('€')}",
    )


def run_coin_flow(report: FlowReport, *, work_directory: Path) -> None:
    detail_result = run_cg("coin", "bitcoin", "--json")
    detail = from_json(detail_result.stdout)
    report.record_check(
        "coin bitcoin --json parses with market data",
        passed=detail_result.returncode == 0
        and detail["id"] == "bitcoin"
        and detail["market_data"]["current_price"]["usd"] > 0,
        detail=f"exit {detail_result.returncode}, rank {detail['market_cap_rank']}",
    )

    chart = run_cg("chart", "btc", "--days", "30", "--json")
    candles = from_json(chart.stdout)
    report.record_check(
        "chart btc 30d returns 180 candles",
        passed=chart.returncode == 0 and len(candles) == 180,
        detail=f"exit {chart.returncode}, {len(candles)} candles",
    )

    chart_image_path = work_directory / "chart-btc-7d.png"
    rendered = run_cg("chart", "btc", "--days", "7", "-o", str(chart_image_path))
    report.record_check(
        "chart btc 7d writes a candlestick png",
        passed=rendered.returncode == 0 and chart_image_path.exists() and chart_image_path.stat().st_size > 10_000,
        detail=f"exit {rendered.returncode}, chart written {chart_image_path.exists()}",
    )

    rejected = run_cg("chart", "btc", "--days", "2")
    report.record_check(
        "chart rejects an unsupported day count cleanly",
        passed=rejected.returncode == 2 and "is not one of" in rejected.stderr + rejected.stdout,
        detail=f"exit {rejected.returncode}",
    )

    without_prices = run_cg("chart", "everycoin", "-o", str(work_directory / "chart-everycoin.png"))
    report.record_check(
        "chart of a coin nobody trades exits 3 with a message and no traceback",
        passed=without_prices.returncode == 3
        and "no everycoin prices" in without_prices.stderr
        and "Traceback" not in without_prices.stderr,
        detail=f"exit {without_prices.returncode}, output {without_prices.stderr.strip()[:60]!r}",
    )

    young_coin = run_cg("coin", "tac")
    report.record_check(
        "coin tac opens without a commit history",
        passed=young_coin.returncode == 0 and "TAC" in young_coin.stdout,
        detail=f"exit {young_coin.returncode}",
    )

    markets = run_cg("markets", "btc")
    report.record_check(
        "markets btc prints a ticker table",
        passed=markets.returncode == 0 and "tickers" in markets.stdout,
        detail=f"exit {markets.returncode}",
    )

    news = run_cg("news", "btc", "--per-page", "5", "--json")
    articles = from_json(news.stdout)
    report.record_check(
        "news btc --json returns five articles with urls",
        passed=news.returncode == 0
        and len(articles) == 5
        and all(article["url"].startswith("http") for article in articles),
        detail=f"exit {news.returncode}, first site {articles[0]['news_site'] if articles else None}",
    )


def run_search_flow(report: FlowReport) -> None:
    bitcoin = run_cg("search", "bitcoin", "--json")
    found_coins = from_json(bitcoin.stdout)["coins"]
    top_id = found_coins[0]["id"] if found_coins else None
    report.record_check(
        "search bitcoin returns coins led by bitcoin",
        passed=bitcoin.returncode == 0 and top_id == "bitcoin",
        detail=f"exit {bitcoin.returncode}, {len(found_coins)} coins, top {top_id}",
    )

    typo = run_cg("search", "bitcvoin")
    report.record_check(
        "typo search returns a valid empty payload",
        passed=typo.returncode == 0 and typo.stdout.strip() != "",
        detail=f"exit {typo.returncode}, stdout {typo.stdout.strip()[:60]!r}",
    )


async def run_library_flow(report: FlowReport) -> None:
    """The endpoints that have no command."""
    async with open_http_client() as http_client:
        client = CoinGeckoClient(http_client)
        allocation = await client.fetch_tokenomics_allocation(coin_id="ethereum")
        emissions = await client.fetch_tokenomics_emissions(coin_id="bitcoin", vs_currency="usd")
        financials = await client.fetch_tokenomics_financials(
            coin_id="bitcoin", duration=TokenomicsDuration.MONTH_1, vs_currency="usd"
        )
        rates = await client.fetch_exchange_rates()
        categories = await client.fetch_coin_categories()
        feed = await client.fetch_news_feed()
        rwa = await client.fetch_rwa(rwa_id="sandisk")
        exchange = await client.fetch_derivatives_exchange(exchange_id="aster", include_tickers="unexpired")
    for name, count in {
        "allocation of ethereum": len(allocation.allocations),
        "emissions of bitcoin": sum(len(series.data) for series in emissions),
        "financials of bitcoin": sum(len(series.data) for series in financials),
        "exchange rates": len(rates),
        "categories": len(categories),
        "news feed": len(feed.data),
        "real-world asset sandisk": int(rwa.id == "sandisk"),
    }.items():
        report.record_check(name, passed=count > 0, detail=f"{count} found")
    report.record_check("aster pairs", passed=bool(exchange.tickers), detail=f"on {exchange.name}")


def main() -> None:
    report = FlowReport()
    run_lookup_flow(report)
    run_markets_flow(report)
    with tempfile.TemporaryDirectory(prefix="coingecko-e2e-") as work_directory:
        run_coin_flow(report, work_directory=Path(work_directory))
    run_search_flow(report)
    uvloop.run(run_library_flow(report))
    print(f"\n{report.passed_check_count} passed, {report.failed_check_count} failed", flush=True)
    raise SystemExit(1 if report.failed_check_count else 0)


if __name__ == "__main__":
    main()
