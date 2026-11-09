from pathlib import Path

from matplotlib import rc_context
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

OUTPUT = Path(__file__).resolve().parent
DPI = 150
FONT_SIZE = 14
LINE_HEIGHT_IN = 0.5
LINE_HEIGHTS_IN = {"incertidumbre": 0.72, "calibracion": 0.62, "comparacion": 0.55, "control": 0.55, "modelos": 0.5, "ajuste": 0.75}
FIGURE_WIDTH_IN = 6.0
STYLE = {"mathtext.fontset": "cm", "savefig.facecolor": "white"}
EQUATIONS = {
    "calibracion": (
        r"N = k\,V",
        r"k = \frac{\sum_i V_i N_i}{\sum_i V_i^2}",
    ),
    "incertidumbre": (
        r"u(k) = \max\,(u_a,\ u_b)",
        r"u_a = \sqrt{\frac{\sum_i (N_i - k V_i)^2}{(n-1)\sum_i V_i^2}}",
        r"u_b = \frac{k\,\delta V}{\sqrt{12}\,\sqrt{\sum_i V_i^2}}",
    ),
    "comparacion": (
        r"Q_{\mathrm{pal}} = m\,Q_{\mathrm{YF}}",
        r"\Delta = 100\,\frac{Q_{\mathrm{pal}} - Q_{\mathrm{YF}}}{Q_{\mathrm{YF}}}",
        r"\varepsilon = 100\,\frac{N/k - V}{V}",
    ),
    "valvula": (
        r"n = \frac{n_{\mathrm{max}}}{p_{\mathrm{max}}}\,p",
        r"s = n\,s_{\mathrm{vuelta}}",
    ),
    "modelos": (
        r"N = k\,V",
        r"N = k\,V + b",
        r"N = \sum_{j=0}^{3} a_j\,V^j",
        r"N = f(V;\,\theta)",
    ),
    "ajuste": (
        r"R^2 = 1 - \frac{\sum_i (N_i - \hat{N}_i)^2}{\sum_i (N_i - \bar{N})^2}",
        r"Q = \frac{f}{N\,'(\bar{V})}",
    ),
    "control": (
        r"p_{j+1} = p_j + \Delta p_j\,\mathrm{sgn}(Q^{*} - Q_j)",
        r"\delta Q = \max\,(0{,}05\,Q^{*},\ 1/(k\,\tau))",
    ),
}


def render(name, lines):
    height = LINE_HEIGHTS_IN.get(name, LINE_HEIGHT_IN) * len(lines)
    figure = Figure(figsize=(FIGURE_WIDTH_IN, height))
    FigureCanvasAgg(figure)
    for index, line in enumerate(lines):
        figure.text(0.02, 1 - (index + 0.5) / len(lines), f"${line}$", fontsize=FONT_SIZE, va="center", color="#111111")
    figure.savefig(OUTPUT / f"{name}.png", dpi=DPI, bbox_inches="tight", pad_inches=0.14)


def main():
    with rc_context(STYLE):
        for name, lines in EQUATIONS.items():
            render(name, lines)


if __name__ == "__main__":
    main()
