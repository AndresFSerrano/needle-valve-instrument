import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import curve_fit

RANGEABILITY = 50.0


def travel(u, u0):
    return np.clip((u - u0) / (100.0 - u0), 0.0, 1.0)


def inherent(kind, x):
    if kind == "lineal":
        return x
    if kind == "apertura rápida":
        return np.sqrt(x)
    return np.where(x > 0, RANGEABILITY ** (x - 1.0), 0.0)


def installed(kind):
    def model(u, q_max, authority, u0):
        f = inherent(kind, travel(u, u0))
        return q_max * f / np.sqrt(authority + (1.0 - authority) * f**2 + 1e-12)
    return model


points = defaultdict(list)
for name in sys.argv[1:]:
    for row in csv.DictReader(Path(name).open(encoding="utf-8")):
        points[(row["sentido"], float(row["apertura_pct"]))].append(float(row["s401_l_min"]))

kinds = ("lineal", "apertura rápida", "isoporcentual")
FORMULAS = {"lineal": r"$f=x$", "apertura rápida": r"$f=\sqrt{x}$", "isoporcentual": r"$f=50^{\,x-1}$"}


def comma(value, digits):
    return f"{value:.{digits}f}".replace(".", ",")
colors = {"lineal": "#257de0", "apertura rápida": "#f47230", "isoporcentual": "#00b894"}
ink, muted, grid = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": muted, "axes.labelcolor": ink, "xtick.color": muted, "ytick.color": muted})
fig, axes = plt.subplots(1, 2, figsize=(12, 5.6), dpi=200, sharey=True)
for ax, direction, title in zip(axes, ("sube", "baja"), ("Subida (abriendo)", "Bajada (cerrando)")):
    u = np.array(sorted(o for d, o in points if d == direction))
    q = np.array([statistics.mean(points[(direction, o)]) for o in u])
    sd = np.array([statistics.stdev(points[(direction, o)]) if len(points[(direction, o)]) > 1 else 0.0 for o in u])
    ax.errorbar(u, q, yerr=sd if sd.any() else None, fmt="o", color=ink, ms=4, capsize=2, label="Medido", zorder=3)
    fine = np.linspace(0, 100, 400)
    print(direction)
    box = []
    for kind in kinds:
        model = installed(kind)
        best = None
        for start_u0 in (5.0, 8.0, 11.0, 13.0):
            for start_n in (0.01, 0.1, 0.5):
                try:
                    params, cov = curve_fit(model, u, q, p0=(q.max(), start_n, start_u0), bounds=((0, 1e-4, 0), (100, 1, 40)), maxfev=20000)
                except RuntimeError:
                    continue
                residual = q - model(u, *params)
                sse = float(residual @ residual)
                if best is None or sse < best[0]:
                    best = (sse, params, cov)
        sse, params, cov = best
        r2 = 1 - sse / float(((q - q.mean()) ** 2).sum())
        rmse = (sse / len(q)) ** 0.5
        errors = np.sqrt(np.diag(cov))
        dof = len(q) - 3
        chi = ""
        if sd.any():
            sigma = np.maximum(sd, 0.05)
            chi = f" | chi2/nu {float((((q - model(u, *params)) / sigma) ** 2).sum()) / dof:.2f}"
        print(f"  {kind:16s} Qmax {params[0]:.2f}±{errors[0]:.2f} L/min | N {params[1]:.3f}±{errors[1]:.3f} | u0 {params[2]:.1f}±{errors[2]:.1f} % | R2 {r2:.4f} | RMSE {rmse:.2f}{chi}")
        ax.plot(fine, model(fine, *params), color=colors[kind], lw=2, label=f"{kind}: {FORMULAS[kind]}")
        chi_text = ""
        if sd.any():
            chi_text = f",  $\\chi^2/\\nu$ = {comma(float((((q - model(u, *params)) / np.maximum(sd, 0.05)) ** 2).sum()) / dof, 1)}"
        box.append(
            f"{kind}: $Q_{{máx}}$ = {comma(params[0], 2)} L/min,  N = {comma(params[1], 3)},  $u_0$ = {comma(params[2], 1)} %\n"
            f"      R² = {comma(r2, 3)}{chi_text}"
        )
    ax.text(0.98, 0.42, "\n".join(box), transform=ax.transAxes, ha="right", va="center", fontsize=7.5, color=ink,
            bbox={"boxstyle": "round,pad=0.4", "facecolor": "white", "edgecolor": grid})
    ax.set_title(title, color=ink, loc="left")
    ax.set_xlabel("Apertura de la válvula (%)")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, None)
    ax.grid(color=grid, lw=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower right", fontsize=9)
axes[0].set_ylabel("Caudal de salida (L/min)")
fig.suptitle(r"Característica instalada:  $Q = Q_{máx}\,\dfrac{f(x)}{\sqrt{N + (1-N)\,f(x)^2}}$,   $x = \dfrac{u-u_0}{100-u_0}$", color=ink, x=0.01, ha="left", fontsize=12)
fig.tight_layout()
out = Path(sys.argv[1]).with_name("ajuste_caracteristicas.png")
fig.savefig(out)
print(out)
