import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

SALIDA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "textura_protoboard.png")

LARGO = 175.0
ANCHO = 65.0
PASO = 2.54
FILAS = {"a": -13.97, "b": -11.43, "c": -8.89, "d": -6.35, "e": -3.81, "f": 3.81, "g": 6.35, "h": 8.89, "i": 11.43, "j": 13.97}
RIELES = {"+abajo": -22.24, "-abajo": -19.7, "-arriba": 19.7, "+arriba": 22.24}


def columna(u):
    return (u - 32) * PASO


fig = plt.figure(figsize=(LARGO / 25.4, ANCHO / 25.4))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(-LARGO / 2, LARGO / 2)
ax.set_ylim(-ANCHO / 2, ANCHO / 2)
ax.axis("off")
ax.add_patch(Rectangle((-LARGO / 2, -ANCHO / 2), LARGO, ANCHO, fc="#f1f0ea", ec="none"))
ax.add_patch(Rectangle((-LARGO / 2, -1.4), LARGO, 2.8, fc="#d4d3cb", ec="none"))
lado = 1.05
for y in FILAS.values():
    for u in range(1, 64):
        ax.add_patch(Rectangle((columna(u) - lado / 2, y - lado / 2), lado, lado, fc="#2e2e2e", ec="none"))
for y in RIELES.values():
    for u in range(1, 64):
        if u % 6:
            ax.add_patch(Rectangle((columna(u) - lado / 2, y - lado / 2), lado, lado, fc="#2e2e2e", ec="none"))
for y, color in ((23.6, "#d62728"), (18.35, "#2a5db0"), (-18.35, "#2a5db0"), (-23.6, "#d62728")):
    ax.plot([columna(1) - 2, columna(63) + 2], [y, y], color=color, lw=1.6, solid_capstyle="butt")
for y, signo, color in ((22.24, "+", "#d62728"), (19.7, "−", "#2a5db0"), (-19.7, "−", "#2a5db0"), (-22.24, "+", "#d62728")):
    for x in (columna(1) - 4.5, columna(63) + 4.5):
        ax.text(x, y, signo, fontsize=7, ha="center", va="center", color=color, weight="bold")
for u in [1] + list(range(5, 64, 5)):
    ax.text(columna(u), -16.4, str(u), fontsize=4.6, ha="center", va="center", color="#555555")
    ax.text(columna(u), 16.4, str(u), fontsize=4.6, ha="center", va="center", color="#555555")
for fila, y in FILAS.items():
    ax.text(columna(1) - 3.2, y, fila, fontsize=5.0, ha="center", va="center", color="#555555")
    ax.text(columna(63) + 3.2, y, fila, fontsize=5.0, ha="center", va="center", color="#555555")
fig.savefig(SALIDA, dpi=16 * 25.4)
print(SALIDA)
