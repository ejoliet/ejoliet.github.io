"""Produce an accessible SVG from the four measured comparisons."""

import json
from pathlib import Path

out = Path(__file__).resolve().parent / "results"
data = json.loads((out / "results.json").read_text())
svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 610 360" role="img" aria-labelledby="title desc">',
    '<title id="title">Excess F146 flux scatter near a neighbor</title>',
    '<desc id="desc">Dots are relative differences in median scatter. Bars show 95% spatial bootstrap intervals. Both strict samples miss the 500-pair minimum.</desc>',
    '<rect width="610" height="360" rx="12" fill="#f6f5ee"/>',
    '<g font-family="Arial,sans-serif" fill="#122d35" font-size="17">',
    '<text x="18" y="31" font-size="21" font-weight="bold">Extra scatter in the closer group</text>',
]


def x(v):
    return 160 + v * 14


for tick in range(0, 31, 5):
    color = "#ad563f" if tick == 10 else "#cad5d3"
    svg += [
        f'<path d="M{x(tick)} 74V298" stroke="{color}" stroke-dasharray="4 3"/>',
        f'<text x="{x(tick)}" y="66" text-anchor="middle">{tick}%</text>',
    ]
for i, (key, result) in enumerate(data.items()):
    flag, radius = key.split("-")
    y = 96 + 56 * i
    color = "#234d70" if i < 2 else "#08715f"
    lo, hi = result["ci"]
    point = result["excess"]
    svg += [
        f'<text x="18" y="{y - 2}">{flag.title()} {radius}″</text>',
        f'<text x="18" y="{y + 17}" font-size="15">{result["n"]:,} pairs</text>',
        f'<path d="M{x(lo)} {y}H{x(hi)}" stroke="{color}" stroke-width="4" stroke-linecap="round"/>',
        f'<circle cx="{x(point)}" cy="{y}" r="7" fill="{color}"/>',
        f'<text x="{x(point)}" y="{y + 24}" fill="{color}" text-anchor="middle" font-weight="bold">{point:.1f}%</text>',
    ]
svg.append(
    '<text x="18" y="337" font-size="16">Bars: 95% spatial intervals. Rust line: 10% practical threshold.</text></g></svg>'
)
(out / "scatter.svg").write_text("\n".join(svg) + "\n")
