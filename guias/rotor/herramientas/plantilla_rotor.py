import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

SALIDA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "Plantilla del rotor.pdf")

ROJO = "#c00000"
GRIS = "#707070"
AZUL = "#1f4e9a"

fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 210)
ax.set_ylim(0, 297)
ax.set_aspect("equal")
ax.axis("off")


def texto(x, y, s, size=8, **kw):
    ax.text(x, y, s, fontsize=size, va=kw.pop("va", "bottom"), ha=kw.pop("ha", "left"), **kw)


def tarjeta(x, y, largo, ancho, ranura_arriba, letra):
    ax.add_patch(Rectangle((x, y), largo, ancho, fill=False, lw=0.35, ec="black"))
    xm = x + largo / 2
    y1, y2 = (y + ancho, y + ancho / 2) if ranura_arriba else (y, y + ancho / 2)
    ax.plot([xm, xm], [y1, y2], color=ROJO, lw=0.5)
    texto(xm, y + ancho + 0.8, letra, size=5, ha="center", color=GRIS)


def bloque(y_titulo, titulo, largo, ancho, filas, pares):
    texto(15, y_titulo, titulo, size=9, color=AZUL)
    y = y_titulo - 6 - ancho
    for _ in range(filas):
        x = 15
        for _ in range(pares):
            tarjeta(x, y, largo, ancho, True, "A")
            tarjeta(x + largo + 3, y, largo, ancho, False, "B")
            x += 2 * largo + 9
        y -= ancho + 7
    return y


texto(15, 282, "Plantilla del rotor de paletas", size=14, weight="bold")
texto(15, 275, "Imprimir a tamaño real (100 %, sin «ajustar a la página»). El cuadro debe medir 20 mm de lado.", size=8)
ax.add_patch(Rectangle((15, 248), 20, 20, fill=False, lw=0.6, ec="black"))
texto(25, 257, "20 mm", size=7, ha="center", va="center")

k = 5
xa, ya = 60, 241
ax.add_patch(Rectangle((xa, ya), 7 * k, 5 * k, fill=False, lw=0.7))
ax.plot([xa + 3.5 * k] * 2, [ya + 5 * k, ya + 2.5 * k], color=ROJO, lw=1.0)
texto(xa + 3.5 * k, ya + 5 * k + 1, "A", size=7, ha="center")
xb = xa + 7 * k + 6
ax.add_patch(Rectangle((xb, ya), 7 * k, 5 * k, fill=False, lw=0.7))
ax.plot([xb + 3.5 * k] * 2, [ya, ya + 2.5 * k], color=ROJO, lw=1.0)
texto(xb + 3.5 * k, ya + 5 * k + 1, "B", size=7, ha="center")
xc, yc, r = 178, 253.5, 3.5 * k * 0.6
ax.plot([xc - r, xc + r], [yc, yc], color="black", lw=1.4)
ax.plot([xc, xc], [yc - r, yc + r], color="black", lw=1.4)
ax.add_patch(Circle((xc, yc), 0.9, color=ROJO))
texto(xa, ya - 5, "Cortar por el borde negro; la línea roja es una ranura hasta la mitad. A y B se encajan por las ranuras", size=7)
texto(xa, ya - 9, "y quedan en cruz; el alfiler va por la unión (punto rojo).", size=7)

y = bloque(222, "Manguera de 1/4\" (6,35 mm por dentro): tarjetas de 4,5 × 3 mm, alfiler por el centro del tubo", 4.5, 3, 1, 5)
bloque(y - 4, "Manguera de 3/8\" (9,5 mm por dentro), por si acaso: tarjetas de 7 × 5 mm", 7, 5, 1, 3)

fig.savefig(SALIDA)
print(os.path.abspath(SALIDA))
