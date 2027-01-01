"""Render the measured distribution and independent flag counts."""

import csv
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

out = Path("results")


def read(name):
    with (out / name).open() as f:
        return list(csv.DictReader(f))


stats = sorted(read("stats.csv"), key=lambda row: float(row["median_ms"]))
trials = read("trials.csv")
science = [r for r in read("science.csv") if r["radius"] == "90"]
names = {
    "duckdb": "DuckDB",
    "wasm": "DuckDB-Wasm",
    "lsdb": "LSDB / HATS",
    "iceberg": "PyIceberg + NumPy",
    "python": "PyArrow + NumPy",
}
ink = "#172f40"
teal = "#007366"
orange = "#b34d25"
gray = "#496373"
plt.rcParams.update(
    {
        "text.color": ink,
        "xtick.color": gray,
        "ytick.color": ink,
        "font.size": 11,
        "axes.spines.top": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "axes.spines.right": False,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
    }
)
fig = plt.figure(figsize=(10.2, 7.6))
fig.text(
    0.055,
    0.942,
    "ROMAN    /    PID 1006                                           WFI01     •     TWO 90″ SKY REGIONS",
    color=teal,
    weight="bold",
)
fig.text(
    0.055, 0.873, "One catalog query, five ways to run it", weight="bold", fontsize=22
)
fig.text(
    0.055,
    0.823,
    "Time to return detection IDs and flag status   ·   milliseconds, logarithmic scale",
    fontsize=12,
)
ax = fig.add_axes([0.27, 0.485, 0.54, 0.295])
ax.set_xscale("log")
ax.set_yticks(range(5), [names[x["engine"]] for x in stats])
ax.set_ylim(4.55, -0.55)
xall = []
for y, s in enumerate(stats):
    x = [
        float(t["ms"])
        for t in trials
        if t["engine"] == s["engine"] and t["radius"] == "90" and t["trial"] != "0"
    ]
    xall += x
    color = orange if s["engine"] == "wasm" else teal
    ax.plot(
        [float(s["q1_ms"]), float(s["q3_ms"])], [y, y], lw=5, color=color, alpha=0.3
    )
    ax.scatter(x, [y] * len(x), s=34, facecolors="none", edgecolors=color, alpha=0.8)
    ax.scatter(float(s["median_ms"]), y, s=62, c=color, marker="D", zorder=4)
    ax.text(
        1.04,
        y,
        f"{float(s['median_ms']):,.1f} ms",
        transform=ax.get_yaxis_transform(),
        va="center",
        color=color,
        weight="bold",
    )
lo, hi = min(xall) / 1.25, max(xall) * 1.25
ticks = [10**p * k for p in range(-1, 6) for k in (1, 2, 5) if lo < 10**p * k < hi]
ax.set_xticks(ticks, [f"{x:g}" for x in ticks], fontsize=10)
ax.set_xlim(lo, hi)
ax.minorticks_off()
ax.grid(axis="x", color="#e4eaed")
ax.set_axisbelow(True)
fig.text(
    0.055,
    0.405,
    "Circles show nine warm runs. Diamonds mark medians, thick lines the middle 50%.",
    fontsize=10.5,
    color=gray,
)
fig.text(
    0.055,
    0.314,
    "What fraction had all four flag columns set to zero?",
    weight="bold",
    fontsize=15,
)
ax = fig.add_axes([0.27, 0.082, 0.54, 0.196])
ax.set(
    xlim=(0, 100),
    ylim=(3.6, -0.6),
    xticks=[],
    yticks=range(4),
    yticklabels=["A   ·   F062", "A   ·   F146", "B   ·   F062", "B   ·   F146"],
)
for y, row in enumerate(science):
    x = float(row["percent"])
    ax.barh(y, 100, height=0.59, color="#e3ebec")
    ax.barh(y, x, height=0.59, color=ink)
    ax.text(104, y, f"{x:.2f}%", weight="bold", va="center")
    ax.text(
        2,
        y,
        f"{int(row['zero_flags']):,} of {int(row['inside']):,}",
        color="white",
        fontsize=10,
        va="center",
    )
fig.text(
    0.055,
    0.024,
    "STScI / MAST   •   Commissioning detections, not unique stars. Timings exclude preparation and validation.",
    fontsize=9.5,
    color=gray,
)
fig.savefig(out / "benchmark.png", dpi=175)
