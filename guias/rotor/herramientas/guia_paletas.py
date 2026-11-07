import math
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, Polygon, Rectangle

SALIDA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "Guia de corte - rotor de paletas.pdf")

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
    if ranura_arriba:
        ax.plot([xm, xm], [y + ancho, y + ancho / 2], color=ROJO, lw=0.5)
    else:
        ax.plot([xm, xm], [y, y + ancho / 2], color=ROJO, lw=0.5)
    texto(xm, y + ancho + 0.8, letra, size=5, ha="center", color=GRIS)


def fila_tarjetas(x0, y, largo, ancho, pares):
    x = x0
    for _ in range(pares):
        tarjeta(x, y, largo, ancho, True, "A")
        tarjeta(x + largo + 3, y, largo, ancho, False, "B")
        x += 2 * largo + 11


texto(15, 282, "Rotor de paletas: guía de corte y armado", size=14, weight="bold")
texto(15, 275, "Imprimir a tamaño real (100 %, sin «ajustar a la página»). El cuadro debe medir 20 mm de lado.", size=8)

ax.add_patch(Rectangle((15, 250), 20, 20, fill=False, lw=0.6, ec="black"))
texto(25, 259, "20 mm", size=7, ha="center", va="center")
ax.plot([45, 95], [252, 252], color="black", lw=0.6)
for i in range(51):
    alto = 3 if i % 10 == 0 else (2 if i % 5 == 0 else 1)
    ax.plot([45 + i, 45 + i], [252, 252 + alto], color="black", lw=0.3)
for i in range(0, 51, 10):
    texto(45 + i, 256, str(i), size=5, ha="center")
texto(97, 251, "mm", size=6)

texto(15, 238, "1. Paletas", size=11, weight="bold")
texto(15, 232.5, "Aluminio de lata de gaseosa, o acetato con dos manos de aerosol negro por ambas caras (sin pintar, el infrarrojo lo atraviesa).", size=7)
texto(15, 228.5, "Pegar la hoja con cinta sobre el material y cortar con bisturí; la línea roja es una ranura hasta la mitad. Hay repuestos.", size=7)
texto(15, 222, "Tubo de 3/8\" (9,5 mm por dentro): tarjetas de 7 × 5 mm", size=7.5, color=AZUL)
fila_tarjetas(15, 213, 7, 5, 6)
texto(15, 205, "Tubo de 8 mm por dentro: tarjetas de 6 × 4 mm", size=7.5, color=AZUL)
fila_tarjetas(15, 197, 6, 4, 6)

texto(15, 186, "2. Armado", size=11, weight="bold")
texto(15, 181, "Dibujos a escala 6:1", size=7, color=GRIS)
k = 6
xa, ya = 15, 140
ax.add_patch(Rectangle((xa, ya), 7 * k, 5 * k, fill=False, lw=0.8))
ax.plot([xa + 3.5 * k, xa + 3.5 * k], [ya + 5 * k, ya + 2.5 * k], color=ROJO, lw=1.2)
texto(xa + 3.5 * k, ya + 5 * k + 1.5, "A", size=8, ha="center")
xb = xa + 7 * k + 12
ax.add_patch(Rectangle((xb, ya), 7 * k, 5 * k, fill=False, lw=0.8))
ax.plot([xb + 3.5 * k, xb + 3.5 * k], [ya, ya + 2.5 * k], color=ROJO, lw=1.2)
texto(xb + 3.5 * k, ya + 5 * k + 1.5, "B", size=8, ha="center")
texto(xa, ya - 6, "Se encajan por las ranuras y quedan en cruz.", size=7)

xc, yc = 160, 155
r = 3.5 * k
ax.plot([xc - r, xc + r], [yc, yc], color="black", lw=1.6)
ax.plot([xc, xc], [yc - r, yc + r], color="black", lw=1.6)
ax.add_patch(Circle((xc, yc), 1.2, color=ROJO))
texto(xc, yc + r + 2, "Vista a lo largo del alfiler", size=7, ha="center")
texto(xc + 3, yc - 4, "alfiler", size=7, color=ROJO)
texto(xc - r, ya - 6, "El alfiler va por la unión de A y B, con", size=7)
texto(xc - r, ya - 10, "una gota de pegante instantáneo.", size=7)

texto(15, 122, "3. Montaje en el tubo", size=11, weight="bold")
texto(15, 117, "Corte lateral, escala 4:1 (tubo de 3/8\")", size=7, color=GRIS)
s = 4
yc0 = 86
ri, re = 4.75 * s, 5.85 * s
x_i, x_f = 15, 165
for signo in (1, -1):
    ax.add_patch(Rectangle((x_i, yc0 + signo * ri if signo > 0 else yc0 - re), x_f - x_i, re - ri, color="#d9e6f2", lw=0))
    ax.plot([x_i, x_f], [yc0 + signo * ri, yc0 + signo * ri], color="black", lw=0.7)
    ax.plot([x_i, x_f], [yc0 + signo * re, yc0 + signo * re], color="black", lw=0.7)

xr = 85
rr = 3.5 * s
for ang in (45, 135):
    a = math.radians(ang)
    ax.plot([xr - rr * math.cos(a), xr + rr * math.cos(a)], [yc0 - rr * math.sin(a), yc0 + rr * math.sin(a)], color="black", lw=1.6)
ax.add_patch(Circle((xr, yc0), 1.0, color=ROJO))

hi, he = 2.0 * s, 3.0 * s
yh = yc0 + ri - he
x_h0, x_h1 = x_i, xr - rr - 6
for y1, y2 in ((yh + hi, yh + he), (yh - he, yh - hi)):
    ax.add_patch(Rectangle((x_h0, y1), x_h1 - x_h0, y2 - y1, color="#f2d9d9", lw=0))
ax.plot([x_h0, x_h1], [yh + hi, yh + hi], color=GRIS, lw=0.5)
ax.plot([x_h0, x_h1], [yh - hi, yh - hi], color=GRIS, lw=0.5)
ax.add_patch(FancyArrowPatch((x_h0 + 4, yh), (x_h1 + 10, yh), arrowstyle="-|>", mutation_scale=9, color=AZUL, lw=1.0))
texto(x_h0 + 4, yh + 1.5, "gas", size=7, color=AZUL)
ax.add_patch(FancyArrowPatch((xr + rr + 12, yc0), (x_f - 4, yc0), arrowstyle="-|>", mutation_scale=9, color=AZUL, lw=1.0))

xh = xr + 3.0 * s
ax.add_patch(Rectangle((xh - 2.5 * s / 2, yc0 + re), 2.5 * s, 5, color=ROJO, lw=0))
ax.add_patch(Rectangle((xh - 2.5 * s / 2, yc0 - re - 5), 2.5 * s, 5, color="black", lw=0))
ax.plot([xh, xh], [yc0 + re, yc0 - re], color=ROJO, lw=0.8, ls="--")
texto(xh + 7, yc0 + re + 1, "LED infrarrojo", size=7)
texto(xh + 7, yc0 - re - 5, "fototransistor", size=7)
ax.annotate("", xy=(xr, yc0 - ri - 3), xytext=(xh, yc0 - ri - 3), arrowprops=dict(arrowstyle="<->", lw=0.5))
texto((xr + xh) / 2, yc0 - ri - 2.5, "3 mm", size=6, ha="center")
texto(xr - 3, yc0 - 7, "alfiler", size=6, color=ROJO, ha="right")

texto(x_i, yc0 - re - 12, "· La manguera de silicona entra pegada a la pared de arriba, para que el chorro empuje solo las paletas de arriba.", size=7)
texto(x_i, yc0 - re - 16, "· El alfiler atraviesa el tubo de lado a lado y gira en los agujeros; se pega al rotor, no al tubo.", size=7)
texto(x_i, yc0 - re - 20, "· LED arriba y fototransistor abajo, 3 mm después del alfiler (2,5 mm en el tubo de 8 mm). Una cinta negra con una", size=7)
texto(x_i + 2, yc0 - re - 24, "rendija de 1 mm frente al fototransistor afina el haz.", size=7)

texto(15, 31, "4. Tira para marcar el tubo", size=11, weight="bold")
texto(15, 26.5, "Recortar, envolver el tubo cerrando la vuelta y marcar los puntos con un marcador.", size=7)


def tira(x0, y0, diametro_ext, desfase, nombre):
    c = math.pi * diametro_ext
    ancho = 12
    ax.add_patch(Rectangle((x0, y0), c, ancho, fill=False, lw=0.5))
    yb = y0 + 3
    ax.plot([x0, x0 + c], [yb, yb], color=GRIS, lw=0.3, ls=":")
    for frac, dy, etiqueta, color in ((0, 0, "alfiler", ROJO), (0.5, 0, "alfiler", ROJO), (0.25, desfase, "LED", "black"), (0.75, desfase, "fototr.", "black")):
        xp = x0 + frac * c
        ax.plot([xp - 1, xp + 1], [yb + dy - 1, yb + dy + 1], color=color, lw=0.6)
        ax.plot([xp - 1, xp + 1], [yb + dy + 1, yb + dy - 1], color=color, lw=0.6)
        texto(xp, yb + dy + 1.6, etiqueta, size=4.5, ha="center", color=color)
    texto(x0, y0 + ancho + 1.2, nombre, size=6.5, color=AZUL)


tira(15, 8, 11.7, 3.0, "Tubo de 3/8\" (11,7 mm por fuera)")
tira(80, 8, 10.0, 2.5, "Tubo de 8 × 10 mm")
texto(130, 18, "Si el tubo mide otra cosa por fuera:", size=6.5)
texto(130, 14, "envolver una tira, marcar la vuelta", size=6.5)
texto(130, 10, "y dividirla en cuatro.", size=6.5)

fig.savefig(SALIDA)
print(os.path.abspath(SALIDA))
