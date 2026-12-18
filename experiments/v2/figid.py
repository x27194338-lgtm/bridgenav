"""Visual identity of the RCP manuscript, third design (JMSE layout, Palatino text).

Hierarchy by ink, not by a palette of hues:
  RCP          deep sea blue #17609A, the only saturated colour (thick lines, filled marks)
  RCP variants lighter blue #5B8DB8 (FUS-RCP solid, HIST-RCP dashed)
  competitors  one slate grey #7D868C (thin lines; identity by position and a short label)
  baselines    light grey #A9B1B7; the tracked plan of Figure 1 graphite #3A4045
  accent       vermilion #C0533A, reserved for contacts and critical proximity
Checked with the dataviz palette validator (OKLab, simulated CVD): RCP vs competitor grey dE 17.2 (protan 14.6),
RCP vs accent 27.0, accent vs grey 16.3.
Fields fade to white at zero (diverging) or start near white (sequential), so the background carries no ink.
Type: Palatino Linotype; essential text 8.5 pt, ticks 8 pt, panel letters 9 pt; nothing smaller than 7.5 pt.
Widths: FULL 18.2 cm (MDPI full width 18.46 cm), TEXT 13.8 cm (text width 13.86 cm); included at natural size.
"""
import matplotlib as mpl
from matplotlib.colors import LinearSegmentedColormap

CM = 1 / 2.54
FULL = 18.2 * CM
TEXT = 13.8 * CM

INK, INK2, INK3, GUIDE = "#22272b", "#4e565c", "#8a939a", "#e3e7ea"
RCP, RCP_MID, RCP_LIGHT, RCP_PALE = "#17609a", "#5b8db8", "#a9c6df", "#e3edf5"
VARIANT = "#5b8db8"
COMP, COMP_LIGHT = "#7d868c", "#c9cfd3"
BASE = "#a9b1b7"
TRACKED = "#3a4045"
ACCENT = "#c0533a"
WATER, LAND, BUILT, ROAD = "#f1f4f6", "#e9e6e0", "#dcd8d0", "#cfc9bf"
PIER = "#2e3338"

# role of every navigator: colour, line width, line style, marker
ROLE = {
    "RCP": (RCP, 1.9, "-", "o"),
    "FUS-RCP": (VARIANT, 1.2, "-", "o"),
    "HIST-RCP": (VARIANT, 1.2, (0, (4, 2)), "o"),
    "LQG": (COMP, 1.0, "-", "s"), "CC-LQG": (COMP, 1.0, "-", "^"), "HFB": (COMP, 1.0, "-", "D"),
    "RH-CE": (COMP, 1.0, (0, (4, 2)), "v"), "H2": (COMP, 1.0, "-", "s"),
    "V1": (TRACKED, 1.0, "-", "x"), "POL": (BASE, 1.0, "-", "P"), "POL0": (BASE, 1.0, "-", "X"),
    "ILOS": (BASE, 0.9, ":", "."),
}


def col(m):
    return ROLE[m][0]


def lw(m):
    return ROLE[m][1]


def _cmap(name, stops):
    return LinearSegmentedColormap.from_list(name, stops, N=256)


# sequential speed map: near-white to deep slate teal (monotone lightness; kept apart from RCP's blue)
SPEED = _cmap("rcp_speed", ["#f7f9f9", "#d6e3e3", "#a3c0c2", "#6a9599", "#3b6a70", "#1d434a"])
# diverging map for signed errors and cross-flow: deep blue - white - burnt sienna, white at zero
DIVERGE = _cmap("rcp_diverge", ["#0f3e66", "#3f7aae", "#a7c3dd", "#f7f7f5", "#e6b9a0", "#b8693f", "#7a3a1c"])


def setup():
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["Palatino Linotype", "Palatino", "TeX Gyre Pagella", "DejaVu Serif"],
        "mathtext.fontset": "custom", "mathtext.rm": "Palatino Linotype", "mathtext.it": "Palatino Linotype:italic",
        "mathtext.bf": "Palatino Linotype:bold",
        "font.size": 8.5, "axes.titlesize": 8.5, "axes.labelsize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8,
        "legend.fontsize": 8, "axes.linewidth": 0.6, "axes.edgecolor": INK3, "axes.labelcolor": INK,
        "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.direction": "out", "ytick.direction": "out",
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False, "legend.frameon": False,
        "lines.linewidth": 1.0, "lines.markersize": 4, "savefig.dpi": 600, "figure.dpi": 150,
        "pdf.fonttype": 42, "ps.fonttype": 42, "hatch.linewidth": 0.4, "hatch.color": "#9aa2a9",
        "axes.labelpad": 2.5, "xtick.major.pad": 2.0, "ytick.major.pad": 2.0, "axes.facecolor": "white"})


def letter(fig_or_ax, s, x, y, transform=None, **kw):
    """Panel letter in bold, 9 pt, at (x, y) in the given transform (figure fraction by default)."""
    tgt = fig_or_ax
    tr = transform if transform is not None else (tgt.transFigure if hasattr(tgt, "transFigure") else tgt.transAxes)
    tgt.text(x, y, s, transform=tr, ha="left", va="top", fontsize=9.5, fontweight="bold", color=INK, **kw)


def save(fig, out, name, tight=True):
    out.mkdir(parents=True, exist_ok=True)
    kw = dict(bbox_inches="tight", pad_inches=0.01) if tight else {}
    fig.savefig(out / f"{name}.pdf", **kw)
    fig.savefig(out / f"{name}.png", dpi=300, **kw)
