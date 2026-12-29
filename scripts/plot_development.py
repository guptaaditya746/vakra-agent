"""Draw docs/figures/development.png from results/development.json."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INK, GREY, BLUE = "#1f2937", "#9ca3af", "#2563eb"


def main():
    d = json.loads((ROOT / "results/development.json").read_text())
    four, pooled = d["tasks"]["4"], d["pooled_minus_plain"]
    rows = [("Rules in code, task 4,\nquestions with a rule", four["policy"]["minus_plain_with_rule"]),
            ("Rules in code, task 4,\nquestions without a rule", four["policy"]["minus_plain_without_rule"]),
            ("Argument check,\ntasks 1 and 2", pooled["arguments"]),
            ("Submit check,\nall four tasks", pooled["submit"]),
            ("Everything together,\ntask 4", four["full"]["minus_plain_all"])]
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#e6e6e6"})
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for y, (_, r) in enumerate(rows[::-1]):
        low, high = (100 * x for x in r["interval"])
        color = BLUE if low > 0 else GREY
        ax.plot([low, high], [y, y], color=color, lw=3, solid_capstyle="round")
        ax.plot(100 * r["value"], y, "o", color=color, ms=10)
        ax.text(27, y, f"{100 * r['value']:+.1f} points  (n = {r['questions']})", va="center", color=INK, fontsize=10)
    ax.axvline(0, color=INK, lw=1)
    ax.set_yticks(range(len(rows)), [n for n, _ in rows[::-1]], color=INK)
    ax.set(xlim=(-8, 42), ylim=(-0.6, len(rows) - 0.4), xticks=[-5, 0, 5, 10, 15, 20, 25])
    ax.set_xlabel("More right answers than the plain agent, in points", color=INK, loc="left")
    ax.tick_params(length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    fig.suptitle("Rules in code clearly help. The other checks are not proven", x=0.02, ha="left", fontsize=14, fontweight="bold", color=INK)
    fig.text(0.02, 0.01, "Development questions, scored by our own fixed rules, not by the official judge. Lines: 98.75% intervals over domains. Blue: clear of zero.",
             fontsize=8.5, color="#6b7280")
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(ROOT / "docs/figures/development.png", dpi=150)


if __name__ == "__main__":
    main()
