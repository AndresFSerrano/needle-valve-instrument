from pathlib import Path

from matplotlib import rc_context
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

OUTPUT = Path(__file__).resolve().parent
DPI = 150
FONT_SIZE = 14
LINE_HEIGHT_IN = 0.5
LINE_HEIGHTS_IN = {"incertidumbre": 0.72, "calibracion": 0.62, "comparacion": 0.55, "control": 0.55, "pid": 0.62, "modelos": 0.5, "ajuste": 0.75, "cero": 0.55}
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
        r"u = 100\,\frac{p}{p_{\mathrm{max}}}",
        r"n = \frac{n_{\mathrm{max}}}{p_{\mathrm{max}}}\,p",
        r"s = n\,s_{\mathrm{vuelta}}",
    ),
    "cero": (
        r"s_{\mathrm{cero}} = \frac{1{,}5\,s_{\mathrm{vuelta}}}{c}",
        r"s_{\mathrm{max}} = 1{,}2\,n_{\mathrm{max}}\,s_{\mathrm{vuelta}}",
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
    "pid": (
        r"u_j = K_p\left(e_j + \frac{T}{T_i}\sum_{i \leq j} e_i\right) - K_p\,T_d\,\frac{Q_j - Q_{j-1}}{T},\quad e_j = Q^{*} - Q_j",
        r"Q(t) = Q_0 + K\,\Delta u\,\left(1 - e^{-(t-\theta)/\tau}\right)",
        r"\tau = 1{,}5\,(t_{63} - t_{28}),\quad \theta = t_{63} - \tau",
        r"\tau_c = \max\,(\theta',\ 1\ \mathrm{s}),\quad \theta' = \theta + T/2",
        r"K_p = \frac{\tau}{K\,(\tau_c + \theta')},\quad T_i = \min\,(\tau,\ 4\,(\tau_c + \theta'))",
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
