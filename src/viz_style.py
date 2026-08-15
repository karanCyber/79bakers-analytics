"""Shared chart styling.

One palette for the whole project — the same hexes are also written into
powerbi/theme.json so the notebook charts and the Power BI report are visibly
one system.

The categorical order is fixed and never cycled: slot 1 is always the first
series, slot 2 the second. Colour follows the entity, not its rank, so a
filtered chart never repaints the survivors.
"""

import matplotlib as mpl
import matplotlib.pyplot as plt

# Categorical slots, in fixed assignment order (light surface).
SERIES = [
    "#2a78d6",  # 1 blue
    "#eb6834",  # 2 orange
    "#1baf7a",  # 3 aqua
    "#eda100",  # 4 yellow
    "#e87ba4",  # 5 magenta
    "#008300",  # 6 green
    "#4a3aa7",  # 7 violet
    "#e34948",  # 8 red
]

# Single-hue ramp for magnitude (light -> dark).
SEQUENTIAL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
GOOD = "#0ca30c"
CRITICAL = "#d03b3b"


def apply_style() -> None:
    """Recessive chrome, thin marks, text in ink tokens rather than series colour."""
    mpl.rcParams.update({
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "sans-serif"],
        "font.size": 10,
        "axes.titlesize": 13,
        "axes.titleweight": "600",
        "axes.titlelocation": "left",
        # Deep enough to clear the subtitle line that sits just above the axes.
        "axes.titlepad": 30,
        "axes.labelsize": 10,
        "axes.labelcolor": INK_SECONDARY,
        "axes.edgecolor": AXIS,
        "axes.linewidth": 1.0,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,   # gridlines stay behind the marks, never across them
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 1.0,
        "text.color": INK,
        "xtick.color": INK_MUTED,
        "ytick.color": INK_MUTED,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "lines.linewidth": 2.0,
        "lines.markersize": 8,
        "legend.frameon": False,
        "legend.fontsize": 9,
        "figure.dpi": 130,
        "savefig.dpi": 130,
        "savefig.bbox": "tight",
    })


def subtitle(ax, text: str) -> None:
    """A subtitle that stays in secondary ink instead of borrowing a series colour."""
    ax.text(0, 1.015, text, transform=ax.transAxes, fontsize=9.5,
            color=INK_SECONDARY, va="bottom", ha="left")


def money_axis(ax, which: str = "y", unit: str | None = None) -> None:
    """Currency ticks, so the reader never has to guess the unit.

    Pass unit="L" to hold every tick in lakh. Without it an axis spanning the
    ₹1 lakh boundary mixes "₹80,000" and "₹1.0 L" on the same scale, which
    reads as two different units on one axis.
    """
    from matplotlib.ticker import FuncFormatter

    if unit == "L":
        formatter = FuncFormatter(lambda v, _: f"₹{v / 100_000:.1f} L")
    else:
        formatter = FuncFormatter(lambda v, _: inr(v))
    (ax.yaxis if which == "y" else ax.xaxis).set_major_formatter(formatter)


def inr(value: float) -> str:
    """Indian numbering — lakh and crore, because that is how the owner reads it."""
    if abs(value) >= 10_000_000:
        return f"₹{value / 10_000_000:.2f} Cr"
    if abs(value) >= 100_000:
        return f"₹{value / 100_000:.1f} L"
    # Below a lakh, print the actual figure. Rounding order values to "₹1k"
    # collapses ₹1,149 and ₹1,289 into the same label, which is the difference
    # the chart exists to show.
    return f"₹{value:,.0f}"


def save(fig, path) -> None:
    fig.savefig(path)
    plt.close(fig)
    print(f"  chart -> {path.name}")
