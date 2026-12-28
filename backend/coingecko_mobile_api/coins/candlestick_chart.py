from datetime import UTC, datetime
from typing import Final

import matplotlib.axes
import matplotlib.figure
import matplotlib.patches

from coingecko_mobile_api.models import Candle

UP_COLOR: Final = "#2ebd85"
DOWN_COLOR: Final = "#f6465d"
BACKGROUND_COLOR: Final = "#141414"
PANEL_COLOR: Final = "#1d1d20"
GRID_COLOR: Final = "#2b2b2e"
TEXT_COLOR: Final = "#d9d9d9"
BODY_WIDTH: Final = 0.62


class CandlestickChart:
    """A dark candlestick picture of a coin's price."""

    def __init__(self, candles: list[Candle], *, coin_name: str, days_label: str, vs_currency: str) -> None:
        self.candles = candles
        self.coin_name = coin_name
        self.days_label = days_label
        self.vs_currency = vs_currency
        self.currency_sign = "$" if vs_currency.lower() == "usd" else ""
        self.highest = max(candle.high_price for candle in candles)
        self.lowest = min(candle.low_price for candle in candles)

    def save(self, output_path: str) -> None:
        figure = matplotlib.figure.Figure(figsize=(10.2, 5.6), dpi=150, facecolor=BACKGROUND_COLOR)
        axes = figure.add_subplot()
        self.style_axes(axes)
        self.draw_candles(axes)
        self.label_prices(axes)
        figure.tight_layout()
        figure.savefig(output_path, facecolor=BACKGROUND_COLOR)

    def style_axes(self, axes: matplotlib.axes.Axes) -> None:
        margin = (self.highest - self.lowest) * 0.1
        axes.set_facecolor(PANEL_COLOR)
        axes.set_ylim(self.lowest - margin, self.highest + margin)
        axes.set_xlim(-1, len(self.candles))
        axes.grid(color=GRID_COLOR, linewidth=0.6)
        axes.tick_params(colors=TEXT_COLOR, labelsize=9)
        for spine in axes.spines.values():
            spine.set_color(GRID_COLOR)
        axes.yaxis.set_major_formatter(lambda value, _position: f"{self.currency_sign}{value:,.2f}")
        positions = range(0, len(self.candles), max(1, len(self.candles) // 8))
        opening_times = [
            datetime.fromtimestamp(self.candles[position].timestamp_unix_milliseconds / 1000, tz=UTC)
            for position in positions
        ]
        axes.set_xticks(list(positions), labels=[f"{opening_time:%d %b %H:%M}" for opening_time in opening_times])

    def draw_candles(self, axes: matplotlib.axes.Axes) -> None:
        smallest_body = (self.highest - self.lowest) * 0.002
        for position, candle in enumerate(self.candles):
            color = UP_COLOR if candle.close_price >= candle.open_price else DOWN_COLOR
            axes.plot([position, position], [candle.low_price, candle.high_price], color=color, linewidth=1.1, zorder=2)
            axes.add_artist(
                matplotlib.patches.Rectangle(
                    (position - BODY_WIDTH / 2, min(candle.open_price, candle.close_price)),
                    BODY_WIDTH,
                    abs(candle.close_price - candle.open_price) or smallest_body,
                    facecolor=color,
                    edgecolor=color,
                    linewidth=0.6,
                    zorder=3,
                )
            )

    def label_prices(self, axes: matplotlib.axes.Axes) -> None:
        highs = [candle.high_price for candle in self.candles]
        lows = [candle.low_price for candle in self.candles]
        for price, position, offset in (
            (self.highest, highs.index(self.highest), 8),
            (self.lowest, lows.index(self.lowest), -14),
        ):
            axes.annotate(
                f"{self.currency_sign}{price:,.2f}",
                (position, price),
                xytext=(0, offset),
                textcoords="offset points",
                ha="center",
                color=TEXT_COLOR,
                fontsize=8.5,
            )
        axes.set_title(
            f"{self.days_label} {self.coin_name} Graph\n"
            f"Price: {self.currency_sign}{self.candles[-1].close_price:,.2f} {self.vs_currency.upper()}",
            loc="left",
            color=TEXT_COLOR,
            fontsize=11,
            fontweight="bold",
            pad=14,
        )
