"""P04 GCBudget - the README's two charts, from recorded batches (no new runs).

Usage: python -I make_charts.py      (writes Media/gc_pause_vs_items.png and Media/u1_tradeoff.png)

Chart 1 uses values copied from 09 (Batch B and the S7 check batch). Chart 2 reads its numbers from the batch
manifests in Benchmarks/Raw: U1 as first measured (Batch A, with the cluster flaw of 09 "Mega-polish finish") beside
U0 and the fixed U1 from the batch labelled mp_u1after.
"""
import glob
import json
import os
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MEDIA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Media")
os.makedirs(MEDIA, exist_ok=True)

# Batch B (2026-11-21_064925_s6batchB, 60 s captures, 2 runs): cycle pause p95, median across runs, ms.
N = [1000, 10000, 30000, 100000]
U0 = [1.046, 1.233, 2.018, 4.011]
S1 = [1.013, 1.073, 1.217, 1.910]
E0 = 1.031
# S7 check batch (2026-11-21_082841_s7check, 20 s captures, 2 runs): S0 at 100k.
S0_100K = 1.408

fig, ax = plt.subplots(figsize=(7, 4.2), dpi=120)
ax.plot(N, U0, "o-", color="#c0392b", label="U0: one UObject per item")
ax.plot(N, S1, "s-", color="#2980b9", label="S1: structs holding a TObjectPtr")
ax.axhline(E0, color="#7f8c8d", linestyle="--", label="E0: no items (engine floor)")
ax.plot([100000], [S0_100K], "D", color="#27ae60", markersize=9, label="S0: structs, definition by index (check batch)")
ax.set_xscale("log")
ax.set_xlabel("items (N)")
ax.set_ylabel("GC cycle pause p95 (ms)")
ax.set_title("GC pause vs item count, UE 5.8.4 packaged Development")
ax.grid(True, which="both", alpha=0.3)
ax.legend(fontsize=8, loc="upper left")
fig.tight_layout()
fig.savefig(os.path.join(MEDIA, "gc_pause_vs_items.png"))

# Chart 2: U1 at 100,000 items before and after the cluster fix (09, Mega-polish finish), with U0 for scale.
RAW = os.path.join(os.path.dirname(MEDIA), "Benchmarks", "Raw")
CLUSTER_MS = "GCBWorkload/ClusterMs"
ITEMS = 100000


def across_runs(manifest_path: str, config: str) -> tuple[float, float, int]:
    """(cycle-pause p95, largest cluster rebuild) in ms, each the median across the measured runs, and the run count."""
    with open(manifest_path, encoding="utf-8") as handle:
        runs = [r for r in json.load(handle)["runs"]
                if r["config"] == config and r["items"] == ITEMS and not r.get("priming") and "gc" in r]
    return (statistics.median(r["gc"]["cycle_pause_ms"]["p95"] for r in runs),
            statistics.median(r["stats"][CLUSTER_MS]["max"] for r in runs), len(runs))


before_path = os.path.join(RAW, "2026-11-21_063108_s6batchA_manifest.json")
after_path = sorted(glob.glob(os.path.join(RAW, "*_mp_u1after_manifest.json")))[-1]
after_batch = os.path.basename(after_path)[:-len("_manifest.json")]
u0 = across_runs(after_path, "U0")
u1_before = across_runs(before_path, "U1")
u1_after = across_runs(after_path, "U1")

BLUE, ORANGE, INK, GRID = "#257de0", "#f47230", "#191919", "#d9d9d9"
labels = ["U0\nno clusters", "U1 as first built\n(one cluster for\nthe whole store)", "U1 fixed\n(one cluster\nper page)"]
styles = [dict(color=BLUE), dict(color="white", edgecolor=ORANGE, hatch="///", linewidth=1.2), dict(color=ORANGE)]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 4.2), dpi=120)
panels = ((a1, [u0[0], u1_before[0], u1_after[0]], "GC cycle pause p95 (ms)", "GC pause per cycle", "{:.2f}"),
          (a2, [u0[1], u1_before[1], u1_after[1]], "largest cluster rebuild in a frame (ms)", "Cluster rebuild before each cycle", "{:.1f}"))
for axis, values, ylabel, title, fmt in panels:
    for position, (value, style) in enumerate(zip(values, styles)):
        axis.bar(position, value, width=0.55, **style)
        axis.annotate(fmt.format(value) + " ms", (position, value), ha="center", va="bottom", fontsize=8, color=INK,
                      xytext=(0, 3), textcoords="offset points")
    axis.set_xticks(range(len(labels)))
    axis.set_xticklabels(labels, fontsize=7, color=INK)
    axis.set_ylabel(ylabel, fontsize=8, color=INK)
    axis.set_title(title, fontsize=9, color=INK)
    axis.set_ylim(0, max(values) * 1.18)
    axis.grid(True, axis="y", color=GRID, linewidth=0.6)
    axis.set_axisbelow(True)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
fig.suptitle("100,000 items: most of U1's rebuild stall was a flaw in our own cluster setup", fontsize=10, color=INK)
fig.text(0.5, 0.01, f"UE 5.8.4 packaged Development, 60 s captures, medians across runs. U1 as first built: batch 2026-11-21_063108_s6batchA "
         f"({u1_before[2]} runs). U0 and fixed U1: batch {after_batch} ({u1_after[2]} runs each).", ha="center", fontsize=6, color="#666666")
fig.tight_layout(rect=(0, 0.04, 1, 0.95))
fig.savefig(os.path.join(MEDIA, "u1_tradeoff.png"))
print("wrote", MEDIA)
