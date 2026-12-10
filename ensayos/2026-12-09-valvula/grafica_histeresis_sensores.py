import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

CHANNELS = (
    ("s401_l_min", "YF-S401 (salida)"),
    ("paletas_l_min", "Paletas (IR)"),
    ("s201_l_min", "YF-S201 (Hall)"),
)
COLORS = {"sube": "#257de0", "baja": "#f47230"}
LABELS = {"sube": "Subida (abriendo)", "baja": "Bajada (cerrando)"}
ink, muted, grid = "#191919", "#666666", "#e6e6e6"

path = Path(sys.argv[1])
rows = list(csv.DictReader(path.open(encoding="utf-8")))
complete = {row["ciclo"] for row in rows if row["sentido"] == "baja" and float(row["apertura_pct"]) == 0}
plt.rcParams.update({"font.size": 10, "axes.edgecolor": muted, "axes.labelcolor": ink, "xtick.color": muted, "ytick.color": muted})
fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), dpi=200)
for ax, (key, title) in zip(axes, CHANNELS):
    points = defaultdict(list)
    for row in rows:
        points[(row["sentido"], float(row["apertura_pct"]))].append(float(row[key]))
    for direction in ("sube", "baja"):
        openings = sorted(opening for kind, opening in points if kind == direction)
        values = [points[(direction, opening)] for opening in openings]
        means = [statistics.mean(value) for value in values]
        spread = [statistics.stdev(value) if len(value) > 1 else 0 for value in values]
        ax.errorbar(openings, means, yerr=spread, color=COLORS[direction], lw=2, marker="o", ms=4, capsize=3, label=LABELS[direction])
    ax.set_title(title, color=ink, loc="left")
    ax.set_xlabel("Apertura de la válvula (%)")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, None)
    ax.grid(color=grid, lw=0.8)
    ax.spines[["top", "right"]].set_visible(False)
for ax in axes:
    ax.set_ylabel("Caudal (L/min)")
axes[-1].legend(frameon=False, loc="lower right")
fig.suptitle(f"Histéresis con el YF-S201 con IR, {len(complete)} réplicas completas (media ± desv.)", color=ink, x=0.01, ha="left", fontsize=12)
fig.tight_layout()
out = path.with_name(f"histeresis_sensores_{path.stem.removeprefix('barrido_')}.png")
fig.savefig(out)
print(out)
