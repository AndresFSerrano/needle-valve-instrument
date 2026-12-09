import csv
import sys
from pathlib import Path

import matplotlib.pyplot as plt

path = Path(sys.argv[1])
rows = [row for row in csv.DictReader(path.open(encoding="utf-8")) if row["sentido"] == "sube"]
opening = [float(row["apertura_pct"]) for row in rows]
s401 = [float(row["s401_l_min"]) for row in rows]
paddles = [float(row["paletas_l_min"]) for row in rows]
ink, muted, grid = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 11, "axes.edgecolor": muted, "axes.labelcolor": ink, "xtick.color": muted, "ytick.color": muted})
fig, ax = plt.subplots(figsize=(8, 5), dpi=200)
ax.plot(opening, s401, color="#257de0", lw=2, marker="o", ms=5, label="YF-S401 (salida)")
ax.plot(opening, paddles, color="#f47230", lw=2, marker="o", ms=5, label="Paletas (entrada)")
ax.set_xlabel("Apertura de la válvula (%)")
ax.set_ylabel("Caudal (L/min)")
ax.set_title("Subida 0 → 100 % a 20,5 V", color=ink, loc="left")
ax.set_xlim(0, 100)
ax.set_ylim(0, None)
ax.grid(color=grid, lw=0.8)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False, loc="lower right")
ax.text(opening[-1], s401[-1] - 1.2, f"{s401[-1]:.1f}".replace(".", ","), color=ink, ha="right")
fig.tight_layout()
out = path.with_name("subida_" + path.stem.removeprefix("barrido_") + ".png")
fig.savefig(out)
print(out)
