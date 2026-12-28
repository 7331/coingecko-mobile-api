from pathlib import Path

from pydantic import BaseModel, TypeAdapter

from cli_runner import run_cg
from flow_report import FlowReport


class CoinDetailModel(BaseModel):
    id: str
    symbol: str
    name: str
    market_cap_rank: int | None
    market_data: CoinMarketDataModel | None
    links: object


class CoinMarketDataModel(BaseModel):
    current_price: dict[str, float | None]
    price_change_percentage_24h: float | None
    price_change_percentage_7d: float | None
    total_volume: dict[str, float | None]
    total_supply: float | None
    max_supply: float | None


class CandleModel(BaseModel):
    timestamp_unix_milliseconds: int
    open_price: float
    high_price: float
    low_price: float
    close_price: float


ChartListAdapter = TypeAdapter(list[CandleModel])


class NewsModel(BaseModel):
    title: str
    news_site: str
    url: str


class TickerPriceDataModel(BaseModel):
    id: int
    market_name: str
    last: str
    volume_percentage: float | None


def run_coin_flow(report: FlowReport, *, work_directory: Path) -> None:
    detail_result = run_cg("coin", "bitcoin", "--json")
    detail = CoinDetailModel.model_validate_json(detail_result.stdout)
    report.record_check(
        "coin bitcoin --json parses with market data",
        passed=detail_result.returncode == 0 and detail.id == "bitcoin" and detail.market_data is not None,
        detail=f"exit {detail_result.returncode}, rank {detail.market_cap_rank}",
    )

    chart = run_cg("chart", "btc", "--days", "30", "--json")
    candles = ChartListAdapter.validate_json(chart.stdout)
    report.record_check(
        "chart btc 30d returns 180 candles",
        passed=chart.returncode == 0 and len(candles) == 180,
        detail=f"exit {chart.returncode}, {len(candles)} candles, first {candles[0].open_price:.2f}",
    )

    chart_image_path = work_directory / "chart-btc-7d.png"
    rendered = run_cg("chart", "btc", "--days", "7", "-o", str(chart_image_path))
    report.record_check(
        "chart btc 7d writes a candlestick png",
        passed=rendered.returncode == 0 and chart_image_path.exists() and chart_image_path.stat().st_size > 10_000,
        detail=f"exit {rendered.returncode}, {chart_image_path.stat().st_size if chart_image_path.exists() else 0} bytes",
    )

    rejected = run_cg("chart", "btc", "--days", "2")
    report.record_check(
        "chart rejects an unsupported day count cleanly",
        passed=rejected.returncode == 2 and "is not one of" in rejected.stderr + rejected.stdout,
        detail=f"exit {rejected.returncode}",
    )

    markets = run_cg("markets", "btc")
    report.record_check(
        "markets btc prints a ticker table",
        passed=markets.returncode == 0 and "tickers" in markets.stdout,
        detail=f"exit {markets.returncode}",
    )

    news = run_cg("news", "btc", "--per-page", "5", "--json")
    articles = TypeAdapter(list[NewsModel]).validate_json(news.stdout)
    report.record_check(
        "news btc --json returns five articles with urls",
        passed=news.returncode == 0
        and len(articles) == 5
        and all(article.url.startswith("http") for article in articles),
        detail=f"exit {news.returncode}, first site {articles[0].news_site if articles else None}",
    )

    allocation = run_cg("allocation", "eth")
    report.record_check(
        "allocation eth prints allocation slices",
        passed=allocation.returncode == 0 and "allocation" in allocation.stdout,
        detail=f"exit {allocation.returncode}",
    )

    emissions = run_cg("emissions", "btc")
    report.record_check(
        "emissions btc prints a series with points",
        passed=emissions.returncode == 0 and "points" in emissions.stdout,
        detail=f"exit {emissions.returncode}",
    )

    financials = run_cg("financials", "btc", "--duration", "m1")
    report.record_check(
        "financials btc prints the fees series",
        passed=financials.returncode == 0 and "Fees" in financials.stdout,
        detail=f"exit {financials.returncode}",
    )

    insights = run_cg("insights", "bitcoin")
    report.record_check(
        "insights bitcoin returns an empty list (endpoint ships no items today)",
        passed=insights.returncode == 0 and insights.stdout.strip() == "[]",
        detail=f"exit {insights.returncode}, stdout {insights.stdout.strip()[:40]!r}",
    )

    categories = run_cg("categories", "--contains", "meme")
    report.record_check(
        "categories --contains meme finds meme categories",
        passed=categories.returncode == 0 and "meme" in categories.stdout.lower(),
        detail=f"exit {categories.returncode}",
    )
