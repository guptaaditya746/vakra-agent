"""Watch the agent on a made-up library. CPU, one second, no AI model, no download.

  python scripts/demo.py            # the seven cases, four versions of the agent
  python scripts/demo.py --chart    # also draws docs/figures/demo.png (needs matplotlib)
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vakra_agent.demo import CASES, VERSIONS, play, table  # noqa: E402


def chart(rows, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans"})
    fig, ax = plt.subplots(figsize=(10.5, 4.3))
    names = list(rows)
    for x, name in enumerate(names):
        for y, c in enumerate(CASES):
            ok = rows[name][c.name]
            ax.add_patch(plt.Rectangle((x + 0.03, y + 0.06), 0.94, 0.88, color="#257de0" if ok else "#f9d5c2", lw=0))
            ax.text(x + 0.5, y + 0.5, "right" if ok else "wrong", ha="center", va="center", fontsize=10, color="white" if ok else "#9a3d10")
    ax.set(xlim=(0, len(names)), ylim=(len(CASES), 0))
    ax.set_xticks([i + 0.5 for i in range(len(names))], [f"{n}\n{sum(rows[n].values())} of {len(CASES)}" for n in names], fontsize=10)
    ax.set_yticks([i + 0.5 for i in range(len(CASES))], [c.name.capitalize() for c in CASES], fontsize=10)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.text(0.01, 0.015, "Made-up library, seven cases built to trigger known mistakes, pretend model. This shows what each part does, not how good a real agent is.",
             fontsize=8.5, color="#666666")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=160)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--chart", action="store_true")
    args = parser.parse_args()
    full = list(VERSIONS.values())[-1]
    for c in CASES:
        r = play(c, full)
        print(f"\n{c.name.upper()}: {c.question}")
        if c.rule:
            print(f"  rule    {c.rule[:92]}{'...' if len(c.rule) > 92 else ''}")
        for call, result in r.calls:
            print(f"  call    {call.name}({', '.join(f'{k}={v!r}' for k, v in call.arguments.items())}) -> {result}")
        for e in r.events:
            print(f"  guard   {e}")
        print(f"  answer  {r.answer}   [{'right' if r.answer == c.answer else 'WRONG'}]")
    rows = table()
    print("\nRight answers, made-up cases only:")
    for name, row in rows.items():
        print(f"  {name:26} {sum(row.values())} of {len(row)}")
    if args.chart:
        chart(rows, ROOT / "docs" / "figures" / "demo.png")


if __name__ == "__main__":
    main()
