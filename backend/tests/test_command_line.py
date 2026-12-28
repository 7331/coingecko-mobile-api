import subprocess
import sys
from unittest import TestCase

from typer.main import get_group

from coingecko_mobile_api.cli import command_line

LIST_LOADED_MODULES = """
import atexit, sys
from coingecko_mobile_api.cli import run_command_line
atexit.register(lambda: print(*sys.modules, file=sys.stderr))
run_command_line()
"""


class CommandLineTest(TestCase):
    """Only help pages, so no test needs the network."""

    def run_command_line(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-c", LIST_LOADED_MODULES, *arguments], capture_output=True, text=True, check=True
        )

    def test_help_loads_no_heavy_package(self) -> None:
        loaded = set(self.run_command_line("--help").stderr.split())
        self.assertIn("typer", loaded)
        self.assertEqual(loaded & {"httpx", "matplotlib", "pydantic", "pydantic_core", "uvloop"}, set())

    def test_a_coin_without_a_command_means_its_price(self) -> None:
        self.assertEqual(
            self.run_command_line("btc", "--help").stdout, self.run_command_line("price", "btc", "--help").stdout
        )

    def test_every_command_can_print_json(self) -> None:
        for name, command in get_group(command_line).commands.items():
            with self.subTest(command=name):
                self.assertIn("--json", [option for parameter in command.params for option in parameter.opts])
