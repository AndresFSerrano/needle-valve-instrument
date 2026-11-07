import json
import math
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch

CARPETA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "render")
DATOS = json.load(open(os.path.join(CARPETA, "anclas.json"), encoding="utf-8"))
DPI = 200

COLOR = {
    1: "#d62728", 2: "#232323", 3: "#d62728", 4: "#232323", 5: "#d62728", 6: "#232323", 7: "#232323", 8: "#d62728",
    9: "#ff7f0e", 10: "#2ca02c", 11: "#17becf", 12: "#8c564b", 13: "#d62728", 14: "#1f77b4", 15: "#9467bd",
    16: "#232323", 17: "#d62728", 18: "#232323", 19: "#e0b000",
}


def lienzo(nombre):
    imagen = plt.imread(os.path.join(CARPETA, nombre + ".png"))
    alto, ancho = imagen.shape[:2]
    fig = plt.figure(figsize=(ancho / DPI, alto / DPI), dpi=DPI)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(imagen)
    ax.set_xlim(0, ancho)
    ax.set_ylim(alto, 0)
    ax.axis("off")
    return fig, ax, ancho / 1800


def pt(px):
    return px * 72 / DPI


def numero(ax, x, y, n, k, radio=15):
    ax.add_patch(Circle((x, y), radio * k, fc="white", ec=COLOR[n], lw=pt(4 * k), zorder=10))
    ax.text(x, y, str(n), fontsize=pt(17 * k), ha="center", va="center", weight="bold", zorder=11)


def caja_texto(ax, x, y, s, k, tam=17, ha="center"):
    ax.text(x, y, s, fontsize=pt(tam * k), ha=ha, va="center", zorder=11,
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#555555", lw=pt(1.5 * k)))


def dentro(p, k):
    return p[2] > 0 and 0 <= p[0] <= 1800 * k and 0 <= p[1] <= 1200 * k


def guardar(fig, nombre):
    fig.savefig(os.path.join(CARPETA, nombre + "_etiquetas.png"), dpi=DPI)
    plt.close(fig)


fig, ax, k = lienzo("general")
for letra, p in DATOS["general"]["componentes"].items():
    x, y = p[0], p[1] - 46 * k
    ax.plot([p[0], x], [p[1], y], color="black", lw=pt(2 * k), zorder=9)
    ax.add_patch(Circle((x, y), 19 * k, fc="black", ec="white", lw=pt(2 * k), zorder=10))
    ax.text(x, y, letra, fontsize=pt(21 * k), ha="center", va="center", color="white", weight="bold", zorder=11)
guardar(fig, "general")

fig, ax, k = lienzo("protoboard")
for n, extremos in DATOS["protoboard"]["cables"].items():
    for p, tipo, _ in extremos:
        if tipo == "placa" and dentro(p, k):
            numero(ax, p[0], p[1], int(n), k, radio=17)
guardar(fig, "protoboard")

fig, ax, k = lienzo("piezas")
for punto, etiqueta, texto in DATOS["piezas"]["patas"]:
    if math.hypot(etiqueta[0] - punto[0], etiqueta[1] - punto[1]) > 60 * k:
        ax.plot([punto[0], etiqueta[0]], [punto[1], etiqueta[1]], color="#555555", lw=pt(1.5 * k), zorder=9)
    caja_texto(ax, etiqueta[0], etiqueta[1], texto, k, tam=26)
guardar(fig, "piezas")

fig, ax, k = lienzo("arduino")
pines = []
for n, extremos in DATOS["arduino"]["cables"].items():
    for p, tipo, texto in extremos:
        if tipo == "arduino" and dentro(p, k):
            pines.append((p[0], p[1], int(n), texto))
pines.sort()
for i, (x, y, n, texto) in enumerate(pines):
    numero(ax, x, y - 30 * k, n, k, radio=19)
    alto = 72 if i % 2 == 0 else 118
    ax.plot([x, x], [y - 50 * k, y - alto * k], color="#555555", lw=pt(1.5 * k), zorder=9)
    caja_texto(ax, x, y - alto * k, texto, k, tam=22)
guardar(fig, "arduino")

fig, ax, k = lienzo("tubo")
for n, extremos in DATOS["tubo"]["cables"].items():
    for p, tipo, texto in extremos:
        if tipo == "tubo" and dentro(p, k):
            izquierda = texto == "pata larga"
            dx = -1 if izquierda else 1
            dy = -30 if p[1] < 600 * k else 30
            numero(ax, p[0] + dx * 30 * k, p[1] + dy * k, int(n), k, radio=19)
            caja_texto(ax, p[0] + dx * 58 * k, p[1] + dy * k, texto, k, tam=21, ha="right" if izquierda else "left")
        if tipo == "yf" and dentro(p, k):
            x, y = p[0] + (int(n) - 18) * 46 * k, p[1] - 70 * k
            ax.plot([p[0], x], [p[1], y], color="#555555", lw=pt(1.5 * k), zorder=9)
            numero(ax, x, y, int(n), k, radio=19)
guardar(fig, "tubo")
print("etiquetas en", CARPETA)
