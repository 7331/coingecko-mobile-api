from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import UTC, datetime
import sys
from typing import Annotated, Final, NoReturn

from rich.console import Console
import typer
from typer.main import get_group
lazy import httpx
lazy from pydantic import TypeAdapter
lazy from pydantic_core import to_json
lazy from rich.table import Table
lazy import uvloop

from coingecko_mobile_api.enums import ChartDays, CoinsOrder, CoinTickersOrder, TickersType, TokenomicsDuration
lazy from coingecko_mobile_api.client import CoinGeckoClient, open_http_client
lazy from coingecko_mobile_api.coins.candlestick_chart import CandlestickChart
lazy from coingecko_mobile_api.coins.service import CoinService
lazy from coingecko_mobile_api.configuration import CommandLineSettings
lazy from coingecko_mobile_api.models import Coin, CoinLite, CoinMarketData, FullCoin, MobileCoinDetail

CURRENCY_SYMBOLS: Final = {"usd": "$", "eur": "€", "gbp": "£", "jpy": "¥", "btc": "₿", "eth": "Ξ"}
NUMBER_SUFFIXES: Final = ((1_000_000_000_000, "T"), (1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K"))
LARGEST_COINS_CATEGORY_ID: Final = "300"
TICKERS_SHOWN: Final = 30
PAIRS_SHOWN: Final = 30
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
LocaleOption = Annotated[str, typer.Option("--locale")]
JSONOption = Annotated[bool, typer.Option("--json", help="Print the full model as JSON instead of a table")]

console: Final = Console(highlight=False)
command_line: Final = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="CoinGecko mobile API client. `cg <query>` prices any coin; `cg --help` lists every endpoint command.",
)


def run_operation[Result](operation: Callable[[CoinGeckoClient], Awaitable[Result]]) -> Result:
    settings = CommandLineSettings()

    async def run_with_client() -> Result:
        async with open_http_client(
            base_url=settings.api_base_url, timeout_seconds=settings.api_request_timeout_seconds
        ) as http_client:
            return await operation(CoinGeckoClient(http_client))

    try:
        return uvloop.run(run_with_client())
    except httpx.HTTPStatusError as error:
        stop(
            f"CoinGecko answered {error.response.status_code}: {error.response.text[:300]}",
            exit_code=2,
        )
    except httpx.HTTPError as error:
        stop(f"Network error: {type(error).__name__} {error}", exit_code=1)
    except (ValueError, LookupError) as error:
        stop(f"CoinGecko's reply doesn't fit the model: {error}", exit_code=2)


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
    return f"{value:,.6f}".rstrip("0").rstrip(".")


def format_money(value: float | None, *, currency: str) -> str:
    if value is None:
        return "-"
    if symbol := CURRENCY_SYMBOLS.get(currency.lower()):
        return f"{symbol}{format_number(value)}"
    return f"{format_number(value)} {currency.upper()}"


def format_percentage(value: float | None, *, decimals: int = 2) -> str:
    return "-" if value is None else f"{value:+.{decimals}f}%"


def format_trend(value: float) -> str:
    return f"[green]↑ {value:+.2f}%[/]" if value >= 0 else f"[red]↓ {value:+.2f}%[/]"


def shorten_text(text: str, *, maximum_length: int = 90) -> str:
    return text if len(text) <= maximum_length else f"{text[: maximum_length - 3]}..."


async def load_top_coins(client: CoinGeckoClient) -> list[CoinLite]:
    """The largest coins, kept in a file for an hour so most lookups need no extra request. A damaged file is replaced."""
    settings = CommandLineSettings()
    path = settings.lookup_cache_directory.expanduser() / "top_coins.json"
    with suppress(FileNotFoundError, ValueError):
        if datetime.now(UTC).timestamp() - path.stat().st_mtime <= settings.lookup_cache_maximum_age_seconds:
            return TypeAdapter(list[CoinLite]).validate_json(path.read_bytes())
    top_coins = await client.fetch_market_coins(
        vs_currency="usd", category_id=LARGEST_COINS_CATEGORY_ID, per_page=settings.lookup_index_size
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(to_json(top_coins))
    return top_coins


def run_coin_operation[Result](
    query: str, *, operation: Callable[[CoinGeckoClient, Coin], Awaitable[Result]]
) -> tuple[Coin, Result]:
    async def find_coin_first(client: CoinGeckoClient) -> tuple[Coin, Result]:
        if (coin := await CoinService(client).find_coin(query, top_coins=await load_top_coins(client))) is None:
            stop(f"no coin matches {query!r}", exit_code=UNKNOWN_COIN_EXIT_CODE)
        return coin, await operation(client, coin)

    return run_operation(find_coin_first)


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
    locale: LocaleOption = "en",
    order: Annotated[CoinsOrder, typer.Option("--order")] = CoinsOrder.MARKET_CAP_DESC,
    multiple_currencies: Annotated[bool, typer.Option("--multiple-currencies")] = False,
    full: Annotated[
        bool, typer.Option("--full", help="Fetch the plain v3 shape instead of the slim mobile shape")
    ] = False,
    as_json: JSONOption = False,
) -> None:
    async def list_coins(client: CoinGeckoClient) -> list[CoinLite] | list[FullCoin]:
        list_page = client.fetch_market_coins_full if full else client.fetch_market_coins
        return await list_page(
            vs_currency=vs_currency,
            category_id=category_id,
            page=page,
            per_page=per_page,
            locale=locale,
            order=order,
            multiple_currencies=multiple_currencies,
        )

    coins = run_operation(list_coins)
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
    localization: Annotated[bool, typer.Option("--localization/--no-localization")] = True,
    tickers: Annotated[bool, typer.Option("--tickers/--no-tickers")] = False,
    market_data: Annotated[bool, typer.Option("--market-data/--no-market-data")] = True,
    community_data: Annotated[bool, typer.Option("--community/--no-community")] = True,
    developer_data: Annotated[bool, typer.Option("--developer/--no-developer")] = True,
    sparkline: Annotated[bool, typer.Option("--sparkline/--no-sparkline")] = False,
    include_categories_details: Annotated[bool, typer.Option("--categories-details/--no-categories-details")] = True,
    as_json: JSONOption = False,
) -> None:
    coin, detail = run_coin_operation(
        query,
        operation=lambda client, coin: client.fetch_coin(
            coin_id=coin.id,
            localization=localization,
            tickers=tickers,
            market_data=market_data,
            community_data=community_data,
            developer_data=developer_data,
            sparkline=sparkline,
            include_categories_details=include_categories_details,
        ),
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
    if detail.tickers:
        console.print(f"[dim]{len(detail.tickers)} tickers included; use markets for the table[/]")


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
    if description := detail.description.get("en", "").strip():
        first_line = shorten_text(description.splitlines()[0], maximum_length=280)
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
    locale: LocaleOption = "en",
    as_json: JSONOption = False,
) -> None:
    coin, articles = run_coin_operation(
        query,
        operation=lambda client, coin: CoinService(client).fetch_news(
            coin, page=page, per_page=per_page, locale=locale
        ),
    )
    if as_json:
        print_json(articles)
        return
    print_guess(coin, query=query)
    if not articles:
        console.print(f"no news about {coin.id}; [bold]cg news-feed[/] shows the general feed")
        return
    print_table(
        title=f"News · {coin.id} · page {page}",
        columns=["Updated", "Site", "Title"],
        rows=[
            [article.updated_at[:16].replace("T", " "), article.news_site, shorten_text(article.title)]
            for article in articles
        ],
    )


@command_line.command("insights")
def run_insights_command(
    *,
    api_symbol: Annotated[str, typer.Argument(help="api_symbol, for example bitcoin")],
    locale: LocaleOption = "en",
    page: PageOption = 1,
    per_page: Annotated[int, typer.Option("--per-page", min=1)] = 10,
    as_json: JSONOption = False,
) -> None:
    insights = run_operation(
        lambda client: client.fetch_coin_insights(api_symbol=api_symbol, locale=locale, page=page, per_page=per_page)
    )
    if as_json or not insights:
        print_json(insights)
        return
    console.print(f"[bold]{len(insights)} insights[/]")


@command_line.command("allocation")
def run_allocation_command(*, query: QueryArgument, as_json: JSONOption = False) -> None:
    coin, allocation = run_coin_operation(
        query, operation=lambda client, coin: client.fetch_tokenomics_allocation(coin_id=coin.id)
    )
    if as_json:
        print_json({"id": coin.id, "data": allocation})
        return
    print_guess(coin, query=query)
    total_allocated = sum(holder.y for holder in allocation.allocations) or 1.0
    console.print(
        f"[bold]{coin.id} allocation[/] · supply {format_number(allocation.total_supply)} · "
        f"unlocked {format_number(allocation.total_unlocked_amount)} · "
        f"locked {format_number(allocation.total_locked_amount)} · updated {allocation.last_updated_at}"
    )
    print_table(
        title="Allocations",
        columns=["Holder", "Amount", "Share"],
        rows=[
            [holder.name, f"{holder.y:,.0f}", f"{holder.y / total_allocated * 100:.2f}%"]
            for holder in allocation.allocations
        ],
    )


@command_line.command("emissions")
def run_emissions_command(
    *, query: QueryArgument, vs_currency: CurrencyOption = "usd", as_json: JSONOption = False
) -> None:
    coin, emissions = run_coin_operation(
        query,
        operation=lambda client, coin: client.fetch_tokenomics_emissions(coin_id=coin.id, vs_currency=vs_currency),
    )
    if as_json:
        print_json(emissions)
        return
    print_guess(coin, query=query)
    for series in emissions:
        if series.data:
            latest = series.data[-1]
            latest_time = datetime.fromtimestamp(latest.timestamp_unix_milliseconds / 1000, tz=UTC)
            console.print(
                f"[bold]{series.name}[/] · {len(series.data)} points · latest {latest_time:%Y-%m-%d %H:%M}: "
                f"supply {format_number(latest.supply_amount)}, "
                f"value {format_money(latest.value_in_currency, currency=vs_currency)}"
            )


@command_line.command("financials")
def run_financials_command(
    *,
    query: QueryArgument,
    duration: Annotated[TokenomicsDuration, typer.Option("--duration")] = TokenomicsDuration.MONTH_1,
    vs_currency: CurrencyOption = "usd",
    as_json: JSONOption = False,
) -> None:
    coin, financials = run_coin_operation(
        query,
        operation=lambda client, coin: client.fetch_tokenomics_financials(
            coin_id=coin.id, duration=duration, vs_currency=vs_currency
        ),
    )
    if as_json:
        print_json(financials)
        return
    print_guess(coin, query=query)
    amounts_by_series = {series.name: [point.value_in_currency for point in series.data] for series in financials}
    print_table(
        title=f"{coin.id} financials · {duration} · in {vs_currency.upper()}",
        columns=["Series", "Points", "Latest", "Total", "Average"],
        rows=[
            [
                name,
                str(len(amounts)),
                format_money(amounts[-1] if amounts else None, currency=vs_currency),
                format_money(sum(amounts), currency=vs_currency),
                format_money(sum(amounts) / len(amounts) if amounts else None, currency=vs_currency),
            ]
            for name, amounts in amounts_by_series.items()
        ],
    )


@command_line.command("global")
def run_global_command(
    *, as_json: JSONOption = False, vs_currency: Annotated[str | None, typer.Option("--vs")] = None
) -> None:
    market = run_operation(lambda client: client.fetch_global_market_data(vs_currency=vs_currency))
    if as_json:
        print_json({"data": market})
        return
    console.print(
        f"[bold]Global market[/] · {market.active_cryptocurrencies:,} coins · {market.markets:,} exchanges · "
        f"fear & greed {market.fear_and_greed_index.value} ({market.fear_and_greed_index.sentiment})"
    )
    console.print(
        f"Total market cap {format_money(market.total_market_cap.get('usd'), currency='usd')} "
        f"{format_trend(market.market_cap_change_percentage_24h_usd)} · "
        f"volume {format_money(market.total_volume.get('usd'), currency='usd')} "
        f"{format_trend(market.volume_change_percentage_24h_usd)}"
    )
    largest_shares = sorted(market.market_cap_percentage.items(), key=lambda share: -(share[1] or 0.0))[:5]
    print_table(
        title="Dominance",
        columns=["Coin", "Share"],
        rows=[[symbol.upper(), f"{share or 0.0:.2f}%"] for symbol, share in largest_shares],
    )


@command_line.command("search")
def run_search_command(
    *,
    query: Annotated[str, typer.Argument(help="Search text")],
    vs_currency: CurrencyOption = "usd",
    locale: LocaleOption = "en",
    as_json: JSONOption = False,
) -> None:
    results = run_operation(lambda client: client.search(query=query, vs_currency=vs_currency, locale=locale))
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


@command_line.command("ticker")
def run_ticker_command(
    *,
    ticker_id: Annotated[int, typer.Argument(help="Numeric ticker id")],
    total_volume_btc: Annotated[float | None, typer.Option("--total-volume-btc")] = None,
    as_json: JSONOption = False,
) -> None:
    ticker = run_operation(
        lambda client: client.fetch_ticker_price_data(ticker_id=ticker_id, total_volume_btc=total_volume_btc)
    )
    if as_json:
        print_json(ticker)
        return
    centralization = "centralized" if ticker.centralized else "decentralized"
    volume_share = "-" if ticker.volume_percentage is None else ticker.volume_percentage
    console.print(f"[bold]{ticker.market_name}[/] · {ticker.market_identifier} · {centralization}")
    console.print(f"last {ticker.last} · volume {ticker.volume} · updated {ticker.last_updated}")
    console.print(f"converted last {ticker.converted_last} · volume share {volume_share}%")


@command_line.command("rates")
def run_rates_command(
    *,
    currency_filter: Annotated[str | None, typer.Argument(help="Only codes or names containing this text")] = None,
    as_json: JSONOption = False,
) -> None:
    exchange_rates = run_operation(lambda client: client.fetch_exchange_rates())
    if as_json:
        print_json({"rates": exchange_rates})
        return
    wanted = (currency_filter or "").lower()
    rows = [
        [code.upper(), rate.name, rate.unit, f"{rate.value:,.4f}", rate.rate_type]
        for code, rate in sorted(exchange_rates.items(), key=lambda item: item[1].value)
        if wanted in code.lower() or wanted in rate.name.lower()
    ]
    print_table(
        title=f"Exchange rates · {len(rows)} of {len(exchange_rates)} · units per 1 BTC",
        columns=["Code", "Name", "Unit", "Value", "Type"],
        rows=rows,
    )


@command_line.command("news-feed")
def run_news_feed_command(
    *,
    page: PageOption = 1,
    locale: LocaleOption = "en",
    as_json: JSONOption = False,
) -> None:
    feed = run_operation(lambda client: client.fetch_news_feed(page=page, locale=locale))
    if as_json:
        print_json(feed)
        return
    print_table(
        title=f"News feed · page {page}",
        columns=["Updated", "Site", "Coins", "Title"],
        rows=[
            [
                f"{datetime.fromtimestamp(article.updated_at, tz=UTC):%Y-%m-%d %H:%M}",
                article.news_site,
                ", ".join(coin.crypto_symbol for coin in (article.coins or [])[:3]),
                shorten_text(article.title),
            ]
            for article in feed.data
        ],
    )


@command_line.command("rwa")
def run_rwa_command(
    *,
    rwa_id: Annotated[str, typer.Argument(help="Real-world asset id from `cg search`, for example sandisk")],
    as_json: JSONOption = False,
) -> None:
    rwa = run_operation(lambda client: client.fetch_rwa(rwa_id=rwa_id))
    if as_json:
        print_json(rwa)
        return
    console.print(f"[bold]{rwa.name}[/] ({rwa.symbol.upper()}) · {rwa.asset_type} · {rwa.id}")


@command_line.command("derivatives")
def run_derivatives_command(
    *,
    exchange_id: Annotated[str, typer.Argument(help="Derivatives exchange id, for example aster or binance_futures")],
    base: Annotated[str | None, typer.Option("--base", help="Only pairs of this base asset, for example TAC")] = None,
    as_json: JSONOption = False,
) -> None:
    exchange = run_operation(
        lambda client: client.fetch_derivatives_exchange(exchange_id=exchange_id, include_tickers="unexpired")
    )
    pairs = [pair for pair in exchange.tickers or [] if base is None or pair.base.upper() == base.upper()]
    if as_json:
        exchange.tickers = pairs
        print_json(exchange)
        return
    pairs.sort(key=lambda pair: -(pair.open_interest_usd or 0.0))
    print_table(
        title=f"{exchange.name} · {len(pairs)} pairs (top {PAIRS_SHOWN} by open interest shown)",
        columns=["Pair", "Coin or RWA id", "Last", "24h", "Funding", "Open interest", "Basis"],
        rows=[
            [
                pair.symbol,
                pair.coin_id or pair.rwa_id or "-",
                format_number(pair.last),
                format_percentage(pair.h24_percentage_change),
                format_percentage(pair.funding_rate, decimals=3),
                format_money(pair.open_interest_usd, currency="usd"),
                format_percentage(pair.index_basis_percentage, decimals=3),
            ]
            for pair in pairs[:PAIRS_SHOWN]
        ],
    )


@command_line.command("categories")
def run_categories_command(
    *,
    contains: Annotated[
        str | None, typer.Option("--contains", help="Only categories whose id or name contains this text")
    ] = None,
    as_json: JSONOption = False,
) -> None:
    wanted = (contains or "").lower()
    categories = [
        category
        for category in run_operation(lambda client: client.fetch_coin_categories())
        if wanted in category.category_id or wanted in category.name.lower()
    ]
    if as_json:
        print_json(categories)
        return
    print_table(
        title=f"Categories · {len(categories)} shown",
        columns=["Category id", "Name"],
        rows=[[category.category_id, category.name] for category in categories[:80]],
    )


def run_command_line() -> None:
    """Lets ``cg btc`` mean ``cg price btc``."""
    match sys.argv[1:]:
        case [query, *options] if not query.startswith("-") and query not in get_group(command_line).commands:
            command_line(["price", query, *options])
        case arguments:
            command_line(arguments)
