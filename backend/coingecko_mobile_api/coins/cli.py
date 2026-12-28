from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Annotated, Final

import typer

from coingecko_mobile_api.command import CoinGeckoCommand, JSONOption
from coingecko_mobile_api.enums import ChartDays, CoinsOrder, CoinTickersOrder, TickersType, TokenomicsDuration
lazy from coingecko_mobile_api.client import CoinGeckoClient
lazy from coingecko_mobile_api.coins.candlestick_chart import CandlestickChart
lazy from coingecko_mobile_api.coins.lookup_service import CoinLookupService
lazy from coingecko_mobile_api.coins.service import CoinService
lazy from coingecko_mobile_api.coins.top_coins_file import TopCoinsFile
lazy from coingecko_mobile_api.configuration import CommandLineSettings
lazy from coingecko_mobile_api.models import Coin, CoinLite, CoinMarketData, FullCoin, MobileCoinDetail

LARGEST_COINS_CATEGORY_ID: Final = "300"
TICKERS_SHOWN: Final = 30
LONGEST_DESCRIPTION: Final = 280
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

command: Final = CoinGeckoCommand()
coins_command_line: Final = typer.Typer()


async def find_coin(client: CoinGeckoClient, *, query: str) -> Coin:
    settings = CommandLineSettings()
    top_coins_file = TopCoinsFile(
        settings.lookup_cache_directory.expanduser() / "top_coins.json",
        maximum_age_seconds=settings.lookup_cache_maximum_age_seconds,
    )
    top_coins = top_coins_file.find_top_coins()
    if top_coins is None:
        top_coins = await client.fetch_market_coins(
            vs_currency="usd", category_id=LARGEST_COINS_CATEGORY_ID, per_page=settings.lookup_index_size
        )
        top_coins_file.write(top_coins)
    coin = await CoinLookupService(client=client, top_coins=top_coins).find_coin(query)
    if coin is None:
        command.stop(f"no coin matches {query!r}", exit_code=UNKNOWN_COIN_EXIT_CODE)
    return coin


def run_coin_operation[Result](
    query: str, *, operation: Callable[[CoinGeckoClient, Coin], Awaitable[Result]]
) -> tuple[Coin, Result]:
    async def find_coin_first(client: CoinGeckoClient) -> tuple[Coin, Result]:
        coin = await find_coin(client, query=query)
        return coin, await operation(client, coin)

    return command.run_operation(find_coin_first)


def print_guess(coin: Coin, *, query: str) -> None:
    """Says which coin was picked when the query wasn't its exact id, symbol or name."""
    if query.strip().lower() not in {coin.id, coin.symbol.lower(), coin.name.lower()}:
        command.console.print(f"[dim]{query!r} → {coin.id} ({coin.name})[/]")


@coins_command_line.command("price")
def run_price_command(
    *, query: QueryArgument, vs_currency: CurrencyOption = "usd", as_json: JSONOption = False
) -> None:
    coin, price = run_coin_operation(
        query, operation=lambda client, coin: CoinService(client).fetch_price_summary(coin, vs_currency=vs_currency)
    )
    if price is None:
        command.stop(f"CoinGecko has no {coin.id} price in {vs_currency}", exit_code=UNKNOWN_COIN_EXIT_CODE)
    if as_json:
        command.print_json(price)
        return
    currency = price.vs_currency
    rank = "" if price.market_cap_rank is None else f" #{price.market_cap_rank}"
    command.console.print(f"[bold]{price.name}[/] ({price.symbol.upper()}) · {price.coin_id}")
    command.console.print(
        f"[bold]{command.format_money(price.current_price, currency=currency)}[/] · "
        f"1h {command.format_percentage(price.price_change_percentage_1h)} · "
        f"24h {command.format_percentage(price.price_change_percentage_24h)} · "
        f"7d {command.format_percentage(price.price_change_percentage_7d)}"
    )
    command.console.print(
        f"mcap {command.format_money(price.market_cap, currency=currency)}{rank} · "
        f"vol {command.format_money(price.total_volume, currency=currency)} · "
        f"24h {command.format_money(price.low_24h, currency=currency)} - {command.format_money(price.high_24h, currency=currency)}"
    )
    command.console.print(
        f"circ {command.format_number(price.circulating_supply)} · max {command.format_number(price.max_supply)} · "
        f"ATH {command.format_money(price.ath, currency=currency)}"
    )


@coins_command_line.command("coins")
def run_coins_command(
    *,
    vs_currency: CurrencyOption = "usd",
    category_id: Annotated[str, typer.Option("--category")] = LARGEST_COINS_CATEGORY_ID,
    page: Annotated[int, typer.Option("--page", min=1)] = 1,
    per_page: Annotated[int, typer.Option("--per-page", min=1, max=300)] = 25,
    locale: Annotated[str, typer.Option("--locale")] = "en",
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

    coins = command.run_operation(list_coins)
    if as_json:
        command.print_json(coins)
        return
    currency = vs_currency.lower()
    command.print_table(
        title=f"Coins · {category_id} · page {page} · {len(coins)} items",
        columns=["#", "Symbol", "Name", "Price", "1h", "24h", "7d", "Market cap"],
        rows=[
            [
                str(coin.market_data.market_cap_rank),
                coin.symbol.upper(),
                coin.name,
                command.format_money(coin.market_data.current_price.get(currency), currency=currency),
                command.format_percentage(coin.market_data.price_change_percentage_1h_in_currency.get(currency)),
                command.format_percentage(coin.market_data.price_change_percentage_24h_in_currency.get(currency)),
                command.format_percentage(coin.market_data.price_change_percentage_7d_in_currency.get(currency)),
                command.format_money(coin.market_data.market_cap.get(currency), currency=currency),
            ]
            for coin in coins
        ],
    )


@coins_command_line.command("coin")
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
        command.print_json(detail)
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
        command.console.print(f"[dim]{len(detail.tickers)} tickers included; use markets for the table[/]")


def print_parts(*parts: str | None) -> None:
    if known_parts := [part for part in parts if part]:
        command.console.print(" · ".join(known_parts))


def print_coin_profile(detail: MobileCoinDetail) -> None:
    watchlists = detail.watchlist_portfolio_users
    command.console.print(f"[bold]{detail.name}[/] ({detail.symbol.upper()}) · {detail.id}")
    print_parts(
        None if detail.market_cap_rank is None else f"rank #{detail.market_cap_rank}",
        f"genesis {detail.genesis_date}" if detail.genesis_date else None,
        detail.hashing_algorithm,
        None if watchlists is None else f"{watchlists:,} watchlists",
    )
    if detail.categories:
        command.console.print(f"[dim]{', '.join(detail.categories)}[/]")
    if description := detail.description.get("en", "").strip():
        first_line = command.shorten_text(description.splitlines()[0], maximum_length=LONGEST_DESCRIPTION)
        command.console.print(f"[dim]{first_line}[/]")


def print_coin_market(market_data: CoinMarketData) -> None:
    command.console.print(
        f"Price {command.format_money(market_data.current_price.get('usd'), currency='usd')} · "
        f"24h {command.format_percentage(market_data.price_change_percentage_24h)} · "
        f"7d {command.format_percentage(market_data.price_change_percentage_7d)} · "
        f"30d {command.format_percentage(market_data.price_change_percentage_30d)}"
    )
    command.console.print(
        f"circ {command.format_number(market_data.circulating_supply)} · total {command.format_number(market_data.total_supply)} · "
        f"max {command.format_number(market_data.max_supply)}"
    )


@coins_command_line.command("chart")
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
        command.print_json(candles)
        return
    print_guess(coin, query=query)
    image_path = output_path or f"{coin.id}-{days}.png"
    CandlestickChart(candles, coin_name=coin.name, days_label=CHART_LABELS[days], vs_currency=vs_currency).save(
        image_path
    )
    command.console.print(f"[bold]{len(candles)} candles[/] -> {image_path}")


@coins_command_line.command("markets")
def run_markets_command(
    *,
    query: QueryArgument,
    exchanges_ids: Annotated[str, typer.Option("--exchanges")] = "",
    order: Annotated[CoinTickersOrder, typer.Option("--order")] = CoinTickersOrder.TRUST_SCORE_DESC,
    page: Annotated[int, typer.Option("--page", min=1)] = 1,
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
        command.print_json(listed)
        return
    print_guess(coin, query=query)
    command.print_table(
        title=f"{listed.name} markets · {len(listed.tickers)} tickers (top {TICKERS_SHOWN} shown)",
        columns=["Pair", "Exchange", "Price", "24h volume", "Spread", "Trust", "Flags"],
        rows=[
            [
                f"{ticker.base}/{ticker.target}",
                ticker.market.name,
                command.format_number(ticker.last),
                command.format_money(ticker.converted_volume.usd, currency="usd"),
                "-" if ticker.bid_ask_spread_percentage is None else f"{ticker.bid_ask_spread_percentage:.3f}%",
                ticker.trust_score or ("-" if ticker.trust_rank is None else str(ticker.trust_rank)),
                "anomaly" if ticker.is_anomaly else "stale" if ticker.is_stale else "",
            ]
            for ticker in listed.tickers[:TICKERS_SHOWN]
        ],
    )


@coins_command_line.command("news")
def run_news_command(
    *,
    query: QueryArgument,
    page: Annotated[int, typer.Option("--page", min=1)] = 1,
    per_page: Annotated[int, typer.Option("--per-page", min=1, max=200)] = 10,
    locale: Annotated[str, typer.Option("--locale")] = "en",
    as_json: JSONOption = False,
) -> None:
    coin, articles = run_coin_operation(
        query,
        operation=lambda client, coin: CoinService(client).fetch_news(
            coin, page=page, per_page=per_page, locale=locale
        ),
    )
    if as_json:
        command.print_json(articles)
        return
    print_guess(coin, query=query)
    if not articles:
        command.console.print(f"no news about {coin.id}; [bold]cg news-feed[/] shows the general feed")
        return
    command.print_table(
        title=f"News · {coin.id} · page {page}",
        columns=["Updated", "Site", "Title"],
        rows=[
            [article.updated_at[:16].replace("T", " "), article.news_site, command.shorten_text(article.title)]
            for article in articles
        ],
    )


@coins_command_line.command("insights")
def run_insights_command(
    *,
    api_symbol: Annotated[str, typer.Argument(help="api_symbol, for example bitcoin")],
    locale: Annotated[str, typer.Option("--locale")] = "en",
    page: Annotated[int, typer.Option("--page", min=1)] = 1,
    per_page: Annotated[int, typer.Option("--per-page", min=1)] = 10,
    as_json: JSONOption = False,
) -> None:
    insights = command.run_operation(
        lambda client: client.fetch_coin_insights(api_symbol=api_symbol, locale=locale, page=page, per_page=per_page)
    )
    if as_json or not insights:
        command.print_json(insights)
        return
    command.console.print(f"[bold]{len(insights)} insights[/]")


@coins_command_line.command("allocation")
def run_allocation_command(*, query: QueryArgument, as_json: JSONOption = False) -> None:
    coin, allocation = run_coin_operation(
        query, operation=lambda client, coin: client.fetch_tokenomics_allocation(coin_id=coin.id)
    )
    if as_json:
        command.print_json({"id": coin.id, "data": allocation})
        return
    print_guess(coin, query=query)
    total_allocated = sum(holder.y for holder in allocation.allocations) or 1.0
    command.console.print(
        f"[bold]{coin.id} allocation[/] · supply {command.format_number(allocation.total_supply)} · "
        f"unlocked {command.format_number(allocation.total_unlocked_amount)} · "
        f"locked {command.format_number(allocation.total_locked_amount)} · updated {allocation.last_updated_at}"
    )
    command.print_table(
        title="Allocations",
        columns=["Holder", "Amount", "Share"],
        rows=[
            [holder.name, f"{holder.y:,.0f}", f"{holder.y / total_allocated * 100:.2f}%"]
            for holder in allocation.allocations
        ],
    )


@coins_command_line.command("emissions")
def run_emissions_command(
    *, query: QueryArgument, vs_currency: CurrencyOption = "usd", as_json: JSONOption = False
) -> None:
    coin, emissions = run_coin_operation(
        query,
        operation=lambda client, coin: client.fetch_tokenomics_emissions(coin_id=coin.id, vs_currency=vs_currency),
    )
    if as_json:
        command.print_json(emissions)
        return
    print_guess(coin, query=query)
    for series in emissions:
        if series.data:
            latest = series.data[-1]
            latest_time = datetime.fromtimestamp(latest.timestamp_unix_milliseconds / 1000, tz=UTC)
            command.console.print(
                f"[bold]{series.name}[/] · {len(series.data)} points · latest {latest_time:%Y-%m-%d %H:%M}: "
                f"supply {command.format_number(latest.supply_amount)}, "
                f"value {command.format_money(latest.value_in_currency, currency=vs_currency)}"
            )


@coins_command_line.command("financials")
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
        command.print_json(financials)
        return
    print_guess(coin, query=query)
    amounts_by_series = {series.name: [point.value_in_currency for point in series.data] for series in financials}
    command.print_table(
        title=f"{coin.id} financials · {duration} · in {vs_currency.upper()}",
        columns=["Series", "Points", "Latest", "Total", "Average"],
        rows=[
            [
                name,
                str(len(amounts)),
                command.format_money(amounts[-1] if amounts else None, currency=vs_currency),
                command.format_money(sum(amounts), currency=vs_currency),
                command.format_money(sum(amounts) / len(amounts) if amounts else None, currency=vs_currency),
            ]
            for name, amounts in amounts_by_series.items()
        ],
    )
