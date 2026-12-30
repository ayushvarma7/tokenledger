"""Static charts for the README, drawn from saved results. These are not Databricks screenshots."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
RESULTS, OUT = ROOT / "results", ROOT / "docs" / "img"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, SOFT, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": INK,
                     "axes.edgecolor": GRID, "axes.labelcolor": SOFT, "xtick.color": SOFT,
                     "ytick.color": SOFT, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.left": False, "axes.grid": True, "axes.grid.axis": "y",
                     "grid.color": GRID, "axes.axisbelow": True, "legend.frameon": False,
                     "xtick.major.size": 0, "ytick.major.size": 0})


def rows(name: str) -> list[dict]:
    with (RESULTS / "analysis" / f"{name}.csv").open() as fh:
        return list(csv.DictReader(fh))


def titled(ax, title: str, note: str) -> None:
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", pad=24)
    ax.text(0, 1.03, note, transform=ax.transAxes, color=SOFT, fontsize=9)


def copied_days() -> None:
    days = json.loads((RESULTS / "daily_january.json").read_text())
    fig, ax = plt.subplots(figsize=(9, 3.8))
    x = np.arange(len(days))
    real = [d["requests"] - d["copied"] for d in days]
    copied = [d["copied"] for d in days]
    ax.bar(x, real, width=0.7, color=BLUE, label="Used once")
    ax.bar(x, copied, width=0.7, bottom=real, color=ORANGE, edgecolor="white", linewidth=1,
           label="Repeats an earlier day exactly")
    ax.set_xticks(x[::3], [str(int(d["day"][-2:])) for d in days][::3])
    ax.set_xlabel("January 2024")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:.0f}K"))
    ax.legend(loc="upper right", ncols=2, bbox_to_anchor=(1, 1.13))
    titled(ax, "Ten days of January 2024 are copies of other days", "Requests per day, BurstGPT_2.csv")
    fig.savefig(OUT / "copied_days.png", dpi=160, bbox_inches="tight")


def tokens_and_cost() -> None:
    data = rows("q02_tokens_against_cost")
    data.sort(key=lambda r: float(r["share_of_cost"]))
    names = [f"{r['model'].upper().replace('-TURBO', '')} {r['token_direction'].lower()}" for r in data]
    y = np.arange(len(data))
    fig, ax = plt.subplots(figsize=(9, 3.6))
    for shift, key, color, label in ((0.19, "share_of_cost", BLUE, "Share of cost"),
                                     (-0.19, "share_of_tokens", ORANGE, "Share of tokens")):
        values = [float(r[key]) for r in data]
        ax.barh(y + shift, values, height=0.34, color=color, label=label)
        for yy, v in zip(y + shift, values, strict=True):
            ax.text(v + 0.008, yy, f"{v:.0%}" if v >= 0.01 else f"{v:.1%}", va="center", fontsize=9)
    ax.set_yticks(y, names)
    ax.tick_params(axis="y", colors=INK)
    ax.grid(False)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.legend(loc="lower right")
    titled(ax, "Most tokens are cheap. Most cost is GPT-4.", "Billed usage at published list prices")
    fig.savefig(OUT / "tokens_and_cost.png", dpi=160, bbox_inches="tight")


def caching() -> None:
    data = rows("cache_simulation")
    fig, ax = plt.subplots(figsize=(9, 4))
    sizes = ["1000", "5000", "10000", "50000", "unlimited"]
    for trace, color, name in (("conversation", BLUE, "Conversation"), ("toolagent", ORANGE, "Tools and agents"),
                               ("synthetic", AQUA, "Synthetic")):
        got = {r["cached_blocks"]: float(r["input_cost_with_write_fee"]) for r in data if r["trace"] == trace}
        values = [got[s] for s in sizes]
        ax.plot(range(5), values, color=color, linewidth=2, marker="o", markersize=8, markeredgecolor="white")
        ax.text(4.12, values[-1], name, va="center", color=INK, fontsize=9)
    ax.axhline(1, color=SOFT, linewidth=1)
    ax.text(4.95, 1.015, "no caching", color=SOFT, fontsize=9, ha="right")
    ax.set_xticks(range(5), ["1K", "5K", "10K", "50K", "Unlimited"])
    ax.set_xlabel("Cache size, in blocks of 512 tokens")
    ax.set_xlim(-0.2, 5)
    ax.set_ylim(0.4, 1.3)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    titled(ax, "A small prompt cache can cost more than no cache",
           "Input cost against no caching. Reads at 0.10x, writes at 1.25x the input price")
    fig.savefig(OUT / "caching.png", dpi=160, bbox_inches="tight")


def conversation() -> None:
    data = [r for r in rows("q05_conversation_growth") if int(r["turn"]) <= 14]
    x = [int(r["turn"]) for r in data]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    for key, color, name in (("average_input", BLUE, "Prompt sent"), ("average_output", ORANGE, "Answer")):
        values = [float(r[key]) for r in data]
        ax.plot(x, values, color=color, linewidth=2, marker="o", markersize=7, markeredgecolor="white")
        ax.text(x[-1] + 0.25, values[-1], name, va="center", fontsize=9)
    ax.set_xticks(x)
    ax.set_xlim(0.7, 16)
    ax.set_ylim(0)
    ax.set_xlabel("Turn in the conversation")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    titled(ax, "Prompts grow for five turns, then level off", "Average tokens per successful chat turn, June to September 2024")
    fig.savefig(OUT / "conversation.png", dpi=160, bbox_inches="tight")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for draw in (copied_days, tokens_and_cost, caching, conversation):
        draw()
        print(draw.__name__)


if __name__ == "__main__":
    main()
