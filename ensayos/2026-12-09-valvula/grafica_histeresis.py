import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

COLORS = {"sube": "#257de0", "baja": "#f47230"}
LABELS = {"sube": "Subida (abriendo)", "baja": "Bajada (cerrando)"}
ink, muted, grid = "#191919", "#666666", "#e6e6e6"

points = defaultdict(list)
replicas = set()
for index, name in enumerate(sys.argv[1:]):
    for row in csv.DictReader(Path(name).open(encoding="utf-8")):
        replica = (index, row.get("ciclo", "1"))
        replicas.add(replica)
        points[(row["sentido"], float(row["apertura_pct"]))].append(float(row["s401_l_min"]))

plt.rcParams.update({"font.size": 11, "axes.edgecolor": muted, "axes.labelcolor": ink, "xtick.color": muted, "ytick.color": muted})
fig, ax = plt.subplots(figsize=(8, 5), dpi=200)
for direction in ("sube", "baja"):
    openings = sorted(opening for kind, opening in points if kind == direction)
    means = [statistics.mean(points[(direction, opening)]) for opening in openings]
    spread = [statistics.stdev(points[(direction, opening)]) if len(points[(direction, opening)]) > 1 else 0 for opening in openings]
    ax.errorbar(openings, means, yerr=spread, color=COLORS[direction], lw=2, marker="o", ms=5, capsize=3, label=LABELS[direction])
count = len(replicas)
title = "YF-S401 contra apertura a 20,5 V" + (f", {count} réplicas (media ± desv.)" if count > 1 else ", 1 réplica")
ax.set_title(title, color=ink, loc="left")
ax.set_xlabel("Apertura de la válvula (%)")
ax.set_ylabel("Caudal de salida (L/min)")
ax.set_xlim(0, 100)
ax.set_ylim(0, None)
ax.grid(color=grid, lw=0.8)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False, loc="lower right")
fig.tight_layout()
out = Path(sys.argv[1]).with_name(f"histeresis_{count}_replicas.png")
fig.savefig(out)
print(out)
