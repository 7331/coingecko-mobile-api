from collections.abc import Awaitable, Callable
from typing import Annotated, Final, NoReturn

import typer
lazy import httpx
lazy from pydantic_core import to_json
lazy from rich.console import Console
lazy from rich.table import Table
lazy import uvloop

lazy from coingecko_mobile_api.client import CoinGeckoClient, open_http_client
lazy from coingecko_mobile_api.configuration import CommandLineSettings

CURRENCY_SYMBOLS: Final = {"usd": "$", "eur": "€", "gbp": "£", "jpy": "¥", "btc": "₿", "eth": "Ξ"}
NUMBER_SUFFIXES: Final = ((1_000_000_000_000, "T"), (1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K"))
LONGEST_ERROR_REPLY: Final = 300

JSONOption = Annotated[bool, typer.Option("--json", help="Print the full model as JSON instead of a table")]


class CoinGeckoCommand:
    """Runs one ``cg`` command: asks CoinGecko, prints the answer, and turns a failure into an exit code."""

    def __init__(self) -> None:
        self.console = Console(highlight=False)

    def run_operation[Result](self, operation: Callable[[CoinGeckoClient], Awaitable[Result]]) -> Result:
        settings = CommandLineSettings()

        async def run_with_client() -> Result:
            async with open_http_client(
                base_url=settings.api_base_url, timeout_seconds=settings.api_request_timeout_seconds
            ) as http_client:
                return await operation(CoinGeckoClient(http_client))

        try:
            return uvloop.run(run_with_client())
        except httpx.HTTPStatusError as error:
            self.stop(
                f"CoinGecko answered {error.response.status_code}: {error.response.text[:LONGEST_ERROR_REPLY]}",
                exit_code=2,
            )
        except httpx.HTTPError as error:
            self.stop(f"Network error: {type(error).__name__} {error}", exit_code=1)
        except (ValueError, LookupError) as error:
            self.stop(f"CoinGecko's reply doesn't fit the model: {error}", exit_code=2)

    def stop(self, message: str, *, exit_code: int) -> NoReturn:
        typer.secho(message, err=True, fg=typer.colors.RED)
        raise typer.Exit(exit_code)

    def print_json(self, result: object) -> None:
        typer.echo(to_json(result, by_alias=True, indent=2).decode())

    def print_table(self, *, title: str, columns: list[str], rows: list[list[str]]) -> None:
        table = Table(*columns, title=title, show_lines=False, header_style="bold")
        for row in rows:
            table.add_row(*row)
        self.console.print(table)

    def format_number(self, value: float | None) -> str:
        if value is None:
            return "-"
        for threshold, suffix in NUMBER_SUFFIXES:
            if abs(value) >= threshold:
                return f"{value / threshold:,.2f}{suffix}"
        if abs(value) >= 1:
            return f"{value:,.2f}"
        return f"{value:,.6f}".rstrip("0").rstrip(".")

    def format_money(self, value: float | None, *, currency: str) -> str:
        if value is None:
            return "-"
        if symbol := CURRENCY_SYMBOLS.get(currency.lower()):
            return f"{symbol}{self.format_number(value)}"
        return f"{self.format_number(value)} {currency.upper()}"

    def format_percentage(self, value: float | None, *, decimals: int = 2) -> str:
        return "-" if value is None else f"{value:+.{decimals}f}%"

    def format_trend(self, value: float) -> str:
        return f"[green]↑ {value:+.2f}%[/]" if value >= 0 else f"[red]↓ {value:+.2f}%[/]"

    def shorten_text(self, text: str, *, maximum_length: int = 90) -> str:
        return text if len(text) <= maximum_length else f"{text[: maximum_length - 3]}..."
