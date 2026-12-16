"""Figure style for the manuscript (static print figures, light surface).

Colours follow the validated default palette of the dataviz guidance: categorical slots 1-3
(validated all-pairs for scatter and small multiples), the blue ramp for sequential magnitude,
text and axis inks. No series ever exceeds three categorical slots per panel; reference rules
(code requirements etc.) are dashed in the secondary ink and labelled with name and value.
"""
import matplotlib as mpl
from matplotlib.colors import ListedColormap, BoundaryNorm

INK = "#191919"
INK2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SURFACE = "#ffffff"
CAT = ["#257de0", "#f47230", "#00b894"]          # slots 1-3: blue, orange, aqua
BLUE = {100: "#cce3fd", 150: "#b6d5f8", 200: "#9dc8f7", 250: "#84b9f3", 300: "#6aabf1",
        350: "#519ced", 400: "#338ced", 450: "#257de0", 500: "#2370cd", 550: "#1b64be",
        600: "#1757ac", 650: "#0f4a96", 700: "#0e3d7e"}
SINGLE_IN = 90 / 25.4      # single column width (Elsevier)
DOUBLE_IN = 160 / 25.4     # full text width (scaled ~0.85 in the preprint, ~1.2 in print)
LW = 1.5                   # data line width [pt] (~2 px)
MS = 5.0                   # marker size [pt] (>= 8 px incl. ring)


def setup():
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "mathtext.fontset": "stix", "font.size": 8.5, "axes.titlesize": 8.5, "axes.labelsize": 8.5,
        "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
        "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.6, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.5, "grid.linestyle": "-", "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": LW,
        "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round", "lines.markersize": MS,
        "legend.frameon": False, "figure.dpi": 150, "savefig.dpi": 300, "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02, "pdf.fonttype": 42, "ps.fonttype": 42,
    })


def sequential_cmap(levels):
    """Discrete sequential blue map (light = low, dark = high) for len(levels)-1 bins."""
    steps = [100, 200, 300, 400, 450, 500, 550, 600, 650, 700]
    n = len(levels) - 1
    idx = [round(i * (len(steps) - 1) / max(n - 1, 1)) for i in range(n)]
    cmap = ListedColormap([BLUE[steps[i]] for i in idx])
    return cmap, BoundaryNorm(levels, cmap.N)


def ref_line(ax, y=None, x=None, label=None, side="right"):
    """Dashed reference rule in the secondary ink, labelled with its name and value."""
    kw = dict(color=INK2, lw=1.1, ls=(0, (6, 4)), zorder=1.5)
    if y is not None:
        ax.axhline(y, **kw)
        if label:
            xs = ax.get_xlim()[1] if side == "right" else ax.get_xlim()[0]
            ax.text(xs, y, " " + label, color=INK2, fontsize=6.5, va="bottom",
                    ha="right" if side == "right" else "left")
    if x is not None:
        ax.axvline(x, **kw)
        if label:
            ax.text(x, ax.get_ylim()[1], " " + label, color=INK2, fontsize=6.5, va="top", ha="left",
                    rotation=90)


def end_label(ax, x, y, text, color=INK, dx=3, dy=0):
    ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=6.5, color=INK,
                va="center", ha="left")
