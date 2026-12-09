import csv
import sys
from pathlib import Path

import matplotlib.pyplot as plt

path = Path(sys.argv[1])
rows = list(csv.DictReader(path.open(encoding="utf-8")))
ink, muted, grid = "#191919", "#666666", "#e6e6e6"
blue, orange, aqua, gray = "#257de0", "#f47230", "#00b894", "#8a8a8a"
TITLES = {"paletas": "Control con paletas", "yf-s401": "Control con YF-S401"}
plt.rcParams.update({"font.size": 10, "axes.edgecolor": muted, "axes.labelcolor": ink, "xtick.color": muted, "ytick.color": muted})
runs = [run for run in TITLES if any(row["corrida"] == run for row in rows)]
fig, axes = plt.subplots(2, len(runs), figsize=(6.5 * len(runs), 6.5), dpi=200, sharex="col", squeeze=False,
                         gridspec_kw={"height_ratios": (3, 2)})


def series(selected, key):
    return [float(row[key]) if row[key] != "" else float("nan") for row in selected]


for column, run in enumerate(runs):
    selected = [row for row in rows if row["corrida"] == run]
    start = float(selected[0]["t_s"])
    t = [float(row["t_s"]) - start for row in selected]
    flow_ax, opening_ax = axes[0][column], axes[1][column]
    flow_ax.plot(t, series(selected, "q_deseado_l_min"), color=ink, lw=1.5, ls="--", label="Caudal deseado")
    if run == "yf-s401":
        flow_ax.plot(t, series(selected, "q_s401_l_min"), color=blue, lw=1.5, label="YF-S401 (salida)")
    else:
        flow_ax.plot(t, series(selected, "q_paletas_l_min"), color=orange, lw=1.5, label="Paletas (entrada)")
    flow_ax.set_title(TITLES[run], color=ink, loc="left")
    flow_ax.set_ylabel("Caudal (L/min)")
    flow_ax.set_ylim(0, None)
    opening_ax.plot(t, series(selected, "apertura_pedida_pct"), color=gray, lw=1.5, ls="--", label="Pedida")
    opening_ax.plot(t, series(selected, "apertura_pct"), color=aqua, lw=1.5, label="Real")
    opening_ax.set_ylabel("Apertura (%)")
    opening_ax.set_xlabel("Tiempo (s)")
    opening_ax.set_ylim(0, 100)
    for ax in (flow_ax, opening_ax):
        ax.grid(color=grid, lw=0.8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, loc="lower right", fontsize=8)
fig.tight_layout()
out = path.with_suffix(".png")
fig.savefig(out)
print(out)
