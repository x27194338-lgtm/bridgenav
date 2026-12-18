"""Manuscript figures in a maritime visual identity (chart-like waterways, bridges, vessel silhouettes).

Visual identity
  water        pale blue; land warm off-white; built-up areas and roads in light warm greys (St. Louis chart)
  bridges      deck as a slate band across the river, piers as dark blocks; closed spans hatched
  vessels      hull silhouettes (blunt-bowed inland vessel) at true scale
  navigators   one colour family per role: RCP family in blues, competitors in warm hues, baselines and
               ablations in greys; contacts in the status red; uncertainty as translucent corridors
  text         Times, 7-8 pt, minimal; panel letters (a), (b), ...

Figures (text width 140 mm):
  fig_passages  100 benchmark passages of V1, LQG, RCP: overview and close-ups at both bridges
  fig_stl       St. Louis harbour on the chart, survey-to-survey errors of the flow direction, along-reach profile
  fig_concept   how RCP works: anticipation (measured current -> correction) and allocation (risk corridor, reserve)
  fig_bench     per-scene tail-clearance gain of RCP over each navigator
  fig_envelope  failure rate against the following current and the 5 % envelope
  fig_budget    margin of each design below the perfect-information bound (both hulls)

Data: results/v2_local/figdata (experiments/v2/figdata.py), results/v2_local/theory/*.json (method_theory.py),
results/v2 server summaries, the IENC chart cell and USGS surveys in data/.
Usage: python experiments/v2/figures_maritime.py [names ...] [--out paper/figs]
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))
import figstyle as fs  # noqa: E402

FD = ROOT / "results/v2_local/figdata"
W = 140 / 25.4
# --- identity
WATER, WATER_DEEP, LAND, BUILT, ROAD = "#dbe9f5", "#c9def0", "#f5f2ea", "#e6dfd1", "#d2c8b6"
DECK, PIER, CLOSED = "#a9b3bc", "#2e3439", "#c4cbd1"
INK, INK2, INK3 = "#1d1d1f", "#5f6368", "#9aa0a6"
FAIL = "#d62728"
FLOW = "#7d9db3"
NAV = {"RCP": "#1f5fbf", "FUS-RCP": "#4f8fda", "HIST-RCP": "#8aa6c9",
       "LQG": "#e07b28", "CC-LQG": "#b4502b", "HFB": "#c8a03a", "RH-CE": "#8a6a52",
       "V1": "#7c7c7c", "ILOS": "#a3a3a3", "POL": "#b0b0b0", "POL0": "#c6c6c6"}
LABEL = {"V1": "Tracked max\u2013min plan (V1)", "LQG": "Plan + H2 feedback on the measured current (LQG)",
         "RCP": "Risk-calibrated passage planning (RCP)"}


def setup():
    import matplotlib as mpl
    fs.setup()
    mpl.rcParams.update({"font.size": 8.6, "axes.titlesize": 8.6, "axes.labelsize": 8.4, "xtick.labelsize": 7.6,
                         "ytick.labelsize": 7.6, "legend.fontsize": 7.6, "axes.grid": False, "axes.linewidth": 0.5,
                         "xtick.major.size": 2.2, "ytick.major.size": 2.2, "xtick.major.width": 0.5,
                         "ytick.major.width": 0.5, "axes.labelcolor": INK, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.edgecolor": "#b9bdc1", "axes.labelpad": 2.0,
                         "hatch.linewidth": 0.35, "hatch.color": "#8f99a3"})


def tag(ax, letter, title="", x=0.0, y=1.015, size=8.6, **kw):
    ax.text(x, y, f"({letter})" + (f" {title}" if title else ""), transform=ax.transAxes, ha="left", va="bottom",
            fontsize=size, color=INK, **kw)


def save(fig, out, name):
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.pdf")
    fig.savefig(out / f"{name}.png", dpi=250)


def bare(ax):
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)


# ------------------------------------------------------------------------------------------ primitives
def silhouette(c, u, L, B):
    """Blunt-bowed inland hull (contains no point outside the L x B footprint): centre c, unit bow vector u."""
    u = np.asarray(u, float) / np.linalg.norm(u)
    v = np.array([-u[1], u[0]])
    body = [(-0.5, -0.46), (-0.47, -0.5), (0.36, -0.5), (0.46, -0.36), (0.5, -0.2), (0.5, 0.2), (0.46, 0.36),
            (0.36, 0.5), (-0.47, 0.5), (-0.5, 0.46)]
    return np.array([c + a * L * u + b * B * v for a, b in body])


def hull_from_rect(R, L, B):
    """Centre and bow direction from the four corners stored by figdata (bow-stbd, bow-port, stern-port, stern-stbd)."""
    R = np.asarray(R, float)
    c = R.mean(axis=0)
    bow = 0.5 * (R[0] + R[1])
    return c, bow - c


def waterway(ax, piers, xf, s1, L, ylim, xlim, deck_half=5.0):
    """Synthetic two-bridge waterway in (distance in L, lateral m): water, bridge decks, closed spans, piers."""
    from matplotlib.patches import Polygon, Rectangle
    ax.add_patch(Rectangle((xlim[0], ylim[0]), xlim[1] - xlim[0], ylim[1] - ylim[0], fc=WATER, ec="none", zorder=0))
    axes_s = sorted({round(float(np.mean(np.asarray(P)[:, 0])), 0) for P in piers})
    for P in piers:
        P = np.asarray(P, float)
        long = P[:, 0].max() - P[:, 0].min()
        if long < 15.0:                                   # closed span (bridge section over shallow water)
            ax.add_patch(Polygon(np.c_[xf(P[:, 0]), P[:, 1]], closed=True, fc=CLOSED, ec=PIER, lw=0.35,
                                 hatch="////", zorder=2))
        else:                                             # pier at an opening
            ax.add_patch(Polygon(np.c_[xf(P[:, 0]), P[:, 1]], closed=True, fc=PIER, ec=PIER, lw=0.3, zorder=4))
    return axes_s


def flow_arrows(ax, xs, ys, dx, color=FLOW, lw=0.6, alpha=0.9, z=1):
    for x in xs:
        for y in ys:
            ax.annotate("", xy=(x + dx, y), xytext=(x, y),
                        arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, mutation_scale=5, alpha=alpha),
                        zorder=z)


# ------------------------------------------------------------------------------------------- passages
def deck(ax, xb, xlim, half_m, L, z=6.5):
    """Bridge deck overhead (semi-transparent band across the waterway)."""
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((xb - half_m / L, -1e4), 2 * half_m / L, 2e4, fc=DECK, ec="none", alpha=0.35, zorder=z))


SHORT = {"V1": ("V1", "tracked max\u2013min plan"), "LQG": ("LQG", "plan + H2 feedback on the measured current"),
         "RCP": ("RCP", "risk-calibrated passage planning")}


def fig_passages(out):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle, FancyArrowPatch
    d = np.load(FD / "passages.npz", allow_pickle=True)
    L, B, s1, s2, U = d["meta"]
    piers = [np.asarray(P, float) for P in d["piers"]]
    xf = lambda s: (np.asarray(s, float) - s1) / L      # noqa: E731
    b2 = (s2 - s1) / L
    sc_x, sc_y = (-1.45, 4.25), (-44.0, 98.0)
    zw = 0.56
    zoom = {1: ((-zw, zw), (-24.0, 26.0)), 2: ((b2 - zw, b2 + zw), (27.0, 77.0))}
    ws = W - 0.08
    hs = ws * (sc_y[1] - sc_y[0]) / ((sc_x[1] - sc_x[0]) * L)
    wz = (W - 0.08 - 0.12) / 2
    hz = wz * (zoom[1][1][1] - zoom[1][1][0]) / ((zoom[1][0][1] - zoom[1][0][0]) * L)
    gap_r, top_lab = 0.33, 0.22
    H = 0.12 + hs + 0.42 + 3 * hz + 2 * gap_r + top_lab + 0.05
    setup()
    fig = plt.figure(figsize=(W, H))

    def panel(ax, m, xl, yl, show_tracks=True):
        col = NAV[m]
        waterway(ax, piers, xf, s1, L, yl, xl)
        if show_tracks:
            for t_ in d[f"{m}_tracks"]:
                t_ = np.asarray(t_, float)
                ax.plot(xf(t_[:, 0]), t_[:, 1], color=col, lw=0.5, alpha=0.32, zorder=3, solid_capstyle="butt")
        pl = d[f"{m}_plan"]
        ax.plot(xf(pl[:, 0]), pl[:, 1], color=INK, lw=0.7, ls=(0, (4, 2.5)), zorder=5)
        for xb in (0.0, b2):
            deck(ax, xb, xl, 5.0, L)
        ax.set_xlim(*xl)
        ax.set_ylim(*yl)
        ax.set_aspect(1.0 / L, adjustable="box")
        bare(ax)

    def hull(ax, R, ec, fc="none", a=0.9, lw=0.7, z=7):
        R = np.asarray(R, float)
        c, u = hull_from_rect(np.c_[xf(R[:, 0]) * L, R[:, 1]], L, B)
        S = silhouette(c, u, L, B)
        ax.add_patch(Polygon(np.c_[S[:, 0] / L, S[:, 1]], closed=True, fc=fc, ec=ec, lw=lw, alpha=a, zorder=z))

    # scene strip: the passage at true scale with its dimensions
    ax = fig.add_axes([0.04 / W, (H - 0.05 - hs) / H, ws / W, hs / H])
    panel(ax, "RCP", sc_x, sc_y, show_tracks=False)
    for xv in np.linspace(-1.2, 4.0, 6):
        hull(ax, np.array([[0, 0]] * 4), INK) if False else None
    pl = d["RCP_plan"]
    xs_, ns_ = xf(pl[:, 0]), pl[:, 1]
    for xv in (-0.95, 1.5):
        k = int(np.argmin(np.abs(xs_ - xv)))
        k2 = min(k + 1, len(xs_) - 1)
        S = silhouette(np.array([xs_[k] * L, ns_[k]]), np.array([(xs_[k2] - xs_[k]) * L, ns_[k2] - ns_[k]]), L, B)
        ax.add_patch(Polygon(np.c_[S[:, 0] / L, S[:, 1]], closed=True, fc="white", ec=INK, lw=0.6, zorder=8))
    flow_arrows(ax, np.arange(-1.3, 4.2, 0.75), [sc_y[1] - 10, sc_y[0] + 10], 0.35, alpha=0.8, z=2)
    ax.text(-1.38, sc_y[1] - 22, "following current $U_c=0.8U$", fontsize=7.4, color="#4f7590", va="top", zorder=10)
    # dimensions
    yd = sc_y[0] + 24
    ax.add_patch(FancyArrowPatch((0, yd), (b2, yd), arrowstyle="<|-|>", mutation_scale=6, lw=0.6, color=INK, zorder=10))
    ax.text(b2 / 2, yd + 2, "$D=3L$", fontsize=7.6, ha="center", va="bottom", zorder=10,
            bbox=dict(fc=WATER, ec="none", pad=0.3))
    xw = 0.33
    ax.add_patch(FancyArrowPatch((xw, -19.0), (xw, 19.0), arrowstyle="<|-|>", mutation_scale=5, lw=0.6, color=INK,
                                 zorder=10))
    ax.text(xw + 0.04, 0, "$W=4B$", fontsize=7.6, ha="left", va="center", zorder=10)
    xo = b2 + 0.42
    ax.plot([0.12, xo + 0.05], [0, 0], color=INK2, lw=0.5, ls=(0, (1.5, 1.5)), zorder=10)
    ax.add_patch(FancyArrowPatch((xo, 0), (xo, 52.5), arrowstyle="<|-|>", mutation_scale=5, lw=0.6, color=INK, zorder=10))
    ax.text(xo + 0.05, 26, "$\\Delta=0.5L$", fontsize=7.6, ha="left", va="center", zorder=10)
    for k in (1, 2):
        zx, zy = zoom[k]
        ax.add_patch(Rectangle((zx[0], zy[0]), zx[1] - zx[0], zy[1] - zy[0], fc="none", ec=INK, lw=0.7, zorder=11))
        ax.text(zx[0] + 0.03, zy[1] - 2, f"B{k}", fontsize=7.4, va="top", ha="left", zorder=11, fontweight="bold")
    ax.plot([-1.3, -0.3], [sc_y[0] + 22] * 2, color=INK, lw=1.1, solid_capstyle="butt", zorder=10)
    ax.text(-0.8, sc_y[0] + 25, "105 m", ha="center", va="bottom", fontsize=7.0, zorder=10)
    tag(ax, "a", "Two offset openings, true scale (GMS, $L=105$ m, $B=9.5$ m); boxes: close-ups below", y=1.02)
    # close-ups: rows V1, LQG, RCP; columns bridge 1, bridge 2
    for r, m in enumerate(("V1", "LQG", "RCP")):
        con, cpt, clr, hulls = d[f"{m}_contact"], d[f"{m}_cpt"], d[f"{m}_clr"], d[f"{m}_hulls"]
        n_fail = int(np.sum(con))
        near = [int(i) for i in np.argsort(clr)[:5]] if n_fail == 0 else []
        y0 = 0.12 + (2 - r) * (hz + gap_r)
        for k in (1, 2):
            ax = fig.add_axes([(0.04 + (k - 1) * (wz + 0.12)) / W, y0 / H, wz / W, hz / H])
            panel(ax, m, *zoom[k])
            for H_ in hulls:
                hull(ax, H_, INK, fc="white", a=1.0, lw=0.6, z=6)
            for i in range(len(cpt)):
                if con[i] or i in near:
                    ec = FAIL if con[i] else NAV[m]
                    hull(ax, cpt[i], ec, fc=ec, a=0.10, lw=0, z=7)
                    hull(ax, cpt[i], ec, a=0.9, lw=0.6, z=7)
            for sp in ax.spines.values():
                sp.set_visible(True)
                sp.set_edgecolor(INK2)
                sp.set_linewidth(0.6)
            if k == 1:
                ab, desc = SHORT[m]
                ax.text(0.0, 1.035, r"$\mathbf{" + ab + "}$  " + desc, transform=ax.transAxes, fontsize=8.0,
                        color=NAV[m] if m != "V1" else INK, ha="left", va="bottom")
            else:
                ax.text(1.0, 1.035, f"{n_fail} of 100 passages touch a pier", transform=ax.transAxes, fontsize=8.0,
                        color=FAIL if n_fail else NAV[m], ha="right", va="bottom")
            ax.text(0.015, 0.96, f"B{k}", transform=ax.transAxes, fontsize=7.4, va="top", fontweight="bold",
                    bbox=dict(fc="white", ec="none", alpha=0.8, pad=0.6), zorder=12)
            if r == 0 and k == 1:
                ax.text(0.0, 1.30, "(b) Close-ups: 100 passages per navigator; red: the hull at its closest approach in "
                        "passages that touch a pier; blue: RCP's five closest approaches", transform=ax.transAxes,
                        fontsize=8.0, ha="left", va="bottom", color=INK)
    save(fig, out, "fig_passages")
    plt.close(fig)


# ----------------------------------------------------------------------------------------- St. Louis
def _chart_layers(half_m=1900.0):
    """St. Louis chart layers in the local frame (x north, y east): land, built-up areas, roads, bridges,
    piers, spans, sailing line, depth areas, names."""
    import pyogrio
    from shapely.geometry import box
    from bridgenav.realscene import load_site, _read, _swap
    import calib_current_uncertainty as cc
    cell = str(ROOT / cc.CELL)
    lat, lon = cc.CENTER
    site = load_site(cell, lat, lon, half_m=1700.0, name="StLouis")
    pad = half_m / 90000.0 * 1.6
    bbox = (lon - pad * 1.3, lat - pad, lon + pad * 1.3, lat + pad)
    win = box(site.E0 - half_m, site.N0 - half_m, site.E0 + half_m, site.N0 + half_m)
    out = dict(site=site)
    for lyr in ("BUAARE", "ROADWY", "bridge", "DEPARE", "LNDRGN", "RAILWY"):
        df = _read(cell, lyr, bbox)
        geoms = []
        if df is not None:
            for _, r in df.iterrows():
                g = r.geometry
                if g is None or g.is_empty:
                    continue
                g = g.intersection(win)
                if g.is_empty:
                    continue
                name = r.get("OBJNAM") if "OBJNAM" in df.columns else None
                extra = r.get("DRVAL1") if "DRVAL1" in df.columns else None
                geoms.append((_swap(g, site.E0, site.N0), name, extra))
        out[lyr] = geoms
    return out


def _draw_geom(ax, g, **kw):
    """Draw a shapely geometry given in the local frame (x north, y east) with east horizontal."""
    from matplotlib.patches import Polygon
    t = g.geom_type
    if t in ("Polygon",):
        P = np.asarray(g.exterior.coords)
        ax.add_patch(Polygon(P[:, ::-1], closed=True, **kw))
    elif t in ("MultiPolygon", "GeometryCollection"):
        for gg in g.geoms:
            _draw_geom(ax, gg, **kw)
    elif t in ("LineString",):
        P = np.asarray(g.coords)
        kw2 = {k: v for k, v in kw.items() if k in ("color", "lw", "alpha", "zorder", "ls")}
        ax.plot(P[:, 1], P[:, 0], **kw2)
    elif t in ("MultiLineString",):
        for gg in g.geoms:
            _draw_geom(ax, gg, **kw)


def fig_stl(out):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    from matplotlib.colors import TwoSlopeNorm
    from pyproj import Transformer
    from bridgenav.pathref import RefPath
    lay = _chart_layers()
    site = lay["site"]
    d = np.load(FD / "stl.npz", allow_pickle=True)
    sg, ng = d["sg"], d["ng"]
    keys = [str(k) for k in d["keys"]]
    mean = dict(zip(keys, d["mean"]))
    sl = site.sailing_line[::-1] if site.sailing_line[0, 0] < site.sailing_line[-1, 0] else site.sailing_line
    path = RefPath(sl, ds=2.0, smooth_m=60.0)
    piers = [np.asarray(p, float) for p in site.piers]
    pier_sn = [np.array([path.project(x, y) for x, y in P]) for P in piers]
    near = [k for k, P in enumerate(pier_sn) if sg.min() - 40 < P[:, 0].mean() < sg.max() + 40
            and ng.min() - 40 < P[:, 1].mean() < ng.max() + 40]
    s_ref = float(np.median([pier_sn[k][:, 0].mean() for k in near]))
    pairs = [("2016", "2020"), ("2020", "2024"), ("2016", "2024")]
    month = {"2016": "May 2016", "2020": "Aug. 2020", "2024": "May 2024"}
    setup()
    fig = plt.figure(figsize=(W, 4.0))
    gs = fig.add_gridspec(2, 4, width_ratios=[1.55, 1, 1, 1], height_ratios=[1.0, 0.72], wspace=0.07,
                          hspace=0.78, left=0.05, right=0.985, top=0.95, bottom=0.115)
    # (a) chart of the reach
    ax = fig.add_subplot(gs[:, 0])
    ext = 1700.0
    ax.add_patch(plt.Rectangle((-ext, -ext), 2 * ext, 2 * ext, fc=WATER, ec="none", zorder=0))
    _draw_geom(ax, site.land, fc=LAND, ec="#d8d2c4", lw=0.3, zorder=1)
    for g, nm, _ in lay["BUAARE"]:
        _draw_geom(ax, g.intersection(site.land) if site.land is not None else g, fc=BUILT, ec="none", zorder=1.2)
    for g, nm, _ in lay["ROADWY"]:
        _draw_geom(ax, g, color=ROAD, lw=0.25, zorder=1.5)
    for g, nm, _ in lay["RAILWY"]:
        _draw_geom(ax, g, color="#bdb6a8", lw=0.4, zorder=1.5)
    for g, nm, _ in lay["bridge"]:
        _draw_geom(ax, g, fc=DECK, ec=DECK, lw=0.6, color=DECK, zorder=3)
    for P in piers:
        ax.add_patch(Polygon(P[:, ::-1], closed=True, fc=PIER, ec=PIER, lw=0.3, zorder=4))
    ax.plot(sl[:, 1], sl[:, 0], color=INK2, lw=0.5, ls=(0, (3, 2)), zorder=2.5)
    ss = np.linspace(sg.min(), sg.max(), 25)
    edge = [path.to_xy(s, n) for s, n in [(s, ng.min()) for s in ss] + [(s, ng.max()) for s in ss[::-1]]]
    E = np.array([[float(np.ravel(a)[0]), float(np.ravel(b)[0])] for a, b in edge])
    ax.add_patch(Polygon(E[:, ::-1], closed=True, fc="none", ec=NAV["RCP"], lw=0.9, zorder=5))
    # bridge names at the piers' mean positions (north to south)
    north = np.array([P[:, 0].mean() for P in piers])
    order = np.argsort(-north)
    gaps = np.diff(north[order])                       # negative steps from north to south
    cuts = sorted(np.argsort(gaps)[:3])                # the three largest gaps separate the four bridges
    groups, start = [], 0
    for c_ in cuts + [len(order) - 1]:
        groups.append([piers[i] for i in order[start:c_ + 1]])
        start = c_ + 1
    names = ["MLK", "Eads", "Poplar St.", "MacArthur"]
    for nm, grp in zip(names, groups):
        Ps = np.vstack(grp)
        ax.annotate(nm, xy=(Ps[:, 1].max() + 20, Ps[:, 0].mean()), xytext=(560, Ps[:, 0].mean()),
                    fontsize=5.8, color=INK, va="center", ha="left", zorder=6,
                    arrowprops=dict(arrowstyle="-", color=INK3, lw=0.4))
    for g, nm, _ in lay["LNDRGN"]:
        if nm and "Arch" in str(nm):
            c = g.centroid
            ax.plot(c.y, c.x, marker="^", ms=3.2, color=INK2, zorder=6)
            ax.text(c.y - 60, c.x, "Gateway\nArch", fontsize=5.8, color=INK2, ha="right", va="center", zorder=6)
    ax.text(-750, 1150, "ST. LOUIS\n(MO)", fontsize=6.0, color=INK2, ha="center", style="italic", zorder=6)
    ax.text(880, 300, "EAST\nST. LOUIS\n(IL)", fontsize=5.8, color=INK2, ha="center", style="italic", zorder=6)
    ax.text(150, 1350, "Mississippi\nRiver", fontsize=6.2, color="#4f7590", ha="center", style="italic", zorder=6)
    ax.set_xlim(-1100, 1300)
    ax.set_ylim(-ext, ext)
    ax.set_aspect("equal")
    tr = Transformer.from_crs("EPSG:32615", "EPSG:4326", always_xy=True)
    xt, yt = [], []
    for lon_ in (-90.19, -90.17):
        E_, N_ = Transformer.from_crs("EPSG:4326", "EPSG:32615", always_xy=True).transform(lon_, 38.622)
        xt.append(E_ - site.E0)
    for lat_ in (38.61, 38.62, 38.63):
        E_, N_ = Transformer.from_crs("EPSG:4326", "EPSG:32615", always_xy=True).transform(-90.18, lat_)
        yt.append(N_ - site.N0)
    ax.set_xticks(xt)
    ax.set_xticklabels(["90.19\u00b0W", "90.17\u00b0W"])
    ax.set_yticks(yt)
    ax.set_yticklabels(["38.61\u00b0N", "38.62\u00b0N", "38.63\u00b0N"], rotation=90, va="center")
    ax.tick_params(length=2, pad=1, labelsize=6.0)
    for sp in ax.spines.values():
        sp.set_edgecolor(INK2)
    ax.plot([-1000, -500], [-ext + 150, -ext + 150], color=INK, lw=1.2, solid_capstyle="butt", zorder=7)
    ax.text(-750, -ext + 200, "500 m", fontsize=6.0, ha="center", va="bottom", zorder=7)
    ax.annotate("N", xy=(1100, ext - 120), xytext=(1100, ext - 470), ha="center", va="center", fontsize=6.8,
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.8, mutation_scale=7), zorder=7)
    tag(ax, "a", "St. Louis harbour", y=1.01)
    # (b-d) errors of the flow direction, channel coordinates (flow from left to right)
    norm = TwoSlopeNorm(vcenter=0.0, vmin=-7.0, vmax=7.0)
    im = None
    prof = {}
    for r, (i, j) in enumerate(pairs):
        ax = fig.add_subplot(gs[0, r + 1])
        ang = np.degrees(d[f"RN_{i}_{j}"] / mean[j])
        prof[(i, j)] = ang.mean(axis=1)
        ax.add_patch(plt.Rectangle((sg.min() - s_ref - 60, ng.min() - 60), np.ptp(sg) + 120, np.ptp(ng) + 120,
                                   fc=WATER, ec="none", zorder=0))
        im = ax.pcolormesh(sg - s_ref, ng, ang.T, cmap="BrBG", norm=norm, shading="gouraud", rasterized=True, zorder=1)
        # residual flow vectors (exaggerated), every 25 m
        RT, RN = d[f"RT_{i}_{j}"], d[f"RN_{i}_{j}"]
        k1, k2 = slice(4, None, 10), slice(4, None, 10)
        Sg, Ng = np.meshgrid(sg[k1] - s_ref, ng[k2], indexing="ij")
        ax.quiver(Sg, Ng, RT[k1, k2], RN[k1, k2], color=INK, scale=0.9, scale_units="inches", width=0.005,
                  headwidth=3.2, headlength=3.4, alpha=0.75, zorder=3)
        for k in near:
            P = pier_sn[k]
            ax.add_patch(Polygon(np.c_[P[:, 0] - s_ref, P[:, 1]], closed=True, fc=PIER, ec=PIER, lw=0.3, zorder=4))
        p = d[f"pts_{j}"]
        sel = (p[:, 0] > sg.min()) & (p[:, 0] < sg.max()) & (p[:, 1] > ng.min()) & (p[:, 1] < ng.max())
        ax.set_xlim(sg.min() - s_ref, sg.max() - s_ref)
        ax.set_ylim(ng.min(), ng.max())
        ax.set_aspect("equal")
        bare(ax)

        ax.text(0.97, 0.04, f"mean {np.mean(ang):+.1f}\u00b0", transform=ax.transAxes, fontsize=6.5, ha="right",
                va="bottom", bbox=dict(fc="white", ec="none", alpha=0.8, pad=1.0), zorder=6)
        tag(ax, "bcd"[r], f"{month[i]} \u2192 {month[j]}", x=0.0, y=1.02, size=7.6)
        if r == 0:
            ax.annotate("", xy=(sg.min() - s_ref + 150, ng.max() - 40), xytext=(sg.min() - s_ref + 20, ng.max() - 40),
                        arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.8, mutation_scale=6), zorder=6)
            ax.text(sg.min() - s_ref + 160, ng.max() - 40, "flow", fontsize=6.4, va="center", zorder=6,
                    bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.5))
    cax = fig.add_axes([0.50, 0.475, 0.3, 0.016])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=[-6, -3, 0, 3, 6])
    cb.outline.set_linewidth(0.3)
    cb.ax.tick_params(labelsize=6.3, length=1.6, pad=1)
    cb.ax.set_title("error of the predicted flow direction (\u00b0); arrows: velocity error", fontsize=6.5, pad=2)
    # (e) along-reach profile of the direction error
    ax = fig.add_subplot(gs[1, 1:])
    styles = [dict(color="#3b6e8f", lw=1.1), dict(color="#b06b2c", lw=1.1), dict(color="#8a8a8a", lw=1.1, ls=(0, (3, 1.5)))]
    for (pair, y), st in zip(prof.items(), styles):
        ax.plot(sg - s_ref, y, **st)
        xl_ = 60.0
        yl_ = float(np.interp(xl_ + s_ref, sg, y))
        ax.text(xl_, yl_ + (-0.85 if pair == ("2020", "2024") else 0.85), f"{pair[0]} \u2192 {pair[1]}",
                fontsize=7.0, color=st["color"], va="center", ha="center")
    ax.axhline(0, color=INK3, lw=0.5)
    ax.axvline(0, color=PIER, lw=1.6, alpha=0.25)
    ax.text(4, ax.get_ylim()[1] if False else 5.2, "Poplar Street bridge", fontsize=6.3, color=INK2, va="top")
    ax.set_xlim(sg.min() - s_ref, sg.max() - s_ref)
    ax.set_ylim(-7, 7)
    ax.set_xlabel("distance along the sailing line from the Poplar Street bridge (m)")
    ax.set_yticks([-5, 0, 5])
    ax.grid(axis="y", color="#ececec", lw=0.5)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    tag(ax, "e", "error of the flow direction averaged across the channel (\u00b0)", y=1.01)
    save(fig, out, "fig_stl")
    plt.close(fig)


# -------------------------------------------------------------------------------------------- concept
def fig_concept(out):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, FancyArrowPatch, Rectangle
    from paper_figures import shadow_prices
    d = np.load(FD / "passages.npz", allow_pickle=True)
    p = np.load(FD / "policy.npz", allow_pickle=True)
    L, B, s1, s2, U = d["meta"]
    piers = [np.asarray(P, float) for P in d["piers"]]
    xf = lambda s: (np.asarray(s, float) - s1) / L      # noqa: E731
    b2 = (s2 - s1) / L
    pl = d["RCP_plan"]
    xs, nsp = xf(pl[:, 0]), pl[:, 1]
    xp = xf(p["s"])
    npl = np.interp(xp, xs, nsp)
    sp = shadow_prices()
    xlim, ylim = (-1.55, 4.05), (-34.0, 92.0)
    wa = W - 0.1
    ha = wa * (ylim[1] - ylim[0]) / ((xlim[1] - xlim[0]) * L)
    hs = 0.13
    H = 0.2 + ha + 0.32 + ha + 0.08 + hs + 0.12
    setup()
    fig = plt.figure(figsize=(W, H))
    ax_a = fig.add_axes([0.05 / W, (0.12 + hs + 0.08 + ha + 0.32) / H, wa / W, ha / H])
    ax_b = fig.add_axes([0.05 / W, (0.12 + hs + 0.08) / H, wa / W, ha / H])
    ax_c = fig.add_axes([0.05 / W, 0.12 / H, wa / W, hs / H])

    def ship(ax, x, fc="white", ec=INK, lw=0.55, z=8):
        k = int(np.argmin(np.abs(xs - x)))
        k2 = min(k + 1, len(xs) - 1)
        u = np.array([(xs[k2] - xs[k]) * L, nsp[k2] - nsp[k]])
        S = silhouette(np.array([xs[k] * L, nsp[k]]), u, L, B)
        ax.add_patch(Polygon(np.c_[S[:, 0] / L, S[:, 1]], closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
        return xs[k], nsp[k]

    for ax in (ax_a, ax_b):
        waterway(ax, piers, xf, s1, L, ylim, xlim)
        for xb in (0.0, b2):
            deck(ax, xb, xlim, 5.0, L, z=9)
        ax.plot(xs, nsp, color=INK, lw=0.55, ls=(0, (3.5, 2.2)), zorder=5)
        flow_arrows(ax, np.arange(-1.4, 4.0, 0.7), [ylim[1] - 9], 0.32, alpha=0.75, z=2)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_aspect(1.0 / L, adjustable="box")
        bare(ax)
    # (a) anticipation: weights of the measured current in the correction just before bridge 2
    k_act = int(np.argmin(np.abs(xp[:-1] - (b2 - 0.5))))
    g = np.degrees(p["L_rcp"][k_act, 1::2])
    xm = xp[p["st"][1::2]]
    gmax = np.max(np.abs(g))
    hbar = 26.0
    for xj, gj in zip(xm, g):
        if xj >= xp[k_act] or xj < xlim[0]:
            continue
        nj = float(np.interp(xj, xs, nsp))
        colr = "#7b3294" if gj > 0 else "#2b8a4a"
        ax_a.plot([xj, xj], [nj + np.sign(gj) * 1.5, nj + np.sign(gj) * (1.5 + hbar * abs(gj) / gmax)], color=colr,
                  lw=1.25, solid_capstyle="butt", zorder=6)
        ax_a.plot(xj, nj, "o", ms=1.5, color=INK2, zorder=7)
    xa, ya = ship(ax_a, xp[k_act], fc="white", ec=NAV["RCP"], lw=0.8, z=8)
    ship(ax_a, -1.0)
    ax_a.add_patch(FancyArrowPatch((1.55, 38), (xa - 0.33, ya + 5), connectionstyle="arc3,rad=-0.3",
                                   arrowstyle="-|>", mutation_scale=7, lw=0.8, color=NAV["RCP"], zorder=10))
    ax_a.text(1.15, 52, "current measured between the bridges", fontsize=6.6, color="#7b3294", ha="center",
              va="bottom", zorder=10)
    ax_a.text(xa + 0.05, ya - 16, "rudder correction\nbefore bridge 2", fontsize=6.6, color=NAV["RCP"], ha="center",
              va="top", zorder=10)
    tag(ax_a, "a", "Anticipate: the ship measures the current on its way and corrects before the error moves it")
    # (b) allocation: 2-sigma corridors and binding clearances
    for key, colr, a in (("sd_v1", NAV["V1"], 0.22), ("sd_rcp", NAV["RCP"], 0.42)):
        sdv = p[key]
        ax_b.fill_between(xp, npl - 2 * sdv, npl + 2 * sdv, color=colr, alpha=a, lw=0, zorder=3)
    opening = [P for P in piers if np.ptp(P[:, 0]) > 15.0]
    nz = sp["lam"] > 1e-3
    for xi, li in zip(sp["x_item"][nz], sp["lam"][nz]):
        k = int(np.argmin(np.abs(xs - xi)))
        k2 = min(k + 1, len(xs) - 1)
        u = np.array([(xs[k2] - xs[k]) * L, nsp[k2] - nsp[k]])
        S = silhouette(np.array([xi * L, float(np.interp(xi, xs, nsp))]), u, L, B)
        ax_b.add_patch(Polygon(np.c_[S[:, 0] / L, S[:, 1]], closed=True, fc=FAIL, ec="none", alpha=0.10, zorder=6))
        ax_b.add_patch(Polygon(np.c_[S[:, 0] / L, S[:, 1]], closed=True, fc="none", ec=FAIL, lw=0.5, alpha=0.9,
                               zorder=6))
        # the pier that binds: nearest opening pier to the hull footprint
        best = min(opening, key=lambda P: np.min(np.hypot((xf(P[:, 0])[:, None] - S[None, :, 0] / L) * L,
                                                           P[:, 1][:, None] - S[None, :, 1])))
        ax_b.add_patch(Polygon(np.c_[xf(best[:, 0]), best[:, 1]], closed=True, fc="none", ec=FAIL, lw=1.0, zorder=7))
    for yy, txt, cc_ in ((80, "2\u03c3 corridor of the lateral position:", INK), (67, "tracking only", INK2),
                         (54, "RCP", NAV["RCP"])):
        ax_b.text(-1.45, yy, txt, fontsize=6.5, color=cc_, va="bottom", zorder=10)
    ax_b.text(1.55, -28, "red: hull poses and piers where the clearance quantile binds", fontsize=6.5, color=FAIL,
              ha="center", va="bottom")
    tag(ax_b, "b", "Allocate: the scarce rudder narrows the dispersion where the clearance is decided")
    # (c) rudder reserve
    mu = sp["mu"] / sp["mu"].max()
    w = float(np.diff(sp["x_int"]).mean())
    for xk, mk in zip(sp["x_int"], mu):
        if xlim[0] <= xk <= xlim[1]:
            ax_c.add_patch(Rectangle((xk - w / 2, 0), w, 1, fc=NAV["RCP"], alpha=0.06 + 0.9 * mk, lw=0))
    ax_c.set_xlim(*xlim)
    ax_c.set_ylim(0, 1)
    bare(ax_c)
    ax_c.text(xlim[0] + 0.03, 0.5, "where the rudder reserve binds (shadow price)", fontsize=6.3, va="center",
              color=INK, bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.5))
    save(fig, out, "fig_concept")
    plt.close(fig)


# ------------------------------------------------------------------------------------------- results
def fig_bench(out):
    import matplotlib.pyplot as plt
    from paper_tables import load, runs_by
    from paper_figures import rhce_q05
    scene = lambda c: (c["vessel"], float(c["D_L"]), float(c["Uc_U"]))  # noqa: E731
    R = runs_by(load("rcp_bench") + load("rcp_info_bench"), scene)
    scenes = sorted(s for s in R["RCP"] if s != ("gms", 2.0, 0.8))
    rows = []
    for s in scenes:
        row = {"vessel": s[0]}
        for m in ("RCP", "V1", "LQG", "CC-LQG", "HFB", "POL", "POL0"):
            ks = sorted(set(R["RCP"][s]) & set(R[m][s]))
            row[m] = float(np.percentile([R[m][s][k][1] for k in ks], 5))
        rows.append(row)
    rh = rhce_q05()
    groups = [("competitors", [("LQG", "H2 feedback"), ("CC-LQG", "stochastic-MPC tightening"),
                               ("RH-CE", "certainty-equivalent re-planning"), ("HFB", "drift-history feedback")]),
              ("baseline and ablations", [("V1", "tracked max\u2013min plan"), ("POL", "RCP feedback, V1's plan"),
                                          ("POL0", "RCP feedback, plan fixed first")])]
    setup()
    fig, ax = plt.subplots(figsize=(W, 2.65))
    fig.subplots_adjust(left=0.30, right=0.9, top=0.88, bottom=0.16)
    ax.axvspan(0, 14, color=NAV["RCP"], alpha=0.05, lw=0, zorder=0)
    rng = np.random.default_rng(1)
    y, yt, yl = 0.0, [], []
    for gname, items in groups:
        ax.text(-0.02, y + 0.1, gname, transform=ax.get_yaxis_transform(), ha="right", va="bottom", fontsize=6.8,
                color=INK2, style="italic")
        y -= 0.75
        for m, lab in items:
            pts = ([(s[0], a - b) for s, (a, b) in rh.items()] if m == "RH-CE"
                   else [(r["vessel"], r["RCP"] - r[m]) for r in rows])
            g = np.array([v for _, v in pts])
            c = NAV[m]
            for vessel in ("gms", "kvlcc2"):
                v = np.array([dv for ves, dv in pts if ves == vessel])
                if len(v):
                    ax.scatter(v, y + rng.uniform(-0.16, 0.16, len(v)), s=12, marker="o",
                               facecolor=c if vessel == "gms" else "white", edgecolor=c, lw=0.7, zorder=3)
            med = float(np.median(g))
            ax.plot([med, med], [y - 0.3, y + 0.3], color=INK, lw=1.4, solid_capstyle="butt", zorder=4)
            hi, lo = int(np.sum(g > 0.05)), int(np.sum(g < -0.05))
            ax.text(1.015, y, f"{hi} : {lo}", transform=ax.get_yaxis_transform(), ha="left", va="center",
                    fontsize=6.8, color=INK)
            yt.append(y)
            yl.append(r"$\mathbf{" + m.replace("-", r"\text{-}") + "}$  " + lab)
            y -= 0.9
        y -= 0.2
    ax.text(1.015, 0.35, "scenes\nRCP higher : lower", transform=ax.get_yaxis_transform(), ha="left", va="bottom",
            fontsize=6.2, color=INK2)
    ax.axvline(0, color=INK2, lw=0.6)
    ax.set_yticks(yt)
    ax.set_yticklabels(yl)
    ax.tick_params(axis="y", length=0, labelsize=6.9, labelcolor=INK)
    ax.spines["left"].set_visible(False)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.set_ylim(y + 0.55, 0.55)
    ax.set_xlim(-4.6, 13.8)
    ax.set_xticks([-4, -2, 0, 2, 4, 6, 8, 10, 12])
    ax.grid(axis="x", color="#ececec", lw=0.5)
    ax.set_xlabel("RCP's 5 % clearance quantile minus the navigator's (m), one dot per scene")
    ax.text(13.5, y + 0.75, "RCP keeps more clearance \u2192", fontsize=6.5, color=NAV["RCP"], va="bottom", ha="right")
    ax.scatter([], [], s=12, facecolor=INK2, edgecolor=INK2, lw=0.7, label="inland vessel")
    ax.scatter([], [], s=12, facecolor="white", edgecolor=INK2, lw=0.7, label="tanker")
    ax.plot([], [], color=INK, lw=1.4, label="median")
    ax.legend(loc="lower right", ncol=3, fontsize=6.5, handletextpad=0.3, columnspacing=1.0, borderaxespad=0.15,
              bbox_to_anchor=(1.0, 1.0))
    save(fig, out, "fig_bench")
    plt.close(fig)


def fig_envelope(out):
    import matplotlib.pyplot as plt
    import pandas as pd
    from matplotlib.lines import Line2D
    from envelope_ci import crossing
    from envelope_summary import envelope as env_cross
    LEV, Ums = 0.05, 2.777
    E = pd.read_csv(ROOT / "results/v2/info_summary/C_envelope.csv")
    E = E[E.width_B == 4.0]
    cf = pd.read_csv(ROOT / "manuscript/evidence/envelope_D3.csv")
    pred = {("V1" if k.startswith("V1") else k): env_cross(g.sort_values("Uc_U").Uc_U.to_numpy(),
                                                           g.sort_values("Uc_U").p.to_numpy(), LEV)
            for k, g in cf.groupby("design")}
    rng = np.random.default_rng(1)
    pt, ci = {}, {}
    for m, g in E.groupby("method"):
        g = g.sort_values("Uc_U")
        u, f, n = g.Uc_U.to_numpy(), g.fail.to_numpy(), g.n.to_numpy()
        pt[m] = crossing(u, f / n, LEV)
        P = rng.beta(f[None, :] + 0.5, n[None, :] - f[None, :] + 0.5, size=(20000, len(u)))
        ci[m] = np.percentile([crossing(u, q, LEV) for q in P], [2.5, 97.5])
    setup()
    fig = plt.figure(figsize=(W, 2.6))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.2, 1.0], wspace=0.34, left=0.075, right=0.985, top=0.83, bottom=0.17)
    ax = fig.add_subplot(gs[0])
    ax.axhspan(0, 100 * LEV, color=NAV["RCP"], alpha=0.06, lw=0)
    ends = {}
    for m in ("V1", "RH-CE", "CC-LQG", "HFB", "LQG", "RCP"):
        g = E[E.method == m].sort_values("Uc_U")
        c = NAV[m]
        ls = (0, (1.2, 1.4)) if m == "V1" else ((0, (3, 1.5)) if m == "RH-CE" else "-")
        lw = 1.6 if m == "RCP" else 1.0
        ax.plot(g.Uc_U, 100 * g.fail / g.n, color=c, lw=lw, ls=ls, marker="o", ms=2.2, zorder=4 if m == "RCP" else 3)
        ends[m] = float(100 * (g.fail / g.n).iloc[-1])
    lab_y = {"V1": 78, "LQG": 53, "CC-LQG": 46, "HFB": 39, "RCP": 31, "RH-CE": 22}
    for m, yy in lab_y.items():
        ax.text(0.962, yy, m, color=NAV[m], fontsize=6.6, va="center", ha="left", fontweight="bold" if m == "RCP" else None)
    ax.text(0.505, 100 * LEV + 1.0, "5 %", color=INK2, fontsize=6.5, va="bottom")
    ax.set_xlim(0.48, 1.03)
    ax.set_ylim(-1, 84)
    ax.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9])
    ax.set_xlabel("following current $U_c/U$")
    ax.set_ylabel("passages that touch a pier (%)")
    ax.grid(axis="y", color="#ececec", lw=0.5)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    tag(ax, "a", "GMS, $D=3L$, openings $4B$; 100 paired runs per point", y=1.12)
    sec = ax.secondary_xaxis("top", functions=(lambda x: x * Ums, lambda x: x / Ums))
    sec.set_xticks([1.5, 2.0, 2.5])
    sec.set_xlabel("current (m/s)", fontsize=6.5, labelpad=1.5)
    sec.tick_params(labelsize=6.3, length=2, pad=1)
    ax = fig.add_subplot(gs[1])
    order = ["V1", "LQG", "CC-LQG", "RH-CE", "HFB", "POL0", "POL", "HIST-RCP", "RCP", "FUS-RCP"]
    for i, m in enumerate(order):
        y = len(order) - 1 - i
        c = NAV[m]
        if m == "V1":
            ax.annotate("", xy=(0.46, y), xytext=(0.52, y), arrowprops=dict(arrowstyle="-|>", color=c, lw=0.7,
                                                                            mutation_scale=6))
            ax.text(0.53, y, "below 0.5", va="center", fontsize=6.4, color=INK2)
            continue
        lo, hi = ci[m]
        ax.plot([lo, hi], [y, y], color=c, lw=2.4, alpha=0.3, solid_capstyle="butt", zorder=2)
        if m in pred and np.isfinite(pred[m]):
            ax.plot([pred[m]], [y], marker="o", ms=5.2, mfc="white", mec=c, mew=0.9, ls="", zorder=3)
        ax.plot([pt[m]], [y], marker="o", ms=3.2, color=c, ls="", zorder=4)
    ax.axvspan(0.81, 0.85, color=NAV["RCP"], alpha=0.06, lw=0)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels(order[::-1])
    for tl, m in zip(ax.get_yticklabels(), order[::-1]):
        tl.set_color(NAV[m] if m not in ("V1", "POL", "POL0") else INK2)
    ax.tick_params(axis="y", length=0, labelsize=6.7)
    ax.spines["left"].set_visible(False)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.set_xlim(0.45, 0.9)
    ax.set_xlabel("strongest current with $\\leq$5 % failures ($U_c/U$)")
    ax.grid(axis="x", color="#ececec", lw=0.5)
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=INK2, ms=3.2, label="simulated"),
                       Line2D([], [], color=INK2, lw=2.4, alpha=0.3, label="95 % interval"),
                       Line2D([], [], marker="o", ls="", mfc="white", mec=INK2, ms=5.2, label="closed form")],
              loc="lower left", fontsize=6.4, handletextpad=0.4, borderaxespad=0.1)
    tag(ax, "b", "operating envelope", y=1.12)
    save(fig, out, "fig_envelope")
    plt.close(fig)


def fig_budget(out, gms_json=ROOT / "results/v2_local/theory/gms.json",
               tanker_json=ROOT / "results/v2_local/theory/kvlcc2.json"):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle

    def series(path, vessel, D=3.0):
        rows = []
        for r in json.load(open(path, encoding="utf-8")):
            nm = r.get("scene", "")
            if not nm.startswith(f"{vessel}_D{int(D)}_") or not nm.endswith("_W4"):
                continue
            b = r.get("budget") or {}
            cur, his = b.get("current"), b.get("history")
            if not cur:
                continue
            al = r.get("allocation") or {}
            lqg = al.get("lqg")
            tuned = al.get("tuned") or {}
            Bi = cur["B_inf"]
            rows.append(dict(uc=float(nm.split("_U")[1].split("_")[0]), rcp=cur["m_zd"] - Bi,
                             nores=cur["m_noreserve"] - Bi, hist=(his["m_zd"] - Bi) if his else np.nan,
                             lqg=(lqg[0] - Bi) if lqg else np.nan,
                             tuned=max([v["margin"] for v in tuned.values()], default=np.nan) - Bi))
        return sorted(rows, key=lambda q: q["uc"])

    setup()
    fig = plt.figure(figsize=(W, 2.7))
    gs = fig.add_gridspec(1, 2, wspace=0.12, left=0.085, right=0.86, top=0.86, bottom=0.17)
    for j, (rows, title) in enumerate(((series(gms_json, "gms"), "inland vessel (GMS)"),
                                       (series(tanker_json, "kvlcc2"), "tanker (KVLCC2)"))):
        ax = fig.add_subplot(gs[j])
        u = np.array([q["uc"] for q in rows])
        get = lambda k: np.array([q[k] for q in rows])   # noqa: E731
        ax.fill_between(u, 0, get("rcp"), color=NAV["RCP"], alpha=0.16, lw=0, zorder=1)
        ax.fill_between(u, get("rcp"), get("lqg"), color=NAV["LQG"], alpha=0.12, lw=0, zorder=1)
        ax.axhline(0, color=INK, lw=0.9, zorder=2)
        ax.plot(u, get("hist"), color=NAV["HIST-RCP"], lw=1.0, ls=(0, (3, 1.5)), marker="o", ms=2, zorder=3)
        ax.plot(u, get("lqg"), color=NAV["LQG"], lw=1.2, marker="o", ms=2.2, zorder=3)
        ax.plot(u, get("rcp"), color=NAV["RCP"], lw=1.6, marker="o", ms=2.4, zorder=4)
        ax.set_ylim(-7.4, 1.6)
        ax.set_xticks([-0.3, 0, 0.4, 0.8] if j else [-0.3, 0, 0.3, 0.6, 0.9])
        ax.set_xlabel("current $U_c/U$ ($D=3L$)")
        ax.grid(axis="y", color="#ececec", lw=0.5)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        if j == 0:
            ax.set_ylabel("risk-calibrated clearance $\\bar c-2\\sigma$\nbelow the bound (m)")
        else:
            ax.set_yticklabels([])
        tag(ax, "ab"[j], title, y=1.02)
        xe = u.max()
        if j == 1:
            labs = [(get("rcp")[-1], "RCP", NAV["RCP"]), (get("hist")[-1], "same design,\ndrift history", NAV["HIST-RCP"]),
                    (get("lqg")[-1], "LQG", NAV["LQG"])]
            for yy, txt, cc_ in labs:
                ax.text(xe + 0.05, yy, txt, color=cc_, fontsize=6.5, va="center", ha="left", clip_on=False)
            ax.text(xe + 0.05, 0.0, "perfect-information\nbound", color=INK, fontsize=6.5, va="center", ha="left",
                    clip_on=False)
        else:
            ax.annotate("cost of the rudder reserve", xy=(0.8, -0.55), xytext=(0.28, 0.95), fontsize=6.3,
                        color=NAV["RCP"], va="center", arrowprops=dict(arrowstyle="-", color=NAV["RCP"], lw=0.5))
            ax.text(0.6, -3.55, "lost by the H2\nweighting of LQG", color="#b5651d", fontsize=6.3, va="center")
            from matplotlib.patches import Rectangle as _R, Polygon as _P
            x0, y0 = -0.32, 0.25
            ax.add_patch(_R((x0 + 0.22, y0), 0.05, 1.15, fc=PIER, ec="none", zorder=6))
            Sh = silhouette(np.array([x0 + 0.04, y0 + 0.57]), np.array([0, 1.0]), 1.05, 0.05)
            ax.add_patch(_P(Sh, closed=True, fc="white", ec=INK, lw=0.5, zorder=6))
            ax.annotate("", xy=(x0 + 0.22, y0 + 0.57), xytext=(x0 + 0.07, y0 + 0.57),
                        arrowprops=dict(arrowstyle="<->", color=FAIL, lw=0.6, mutation_scale=4), zorder=7)
    save(fig, out, "fig_budget")
    plt.close(fig)



# --------------------------------------------------------------------------------------- simulated flow
def fig_flow(out, scenario="down_050", member="m01"):
    """Shallow-water (ANUGA) flow through the two-bridge reach: speed and streamlines, flow direction, and the
    forecast error of the flow direction of one ensemble member (results/v2/hydro_fields, experiments/v2/hydro_fields.py)."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    from matplotlib.colors import TwoSlopeNorm, LinearSegmentedColormap
    from bridgenav import hydro
    base = ROOT / "results/v2/hydro_fields/fields"
    f0 = np.load(base / f"{scenario}_pred.npz", allow_pickle=True)
    f1 = np.load(base / f"{scenario}_{member}.npz", allow_pickle=True)
    meta = json.loads(str(f0["meta"]).replace("'", '"').replace("None", "null"))
    reach = hydro.Reach(**meta["reach"])
    xg, yg = f0["xg"], f0["yg"]
    VX, VY = f0["VX"], f0["VY"]
    spd = np.hypot(VX, VY)
    dry = f0["H"] < 0.5
    ang = np.degrees(np.arctan2(VY, np.maximum(VX, 1e-6)))
    err = np.degrees(np.arctan2(f1["VY"], np.maximum(f1["VX"], 1e-6))) - ang
    for a_ in (spd, ang, err):
        a_[dry] = np.nan
    piers = [np.asarray(P, float) for P in reach.piers()]
    xl, yl = (xg.min(), xg.max()), (yg.min(), yg.max())
    wa = W - 0.75
    ha = wa * (yl[1] - yl[0]) / (xl[1] - xl[0])
    H = 0.15 + 3 * ha + 2 * 0.3 + 0.45
    setup()
    fig = plt.figure(figsize=(W, H))
    blues = LinearSegmentedColormap.from_list("water", ["#f2f7fb", "#bcd6ea", "#6fa3cc", "#2f6ea6", "#123f6b"])
    panels = [(spd, blues, None, "speed (m/s)", "time-mean flow of the forecast, speed and streamlines"),
              (ang, "BrBG", TwoSlopeNorm(0, -20, 20), "direction (\u00b0)", "direction of the flow relative to the channel axis"),
              (err, "BrBG", TwoSlopeNorm(0, -6, 6), "error (\u00b0)", "forecast error of the flow direction, one ensemble member")]
    stats = {}
    for r, (Z, cmap, norm, clab, title) in enumerate(panels):
        y0 = 0.45 + (2 - r) * (ha + 0.3)
        ax = fig.add_axes([0.06 / W, y0 / H, wa / W, ha / H])
        kw = dict(cmap=cmap, shading="gouraud", rasterized=True)
        if norm is not None:
            kw["norm"] = norm
        else:
            kw.update(vmin=0.0, vmax=float(np.nanpercentile(spd, 99.5)))
        im = ax.pcolormesh(xg, yg, Z.T, **kw)
        if r == 0:
            ax.streamplot(xg, yg, np.where(dry, np.nan, VX).T, np.where(dry, np.nan, VY).T, color="white",
                          linewidth=0.45, density=(2.6, 0.9), arrowsize=0.5, zorder=3)
        for P in piers:
            ax.add_patch(Polygon(P, closed=True, fc=PIER, ec=PIER, lw=0.3, zorder=5))
        for xb, c in ((reach.s_b1, 0.0), (reach.s_b2, reach.off_L * reach.L)):
            ax.plot([xb, xb], [c - reach.width / 2 + 1.5, c + reach.width / 2 - 1.5], color="white", lw=1.6,
                    solid_capstyle="butt", zorder=6)
            ax.plot([xb, xb], [c - reach.width / 2 + 1.5, c + reach.width / 2 - 1.5], color=NAV["RCP"], lw=0.7,
                    solid_capstyle="butt", zorder=7)
        ax.set_xlim(*xl)
        ax.set_ylim(*yl)
        ax.set_aspect("equal")
        ax.set_yticks([-100, 0, 100])
        ax.tick_params(length=2, pad=1)
        if r < 2:
            ax.set_xticklabels([])
        else:
            ax.set_xlabel("distance along the reach (m)")
        if r == 1:
            ax.set_ylabel("across the reach (m)")
        tag(ax, "abc"[r], title, y=1.02, size=8.2)
        cax = fig.add_axes([(0.06 + wa + 0.1) / W, y0 / H, 0.08 / W, ha / H])
        cb = fig.colorbar(im, cax=cax)
        cb.outline.set_linewidth(0.3)
        cb.ax.tick_params(labelsize=6.8, length=1.6, pad=1)
        cb.set_label(clab, fontsize=7.2, labelpad=2)
        stats[r] = (float(np.nanmin(Z)), float(np.nanmax(Z)), float(np.nanmean(Z)), float(np.nanstd(Z)))
    save(fig, out, "fig_flow")
    plt.close(fig)
    near = np.zeros_like(ang, bool)
    for xb in (reach.s_b1, reach.s_b2):
        near |= (np.abs(xg[:, None] - xb) < 40.0)
    print("flow: mean speed %.2f, max %.2f m/s; direction |max| %.1f deg (near piers %.1f); member error mean %+.2f sd %.2f deg"
          % (float(np.nanmean(spd)), float(np.nanmax(spd)), float(np.nanmax(np.abs(ang))),
             float(np.nanmax(np.abs(np.where(near, ang, np.nan)))), float(np.nanmean(err)), float(np.nanstd(err))))



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--out", default=str(ROOT / "paper/figs"))
    a = ap.parse_args()
    jobs = dict(passages=fig_passages, stl=fig_stl, concept=fig_concept, bench=fig_bench, envelope=fig_envelope,
                budget=fig_budget, flow=fig_flow)
    for k, f in jobs.items():
        if a.names and k not in a.names:
            continue
        f(Path(a.out))
        print("wrote", k)


if __name__ == "__main__":
    main()
