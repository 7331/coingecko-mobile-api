from annotationlib import Format, get_annotations
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import inspect
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
from typing import ClassVar, get_type_hints, override
from unittest import TestCase
from urllib.parse import urlsplit

from pydantic import TypeAdapter
from pydantic_core import from_json, to_json
from typer.main import get_group
from typer.testing import CliRunner

from coingecko_mobile_api.cli import command_line
from coingecko_mobile_api.client import CoinGeckoClient
from coingecko_mobile_api.coins.candlestick_chart import CandlestickChart
from coingecko_mobile_api.coins.service import CoinService


class ExampleHandler(BaseHTTPRequestHandler):
    """Answers like CoinGecko, with the documented examples."""

    replies: ClassVar[dict[str, object]]

    def do_GET(self) -> None:
        self.send_response(200)
        self.end_headers()
        self.wfile.write(to_json(self.replies[urlsplit(self.path).path]))

    @override
    def log_message(self, format: str, *args: object) -> None:
        pass


class DocumentationTest(TestCase):
    """The documentation says what the code returns, so a changed model or method has to change it too."""

    @override
    def setUp(self) -> None:
        project_directory = Path(__file__).parents[1]
        self.readme = (project_directory / "README.md").read_text()
        responses = (project_directory / "docs/responses.md").read_text()
        self.examples = {
            name: from_json(block)
            for name, block in re.findall(
                r"^### `([^`]+)`\n(?:(?!```|#).*\n)*```json\n((?s:.+?))^```$", responses, re.MULTILINE
            )
        }
        # Table rows of a method or command that returns the example of another section.
        self.same_as = dict(re.findall(r"^\| `([^`]+)` \| \[`([^`]+)`\]", responses, re.MULTILINE))

    def test_every_example_is_exactly_what_its_method_returns(self) -> None:
        documented = set()
        for owner in (CoinGeckoClient, CoinService):
            for name, method in inspect.getmembers(owner, inspect.isfunction):
                if name in {"__init__", "fetch_reply"}:
                    continue
                with self.subTest(method=name):
                    example = self.examples[self.same_as.get(name, name)]
                    result = TypeAdapter(get_type_hints(method)["return"]).validate_python(example)
                    self.assertEqual(from_json(to_json(result, by_alias=True)), example)
                documented.add(name)
        methods_with_a_row = {name for name in self.same_as if not name.startswith("cg ")}
        self.assertEqual(documented, (set(self.examples) - {"cg global"}) | methods_with_a_row)

    def test_every_command_prints_its_example(self) -> None:
        commands = [name.split()[1:] for name in self.same_as if name.startswith("cg ")]
        self.assertEqual({arguments[0] for arguments in commands}, set(get_group(command_line).commands))
        ExampleHandler.replies = {
            "/api/v3/coins_lite": self.examples["fetch_market_coins"],
            "/api/v3/global": self.examples["cg global"],
            "/api/v3/news": self.examples["fetch_news_feed"],
            "/api/v3/news/bitcoin": self.examples["fetch_coin_news"],
            "/api/mobile/search": self.examples["search"],
            "/api/mobile/coins/bitcoin": self.examples["fetch_coin"],
            "/api/mobile/coins/bitcoin/ohlc": [list(candle.values()) for candle in self.examples["fetch_candles"]],
            "/api/mobile/coins/bitcoin/tickers": self.examples["fetch_coin_tickers"],
        }
        server = ThreadingHTTPServer(("127.0.0.1", 0), ExampleHandler)
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever).start()
        self.addCleanup(server.shutdown)
        with TemporaryDirectory() as folder:
            environment = {
                "COINGECKO_API_BASE_URL": f"http://127.0.0.1:{server.server_port}",
                "COINGECKO_LOOKUP_CACHE_DIRECTORY": folder,
            }
            for arguments in commands:
                with self.subTest(command=arguments[0]):
                    result = CliRunner().invoke(command_line, arguments, env=environment)
                    self.assertEqual(result.exit_code, 0, result.output)
                    self.assertEqual(from_json(result.stdout), self.examples[self.same_as[f"cg {' '.join(arguments)}"]])

    def test_the_readme_lists_every_method_with_its_return_type(self) -> None:
        for owner in (CoinGeckoClient, CoinService, CandlestickChart):
            for name, method in inspect.getmembers(owner, inspect.isfunction):
                if name == "__init__":
                    continue
                with self.subTest(method=f"{owner.__name__}.{name}"):
                    returned = get_annotations(method, format=Format.STRING)["return"].replace("|", r"\|")
                    self.assertRegex(self.readme, rf"(?m)^\| \[?`{name}\([^|]*\| `{re.escape(returned)}` \|")
