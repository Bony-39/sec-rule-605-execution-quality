"""Plot paired reported execution-time gaps from the ranking replication."""

from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
INK = "#172e3c"
MUTED = "#485d67"
TEAL = "#137975"
LIGHT_TEAL = "#e4f2ed"
GRAY = "#74848c"
GRID = "#dce3e3"
GOLD = "#ac4a15"


def signed_tick(value, _position):
    return f"{value:+.0f}".replace("-", "−") if value else "0"


def main():
    cells = pd.read_csv(ROOT / "results/rank_cells.csv", dtype={"month": str})
    example = pd.read_csv(ROOT / "results/match_example.csv", dtype={"month": str}).iloc[0]
    x = cells.brokerage_minus_robinhood_ms
    y = cells.clearing_minus_robinhood_ms
    reversal = cells.reversal_50ms
    if not reversal.equals((x.ge(50) & y.le(-50)) | (x.le(-50) & y.ge(50))):
        raise ValueError("Reversal flags disagree with the signed gaps")

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "text.color": INK,
        "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    })
    fig = plt.figure(figsize=(13.6, 7.6), facecolor="white")
    fig.text(.075, .942, "Changing the reporting entity can reverse the speed ranking",
             size=23, weight="bold", va="top")
    fig.text(.075, .87, "Each dot compares Fidelity and its clearing firm, NFS, with Robinhood in one eligible market-order group.",
             size=12, color=MUTED)

    ax = fig.add_axes([.085, .28, .52, .455])
    # This linear view exposes the two 50 ms thresholds. Monthly rates include
    # points outside the view. The exact visible count is printed in the figure.
    x_min, x_max = -150, 950
    y_min, y_max = -125, 85
    ax.set(xlim=(x_min, x_max), ylim=(y_min, y_max))
    ax.add_patch(Rectangle((50, y_min), x_max - 50, -50 - y_min, color=LIGHT_TEAL, lw=0))
    ax.add_patch(Rectangle((x_min, 50), -50 - x_min, y_max - 50, color=LIGHT_TEAL, lw=0))
    for limit in (-50, 50):
        ax.axvline(limit, color=TEAL, lw=.85, linestyle=(0, (4, 4)))
        ax.axhline(limit, color=TEAL, lw=.85, linestyle=(0, (4, 4)))
    ax.axvline(0, color=GRAY, lw=1)
    ax.axhline(0, color=GRAY, lw=1)
    ax.scatter(x[~reversal], y[~reversal], s=11, c=GRAY, alpha=.44, linewidths=0)
    ax.scatter(x[reversal], y[reversal], s=11, c=TEAL, alpha=.49, linewidths=0)
    selected = cells.loc[(cells.month == example.month) & (cells.symbol == example.symbol)
                         & (cells.lot == example.lot) & (cells.size_floor_usd == example.size_floor_usd)]
    if len(selected) != 1:
        raise ValueError("The documented example must identify exactly one ranking cell")
    point = selected.iloc[0]
    px, py = point.brokerage_minus_robinhood_ms, point.clearing_minus_robinhood_ms
    ax.scatter([px], [py], s=54, facecolors="white", edgecolors=GOLD, linewidths=1.7, zorder=5)
    ax.annotate(f"{example.symbol} · {datetime.strptime(example.month, '%Y%m'):%b}",
                xy=(px, py), xytext=(px + 100, py - 13),
                fontsize=10, weight="bold", color=GOLD, ha="left", va="center",
                arrowprops={"arrowstyle": "-", "color": GOLD, "lw": 1},
                bbox={"boxstyle": "round,pad=0.12", "fc": "white", "ec": "none", "alpha": .95})
    ax.set(xticks=[-100, 0, 250, 500, 750], yticks=[-100, -50, 0, 50],
           xlabel="Fidelity brokerage minus Robinhood (ms)",
           ylabel="NFS minus Robinhood (ms)")
    ax.xaxis.set_major_formatter(FuncFormatter(signed_tick))
    ax.yaxis.set_major_formatter(FuncFormatter(signed_tick))
    ax.xaxis.labelpad = 10
    ax.yaxis.labelpad = 8
    ax.spines[["top", "right"]].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#94a4a9")
    ax.tick_params(length=3.5, color="#94a4a9")
    ax.set_title("Paired gaps in reported mean time", fontsize=14, weight="bold",
                 loc="left", pad=15)

    months = cells.groupby("month", sort=True).reversal_50ms.agg(["sum", "count"])
    bx = fig.add_axes([.695, .28, .255, .455])
    bx.set(xlim=(0, 1), ylim=(0, 1))
    bx.set_axis_off()
    bx.set_title("Reversals by month", fontsize=14, weight="bold", loc="left", pad=15)
    height = 1 / len(months)
    for index, (month, row) in enumerate(months.iterrows()):
        share = row["sum"] / row["count"]
        top = 1 - index * height
        label = datetime.strptime(month, "%Y%m").strftime("%b %Y")
        bx.text(0, top - .06, label, color=MUTED, size=11, va="center")
        bx.text(1, top - .06, f"{share:.1%}", size=19, color=TEAL,
                weight="bold", ha="right", va="center")
        bx.barh(top - .144, 1, height=.031, color="#e8edee", align="center")
        bx.barh(top - .144, share, height=.031, color=TEAL, align="center")
        bx.text(0, top - .219, f"{row['sum']:,} of {row['count']:,} eligible groups",
                size=10, color=MUTED, va="center")

    visible = x.between(x_min, x_max) & y.between(y_min, y_max)
    fig.add_artist(plt.Line2D([.075, .95], [.16, .16], transform=fig.transFigure, color=GRID))
    fig.text(.075, .112, "Positive gaps mean more reported time than Robinhood. Shading marks opposite signs with a gap of at least 50 ms on each axis.",
             size=10, color=INK)
    fig.text(.075, .069, f"Linear zoom shows {visible.sum():,} of {len(cells):,} groups. Monthly fractions use all eligible groups. Source: public SEC Rule 605 entity reports.",
             size=10, color=MUTED)
    target = ROOT / "figures/ranking-reversal.png"
    target.parent.mkdir(exist_ok=True)
    fig.savefig(target, dpi=160, facecolor="white", metadata={"Software": "Matplotlib"})
    plt.close(fig)


if __name__ == "__main__":
    main()
