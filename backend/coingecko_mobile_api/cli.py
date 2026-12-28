import sys
from typing import Final

import typer
from typer.main import get_group

from coingecko_mobile_api.coins.cli import coins_command_line
from coingecko_mobile_api.market.cli import market_command_line

command_line: Final = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="CoinGecko mobile API client. `cg <query>` prices any coin; `cg --help` lists every endpoint command.",
)
command_line.add_typer(coins_command_line)
command_line.add_typer(market_command_line)


def run_command_line() -> None:
    """Lets ``cg btc`` mean ``cg price btc``."""
    match sys.argv[1:]:
        case [query, *options] if not query.startswith("-") and query not in get_group(command_line).commands:
            command_line(["price", query, *options])
        case arguments:
            command_line(arguments)
