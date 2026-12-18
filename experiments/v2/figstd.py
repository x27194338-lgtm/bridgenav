"""Publication figure standard of the RCP manuscript (JMSE/MDPI layout, Palatino text).

Type      Palatino Linotype (matches the MDPI class), 8 pt labels, 7 pt ticks, 8 pt panel letters "(a)".
Widths    FULL = 18.2 cm, TEXT = 13.8 cm: the MDPI class gives \\textwidth 13.86 cm and, with the margin
          extension (adjustwidth by \\extralength), 18.46 cm; figures are included at their natural size.
Lines     data 1.1 pt, proposed method 1.6 pt, references 0.7 pt grey dashed; axes 0.6 pt; no grids except
          faint horizontal guides where values are read.
Colour    Okabe-Ito hues (colour-vision-deficiency safe), one per method everywhere, each paired with a marker and a
          line style so that the figures also read in greyscale:
            RCP family  blue (RCP solid circle; FUS-RCP sky blue; HIST-RCP sky blue dashed)
            competitors LQG vermilion square, CC-LQG reddish purple triangle, HFB bluish green diamond,
                        RH-CE orange inverted triangle (dashed: 25 runs per point)
            baseline    V1 black, thin, cross; ablations POL/POL0 greys
          Contacts/failures: vermilion is NOT used for them; contacts are drawn in black with a cross mark.
Fields    sequential: cmocean 'tempo' (speed); diverging: cmocean 'balance' with symmetric, shared limits.
Plan view water #EEF2F5, land #F5F3EF, piers #2B2F33, bridge decks #8E979F (translucent), closed spans hatched.
"""
import matplotlib as mpl

CM = 1 / 2.54
FULL = 18.2 * CM
TEXT = 13.8 * CM
INK, INK2, INK3, GUIDE = "#1a1a1a", "#555555", "#8c8c8c", "#e3e3e3"
WATER, LAND, BUILT, ROAD = "#eef2f5", "#f5f3ef", "#e9e5dd", "#d7d1c6"   # chart (map) layers
REACH = "#f2f2f2"                     # neutral background of the schematic plan views (the water of the reach)
PIER, DECK, CLOSED = "#2b2f33", "#8e979f", "#d3d7db"
M = {  # colour, marker, line style, line width
    "RCP": ("#0072B2", "o", "-", 1.6), "FUS-RCP": ("#56B4E9", "p", "-", 1.1), "HIST-RCP": ("#56B4E9", "h", (0, (4, 2)), 1.1),
    "LQG": ("#D55E00", "s", "-", 1.1), "CC-LQG": ("#CC79A7", "^", "-", 1.1), "HFB": ("#009E73", "D", "-", 1.1),
    "RH-CE": ("#E69F00", "v", (0, (5, 2)), 1.1), "V1": ("#000000", "x", "-", 0.8),
    "POL": ("#7f7f7f", "P", "-", 0.9), "POL0": ("#b0b0b0", "X", "-", 0.9), "ILOS": ("#b0b0b0", ".", ":", 0.8)}


def col(m):
    return M[m][0]


# text in a method's colour (direct labels) uses a darker shade of the light hues, for at least 4.5:1 contrast on white
TXT = {"RCP": "#0072B2", "FUS-RCP": "#357090", "HIST-RCP": "#357090", "LQG": "#b84f00", "CC-LQG": "#a36186",
       "HFB": "#008662", "RH-CE": "#966700", "V1": "#000000", "POL": "#555555", "POL0": "#6b6b6b", "ILOS": "#6b6b6b"}


def tcol(m):
    return TXT[m]


def setup():
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["Palatino Linotype", "Palatino", "TeX Gyre Pagella", "DejaVu Serif"],
        "mathtext.fontset": "custom", "mathtext.rm": "Palatino Linotype", "mathtext.it": "Palatino Linotype:italic",
        "mathtext.bf": "Palatino Linotype:bold",
        "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "legend.fontsize": 7, "axes.linewidth": 0.6, "axes.edgecolor": INK2, "axes.labelcolor": INK,
        "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.direction": "out", "ytick.direction": "out",
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False, "legend.frameon": False,
        "lines.linewidth": 1.1, "lines.markersize": 3.5, "savefig.dpi": 600, "figure.dpi": 150,
        "pdf.fonttype": 42, "ps.fonttype": 42, "hatch.linewidth": 0.4, "hatch.color": "#9aa2a9",
        "axes.labelpad": 2.0, "xtick.major.pad": 2.0, "ytick.major.pad": 2.0})


def letter(ax, s, x=-0.01, y=1.01, title=None, **kw):
    ax.text(x, y, f"({s})" + (f"  {title}" if title else ""), transform=ax.transAxes, ha="left", va="bottom",
            fontsize=8, color=INK, **kw)


def save(fig, out, name):
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight", pad_inches=0.01)
    fig.savefig(out / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.01)
