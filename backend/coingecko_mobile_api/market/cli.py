from datetime import UTC, datetime
from typing import Annotated, Final

import typer

from coingecko_mobile_api.command import CoinGeckoCommand, JSONOption

NEWS_COINS_SHOWN: Final = 3
PAIRS_SHOWN: Final = 30
LARGEST_SHARES_SHOWN: Final = 5
COINS_SHOWN: Final = 15
CATEGORIES_SHOWN: Final = 80

command: Final = CoinGeckoCommand()
market_command_line: Final = typer.Typer()


@market_command_line.command("global")
def run_global_command(
    *, as_json: JSONOption = False, vs_currency: Annotated[str | None, typer.Option("--vs")] = None
) -> None:
    market = command.run_operation(lambda client: client.fetch_global_market_data(vs_currency=vs_currency))
    if as_json:
        command.print_json({"data": market})
        return
    command.console.print(
        f"[bold]Global market[/] · {market.active_cryptocurrencies:,} coins · {market.markets:,} exchanges · "
        f"fear & greed {market.fear_and_greed_index.value} ({market.fear_and_greed_index.sentiment})"
    )
    command.console.print(
        f"Total market cap {command.format_money(market.total_market_cap.get('usd'), currency='usd')} "
        f"{command.format_trend(market.market_cap_change_percentage_24h_usd)} · "
        f"volume {command.format_money(market.total_volume.get('usd'), currency='usd')} "
        f"{command.format_trend(market.volume_change_percentage_24h_usd)}"
    )
    largest_shares = sorted(market.market_cap_percentage.items(), key=lambda share: -(share[1] or 0.0))[
        :LARGEST_SHARES_SHOWN
    ]
    command.print_table(
        title="Dominance",
        columns=["Coin", "Share"],
        rows=[[symbol.upper(), f"{share or 0.0:.2f}%"] for symbol, share in largest_shares],
    )


@market_command_line.command("search")
def run_search_command(
    *,
    query: Annotated[str, typer.Argument(help="Search text")],
    vs_currency: Annotated[str, typer.Option("--vs")] = "usd",
    locale: Annotated[str, typer.Option("--locale")] = "en",
    as_json: JSONOption = False,
) -> None:
    results = command.run_operation(lambda client: client.search(query=query, vs_currency=vs_currency, locale=locale))
    if as_json:
        command.print_json(results)
        return
    command.print_table(
        title=f"Search {query!r} · {len(results.coins)} coins, {len(results.rwas)} RWAs, "
        f"{len(results.nft_contracts)} NFTs, {len(results.markets)} exchanges, {len(results.categories)} categories",
        columns=["#", "Symbol", "Name", "Price", "24h"],
        rows=[
            [
                "-" if coin.market_cap_rank is None else str(coin.market_cap_rank),
                coin.symbol.upper(),
                coin.name,
                command.format_money(coin.data.price, currency=vs_currency),
                command.format_percentage(coin.data.price_change_percentage_24h),
            ]
            for coin in results.coins[:COINS_SHOWN]
        ],
    )


@market_command_line.command("ticker")
def run_ticker_command(
    *,
    ticker_id: Annotated[int, typer.Argument(help="Numeric ticker id")],
    total_volume_btc: Annotated[float | None, typer.Option("--total-volume-btc")] = None,
    as_json: JSONOption = False,
) -> None:
    ticker = command.run_operation(
        lambda client: client.fetch_ticker_price_data(ticker_id=ticker_id, total_volume_btc=total_volume_btc)
    )
    if as_json:
        command.print_json(ticker)
        return
    centralization = "centralized" if ticker.centralized else "decentralized"
    volume_share = "-" if ticker.volume_percentage is None else ticker.volume_percentage
    command.console.print(f"[bold]{ticker.market_name}[/] · {ticker.market_identifier} · {centralization}")
    command.console.print(f"last {ticker.last} · volume {ticker.volume} · updated {ticker.last_updated}")
    command.console.print(f"converted last {ticker.converted_last} · volume share {volume_share}%")


@market_command_line.command("rates")
def run_rates_command(
    *,
    currency_filter: Annotated[str | None, typer.Argument(help="Only codes or names containing this text")] = None,
    as_json: JSONOption = False,
) -> None:
    exchange_rates = command.run_operation(lambda client: client.fetch_exchange_rates())
    if as_json:
        command.print_json({"rates": exchange_rates})
        return
    wanted = (currency_filter or "").lower()
    rows = [
        [code.upper(), rate.name, rate.unit, f"{rate.value:,.4f}", rate.rate_type]
        for code, rate in sorted(exchange_rates.items(), key=lambda item: item[1].value)
        if wanted in code.lower() or wanted in rate.name.lower()
    ]
    command.print_table(
        title=f"Exchange rates · {len(rows)} of {len(exchange_rates)} · units per 1 BTC",
        columns=["Code", "Name", "Unit", "Value", "Type"],
        rows=rows,
    )


@market_command_line.command("news-feed")
def run_news_feed_command(
    *,
    page: Annotated[int, typer.Option("--page", min=1)] = 1,
    locale: Annotated[str, typer.Option("--locale")] = "en",
    as_json: JSONOption = False,
) -> None:
    feed = command.run_operation(lambda client: client.fetch_news_feed(page=page, locale=locale))
    if as_json:
        command.print_json(feed)
        return
    command.print_table(
        title=f"News feed · page {page}",
        columns=["Updated", "Site", "Coins", "Title"],
        rows=[
            [
                f"{datetime.fromtimestamp(article.updated_at, tz=UTC):%Y-%m-%d %H:%M}",
                article.news_site,
                ", ".join(coin.crypto_symbol for coin in (article.coins or [])[:NEWS_COINS_SHOWN]),
                command.shorten_text(article.title),
            ]
            for article in feed.data
        ],
    )


@market_command_line.command("rwa")
def run_rwa_command(
    *,
    rwa_id: Annotated[str, typer.Argument(help="Real-world asset id from `cg search`, for example sandisk")],
    as_json: JSONOption = False,
) -> None:
    rwa = command.run_operation(lambda client: client.fetch_rwa(rwa_id=rwa_id))
    if as_json:
        command.print_json(rwa)
        return
    command.console.print(f"[bold]{rwa.name}[/] ({rwa.symbol.upper()}) · {rwa.asset_type} · {rwa.id}")


@market_command_line.command("derivatives")
def run_derivatives_command(
    *,
    exchange_id: Annotated[str, typer.Argument(help="Derivatives exchange id, for example aster or binance_futures")],
    base: Annotated[str | None, typer.Option("--base", help="Only pairs of this base asset, for example TAC")] = None,
    as_json: JSONOption = False,
) -> None:
    exchange = command.run_operation(
        lambda client: client.fetch_derivatives_exchange(exchange_id=exchange_id, include_tickers="unexpired")
    )
    pairs = [pair for pair in exchange.tickers or [] if base is None or pair.base.upper() == base.upper()]
    if as_json:
        exchange.tickers = pairs
        command.print_json(exchange)
        return
    pairs.sort(key=lambda pair: -(pair.open_interest_usd or 0.0))
    command.print_table(
        title=f"{exchange.name} · {len(pairs)} pairs (top {PAIRS_SHOWN} by open interest shown)",
        columns=["Pair", "Coin or RWA id", "Last", "24h", "Funding", "Open interest", "Basis"],
        rows=[
            [
                pair.symbol,
                pair.coin_id or pair.rwa_id or "-",
                command.format_number(pair.last),
                command.format_percentage(pair.h24_percentage_change),
                command.format_percentage(pair.funding_rate, decimals=3),
                command.format_money(pair.open_interest_usd, currency="usd"),
                command.format_percentage(pair.index_basis_percentage, decimals=3),
            ]
            for pair in pairs[:PAIRS_SHOWN]
        ],
    )


@market_command_line.command("categories")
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
        for category in command.run_operation(lambda client: client.fetch_coin_categories())
        if wanted in category.category_id or wanted in category.name.lower()
    ]
    if as_json:
        command.print_json(categories)
        return
    command.print_table(
        title=f"Categories · {len(categories)} shown",
        columns=["Category id", "Name"],
        rows=[[category.category_id, category.name] for category in categories[:CATEGORIES_SHOWN]],
    )
