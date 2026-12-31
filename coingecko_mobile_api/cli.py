from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import UTC, datetime
from importlib.util import find_spec
import sys
from typing import Annotated, Final, NoReturn

from rich.console import Console
import typer
from typer.main import get_group
lazy import httpx
lazy from pydantic import TypeAdapter, ValidationError
lazy from pydantic_core import to_json
lazy from rich.table import Table
lazy import uvloop

from coingecko_mobile_api.enums import ChartDays, CoinsOrder, CoinTickersOrder, TickersType
lazy from coingecko_mobile_api.client import CoinGeckoClient, open_http_client
lazy from coingecko_mobile_api.coins.candlestick_chart import CandlestickChart
lazy from coingecko_mobile_api.coins.service import CoinService
lazy from coingecko_mobile_api.configuration import CommandLineSettings
lazy from coingecko_mobile_api.models import Coin, CoinLite, CoinMarketData, MobileCoinDetail

CURRENCY_SYMBOLS: Final = {"usd": "$", "eur": "€", "gbp": "£", "jpy": "¥", "btc": "₿", "eth": "Ξ"}
NUMBER_SUFFIXES: Final = ((1_000_000_000_000, "T"), (1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K"))
LARGEST_COINS_CATEGORY_ID: Final = "300"
TICKERS_SHOWN: Final = 30
UNKNOWN_COIN_EXIT_CODE: Final = 3
CHART_LABELS: Final = {
    ChartDays.DAYS_1: "24H",
    ChartDays.DAYS_7: "7D",
    ChartDays.DAYS_14: "14D",
    ChartDays.DAYS_30: "30D",
    ChartDays.DAYS_90: "90D",
    ChartDays.DAYS_180: "180D",
    ChartDays.DAYS_365: "1Y",
    ChartDays.MAXIMUM: "MAX",
}

QueryArgument = Annotated[
    str, typer.Argument(help="Coin id, symbol or name, exact or fuzzy, for example bitcoin, BTC or bitcvoin")
]
CurrencyOption = Annotated[str, typer.Option("--vs")]
PageOption = Annotated[int, typer.Option("--page", min=1)]
JSONOption = Annotated[bool, typer.Option("--json", help="Print the full model as JSON instead of a table")]

console: Final = Console(highlight=False)
command_line: Final = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
    help="CoinGecko mobile API client. `cg <query>` prices any coin; `cg --help` lists the other commands.",
)


def read_settings() -> CommandLineSettings:
    try:
        settings = CommandLineSettings()
    except ValidationError as error:
        fields = ", ".join(f"COINGECKO_{str(issue['loc'][0]).upper()}" for issue in error.errors(include_input=False))
        stop(f"Invalid settings: {fields}", exit_code=2)
    try:
        url = httpx.URL(settings.api_base_url)
    except httpx.InvalidURL:
        stop("Invalid COINGECKO_API_BASE_URL", exit_code=2)
    if url.scheme not in {"http", "https"} or not url.host or any(char.isspace() for char in settings.api_base_url):
        stop("COINGECKO_API_BASE_URL needs an HTTP or HTTPS address with a host", exit_code=2)
    if settings.api_request_timeout_seconds <= 0:
        stop("COINGECKO_API_REQUEST_TIMEOUT_SECONDS must be positive", exit_code=2)
    if settings.lookup_cache_maximum_age_seconds < 0:
        stop("COINGECKO_LOOKUP_CACHE_MAXIMUM_AGE_SECONDS cannot be negative", exit_code=2)
    if settings.lookup_index_size < 1:
        stop("COINGECKO_LOOKUP_INDEX_SIZE must be positive", exit_code=2)
    return settings


def run_operation[Result](
    operation: Callable[[CoinGeckoClient], Awaitable[Result]], *, settings: CommandLineSettings
) -> Result:
    async def run_with_client() -> Result:
        async with open_http_client(
            base_url=settings.api_base_url, timeout_seconds=settings.api_request_timeout_seconds
        ) as http_client:
            return await operation(CoinGeckoClient(http_client))

    try:
        return uvloop.run(run_with_client())
    except httpx.HTTPStatusError as error:
        stop(f"CoinGecko answered HTTP {error.response.status_code}", exit_code=2)
    except httpx.HTTPError as error:
        stop(f"Network error: {type(error).__name__}", exit_code=1)
    except OSError as error:
        stop(f"Cannot use the coin cache: {error.strerror}", exit_code=1)
    except (ValueError, LookupError) as error:
        stop(f"CoinGecko's reply doesn't fit the model: {type(error).__name__}", exit_code=2)


def stop(message: str, *, exit_code: int) -> NoReturn:
    typer.secho(message, err=True, fg=typer.colors.RED)
    raise typer.Exit(exit_code)


def print_json(result: object) -> None:
    typer.echo(to_json(result, by_alias=True, indent=2).decode())


def print_table(*, title: str, columns: list[str], rows: list[list[str]]) -> None:
    table = Table(*columns, title=title, show_lines=False, header_style="bold")
    for row in rows:
        table.add_row(*row)
    console.print(table)


def format_number(value: float | None) -> str:
    if value is None:
        return "-"
    for threshold, suffix in NUMBER_SUFFIXES:
        if abs(value) >= threshold:
            return f"{value / threshold:,.2f}{suffix}"
    if abs(value) >= 1:
        return f"{value:,.2f}"
    return f"{value:.6g}"


def format_money(value: float | None, *, currency: str) -> str:
    if value is None:
        return "-"
    if symbol := CURRENCY_SYMBOLS.get(currency.lower()):
        return f"{symbol}{format_number(value)}"
    return f"{format_number(value)} {currency.upper()}"


def format_percentage(value: float | None, *, decimals: int = 2) -> str:
    return "-" if value is None else f"{value:+.{decimals}f}%"


def format_global_total(value: float | None, *, currency: str, change_usd: float) -> str:
    """CoinGecko only reports the 24-hour change in USD."""
    amount = format_money(value, currency=currency)
    if currency != "usd" or value is None:
        return amount
    color, arrow = ("green", "↑") if change_usd >= 0 else ("red", "↓")
    return f"{amount} [{color}]{arrow} {change_usd:+.2f}%[/]"


def shorten_text(text: str, *, maximum_length: int = 90) -> str:
    return text if len(text) <= maximum_length else f"{text[: maximum_length - 3]}..."


async def load_top_coins(client: CoinGeckoClient, *, settings: CommandLineSettings) -> list[CoinLite]:
    """The largest coins, kept in a file for an hour so most lookups need no extra request. A damaged file is replaced."""
    path = settings.lookup_cache_directory.expanduser() / "top_coins.json"
    with suppress(FileNotFoundError, ValueError):
        if 0 <= datetime.now(UTC).timestamp() - path.stat().st_mtime < settings.lookup_cache_maximum_age_seconds:
            cached = TypeAdapter(list[CoinLite]).validate_json(path.read_bytes())
            if len(cached) >= settings.lookup_index_size:
                return cached[: settings.lookup_index_size]
    top_coins = await client.fetch_market_coins(
        vs_currency="usd", category_id=LARGEST_COINS_CATEGORY_ID, per_page=settings.lookup_index_size
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(to_json(top_coins))
    return top_coins


def run_coin_operation[Result](
    query: str, *, operation: Callable[[CoinGeckoClient, Coin], Awaitable[Result]]
) -> tuple[Coin, Result]:
    if not query.strip():
        stop("Enter a coin id, symbol or name", exit_code=UNKNOWN_COIN_EXIT_CODE)

    settings = read_settings()

    async def find_coin_first(client: CoinGeckoClient) -> tuple[Coin, Result]:
        top_coins = await load_top_coins(client, settings=settings)
        if (coin := await CoinService(client).find_coin(query, top_coins=top_coins)) is None:
            stop(f"no coin matches {query!r}", exit_code=UNKNOWN_COIN_EXIT_CODE)
        return coin, await operation(client, coin)

    return run_operation(find_coin_first, settings=settings)


def print_guess(coin: Coin, *, query: str) -> None:
    """Says which coin was picked when the query wasn't its exact id, symbol or name."""
    if query.strip().lower() not in {coin.id, coin.symbol.lower(), coin.name.lower()}:
        console.print(f"[dim]{query!r} → {coin.id} ({coin.name})[/]")


@command_line.command("price")
def run_price_command(
    *, query: QueryArgument, vs_currency: CurrencyOption = "usd", as_json: JSONOption = False
) -> None:
    coin, price = run_coin_operation(
        query, operation=lambda client, coin: CoinService(client).fetch_price_summary(coin, vs_currency=vs_currency)
    )
    if price is None:
        stop(f"CoinGecko has no {coin.id} price in {vs_currency}", exit_code=UNKNOWN_COIN_EXIT_CODE)
    if as_json:
        print_json(price)
        return
    currency = price.vs_currency
    rank = "" if price.market_cap_rank is None else f" #{price.market_cap_rank}"
    console.print(f"[bold]{price.name}[/] ({price.symbol.upper()}) · {price.coin_id}")
    console.print(
        f"[bold]{format_money(price.current_price, currency=currency)}[/] · "
        f"1h {format_percentage(price.price_change_percentage_1h)} · "
        f"24h {format_percentage(price.price_change_percentage_24h)} · "
        f"7d {format_percentage(price.price_change_percentage_7d)}"
    )
    console.print(
        f"mcap {format_money(price.market_cap, currency=currency)}{rank} · "
        f"vol {format_money(price.total_volume, currency=currency)} · "
        f"24h {format_money(price.low_24h, currency=currency)} - {format_money(price.high_24h, currency=currency)}"
    )
    console.print(
        f"circ {format_number(price.circulating_supply)} · max {format_number(price.max_supply)} · "
        f"ATH {format_money(price.ath, currency=currency)}"
    )


@command_line.command("coins")
def run_coins_command(
    *,
    vs_currency: CurrencyOption = "usd",
    category_id: Annotated[str, typer.Option("--category")] = LARGEST_COINS_CATEGORY_ID,
    page: PageOption = 1,
    per_page: Annotated[int, typer.Option("--per-page", min=1, max=300)] = 25,
    order: Annotated[CoinsOrder, typer.Option("--order")] = CoinsOrder.MARKET_CAP_DESC,
    as_json: JSONOption = False,
) -> None:
    coins = run_operation(
        lambda client: client.fetch_market_coins(
            vs_currency=vs_currency, category_id=category_id, page=page, per_page=per_page, order=order
        ),
        settings=read_settings(),
    )
    if as_json:
        print_json(coins)
        return
    currency = vs_currency.lower()
    print_table(
        title=f"Coins · {category_id} · page {page} · {len(coins)} items",
        columns=["#", "Symbol", "Name", "Price", "1h", "24h", "7d", "Market cap"],
        rows=[
            [
                str(coin.market_data.market_cap_rank),
                coin.symbol.upper(),
                coin.name,
                format_money(coin.market_data.current_price.get(currency), currency=currency),
                format_percentage(coin.market_data.price_change_percentage_1h_in_currency.get(currency)),
                format_percentage(coin.market_data.price_change_percentage_24h_in_currency.get(currency)),
                format_percentage(coin.market_data.price_change_percentage_7d_in_currency.get(currency)),
                format_money(coin.market_data.market_cap.get(currency), currency=currency),
            ]
            for coin in coins
        ],
    )


@command_line.command("coin")
def run_coin_command(
    *,
    query: QueryArgument,
    as_json: JSONOption = False,
) -> None:
    coin, detail = run_coin_operation(
        query,
        operation=lambda client, coin: client.fetch_coin(coin_id=coin.id, tickers=False),
    )
    if as_json:
        print_json(detail)
        return
    print_guess(coin, query=query)
    print_coin_profile(detail)
    if detail.market_data is not None:
        print_coin_market(detail.market_data)
    sentiment = detail.sentiment_votes_up_percentage
    print_parts(
        None if sentiment is None else f"sentiment up {sentiment:.1f}%",
        next((url for url in detail.links.homepage if url), None),
    )


def print_parts(*parts: str | None) -> None:
    if known_parts := [part for part in parts if part]:
        console.print(" · ".join(known_parts))


def print_coin_profile(detail: MobileCoinDetail) -> None:
    watchlists = detail.watchlist_portfolio_users
    console.print(f"[bold]{detail.name}[/] ({detail.symbol.upper()}) · {detail.id}")
    print_parts(
        None if detail.market_cap_rank is None else f"rank #{detail.market_cap_rank}",
        f"genesis {detail.genesis_date}" if detail.genesis_date else None,
        detail.hashing_algorithm,
        None if watchlists is None else f"{watchlists:,} watchlists",
    )
    if detail.categories:
        console.print(f"[dim]{', '.join(detail.categories)}[/]")
    if (description := detail.description.get("en")) and (lines := description.strip().splitlines()):
        first_line = shorten_text(lines[0], maximum_length=280)
        console.print(f"[dim]{first_line}[/]")


def print_coin_market(market_data: CoinMarketData) -> None:
    console.print(
        f"Price {format_money(market_data.current_price.get('usd'), currency='usd')} · "
        f"24h {format_percentage(market_data.price_change_percentage_24h)} · "
        f"7d {format_percentage(market_data.price_change_percentage_7d)} · "
        f"30d {format_percentage(market_data.price_change_percentage_30d)}"
    )
    console.print(
        f"circ {format_number(market_data.circulating_supply)} · total {format_number(market_data.total_supply)} · "
        f"max {format_number(market_data.max_supply)}"
    )


@command_line.command("chart")
def run_chart_command(
    *,
    query: QueryArgument,
    vs_currency: CurrencyOption = "usd",
    days: Annotated[ChartDays, typer.Option("--days")] = ChartDays.DAYS_1,
    output_path: Annotated[
        str | None, typer.Option("-o", "--output", help="Image path; defaults to ./<coin>-<days>.png")
    ] = None,
    as_json: JSONOption = False,
) -> None:
    if not as_json and find_spec("matplotlib") is None:
        stop("Drawing a chart needs the charts extra: install coingecko-mobile-api[charts], or add --json", exit_code=1)
    coin, candles = run_coin_operation(
        query,
        operation=lambda client, coin: client.fetch_candles(coin_id=coin.id, vs_currency=vs_currency, days=days),
    )
    if as_json:
        print_json(candles)
        return
    if not candles:
        stop(f"CoinGecko has no {coin.id} prices for this chart", exit_code=UNKNOWN_COIN_EXIT_CODE)
    print_guess(coin, query=query)
    image_path = output_path or f"{coin.id}-{days}.png"
    CandlestickChart(candles, coin_name=coin.name, days_label=CHART_LABELS[days], vs_currency=vs_currency).save(
        image_path
    )
    console.print(f"[bold]{len(candles)} candles[/] -> {image_path}")


@command_line.command("markets")
def run_markets_command(
    *,
    query: QueryArgument,
    exchanges_ids: Annotated[str, typer.Option("--exchanges")] = "",
    order: Annotated[CoinTickersOrder, typer.Option("--order")] = CoinTickersOrder.TRUST_SCORE_DESC,
    page: PageOption = 1,
    tickers_type: Annotated[TickersType, typer.Option("--type")] = TickersType.SPOT,
    as_json: JSONOption = False,
) -> None:
    coin, listed = run_coin_operation(
        query,
        operation=lambda client, coin: client.fetch_coin_tickers(
            coin_id=coin.id, exchanges_ids=exchanges_ids, order=order, page=page, tickers_type=tickers_type
        ),
    )
    if as_json:
        print_json(listed)
        return
    print_guess(coin, query=query)
    print_table(
        title=f"{listed.name} markets · {len(listed.tickers)} tickers (top {TICKERS_SHOWN} shown)",
        columns=["Pair", "Exchange", "Price", "24h volume", "Spread", "Trust", "Flags"],
        rows=[
            [
                f"{ticker.base}/{ticker.target}",
                ticker.market.name,
                format_number(ticker.last),
                format_money(ticker.converted_volume.usd, currency="usd"),
                "-" if ticker.bid_ask_spread_percentage is None else f"{ticker.bid_ask_spread_percentage:.3f}%",
                ticker.trust_score or ("-" if ticker.trust_rank is None else str(ticker.trust_rank)),
                "anomaly" if ticker.is_anomaly else "stale" if ticker.is_stale else "",
            ]
            for ticker in listed.tickers[:TICKERS_SHOWN]
        ],
    )


@command_line.command("news")
def run_news_command(
    *,
    query: QueryArgument,
    page: PageOption = 1,
    per_page: Annotated[int, typer.Option("--per-page", min=1, max=200)] = 10,
    as_json: JSONOption = False,
) -> None:
    coin, articles = run_coin_operation(
        query,
        operation=lambda client, coin: CoinService(client).fetch_news(coin, page=page, per_page=per_page),
    )
    if as_json:
        print_json(articles)
        return
    print_guess(coin, query=query)
    if not articles:
        console.print(f"no news about {coin.id}")
        return
    print_table(
        title=f"News · {coin.id} · page {page}",
        columns=["Updated", "Site", "Title"],
        rows=[
            [article.updated_at[:16].replace("T", " "), article.news_site, shorten_text(article.title)]
            for article in articles
        ],
    )


@command_line.command("global")
def run_global_command(
    *, as_json: JSONOption = False, vs_currency: Annotated[str | None, typer.Option("--vs")] = None
) -> None:
    currency = "usd" if vs_currency is None else vs_currency.strip().lower()
    if not currency:
        stop("Enter a currency after --vs", exit_code=2)
    market = run_operation(
        lambda client: client.fetch_global_market_data(vs_currency=None if vs_currency is None else currency),
        settings=read_settings(),
    )
    if as_json:
        print_json({"data": market})
        return
    market_cap = market.total_market_cap.get(currency)
    volume = market.total_volume.get(currency)
    if market_cap is None and volume is None:
        stop(f"CoinGecko has no global totals in {currency}", exit_code=UNKNOWN_COIN_EXIT_CODE)
    console.print(
        f"[bold]Global market[/] · {market.active_cryptocurrencies:,} coins · {market.markets:,} exchanges · "
        f"fear & greed {market.fear_and_greed_index.value} ({market.fear_and_greed_index.sentiment})"
    )
    console.print(
        f"Total market cap {format_global_total(market_cap, currency=currency, change_usd=market.market_cap_change_percentage_24h_usd)} · "
        f"volume {format_global_total(volume, currency=currency, change_usd=market.volume_change_percentage_24h_usd)}"
    )
    shares = [(share, symbol) for symbol, share in market.market_cap_percentage.items() if share is not None]
    print_table(
        title="Dominance",
        columns=["Coin", "Share"],
        rows=[[symbol.upper(), f"{share:.2f}%"] for share, symbol in sorted(shares, reverse=True)[:5]],
    )


@command_line.command("search")
def run_search_command(
    *,
    query: Annotated[str, typer.Argument(help="Search text")],
    vs_currency: CurrencyOption = "usd",
    as_json: JSONOption = False,
) -> None:
    if not query.strip():
        stop("Enter search text", exit_code=2)
    results = run_operation(
        lambda client: client.search(query=query, vs_currency=vs_currency), settings=read_settings()
    )
    if as_json:
        print_json(results)
        return
    print_table(
        title=f"Search {query!r} · {len(results.coins)} coins, {len(results.rwas)} RWAs, "
        f"{len(results.nft_contracts)} NFTs, {len(results.markets)} exchanges, {len(results.categories)} categories",
        columns=["#", "Symbol", "Name", "Price", "24h"],
        rows=[
            [
                "-" if coin.market_cap_rank is None else str(coin.market_cap_rank),
                coin.symbol.upper(),
                coin.name,
                format_money(coin.data.price, currency=vs_currency),
                format_percentage(coin.data.price_change_percentage_24h),
            ]
            for coin in results.coins[:15]
        ],
    )


def run_command_line() -> None:
    """Lets ``cg btc`` mean ``cg price btc``."""
    match sys.argv[1:]:
        case [query, *options] if not query.startswith("-") and query not in get_group(command_line).commands:
            command_line(["price", query, *options])
        case arguments:
            command_line(arguments)
