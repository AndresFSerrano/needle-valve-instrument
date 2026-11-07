import math
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, PathPatch, Polygon, Rectangle, Wedge
from matplotlib.path import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "..", "Guia de conexion - sensor de paletas.pdf")

ROJO = "#c00000"
GRIS = "#707070"
AZUL = "#1f4e9a"
CAFE = "#7b4a12"
NARANJA = "#f08c00"
DORADO = "#c9a227"
CUERPO = "#ead9b0"
AGUA = "#d9e6f2"
PVC = "#cfe0f0"
SILICONA = "#eeeeee"

C_MAS = "#d62728"
C_GND = "#222222"
C_A0 = "#17becf"
C_A1 = "#2ca02c"
C_D2 = "#1f77b4"
C_D3 = "#e0b000"
C_CURSOR = "#ff7f0e"
C_LED = "#9467bd"
C_REC = "#8c564b"

FILAS = {"a": 3, "b": 4, "c": 5, "d": 6, "e": 7, "f": 9, "g": 10, "h": 11, "i": 12, "j": 13}
RIELES = {("abajo", "+"): 0, ("abajo", "-"): 1, ("arriba", "-"): 15, ("arriba", "+"): 16}
PIN_ARDUINO = {"5V": 3, "GND": 5, "A0": 9, "A1": 11, "2": 19, "3": 21}
V_ARDUINO = -4.6

LED_LARGA = (36.7, 13.6)
LED_CORTA = (37.3, 13.1)
REC_LARGA = (36.7, 5.4)
REC_CORTA = (37.3, 5.9)
YF_ROJO = (34.0, 3.0)
YF_NEGRO = (34.0, 2.2)
YF_AMARILLO = (34.0, 1.4)
HER_VCC = (34.0, -1.6)
HER_GND = (34.0, -2.4)
HER_DO = (34.0, -3.2)

ax = None
X0 = 0.0
Y0 = 0.0
S = 4.0


def pagina():
    global ax
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 210)
    ax.set_ylim(0, 297)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig


def texto(x, y, s, size=8, **kw):
    ax.text(x, y, s, fontsize=size, va=kw.pop("va", "bottom"), ha=kw.pop("ha", "left"), **kw)


def parrafo(x, y, lineas, size=7.5, salto=4.4):
    for linea in lineas:
        texto(x, y, linea, size=size)
        y -= salto
    return y


def hueco(nombre):
    return (int(nombre[1:]), FILAS[nombre[0]])


def riel(lado, signo, u):
    return (u, RIELES[(lado, signo)])


def arduino(pin):
    return (PIN_ARDUINO[pin], V_ARDUINO)


def P(punto):
    return (X0 + punto[0] * S, Y0 + punto[1] * S)


def fs(base):
    return base * S / 4.0


def lw(base):
    return base * S / 4.0


def rect(u, v, ancho, alto, **kw):
    x, y = P((u, v))
    ax.add_patch(Rectangle((x, y), ancho * S, alto * S, **kw))


def etiqueta_placa(u, v, s, size, **kw):
    x, y = P((u, v))
    texto(x, y, s, size=fs(size), **kw)


def dibujar_protoboard():
    rect(0, -0.8, 31, 17.6, fc="#f5f5f0", ec="none", zorder=0)
    x_izq, y_abajo = P((0, -0.8))
    x_der, y_arriba = P((31, 16.8))
    ax.plot([x_der, x_izq, x_izq, x_der], [y_abajo, y_abajo, y_arriba, y_arriba], color="#b0b0b0", lw=0.6, zorder=0)
    ax.plot([x_der, x_der], [y_abajo, y_arriba], color="#b0b0b0", lw=0.6, ls=(0, (2, 2)), zorder=0)
    rect(0.3, 7.6, 30.7, 0.8, fc="#e3e3dc", ec="none", zorder=0)
    for fila, v in FILAS.items():
        etiqueta_placa(0.45, v, fila, 4.6, ha="center", va="center", color=GRIS)
        for u in range(1, 31):
            rect(u - 0.18, v - 0.18, 0.36, 0.36, fc="#9a9a9a", ec="none", zorder=1)
    for (lado, signo), v in RIELES.items():
        for u in range(1, 31):
            if u % 6:
                rect(u - 0.18, v - 0.18, 0.36, 0.36, fc="#9a9a9a", ec="none", zorder=1)
        color = C_MAS if signo == "+" else "#2a5db0"
        afuera = (signo == "+")
        dv = 0.5 if (lado == "arriba") == afuera else -0.5
        x1, y1 = P((0.8, v + dv))
        x2, y2 = P((30.6, v + dv))
        ax.plot([x1, x2], [y1, y2], color=color, lw=0.7, zorder=1)
        etiqueta_placa(0.45, v, "+" if signo == "+" else "−", 6, ha="center", va="center", color=color, weight="bold")
    for u in range(1, 31):
        etiqueta_placa(u, 2.05, str(u), 3.6, ha="center", va="center", color=GRIS)
        etiqueta_placa(u, 13.95, str(u), 3.6, ha="center", va="center", color=GRIS)


def dibujar_arduino():
    rect(1, -8.5, 23, 3.9, fc="#00878f", ec="#005f66", lw=0.8, zorder=2)
    for pin, u in PIN_ARDUINO.items():
        rect(u - 0.35, V_ARDUINO - 0.7, 0.7, 0.7, fc="#111111", ec="none", zorder=3)
        etiqueta_placa(u, V_ARDUINO - 1.3, pin, 5.2, ha="center", va="center", color="white", weight="bold", zorder=3)
    for u, nombre in ((4, "POWER"), (10, "ANALOG IN"), (20, "DIGITAL")):
        etiqueta_placa(u, V_ARDUINO - 2.25, nombre, 3.8, ha="center", va="center", color="white", zorder=3)
    etiqueta_placa(14.5, -7.6, "Arduino Uno", 7, ha="center", va="center", color="white", weight="bold", zorder=3)


def punta(punto, color, alpha):
    x, y = P(punto)
    ax.add_patch(Circle((x, y), 0.2 * S, color=color, alpha=alpha, zorder=6))


def curva(puntos, color, alpha, ancho):
    verts = [P(p) for p in puntos]
    codigos = [Path.MOVETO] + [Path.CURVE4] * 3 if len(verts) == 4 else [Path.MOVETO, Path.CURVE3, Path.CURVE3]
    ax.add_patch(PathPatch(Path(verts, codigos), fc="none", ec=color, lw=ancho, alpha=alpha, zorder=5, capstyle="round"))


def dibujar_cable(e, alpha):
    a, b = e["a"], e["b"]
    du, dv = b[0] - a[0], b[1] - a[1]
    largo = math.hypot(du, dv)
    arco = e.get("arco", 0.35)
    medio = ((a[0] + b[0]) / 2 - dv / largo * arco, (a[1] + b[1]) / 2 + du / largo * arco)
    curva([a, medio, b], e["color"], alpha, lw(2.0))
    punta(a, e["color"], alpha)
    punta(b, e["color"], alpha)


def dibujar_alambre(e, alpha):
    a, b = e["a"], e["b"]
    da = e.get("da", (0, -3))
    db = e.get("db", (0, 3))
    curva([a, (a[0] + da[0], a[1] + da[1]), (b[0] + db[0], b[1] + db[1]), b], e["color"], alpha, lw(2.0))
    punta(a, e["color"], alpha)
    punta(b, e["color"], alpha)


def dibujar_resistencia(e, alpha):
    a, b = e["a"], e["b"]
    xa, ya = P(a)
    xb, yb = P(b)
    ax.plot([xa, xb], [ya, yb], color="#8a8a8a", lw=lw(1.2), alpha=alpha, zorder=4)
    xm, ym = (xa + xb) / 2, (ya + yb) / 2
    largo = 1.5 * S
    ancho = 0.6 * S
    ax.add_patch(FancyBboxPatch((xm - ancho / 2, ym - largo / 2), ancho, largo, boxstyle="round,pad=0,rounding_size=%f" % (0.25 * S),
                                fc=CUERPO, ec="#7a6a4a", lw=0.5, alpha=alpha, zorder=4))
    for frac, color in zip((0.82, 0.66, 0.5, 0.2), e["bandas"]):
        y = ym - largo / 2 + frac * largo
        ax.add_patch(Rectangle((xm - ancho / 2, y - 0.09 * S), ancho, 0.18 * S, fc=color, ec="none", alpha=alpha, zorder=4))
    punta(a, "#8a8a8a", alpha)
    punta(b, "#8a8a8a", alpha)


def dibujar_chip(alpha):
    for u in range(20, 24):
        rect(u - 0.2, 7.0, 0.4, 0.35, fc="#b8b8b8", ec="none", alpha=alpha, zorder=4)
        rect(u - 0.2, 8.65, 0.4, 0.35, fc="#b8b8b8", ec="none", alpha=alpha, zorder=4)
    rect(19.5, 7.3, 4.0, 1.4, fc="#2b2b2b", ec="black", lw=0.6, alpha=alpha, zorder=4)
    x, y = P((19.5, 8.0))
    ax.add_patch(Wedge((x, y), 0.32 * S, -90, 90, fc="#f5f5f0", ec="none", alpha=alpha, zorder=4))
    x, y = P((20.0, 7.55))
    ax.add_patch(Circle((x, y), 0.1 * S, color="white", alpha=alpha, zorder=4))
    etiqueta_placa(21.7, 8.0, "LM358", 5.5, ha="center", va="center", color="white", alpha=alpha, zorder=4, weight="bold")


def dibujar_trimmer(alpha):
    for u in (12, 13, 14):
        rect(u - 0.1, 6.6, 0.2, 0.45, fc="#b8b8b8", ec="none", alpha=alpha, zorder=4)
    x, y = P((11.4, 6.95))
    ax.add_patch(FancyBboxPatch((x, y), 3.2 * S, 1.5 * S, boxstyle="round,pad=0,rounding_size=%f" % (0.2 * S), fc="#2f6fd0", ec="#1d4a90", lw=0.6, alpha=alpha, zorder=4))
    x, y = P((14.05, 7.95))
    ax.add_patch(Circle((x, y), 0.3 * S, fc=DORADO, ec="#8a6d10", lw=0.5, alpha=alpha, zorder=4))
    etiqueta_placa(12.6, 7.7, "20 kΩ", 4.8, ha="center", va="center", color="white", alpha=alpha, zorder=4)


def dibujar_tubo(alpha):
    rect(33, 8.7, 8, 1.6, fc=PVC, ec="#7f9fbf", lw=0.6, alpha=alpha, zorder=2)
    etiqueta_placa(41.3, 9.5, "tubo", 5.5, va="center", color=GRIS, alpha=alpha)


def dibujar_led(alpha):
    x, y = P((37.0, 10.9))
    ax.add_patch(Wedge((x, y), 0.55 * S, 180, 360, fc="#dfe6ff", ec="#6a7bb0", lw=0.5, alpha=alpha, zorder=4))
    rect(36.45, 10.9, 1.1, 0.9, fc="#dfe6ff", ec="#6a7bb0", lw=0.5, alpha=alpha, zorder=4)
    rect(36.3, 11.8, 1.4, 0.2, fc="#dfe6ff", ec="#6a7bb0", lw=0.5, alpha=alpha, zorder=4)
    for punto in (LED_LARGA, LED_CORTA):
        xa, ya = P((punto[0], 12.0))
        xb, yb = P(punto)
        ax.plot([xa, xb], [ya, yb], color="#8a8a8a", lw=lw(1.0), alpha=alpha, zorder=4)
    etiqueta_placa(38.1, 12.3, "LED IR", 6, va="center", alpha=alpha)
    etiqueta_placa(38.1, 11.2, "pata larga a la izq.", 4.6, va="center", color=GRIS, alpha=alpha)


def dibujar_receptor(alpha):
    x, y = P((37.0, 8.1))
    ax.add_patch(Wedge((x, y), 0.55 * S, 0, 180, fc="#1a1a1a", ec="black", lw=0.5, alpha=alpha, zorder=4))
    rect(36.45, 7.2, 1.1, 0.9, fc="#1a1a1a", ec="black", lw=0.5, alpha=alpha, zorder=4)
    rect(36.3, 7.0, 1.4, 0.2, fc="#1a1a1a", ec="black", lw=0.5, alpha=alpha, zorder=4)
    for punto in (REC_LARGA, REC_CORTA):
        xa, ya = P((punto[0], 7.0))
        xb, yb = P(punto)
        ax.plot([xa, xb], [ya, yb], color="#8a8a8a", lw=lw(1.0), alpha=alpha, zorder=4)
    etiqueta_placa(38.1, 7.6, "receptor IR", 6, va="center", alpha=alpha)
    etiqueta_placa(38.1, 6.5, "pata larga a la izq.", 4.6, va="center", color=GRIS, alpha=alpha)


def dibujar_yf(alpha):
    rect(33.6, 1.0, 0.5, 2.4, fc="#111111", ec="none", alpha=alpha, zorder=4)
    rect(34.1, 0.8, 6.4, 2.8, fc="#e8e8e8", ec="#8a8a8a", lw=0.6, alpha=alpha, zorder=4)
    etiqueta_placa(37.3, 2.2, "YF-S401", 6, ha="center", va="center", alpha=alpha, zorder=4)


def dibujar_herradura(alpha):
    rect(33.6, -3.6, 0.5, 2.4, fc="#111111", ec="none", alpha=alpha, zorder=4)
    rect(34.1, -3.8, 5.6, 2.8, fc="#2f6fb0", ec="#1d4a80", lw=0.6, alpha=alpha, zorder=4)
    rect(38.0, -3.4, 0.5, 2.0, fc="#111111", ec="none", alpha=alpha, zorder=4)
    rect(39.0, -3.4, 0.5, 2.0, fc="#111111", ec="none", alpha=alpha, zorder=4)
    for punto, nombre in ((HER_VCC, "VCC"), (HER_GND, "GND"), (HER_DO, "DO")):
        etiqueta_placa(punto[0] + 0.4, punto[1], nombre, 4.2, va="center", color="white", alpha=alpha, zorder=4)
    etiqueta_placa(36.9, -4.6, "herradura", 5.5, ha="center", va="center", alpha=alpha)


ELEMENTOS = [
    dict(tipo="alambre", a=riel("abajo", "+", 3), b=arduino("5V"), color=C_MAS, paso=1),
    dict(tipo="alambre", a=riel("abajo", "-", 4), b=arduino("GND"), color=C_GND, paso=1),
    dict(tipo="cable", a=riel("abajo", "+", 1), b=riel("arriba", "+", 1), color=C_MAS, paso=1, arco=-0.6),
    dict(tipo="cable", a=riel("abajo", "-", 2), b=riel("arriba", "-", 2), color=C_GND, paso=1, arco=-0.6),
    dict(tipo="chip", paso=2),
    dict(tipo="cable", a=hueco("j20"), b=riel("arriba", "+", 20), color=C_MAS, paso=2),
    dict(tipo="cable", a=hueco("a23"), b=riel("abajo", "-", 23), color=C_GND, paso=2),
    dict(tipo="trimmer", paso=3),
    dict(tipo="cable", a=hueco("a12"), b=riel("abajo", "-", 11), color=C_GND, paso=3),
    dict(tipo="cable", a=hueco("a14"), b=riel("abajo", "+", 14), color=C_MAS, paso=3),
    dict(tipo="cable", a=hueco("b13"), b=hueco("b21"), color=C_CURSOR, paso=3, arco=0.9),
    dict(tipo="alambre", a=hueco("a13"), b=arduino("A1"), color=C_A1, paso=3),
    dict(tipo="resistencia", a=hueco("b22"), b=riel("abajo", "-", 22), bandas=(CAFE, "black", NARANJA, DORADO), paso=4),
    dict(tipo="alambre", a=hueco("c22"), b=arduino("A0"), color=C_A0, paso=4, da=(1.5, -3)),
    dict(tipo="tubo", paso=4),
    dict(tipo="receptor", paso=4),
    dict(tipo="alambre", a=hueco("d22"), b=REC_LARGA, color=C_REC, paso=4, da=(0, 2.5), db=(0, -3)),
    dict(tipo="alambre", a=riel("abajo", "+", 27), b=REC_CORTA, color=C_MAS, paso=4, da=(0, -1.5), db=(0, -3)),
    dict(tipo="alambre", a=hueco("a20"), b=arduino("2"), color=C_D2, paso=5, salida=True),
    dict(tipo="resistencia", a=riel("arriba", "+", 28), b=hueco("j28"), bandas=(ROJO, ROJO, CAFE, DORADO), paso=6),
    dict(tipo="led", paso=6),
    dict(tipo="alambre", a=hueco("h28"), b=LED_LARGA, color=C_LED, paso=6, da=(0, -1.5), db=(0, 3)),
    dict(tipo="alambre", a=riel("arriba", "-", 29), b=LED_CORTA, color=C_GND, paso=6, da=(0, 2.0), db=(0, 2.5)),
    dict(tipo="yf", paso=7),
    dict(tipo="alambre", a=riel("abajo", "+", 25), b=YF_ROJO, color=C_MAS, paso=7, da=(0, -1.6), db=(-3, 0)),
    dict(tipo="alambre", a=riel("abajo", "-", 26), b=YF_NEGRO, color=C_GND, paso=7, da=(0, -1.8), db=(-3, 0)),
    dict(tipo="alambre", a=YF_AMARILLO, b=arduino("3"), color=C_D3, paso=7, da=(-4, -1), db=(0, 3)),
    dict(tipo="herradura", paso=8),
    dict(tipo="alambre", a=riel("abajo", "+", 29), b=HER_VCC, color=C_MAS, paso=8, da=(0, -1.0), db=(-2.5, 0)),
    dict(tipo="alambre", a=riel("abajo", "-", 28), b=HER_GND, color=C_GND, paso=8, da=(0, -1.5), db=(-2.5, 0)),
    dict(tipo="alambre", a=HER_DO, b=arduino("2"), color=C_D2, paso=8, da=(-4, 0), db=(0, 3)),
]

DIBUJO = {
    "cable": dibujar_cable,
    "alambre": dibujar_alambre,
    "resistencia": dibujar_resistencia,
}

ICONO = {
    "chip": dibujar_chip,
    "trimmer": dibujar_trimmer,
    "tubo": dibujar_tubo,
    "led": dibujar_led,
    "receptor": dibujar_receptor,
    "yf": dibujar_yf,
    "herradura": dibujar_herradura,
}


def montaje(x0, y_arriba, paso_actual, todo=False):
    global X0, Y0
    X0 = x0
    Y0 = y_arriba - 16.8 * S
    dibujar_protoboard()
    dibujar_arduino()
    for e in ELEMENTOS:
        if e["paso"] > paso_actual:
            continue
        if paso_actual == 8 and e.get("salida"):
            continue
        if todo and e["paso"] == 8:
            continue
        alpha = 1.0 if (todo or e["paso"] == paso_actual) else 0.22
        if e["tipo"] in ICONO:
            ICONO[e["tipo"]](alpha)
        else:
            DIBUJO[e["tipo"]](e, alpha)
    return Y0 - 8.5 * S


PASOS = [
    ("Paso 1. Alimentación", [
        "Cable rojo del 5V del Arduino al riel + de abajo, y cable negro del GND del Arduino al riel − de abajo.",
        "Dos puentes en la columna 1 y 2: riel + de abajo con riel + de arriba, y riel − de abajo con riel − de arriba.",
        "Así los cuatro rieles quedan con 5 V o con GND. El rojo de la protoboard es + y el azul es −.",
    ]),
    ("Paso 2. Comparador LM358", [
        "Sobre la canaleta del centro, con la muesca hacia la izquierda: patas 1 a 4 en e20, e21, e22 y e23,",
        "y patas 8 a 5 en f20, f21, f22 y f23. La pata 1 tiene un punto al lado.",
        "Cable de j20 al riel + de arriba (pata 8, alimentación) y cable de a23 al riel − de abajo (pata 4, GND).",
    ]),
    ("Paso 3. Trimmer de 20 kΩ", [
        "Las tres patas en e12, e13 y e14, con el cuerpo hacia la canaleta; la del medio es la que cambia al girar el tornillo.",
        "Cables: a12 al riel −, a14 al riel +, b13 a b21 (llega a la pata 2 del LM358) y a13 al A1 del Arduino.",
    ]),
    ("Paso 4. Receptor IR y resistencia de 10 kΩ", [
        "Resistencia de 10 kΩ (café, negro, naranja) de b22 al riel − de abajo. Cable de c22 al A0 del Arduino.",
        "El receptor va en el tubo y llega con dos cables macho-hembra (la hembra entra en la pata):",
        "pata larga a d22 (llega a la pata 3 del LM358) y pata corta al riel + de abajo.",
    ]),
    ("Paso 5. Salida al Arduino", [
        "Cable de a20 (pata 1 del LM358) al pin 2 del Arduino, del lado DIGITAL.",
        "Cada vez que una paleta corta el haz, esta salida cambia y el Arduino suma un pulso.",
    ]),
    ("Paso 6. LED IR y resistencia de 220 Ω", [
        "Resistencia de 220 Ω (rojo, rojo, café) del riel + de arriba a j28.",
        "El LED va en el tubo con dos cables macho-hembra: h28 a la pata larga y la pata corta al riel − de arriba.",
        "La resistencia es la que protege el LED: sin ella se quema.",
    ]),
    ("Paso 7. Sensor YF-S401", [
        "Rojo al riel + de abajo, negro al riel − de abajo y amarillo al pin 3 del Arduino.",
        "Si el cable del YF-S401 termina en un conector, se meten en él tres cables macho-macho.",
        "Para usarlo ya, sin el sensor de paletas armado, bastan los pasos 1 y 7 y el programa.",
    ]),
    ("Paso 8. Opcional: probar el conteo con la herradura", [
        "Sirve para probar el programa antes de tener el rotor. Quitar el cable de a20 y conectar el módulo:",
        "VCC al riel +, GND al riel − y DO al pin 2. Cada vez que algo cruza la ranura suma un pulso.",
        "Al terminar se quita la herradura y se vuelve a poner el cable de a20 al pin 2.",
    ]),
]


def chip_pinout(x0, y1):
    paso = 6
    ancho = 14
    for i in range(4):
        y = y1 - i * paso
        ax.plot([x0 - 3, x0], [y, y], color="#999999", lw=1.6)
        ax.plot([x0 + ancho, x0 + ancho + 3], [y, y], color="#999999", lw=1.6)
        texto(x0 + 1.3, y, str(i + 1), size=6.5, color="white", va="center")
        texto(x0 + ancho - 1.3, y, str(8 - i), size=6.5, color="white", va="center", ha="right")
    ax.add_patch(Rectangle((x0, y1 - 3 * paso - 4), ancho, 3 * paso + 8, fc="#2b2b2b", ec="black", lw=0.8))
    ax.add_patch(Wedge((x0 + ancho / 2, y1 + 4), 2.2, 180, 360, fc="white", ec="none"))
    for i, nombre in enumerate(("salida → pin 2", "entrada −", "entrada +", "GND")):
        texto(x0 - 4, y1 - i * paso, nombre, size=6.5, ha="right", va="center")
    for i, nombre in enumerate(("+5 V", "libre", "libre", "libre")):
        texto(x0 + ancho + 4, y1 - i * paso, nombre, size=6.5, va="center")


def resistencia_h(x1, x2, y, bandas):
    ax.plot([x1, x2], [y, y], color="#8a8a8a", lw=1.0)
    xm = (x1 + x2) / 2
    ax.add_patch(FancyBboxPatch((xm - 5, y - 1.5), 10, 3, boxstyle="round,pad=0,rounding_size=1", fc=CUERPO, ec="#7a6a4a", lw=0.5))
    for frac, color in zip((0.18, 0.34, 0.5, 0.8), bandas):
        ax.add_patch(Rectangle((xm - 5 + frac * 10 - 0.5, y - 1.5), 1.0, 3, fc=color, ec="none"))


def led_suelto(x, y, relleno, borde, nombre):
    ax.add_patch(Wedge((x, y + 8), 3, 0, 180, fc=relleno, ec=borde, lw=0.6))
    ax.add_patch(Rectangle((x - 3, y + 3), 6, 5, fc=relleno, ec=borde, lw=0.6))
    ax.add_patch(Rectangle((x - 3.8, y + 2), 7.6, 1.0, fc=relleno, ec=borde, lw=0.6))
    ax.plot([x - 1.3, x - 1.3], [y + 2, y - 12], color="#8a8a8a", lw=1.0)
    ax.plot([x + 1.3, x + 1.3], [y + 2, y - 7], color="#8a8a8a", lw=1.0)
    texto(x - 1.3, y - 13, "larga", size=5.5, ha="center", va="top", color=GRIS)
    texto(x + 1.6, y - 8, "corta", size=5.5, va="top", color=GRIS)
    texto(x, y + 12, nombre, size=6.5, ha="center")


RENDER = os.path.join(AQUI, "..", "render")


def imagen(nombre, x, y_arriba, ancho):
    img = plt.imread(os.path.join(RENDER, nombre + "_etiquetas.png"))
    alto = ancho * img.shape[0] / img.shape[1]
    ax.imshow(img, extent=(x, x + ancho, y_arriba - alto, y_arriba), interpolation="lanczos", zorder=1)
    ax.add_patch(Rectangle((x, y_arriba - alto), ancho, alto, fill=False, ec="#c8c8c8", lw=0.5, zorder=2))
    ax.set_xlim(0, 210)
    ax.set_ylim(0, 297)
    return y_arriba - alto


CABLES = [
    (1, C_MAS, "riel + de abajo (col. 3)", "5V del Arduino", "macho-macho"),
    (2, C_GND, "riel − de abajo (col. 4)", "GND del Arduino", "macho-macho"),
    (3, C_MAS, "riel + de abajo (col. 1)", "riel + de arriba (col. 1)", "macho-macho"),
    (4, C_GND, "riel − de abajo (col. 2)", "riel − de arriba (col. 2)", "macho-macho"),
    (5, C_MAS, "j20", "riel + de arriba (col. 20)", "macho-macho · pata 8"),
    (6, C_GND, "a23", "riel − de abajo (col. 23)", "macho-macho · pata 4"),
    (7, C_GND, "a12", "riel − de abajo (col. 11)", "macho-macho · trimmer"),
    (8, C_MAS, "a14", "riel + de abajo (col. 14)", "macho-macho · trimmer"),
    (9, C_CURSOR, "b13", "b21", "macho-macho · cursor a pata 2"),
    (10, C_A1, "a13", "A1 del Arduino", "macho-macho"),
    (11, C_A0, "c22", "A0 del Arduino", "macho-macho"),
    (12, C_REC, "d22", "pata larga del receptor IR", "macho-hembra"),
    (13, C_MAS, "riel + de abajo (col. 27)", "pata corta del receptor IR", "macho-hembra"),
    (14, C_D2, "a20", "pin 2 del Arduino", "macho-macho · pata 1"),
    (15, C_LED, "h28", "pata larga del LED IR", "macho-hembra"),
    (16, C_GND, "riel − de arriba (col. 29)", "pata corta del LED IR", "macho-hembra"),
    (17, C_MAS, "cable rojo del YF-S401", "riel + de abajo (col. 25)", ""),
    (18, C_GND, "cable negro del YF-S401", "riel − de abajo (col. 26)", ""),
    (19, C_D3, "cable amarillo del YF-S401", "pin 3 del Arduino", ""),
]


def circulo_numero(x, y, n, color):
    ax.add_patch(Circle((x, y), 2.1, fc="white", ec=color, lw=1.6, zorder=3))
    texto(x, y, str(n), size=6.5, ha="center", va="center", weight="bold", zorder=4)


def pagina_portada(pdf):
    fig = pagina()
    texto(15, 283, "Sensor de paletas: guía de conexión", size=15, weight="bold")
    parrafo(15, 275, [
        "Cada cable tiene un número, el mismo en sus dos extremos y en todas las vistas. La tabla de la página 3 dice de dónde a dónde va cada uno.",
        "Los huecos se nombran como vienen impresos en la protoboard: letra de la fila y número de la columna (c12 = fila c, columna 12).",
    ], size=7.3)
    texto(15, 260, "Vista general", size=11, weight="bold")
    y = imagen("general", 15, 255, 180)
    parrafo(15, y - 7, [
        "A  Arduino Uno        B  protoboard        C  LM358        D  trimmer de 20 kΩ        E  resistencia de 10 kΩ",
        "F  resistencia de 220 Ω        G  LED IR        H  receptor IR        I  tubo del sensor (PVC de 1/4\")        J  YF-S401",
    ], size=7.5, salto=5)
    texto(15, y - 24, "Cómo funciona la protoboard", size=11, weight="bold")
    parrafo(15, y - 31, [
        "En cada columna, los cinco huecos de a a e están unidos entre sí, y los de f a j también; la canaleta del centro los separa.",
        "Los rieles de los bordes (rojo + y azul −) van unidos a lo largo: en un riel cualquier hueco sirve, la columna de la tabla es para ubicarse.",
        "Los colores de los cables solo sirven para distinguirlos. Ayuda usar rojo para +5 V y negro para GND.",
    ], size=7.5)
    pdf.savefig(fig)
    plt.close(fig)


def pagina_protoboard(pdf):
    fig = pagina()
    texto(15, 283, "Piezas en la protoboard: qué pata va en qué hueco", size=11, weight="bold")
    y = imagen("piezas", 15, 278, 180)
    parrafo(15, y - 6, [
        "Junto al LM358, el número es la pata: 1 → e20 es la pata 1 en el hueco e20. Muesca a la izquierda. Trimmer en e12, e13 y e14.",
        "10 kΩ de b22 al riel − de abajo. 220 Ω del riel + de arriba a j28.",
    ], size=7.5)
    texto(15, y - 20, "Cables en la protoboard", size=11, weight="bold")
    imagen("protoboard", 15, y - 25, 172)
    pdf.savefig(fig)
    plt.close(fig)


def pagina_tabla(pdf):
    fig = pagina()
    texto(15, 283, "Tabla de cables", size=11, weight="bold")
    y = 274
    texto(28, y, "Desde", size=7.5, weight="bold", va="center")
    texto(80, y, "Hasta", size=7.5, weight="bold", va="center")
    texto(140, y, "Cable", size=7.5, weight="bold", va="center")
    ax.plot([15, 195], [y - 3, y - 3], color="#c8c8c8", lw=0.5)
    for n, color, desde, hasta, nota in CABLES:
        y -= 6.2
        ax.plot([15, 23.5], [y, y], color=color, lw=2.2, zorder=2)
        circulo_numero(19.2, y, n, color)
        texto(28, y, desde, size=7.3, va="center")
        texto(80, y, "→  " + hasta, size=7.3, va="center")
        texto(140, y, nota, size=7, va="center", color=GRIS)
    texto(15, y - 12, "Arduino", size=11, weight="bold")
    imagen("arduino", 15, y - 17, 150)
    pdf.savefig(fig)
    plt.close(fig)


def pagina_tubo(pdf):
    fig = pagina()
    texto(15, 283, "Tubo del sensor y YF-S401", size=11, weight="bold")
    y = imagen("tubo", 15, 278, 180)
    parrafo(15, y - 6, [
        "El LED va arriba del tubo y el receptor abajo, frente a frente, sobre la cinta negra. Cada pata lleva un cable macho-hembra:",
        "la hembra entra en la pata y el macho en la protoboard (cables 12, 13, 15 y 16).",
        "Los tres cables del YF-S401 (17, 18 y 19) van a los rieles de abajo y al pin 3 del Arduino.",
    ], size=7.5)
    pdf.savefig(fig)
    plt.close(fig)


def pagina_mapa(pdf):
    fig = pagina()
    texto(15, 283, "Mapa de conexiones", size=11, weight="bold")
    parrafo(15, 276, [
        "Lo mismo que los renders, visto desde arriba y dibujado. Los pasos de las páginas siguientes lo arman de a poco.",
    ], size=7.5)
    texto(15, 256, "Así queda todo", size=11, weight="bold")
    global S
    S = 3.9
    montaje(18, 250, 7, todo=True)
    texto(15, 140, "Piezas", size=11, weight="bold")
    texto(15, 132, "LM358 visto desde arriba", size=7.5, color=AZUL)
    chip_pinout(40, 120)
    texto(105, 132, "Patas", size=7.5, color=AZUL)
    led_suelto(112, 104, "#dfe6ff", "#6a7bb0", "LED IR")
    led_suelto(132, 104, "#1a1a1a", "black", "receptor")
    parrafo(145, 112, ["LED: pata larga hacia", "la resistencia de 220 Ω.", "", "Receptor: pata corta", "al riel +."], size=6.8, salto=3.8)
    texto(15, 82, "Resistencias", size=7.5, color=AZUL)
    resistencia_h(15, 45, 74, (ROJO, ROJO, CAFE, DORADO))
    texto(49, 74, "220 Ω: rojo, rojo, café (LED)", size=7, va="center")
    resistencia_h(105, 135, 74, (CAFE, "black", NARANJA, DORADO))
    texto(139, 74, "10 kΩ: café, negro, naranja (receptor)", size=7, va="center")
    texto(15, 60, "Cables", size=7.5, color=AZUL)
    parrafo(15, 54, [
        "Macho-macho: de hueco a hueco y de la protoboard al Arduino.",
        "Macho-hembra: del LED y del receptor, que van pegados al tubo, a la protoboard; la hembra entra en la pata.",
        "Si la hembra queda floja en la pata, se aprieta con un alicate o se asegura con cinta.",
    ], size=7.2)
    pdf.savefig(fig)
    plt.close(fig)


def pagina_pasos(pdf, indices):
    global S
    fig = pagina()
    S = 3.9
    y_titulo = 284
    for i in indices:
        titulo, lineas = PASOS[i]
        texto(15, y_titulo, titulo, size=11, weight="bold")
        y_fin = montaje(18, y_titulo - 6, i + 1)
        parrafo(15, y_fin - 6, lineas, size=7.5)
        y_titulo = 146
    pdf.savefig(fig)
    plt.close(fig)


def pagina_ajuste(pdf):
    fig = pagina()
    texto(15, 283, "Antes de conectar el USB", size=11, weight="bold")
    parrafo(15, 276, [
        "La muesca del LM358 mira a la izquierda y la pata 1 está en e20.",
        "Ningún cable une el riel + con el riel − (eso pone en corto el Arduino).",
        "La de 220 Ω está con el LED y la de 10 kΩ con el receptor.",
        "Ninguna pata del LED ni del receptor toca a la otra.",
    ], size=7.5)
    texto(15, 252, "Programa", size=11, weight="bold")
    parrafo(15, 245, [
        "En el Arduino IDE abrir sensor_paletas.ino (carpeta sensor_paletas), elegir la placa Arduino Uno y su puerto, y subirlo.",
        "Abrir el Monitor serie a 115200 baudios. Cada línea trae cinco números separados por tabulador:",
        "tiempo en ms, A0 (luz que ve el receptor), A1 (el trimmer), pulsos de las paletas y pulsos del YF-S401.",
        "Escribir r y Enter pone los dos contadores en cero.",
    ], size=7.5)
    texto(15, 218, "Ajuste del trimmer", size=11, weight="bold")
    parrafo(15, 211, [
        "1. Con el haz libre, anotar el valor de A0.",
        "2. Con una tarjeta negra entre el LED y el receptor, anotar A0 otra vez.",
        "    Si casi no cambia, voltear el receptor (cambiar de lugar sus dos cables) y repetir.",
        "3. Girar el tornillo del trimmer hasta que A1 quede a mitad de camino entre esos dos valores.",
        "4. Pasar la tarjeta varias veces por el haz: el contador de paletas sube uno por pasada.",
    ], size=7.5)
    texto(15, 182, "Para qué sirve cada parte", size=11, weight="bold")
    parrafo(15, 175, [
        "LED IR: ilumina a través del tubo. Receptor: deja pasar más corriente cuanto más luz recibe, y la de 10 kΩ convierte",
        "esa corriente en un voltaje (A0). Trimmer: fija el voltaje de corte (A1). LM358: compara los dos y entrega 5 V o 0 V,",
        "así que cada paleta que cruza el haz da un pulso limpio en el pin 2. YF-S401: sensor comercial, listo para usar, en el pin 3.",
    ], size=7.5)
    pdf.savefig(fig)
    plt.close(fig)


def tubo_h(x1, x2, yc, radio, **kw):
    ax.add_patch(Rectangle((x1, yc - radio), x2 - x1, 2 * radio, **kw))


def pagina_mangueras(pdf):
    fig = pagina()
    texto(15, 283, "Mangueras y jeringa", size=11, weight="bold")
    yl = 252
    ax.plot([4, 15.5], [yl, yl], color="#888888", lw=2.2)
    ax.plot([4, 4], [yl - 6, yl + 6], color="#888888", lw=2.6)
    ax.add_patch(Rectangle((14, yl - 6), 38, 12, fc="white", ec="black", lw=0.8))
    ax.add_patch(Rectangle((18, yl - 5.6), 33.6, 11.2, fc=AGUA, ec="none"))
    ax.add_patch(Rectangle((15.5, yl - 5.6), 2.5, 11.2, fc="#444444", ec="none"))
    ax.plot([14, 14], [yl - 9, yl + 9], color="black", lw=2.0)
    for i in range(7):
        x = 20 + i * 5
        ax.plot([x, x], [yl + 6, yl + 3.6], color="black", lw=0.4)
    ax.add_patch(Polygon([(52, yl - 3), (52, yl + 3), (61, yl + 1.3), (61, yl - 1.3)], closed=True, fc="white", ec="black", lw=0.7))
    tubo_h(76, 132, yl, 2.6, fc=PVC, ec="black", lw=0.6)
    tubo_h(58, 80, yl, 1.6, fc=SILICONA, ec=GRIS, lw=0.6)
    ax.add_patch(Rectangle((92, yl - 2.6), 14, 5.2, fc="#222222", ec="none", alpha=0.8))
    ax.add_patch(Rectangle((97.5, yl + 2.6), 3, 3.4, fc="#dfe6ff", ec="#6a7bb0", lw=0.5))
    ax.add_patch(Rectangle((97.5, yl - 6), 3, 3.4, fc="#1a1a1a", ec="black", lw=0.5))
    ax.add_patch(Rectangle((130, yl - 1.8), 4.5, 3.6, fc="#d0d0d0", ec="black", lw=0.5))
    ax.add_patch(Rectangle((134, yl - 6), 16, 12, fc="#e8e8e8", ec="black", lw=0.7))
    ax.add_patch(FancyArrowPatch((137, yl), (147, yl), arrowstyle="-|>", mutation_scale=8, color="black", lw=0.8))
    ax.add_patch(Rectangle((150, yl - 1.8), 4.5, 3.6, fc="#d0d0d0", ec="black", lw=0.5))
    ax.plot([152, 176, 180, 180], [yl, yl, yl - 4, 233], color="#7f9fbf", lw=7.0, solid_capstyle="butt", solid_joinstyle="round")
    ax.plot([152, 176, 180, 180], [yl, yl, yl - 4, 233], color=PVC, lw=5.6, solid_capstyle="butt", solid_joinstyle="round")
    ax.plot([173, 173, 187, 187], [240, 200, 200, 240], color="black", lw=0.8)
    ax.add_patch(Rectangle((173.3, 200.3), 13.4, 9, fc=AGUA, ec="none"))
    ax.add_patch(Rectangle((169, 197), 22, 3, fc="white", ec="black", lw=0.7))
    for i in range(9):
        y = 204 + i * 4
        ax.plot([173, 175.5 if i % 2 else 177], [y, y], color="black", lw=0.4)
    ax.add_patch(FancyArrowPatch((64, yl + 11), (126, yl + 11), arrowstyle="-|>", mutation_scale=9, color=AZUL, lw=1.0))
    texto(64, yl + 12.5, "agua", size=7, color=AZUL)
    texto(30, 238, "jeringa de 60 mL", size=7, ha="center", va="top")
    texto(68, 244, "silicona", size=7, ha="center", va="top")
    texto(104, 244, "PVC de 1/4\"", size=7, ha="center", va="top")
    texto(104, 240, "con el sensor de paletas", size=6.5, ha="center", va="top", color=GRIS)
    texto(142, 244, "YF-S401", size=7, ha="center", va="top")
    texto(142, 240, "flecha hacia la probeta", size=6.5, ha="center", va="top", color=GRIS)
    texto(180, 193, "probeta de 250 mL", size=7, ha="center", va="top")
    parrafo(15, 224, [
        "1. La punta de la jeringa entra a presión en la silicona, y la silicona entra justa",
        "    en la PVC: sellan sin racores.",
        "2. La PVC entra a presión en las boquillas del YF-S401 (unos 7 mm por fuera); si queda",
        "    dura, se mete la punta en agua caliente. La flecha del YF-S401 va hacia la probeta.",
        "3. El tramo del sensor va horizontal, con el LED arriba y el receptor abajo, forrado",
        "    con cinta negra: la luz del cuarto también trae infrarrojo y daría pulsos falsos.",
        "4. Mientras el sensor de paletas no esté armado, la PVC va de la silicona directo al YF-S401.",
    ], size=7.5)
    texto(15, 184, "Detalle del cuerpo del sensor (corte, escala 6:1)", size=9, color=AZUL)
    k = 6
    yc = 131
    ri = 3.175 * k
    re = ri + 1.6 * k
    x_i, x_f = 15, 195
    for y1, y2 in ((yc + ri, yc + re), (yc - re, yc - ri)):
        ax.add_patch(Rectangle((x_i, y1), x_f - x_i, y2 - y1, fc=PVC, ec="none"))
    for y in (yc + ri, yc + re, yc - ri, yc - re):
        ax.plot([x_i, x_f], [y, y], color="black", lw=0.7)
    rs_i = 2.0 * k
    x_s1 = 75
    for y1, y2 in ((yc + rs_i, yc + ri), (yc - ri, yc - rs_i)):
        ax.add_patch(Rectangle((x_i, y1), x_s1 - x_i, y2 - y1, fc=SILICONA, ec=GRIS, lw=0.5))
    ax.add_patch(FancyBboxPatch((x_s1 - 2.5, yc - rs_i), 4.5, rs_i, boxstyle="round,pad=0,rounding_size=1.5", fc="#555555", ec="none"))
    ax.add_patch(FancyArrowPatch((x_i + 12, yc + rs_i / 2), (x_s1 + 16, yc + rs_i / 2), arrowstyle="-|>", mutation_scale=9, color=AZUL, lw=1.0))
    xr = x_s1 + 5 * k
    rr = 2.25 * k
    for ang in (45, 135):
        a = math.radians(ang)
        ax.plot([xr - rr * math.cos(a), xr + rr * math.cos(a)], [yc - rr * math.sin(a), yc + rr * math.sin(a)], color="black", lw=1.8)
    ax.add_patch(Circle((xr, yc), 1.0, color=ROJO, zorder=5))
    xh = xr + 2 * k
    for signo in (1, -1):
        y_cinta = yc + signo * re if signo > 0 else yc - re - 1.2
        ax.add_patch(Rectangle((xh - 15, y_cinta), 12, 1.2, fc="black", ec="none"))
        ax.add_patch(Rectangle((xh + 3, y_cinta), 12, 1.2, fc="black", ec="none"))
    ax.add_patch(FancyBboxPatch((xh - 15, yc + re + 1.6), 30, 12, boxstyle="round,pad=0,rounding_size=4", fc="#dfe6ff", ec="#6a7bb0", lw=0.6))
    ax.add_patch(FancyBboxPatch((xh - 15, yc - re - 13.6), 30, 12, boxstyle="round,pad=0,rounding_size=4", fc="#1a1a1a", ec="black", lw=0.6))
    ax.plot([xh, xh], [yc + re, yc - re], color=ROJO, lw=0.8, ls="--")
    ax.add_patch(FancyArrowPatch((xh + 22, yc), (x_f - 4, yc), arrowstyle="-|>", mutation_scale=9, color=AZUL, lw=1.0))
    ax.annotate("", xy=(xr, yc - ri + 3), xytext=(xh, yc - ri + 3), arrowprops=dict(arrowstyle="<->", lw=0.5))
    texto((xr + xh) / 2, yc - ri + 4, "2 mm", size=6, ha="center")
    ax.annotate("", xy=(x_s1, yc + ri - 3), xytext=(xr, yc + ri - 3), arrowprops=dict(arrowstyle="<->", lw=0.5))
    texto((x_s1 + xr) / 2, yc + ri - 2, "≈ 5 mm", size=6, ha="center")
    texto(xr - 11, yc - 1, "alfiler", size=6.5, color=ROJO, ha="right", va="center")
    texto(xh + 18, yc + re + 7, "LED IR", size=7, va="center")
    texto(xh + 18, yc - re - 7.6, "receptor IR", size=7, va="center")
    texto(xh + 18, yc + re + 1.2, "cinta negra con rendija de 1 mm", size=6.5, va="center", color=GRIS)
    texto(x_i + 2, yc + re + 2, "silicona dentro de la PVC", size=6.5, color=GRIS)
    ax.annotate("gota de pegante: tapa la mitad de abajo", xy=(x_s1, yc - rs_i / 2), xytext=(x_i + 2, yc - re - 8),
                fontsize=6.5, color=GRIS, arrowprops=dict(arrowstyle="-", lw=0.4, color=GRIS))
    texto(x_i, 79, "El chorro sale por la mitad de arriba y empuja solo las paletas de arriba; el rotor gira y cada paleta corta el haz", size=7)
    texto(x_i, 74.6, "del LED, que cruza el tubo 2 mm después del alfiler.", size=7)
    texto(15, 63, "Calibración con la jeringa", size=11, weight="bold")
    parrafo(15, 56, [
        "1. Llenar la línea empujando agua con la jeringa hasta que salga por la probeta sin burbujas; vaciar la probeta.",
        "2. Escribir r en el Monitor serie para poner los contadores en cero.",
        "3. Empujar los 60 mL a ritmo parejo. Anotar los pulsos de las paletas, los del YF-S401 y el volumen de la probeta.",
        "4. K = pulsos / volumen, en pulsos por mL. Repetir rápido y lento: si K se mantiene, el sensor responde igual en ese rango.",
    ], size=7.5)
    parrafo(15, 35, [
        "El YF-S401 se puede calibrar desde ya con esta misma prueba, y cuando el sensor de paletas esté armado los dos cuentan a la vez.",
        "Los vendedores dicen unos 5,9 pulsos por mL y que empieza a contar desde 0,3 L/min (5 mL/s): para que registre, los 60 mL",
        "deben salir en menos de 12 s. El valor que vale es el que da la probeta.",
    ], size=7.5)
    pdf.savefig(fig)
    plt.close(fig)


with PdfPages(SALIDA) as pdf:
    pagina_portada(pdf)
    pagina_protoboard(pdf)
    pagina_tabla(pdf)
    pagina_tubo(pdf)
    pagina_mapa(pdf)
    pagina_pasos(pdf, (0, 1))
    pagina_pasos(pdf, (2, 3))
    pagina_pasos(pdf, (4, 5))
    pagina_pasos(pdf, (6, 7))
    pagina_ajuste(pdf)
    pagina_mangueras(pdf)

print(os.path.abspath(SALIDA))
