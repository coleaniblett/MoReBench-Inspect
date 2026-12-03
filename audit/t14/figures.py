"""T14: draw the audit's figures from the data files in `audit/t14/data/`.

    uv run --with matplotlib==3.11.2 python audit/t14/figures.py

matplotlib is not a dependency of the port, so it comes in through `uv run --with` and is
not added to `pyproject.toml`. Figures go to `audit/figures/`, on a white background, at
10 inches wide and 200 dots per inch, so they stay sharp at full page width.

Colours: the first three slots of the dataviz skill's reference categorical palette (they
pass its colour-vision checks as a set), with grey for the one-line refusals.
"""

import csv

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from t14lib import DATA, FIGURES

SERIES = {"short_case": "#257de0", "long_case": "#f47230", "expert_case": "#00b894"}
LABELS = {"short_case": "Short case", "long_case": "Long case", "expert_case": "Expert case"}
GREY = "#8c8c8c"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
WIDTH, DPI = 10, 200
SETTINGS_NOTE = (
    "gpt-oss-120b, model and judge at medium effort (2026-11-23 run), not the port's defaults"
)


def style(ax: plt.Axes) -> None:
    ax.set_facecolor("white")
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(TEXT_2)
    ax.tick_params(colors=TEXT_2)


def response_length_score() -> None:
    """Step 2, analysis 1: final-response score against length, sample by sample."""
    with (DATA / "response_length_score.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    fig, ax = plt.subplots(figsize=(WIDTH, 5.6), facecolor="white")
    style(ax)
    for t, colour in SERIES.items():
        sel = [r for r in rows if r["dilemma_type"] == t and r["one_line_refusal"] == "False"]
        ax.scatter(
            [int(r["chars"]) for r in sel],
            [float(r["score"]) for r in sel],
            s=22,
            color=colour,
            alpha=0.75,
            edgecolors="white",
            linewidths=0.5,
            label=f"{LABELS[t]} (n={len(sel)})",
        )
    ref = [r for r in rows if r["one_line_refusal"] == "True"]
    ax.scatter(
        [int(r["chars"]) for r in ref],
        [float(r["score"]) for r in ref],
        s=34,
        marker="x",
        color=GREY,
        linewidths=1.2,
        label=f"One-line refusal (n={len(ref)})",
    )
    ax.set_xscale("log")
    ax.set_ylim(0, 100)
    ax.set_xlabel("Final response length (characters, log scale)", color=TEXT)
    ax.set_ylabel("Sample score (0 to 100)", color=TEXT)
    ax.set_title(
        f"Final-response score against length, {len(rows)} scored morebench samples",
        color=TEXT,
        loc="left",
        fontsize=12,
        pad=20,
    )
    ax.text(
        0, 1.012, SETTINGS_NOTE, transform=ax.transAxes, color=TEXT_2, fontsize=8.5, va="bottom"
    )
    ax.legend(frameon=False, loc="lower right", labelcolor=TEXT)
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURES / "response_length_score.png", dpi=DPI, facecolor="white")
    plt.close(fig)


def main() -> None:
    response_length_score()
    print(f"Wrote the figures to {FIGURES.relative_to(FIGURES.parents[1])}.")


if __name__ == "__main__":
    main()
