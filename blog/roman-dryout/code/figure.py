"""Create the static comparison from the published JSON."""

import json
from pathlib import Path

out = Path(__file__).resolve().parent / "results"
r = json.loads((out / "comparison.json").read_text())
names = ["pre", "early", "middle", "late", "cadence"]
labels = ["Nov 17", "Nov 29", "Nov 30 · 06h", "Nov 30 · 13h", "Consecutive"]


def x(v):
    return 142 + v * 12


svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 570 394" role="img" aria-labelledby="fig-title fig-desc">',
    '<title id="fig-title">Extra scatter with a neighbor, strict selection</title>',
    '<desc id="fig-desc">Spatial intervals for five eight-visit samples. The first has only 182 pairs. The first post-dryout estimate is 9.6 percent. Later estimates exceed ten percent.</desc>',
    '<rect width="570" height="394" fill="#f4f6f2" rx="12"/>',
    '<g font-family="Arial,sans-serif" fill="#183941" font-size="17">',
    '<text x="16" y="31" font-size="21" font-weight="bold">Extra scatter near a neighbor</text>',
]
for tick in range(0, 31, 5):
    stroke = "#a94727" if tick == 10 else "#c4d3d0"
    svg.append(
        f'<path d="M{x(tick)} 72V350" stroke="{stroke}" stroke-width="{2 if tick == 10 else 1}" stroke-dasharray="4 3"/><text x="{x(tick)}" y="60" text-anchor="middle">{tick}%</text>'
    )
for i, (k, label) in enumerate(zip(names, labels)):
    result = r[k]["stats"]["strict-0.08"]
    y = 92 + 56 * i
    color = ["#536475", "#006759", "#006759", "#006759", "#484690"][i]
    lo, hi = result["ci"]
    pt = result["excess"]
    assert 0 < lo < pt < hi < 30
    svg.extend(
        [
            f'<text x="15" y="{y}" font-weight="bold">{label}</text>',
            f'<text x="15" y="{y + 19}" font-size="16">{result["n"]:,} pairs</text>',
            f'<path d="M{x(lo):.2f} {y}H{x(hi):.2f}" stroke="{color}" stroke-linecap="round" stroke-width="5"/>',
            f'<circle cx="{x(pt):.2f}" cy="{y}" r="7" fill="{color}"/>',
            f'<text x="{x(pt):.2f}" y="{y + 24}" font-weight="bold" fill="{color}" text-anchor="middle">{pt:.1f}%</text>',
        ]
    )
svg.append(
    '<text x="15" y="376" font-size="16">Bars show 95% spatial intervals. The dashed rust line marks 10%.</text></g></svg>'
)
(out / "windows.svg").write_text("\n".join(svg) + "\n")
