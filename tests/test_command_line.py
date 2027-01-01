import subprocess
import sys
from unittest import TestCase

from typer.main import get_group

from coingecko_mobile_api.cli import command_line, format_global_total, format_number


class CommandLineTest(TestCase):
    """Help, configuration and display without contacting CoinGecko."""

    def run_command_line(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        list_loaded_modules = """
import atexit, sys
from coingecko_mobile_api.cli import run_command_line
atexit.register(lambda: print(*sys.modules, file=sys.stderr))
run_command_line()
"""
        return subprocess.run(
            [sys.executable, "-c", list_loaded_modules, *arguments], capture_output=True, text=True, check=True
        )

    def test_help_loads_no_heavy_package(self) -> None:
        loaded = set(self.run_command_line("--help").stderr.split())
        self.assertIn("typer", loaded)
        self.assertEqual(loaded & {"httpx2", "matplotlib", "pydantic", "pydantic_core", "uvloop"}, set())

    def test_a_coin_without_a_command_means_its_price(self) -> None:
        self.assertEqual(
            self.run_command_line("btc", "--help").stdout, self.run_command_line("price", "btc", "--help").stdout
        )

    def test_every_command_can_print_json(self) -> None:
        for name, command in get_group(command_line).commands.items():
            with self.subTest(command=name):
                self.assertIn("--json", [option for parameter in command.params for option in parameter.opts])

    def test_bad_settings_stop_before_a_request_and_hide_input(self) -> None:
        for field, value in (
            ("API_BASE_URL", "https://"),
            ("API_REQUEST_TIMEOUT_SECONDS", "nan"),
            ("API_REQUEST_TIMEOUT_SECONDS", "0"),
            ("LOOKUP_CACHE_MAXIMUM_AGE_SECONDS", "-1"),
            ("LOOKUP_INDEX_SIZE", "0"),
            ("LOOKUP_INDEX_SIZE", "private-value"),
        ):
            setting = f"COINGECKO_{field}"
            with self.subTest(setting=setting, value=value):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        "from coingecko_mobile_api.cli import run_command_line; run_command_line()",
                        "global",
                    ],
                    env={"COINGECKO_API_BASE_URL": "http://127.0.0.1:1", setting: value},
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn(setting, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertNotIn("private-value", result.stderr)

    def test_a_chart_without_matplotlib_says_what_to_install_before_any_request(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; sys.modules['matplotlib'] = None; import coingecko_mobile_api.cli as cli; cli.run_command_line()",
                "chart",
                "btc",
            ],
            env={"COINGECKO_API_BASE_URL": "http://127.0.0.1:1"},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("coingecko-mobile-api[charts]", result.stderr)

    def test_nonzero_prices_keep_significant_digits(self) -> None:
        self.assertEqual(format_number(None), "-")
        self.assertEqual(format_number(0.0), "0")
        self.assertEqual(float(format_number(0.0000000123)), 0.0000000123)

    def test_usd_trends_only_accompany_usd_amounts(self) -> None:
        self.assertEqual(format_global_total(12.5, currency="eur", change_usd=1.5), "€12.50")
        self.assertIn("+1.50%", format_global_total(12.5, currency="usd", change_usd=1.5))
        self.assertEqual(format_global_total(None, currency="usd", change_usd=1.5), "-")
