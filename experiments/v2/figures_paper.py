"""Figures of the manuscript (final visual language).

One style for all figures: Times text with STIX mathematics, 8/7 pt, light axes, no decoration. Colours
follow the entity, never the rank: RCP blue, LQG orange, FUS-RCP aqua, HIST-RCP violet, the tracked plan V1
grey (dotted); other competitors in neutral greys told apart by line style; contacts in the status red with a
cross; piers near-black; bridge axes as light bands. Geometry is drawn at true scale.

  fig_passages  100 benchmark passages of V1, LQG and RCP in plan view (figdata.py passages)
  fig_stl       survey-to-survey direction errors at St. Louis, with the reach (figdata.py stl)
  fig_policy    causal gain matrices of LQG and RCP and the lateral dispersion they leave (figdata.py policy)
  fig_bench     tail-clearance gain of RCP per benchmark scene (raw server results)
  fig_envelope  failure rate against the following current and the 5 % envelope (server summary)
  fig_limits    shadow prices along the passage and the distance to the perfect-information bound
                (method_theory gms.json / kvlcc2.json, allocation_duality)

Usage: python experiments/v2/figures_paper.py [names ...] [--out paper/figs]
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
COL = {"RCP": "#257de0", "LQG": "#f47230", "FUS-RCP": "#00b894", "HIST-RCP": "#6a4ce2", "V1": "#7a7a7a"}
NEUTRAL = {"CC-LQG": ("#5c5c5c", (0, (5, 2))), "HFB": ("#5c5c5c", (0, (5, 1.5, 1, 1.5))),
           "RH-CE": ("#9a9a9a", (0, (1.5, 1.5))), "POL": ("#9a9a9a", "-"), "POL0": ("#9a9a9a", (0, (3, 2)))}
CONTACT = "#dc3c3d"
PIER = "#262626"
BAND = "#ececec"
INK, INK2 = fs.INK, fs.INK2
W_FULL = 140 / 25.4                          # text width of the manuscript


def setup():
    import matplotlib as mpl
    fs.setup()
    mpl.rcParams.update({"font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7,
                         "ytick.labelsize": 7, "legend.fontsize": 7, "axes.grid": False, "axes.linewidth": 0.6,
                         "xtick.major.size": 2.5, "ytick.major.size": 2.5, "xtick.major.width": 0.6,
                         "ytick.major.width": 0.6, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                         "axes.labelpad": 2.5})


def line_style(m):
    if m in COL:
        return dict(color=COL[m], ls=(0, (1.2, 1.6)) if m == "V1" else "-", lw=1.4)
    c, ls = NEUTRAL[m]
    return dict(color=c, ls=ls, lw=1.0)


def tag(ax, letter, title="", x=0.0, y=1.02):
    ax.text(x, y, f"({letter})" + (f"  {title}" if title else ""), transform=ax.transAxes, ha="left", va="bottom",
            fontsize=8, color=INK)


def save(fig, out, name):
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.pdf")
    fig.savefig(out / f"{name}.png", dpi=220)


# ----------------------------------------------------------------------------------------------- passages
def fig_passages(out):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    d = np.load(FD / "passages.npz", allow_pickle=True)
    L, B, s1, s2, U = d["meta"]
    piers = list(d["piers"])
    rows = [("V1", "Tracked max\u2013min plan (V1)"), ("LQG", "Plan + H2 feedback on the measured current (LQG)"),
            ("RCP", "Risk-calibrated passage planning (RCP)")]
    x0, x1 = -1.9, 4.1                                   # window in ship lengths from the first bridge axis
    yl = (-30.0, 84.0)
    setup()
    fig, axs = plt.subplots(3, 1, figsize=(W_FULL, 3.55), sharex=True)
    fig.subplots_adjust(hspace=0.36, left=0.065, right=0.835, top=0.955, bottom=0.12)
    sx = lambda s: (np.asarray(s, float) - s1) / L      # noqa: E731
    for ax, (m, title) in zip(axs, rows):
        col = COL[m]
        tr, con = d[f"{m}_tracks"], d[f"{m}_contact"]
        for t_ in tr:
            t_ = np.asarray(t_, float)
            ax.plot(sx(t_[:, 0]), t_[:, 1], color=col, lw=0.4, alpha=0.32 if m != "V1" else 0.4, zorder=2,
                    solid_capstyle="butt")
        pl = d[f"{m}_plan"]
        ax.plot(sx(pl[:, 0]), pl[:, 1], color=INK, lw=0.6, ls=(0, (4, 2.5)), zorder=3)
        for H in d[f"{m}_hulls"]:
            H = np.asarray(H, float)
            ax.add_patch(Polygon(np.c_[sx(H[:, 0]), H[:, 1]], closed=True, fc="none", ec=INK, lw=0.6, zorder=4))
        for H, c in zip(d[f"{m}_cpt"], con):
            if c:
                H = np.asarray(H, float)
                ax.add_patch(Polygon(np.c_[sx(H[:, 0]), H[:, 1]], closed=True, fc="none", ec=CONTACT, lw=0.45,
                                     alpha=0.85, zorder=5))
        for P in piers:
            P = np.asarray(P, float)
            ax.add_patch(Polygon(np.c_[sx(P[:, 0]), P[:, 1]], closed=True, fc=PIER, ec=PIER, lw=0.3, zorder=6))
        n_fail = int(np.sum(con))
        ax.text(1.02, 0.52, f"{n_fail}", transform=ax.transAxes, ha="left", va="center", fontsize=11,
                color=CONTACT if n_fail else INK)
        ax.text(1.02 + 0.033 * len(str(n_fail)) + 0.01, 0.52, "of 100 passages\ntouch a pier",
                transform=ax.transAxes, ha="left", va="center", fontsize=6.8, color=INK2, linespacing=1.2)
        ax.set_ylim(*yl)
        ax.set_xlim(x0, x1)
        ax.set_aspect(1.0 / L, adjustable="box")
        ax.set_yticks([0, 50])
        ax.spines["left"].set_bounds(0, 50)
        ax.text(0.0, 1.04, title, transform=ax.transAxes, ha="left", va="bottom", fontsize=7.8,
                color=col if m != "V1" else INK)
    axs[0].annotate("", xy=(-1.25, 70), xytext=(-1.85, 70),
                    arrowprops=dict(arrowstyle="-|>", color=INK2, lw=0.8, mutation_scale=7))
    axs[0].text(-1.2, 70, "current $0.8U$", va="center", ha="left", fontsize=6.8, color=INK2)
    axs[-1].set_xlabel("distance from the first bridge axis (ship lengths; $L=105$ m, beam $B=9.5$ m)")
    axs[1].set_ylabel("lateral position (m)")
    for ax in axs:
        ax.set_xticks([-1, 0, 1, 2, 3, 4])
    save(fig, out, "fig_passages")
    plt.close(fig)


# ---------------------------------------------------------------------------------------- St. Louis errors
def fig_stl(out):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    from matplotlib.colors import TwoSlopeNorm
    d = np.load(FD / "stl.npz", allow_pickle=True)
    sg, ng = d["sg"], d["ng"]
    keys = [str(k) for k in d["keys"]]
    mean = dict(zip(keys, d["mean"]))
    piers = [np.asarray(p, float) for p in d["piers"]]
    near = [p for p in piers if sg.min() - 30 < p[:, 0].mean() < sg.max() + 30 and ng.min() - 30 < p[:, 1].mean() < ng.max() + 30]
    s_ref = float(np.median([p[:, 0].mean() for p in near])) if near else float(sg.mean())
    pairs = [("2016", "2020"), ("2020", "2024"), ("2016", "2024")]
    month = {"2016": "May 2016", "2020": "Aug. 2020", "2024": "May 2024"}
    setup()
    fig = plt.figure(figsize=(W_FULL, 2.35))
    gs = fig.add_gridspec(1, 5, width_ratios=[0.62, 1, 1, 1, 0.05], wspace=0.1, left=0.005, right=0.93,
                          top=0.86, bottom=0.17)
    axm = fig.add_subplot(gs[0])
    _reach_map(axm, (sg.min(), sg.max(), ng.min(), ng.max()))
    tag(axm, "a", "St. Louis harbour", y=1.0)
    norm = TwoSlopeNorm(vcenter=0.0, vmin=-6.0, vmax=6.0)
    im = None
    for r, (i, j) in enumerate(pairs):
        ax = fig.add_subplot(gs[r + 1])
        ang = np.degrees(d[f"RN_{i}_{j}"] / mean[j])    # direction error of the flow (small-angle)
        im = ax.pcolormesh(sg - s_ref, ng, ang.T, cmap="BrBG", norm=norm, shading="nearest", rasterized=True)
        ax.contour(sg - s_ref, ng, ang.T, levels=[-3, 3], colors=[INK2], linewidths=0.35)
        p = d[f"pts_{j}"]
        sel = (p[:, 0] > sg.min()) & (p[:, 0] < sg.max()) & (p[:, 1] > ng.min()) & (p[:, 1] < ng.max())
        ax.plot(p[sel, 0] - s_ref, p[sel, 1], ".", ms=0.35, color=INK, alpha=0.18, zorder=2, rasterized=True)
        for P in near:
            ax.add_patch(Polygon(np.c_[P[:, 0] - s_ref, P[:, 1]], closed=True, fc=PIER, ec=PIER, lw=0.3, zorder=3))
        ax.set_xlim(sg.min() - s_ref, sg.max() - s_ref)
        ax.set_ylim(ng.min(), ng.max())
        ax.set_aspect("equal")
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.set_xticks([-200, 0, 200])
        if r == 1:
            ax.set_xlabel("along the sailing line from the Poplar Street bridge (m)")
        sd = float(np.std(ang))
        tag(ax, "bcd"[r], f"{month[i]} \u2192 {month[j]}", y=1.02)
        ax.text(0.97, 0.04, f"sd {sd:.1f}\u00b0", transform=ax.transAxes, ha="right", va="bottom", fontsize=6.8,
                color=INK, bbox=dict(fc="white", ec="none", alpha=0.75, pad=1.0))
        if r == 0:
            ax.annotate("", xy=(sg.min() - s_ref + 150, ng.max() - 25), xytext=(sg.min() - s_ref + 30, ng.max() - 25),
                        arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.8, mutation_scale=6))
            ax.text(sg.min() - s_ref + 160, ng.max() - 25, "flow", va="center", fontsize=6.8)
    cax = fig.add_subplot(gs[4])
    cb = fig.colorbar(im, cax=cax, ticks=[-6, -3, 0, 3, 6])
    cb.outline.set_linewidth(0.4)
    cb.ax.tick_params(labelsize=7, length=2)
    cb.set_label("direction error of the predicted flow (\u00b0)", fontsize=7)
    save(fig, out, "fig_stl")
    plt.close(fig)


def _reach_map(ax, box):
    """The St. Louis reach from the chart: land, bridge piers, sailing line and the surveyed section."""
    import calib_current_uncertainty as cc
    from matplotlib.patches import Polygon
    from bridgenav.realscene import load_site
    from bridgenav.pathref import RefPath
    site = load_site(str(ROOT / cc.CELL), *cc.CENTER, half_m=1700.0, name="StLouis")
    land = site.land
    geoms = list(getattr(land, "geoms", [land])) if hasattr(land, "geoms") or hasattr(land, "exterior") else list(land)
    for poly in geoms:
        P = np.asarray(poly.exterior.coords if hasattr(poly, "exterior") else poly, float)
        ax.add_patch(Polygon(P[:, ::-1], closed=True, fc="#e3e3e3", ec="#cfcfcf", lw=0.3, zorder=1))
    for P in site.piers:
        P = np.asarray(P, float)
        ax.add_patch(Polygon(P[:, ::-1], closed=True, fc=PIER, ec=PIER, lw=0.4, zorder=3))
    sl = site.sailing_line[::-1] if site.sailing_line[0, 0] < site.sailing_line[-1, 0] else site.sailing_line
    path = RefPath(sl, ds=2.0, smooth_m=60.0)
    ax.plot(sl[:, 1], sl[:, 0], color=INK2, lw=0.6, ls=(0, (4, 2)), zorder=2)
    s0, s1_, n0, n1 = box
    ss = np.linspace(s0, s1_, 30)
    edge = [path.to_xy(s, n) for s, n in [(s, n0) for s in ss] + [(s, n1) for s in ss[::-1]]]
    E = np.array([[float(np.ravel(a)[0]), float(np.ravel(b)[0])] for a, b in edge])
    ax.add_patch(Polygon(E[:, ::-1], closed=True, fc="none", ec=INK, lw=0.9, zorder=4))
    ax.set_aspect("equal")
    ax.set_xlim(-900, 900)
    ax.set_ylim(-1650, 1650)
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.plot([250, 750], [-1580, -1580], color=INK, lw=1.0)
    ax.text(500, -1530, "500 m", ha="center", va="bottom", fontsize=6.3)
    ax.annotate("N", xy=(-700, 1600), xytext=(-700, 1250), ha="center", va="top", fontsize=7,
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.7, mutation_scale=6))


# ------------------------------------------------------------------------------------------------- policy
def fig_policy(out):
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    d = np.load(FD / "policy.npz", allow_pickle=True)
    s, st = d["s"], d["st"]
    L, B, s1, s2 = d["meta"]
    x = (s - s1) / L
    xs = x[st[1::2]]                                     # measurement station of each cross-channel row
    xk = 0.5 * (x[:-1] + x[1:])                          # rudder interval centres
    G = {m: np.degrees(d[f"L_{m}"][:, 1::2]) for m in ("lqg", "rcp")}
    vmax = float(np.percentile(np.abs(G["rcp"]), 99.5))
    vmax = 10 * math.ceil(vmax / 10)
    setup()
    fig = plt.figure(figsize=(W_FULL, 4.6))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.0, 0.55], width_ratios=[1, 1, 0.045], hspace=0.45, wspace=0.12,
                          left=0.085, right=0.9, top=0.93, bottom=0.09)
    norm = TwoSlopeNorm(vcenter=0.0, vmin=-vmax, vmax=vmax)
    xb = (0.0, (s2 - s1) / L)
    lim = (x.min(), x.max())
    im = None
    for j, (m, title) in enumerate((("lqg", "LQG: H2 gains"), ("rcp", "RCP: risk-optimal gains"))):
        ax = fig.add_subplot(gs[0, j])
        im = ax.pcolormesh(xs, xk, np.ma.masked_where(G[m] == 0.0, G[m]), cmap="PRGn_r", norm=norm,
                           shading="nearest", rasterized=True)
        ax.plot(lim, lim, color=INK2, lw=0.5, ls=(0, (2, 2)))
        for b in xb:
            ax.axvline(b, color=INK2, lw=0.4, ls="-", alpha=0.6)
            ax.axhline(b, color=INK2, lw=0.4, ls="-", alpha=0.6)
        ax.set_xlim(*lim)
        ax.set_ylim(lim[1], lim[0])
        ax.set_aspect("equal")
        ax.set_xlabel("where the current is measured ($L$)")
        if j == 0:
            ax.set_ylabel("where the rudder acts ($L$)")
        else:
            ax.set_yticklabels([])
        ax.text(0.95, 0.93, "not yet\nmeasured", transform=ax.transAxes, ha="right", va="top", fontsize=6.8,
                color=INK2)
        ax.set_xticks([-6, -4, -2, 0, 2, 4, 6])
        ax.set_yticks([-6, -4, -2, 0, 2, 4, 6])
        for b, lab in zip(xb, ("B1", "B2")):
            ax.text(b, lim[0] - 0.25, lab, ha="center", va="bottom", fontsize=6.5, color=INK2)
        tag(ax, "ab"[j], title, y=1.07)
    cax = fig.add_subplot(gs[0, 2])
    cb = fig.colorbar(im, cax=cax, ticks=[-vmax, -vmax / 2, 0, vmax / 2, vmax])
    cb.outline.set_linewidth(0.4)
    cb.ax.tick_params(labelsize=7, length=2)
    cb.set_label("rudder per measured cross-current\nerror (\u00b0 per m/s)", fontsize=7)
    ax = fig.add_subplot(gs[1, :2])
    for b in xb:
        ax.axvspan(b - 12.5 / L, b + 12.5 / L, color=BAND, lw=0, zorder=0)
    for m, key, lab in (("V1", "sd_v1", "tracker only (V1)"), ("LQG", "sd_lqg", "LQG"), ("RCP", "sd_rcp", "RCP")):
        ax.plot(x, d[key], **line_style(m), zorder=3, label=lab)
    ax.legend(loc="upper left", ncol=3, fontsize=6.8, handlelength=2.4, columnspacing=1.4, borderaxespad=0.1)
    ax.set_xlim(*lim)
    ax.set_ylim(0, None)
    ax.set_xlabel("distance from the first bridge axis ($L$)")
    ax.set_ylabel("sd of the lateral\noffset (m)")
    ax.grid(axis="y", color=fs.GRID, lw=0.5)
    ax.set_ylim(0, 11.5)
    tag(ax, "c", "Lateral dispersion that each feedback leaves on RCP's plan (closed form; grey bands: bridge axes)")
    save(fig, out, "fig_policy")
    plt.close(fig)


# -------------------------------------------------------------------------------------------- benchmark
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
    groups = [("Competitors", [("LQG", "LQG  (H2 current feedback)"), ("CC-LQG", "CC-LQG  (stochastic-MPC tightening)"),
                                ("RH-CE", "RH-CE  (certainty-equivalent re-planning)"),
                                ("HFB", "HFB  (feedback on the drift history)")]),
              ("Baseline and ablations", [("V1", "V1  (tracked max\u2013min plan)"),
                                          ("POL", "POL  (RCP feedback on V1's plan)"),
                                          ("POL0", "POL0  (RCP feedback, plan fixed first)")])]
    rh = rhce_q05()
    setup()
    fig, ax = plt.subplots(figsize=(W_FULL, 3.0))
    fig.subplots_adjust(left=0.33, right=0.88, top=0.9, bottom=0.15)
    rng = np.random.default_rng(1)
    y, yt, yl = 0, [], []
    for gname, items in groups:
        ax.text(-0.02, y + 0.15, gname, transform=ax.get_yaxis_transform(), ha="right", va="bottom", fontsize=7.5,
                fontweight="bold", color=INK)
        y -= 0.85
        for m, lab in items:
            if m == "RH-CE":
                pts = [(s[0], a - b) for s, (a, b) in rh.items()]
            else:
                pts = [(r["vessel"], r["RCP"] - r[m]) for r in rows]
            g = np.array([v for _, v in pts])
            for vessel, fc in (("gms", INK), ("kvlcc2", "white")):
                v = np.array([dv for ves, dv in pts if ves == vessel])
                if len(v):
                    ax.scatter(v, y + rng.uniform(-0.17, 0.17, len(v)), s=13, facecolor=fc, edgecolor=INK, lw=0.6,
                               zorder=3)
            med = float(np.median(g))
            ax.plot([med, med], [y - 0.33, y + 0.33], color=COL["RCP"], lw=2.0, solid_capstyle="butt", zorder=4)
            hi, lo = int(np.sum(g > 0.05)), int(np.sum(g < -0.05))
            ax.text(1.01, y, f"{hi} / {lo}", transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=7)
            yt.append(y)
            yl.append(lab)
            y -= 1.0
        y -= 0.35
    ax.text(1.01, 0.2, "scenes\nhigher / lower", transform=ax.get_yaxis_transform(), ha="left", va="bottom",
            fontsize=6.5, color=INK2)
    ax.axvline(0, color=INK2, lw=0.6)
    ax.set_yticks(yt)
    ax.set_yticklabels(yl)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_ylim(y + 0.7, 0.75)
    ax.set_xlim(-4.6, 13.6)
    ax.grid(axis="x", color=fs.GRID, lw=0.5)
    ax.set_xlabel("RCP's 5 % clearance quantile minus the navigator's, per scene (m)")
    ax.scatter([], [], s=13, facecolor=INK, edgecolor=INK, lw=0.6, label="inland vessel (GMS)")
    ax.scatter([], [], s=13, facecolor="white", edgecolor=INK, lw=0.6, label="tanker (KVLCC2)")
    ax.plot([], [], color=COL["RCP"], lw=2.0, label="median over scenes")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=6.8, handletextpad=0.3,
              columnspacing=1.4, borderaxespad=0.1)
    ax.set_xticks([-4, -2, 0, 2, 4, 6, 8, 10, 12])
    ax.tick_params(axis="y", labelcolor=INK)
    save(fig, out, "fig_bench")
    plt.close(fig)


# ---------------------------------------------------------------------------------------------- envelope
def fig_envelope(out):
    import matplotlib.pyplot as plt
    import pandas as pd
    from envelope_ci import crossing
    from envelope_summary import envelope as env_cross
    LEV = 0.05
    E = pd.read_csv(ROOT / "results/v2/info_summary/C_envelope.csv")
    E = E[E.width_B == 4.0]
    cf = pd.read_csv(ROOT / "manuscript/evidence/envelope_D3.csv")
    pred = {}
    for dsg, g in cf.groupby("design"):
        g = g.sort_values("Uc_U")
        pred["V1" if dsg.startswith("V1") else dsg] = env_cross(g.Uc_U.to_numpy(), g.p.to_numpy(), LEV)
    rng = np.random.default_rng(1)
    pt, ci = {}, {}
    for m, g in E.groupby("method"):
        g = g.sort_values("Uc_U")
        u, f, n = g.Uc_U.to_numpy(), g.fail.to_numpy(), g.n.to_numpy()
        pt[m] = crossing(u, f / n, LEV)
        P = rng.beta(f[None, :] + 0.5, n[None, :] - f[None, :] + 0.5, size=(20000, len(u)))
        ci[m] = np.percentile([crossing(u, q, LEV) for q in P], [2.5, 97.5])
    setup()
    fig = plt.figure(figsize=(W_FULL, 2.75))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1.0], wspace=0.42, left=0.075, right=0.98, top=0.9, bottom=0.16)
    ax = fig.add_subplot(gs[0])
    show = ["V1", "RH-CE", "CC-LQG", "HFB", "LQG", "RCP"]
    for m in show:
        g = E[E.method == m].sort_values("Uc_U")
        st = line_style(m)
        ax.plot(g.Uc_U, 100 * g.fail / g.n, marker="o", ms=2.6 if m in ("RCP", "LQG") else 2.0, **st,
                zorder=3 if m == "RCP" else 2, label=m)
        if m in ("RCP", "LQG"):
            ax.vlines(g.Uc_U, 100 * g.lo, 100 * g.hi, color=st["color"], lw=0.7, alpha=0.6, zorder=2)
    ax.axhline(100 * LEV, color=INK2, lw=0.6, ls=(0, (4, 3)))
    ax.text(0.505, 100 * LEV + 1.2, "5 %", color=INK2, fontsize=6.8, va="bottom")
    ax.legend(loc="upper left", fontsize=6.8, ncol=2, handlelength=2.6, columnspacing=1.2, borderaxespad=0.1)
    ax.set_xlim(0.48, 0.97)
    ax.set_ylim(-2, 88)
    ax.set_xlabel("following current $U_c/U$")
    ax.set_ylabel("passages failed (%)")
    ax.grid(axis="y", color=fs.GRID, lw=0.5)
    tag(ax, "a", "GMS, $D=3L$, openings $4B$; 100 paired runs per point")
    ax = fig.add_subplot(gs[1])
    order = ["V1", "LQG", "CC-LQG", "RH-CE", "HFB", "POL0", "POL", "HIST-RCP", "RCP", "FUS-RCP"]
    for i, m in enumerate(order):
        y = len(order) - 1 - i
        c = COL.get(m, NEUTRAL.get(m, (INK2,))[0])
        if m == "V1":
            ax.annotate("", xy=(0.47, y), xytext=(0.53, y), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=0.7,
                                                                            mutation_scale=6))
            ax.text(0.54, y, "below 0.5", va="center", fontsize=6.8, color=INK2)
            continue
        lo, hi = ci[m]
        ax.plot([lo, hi], [y, y], color=c, lw=2.2, alpha=0.32, solid_capstyle="butt", zorder=2)
        if m in pred and np.isfinite(pred[m]):
            ax.plot([pred[m]], [y], marker="o", ms=5.5, mfc="white", mec=c, mew=0.9, ls="", zorder=3)
        ax.plot([pt[m]], [y], marker="o", ms=3.2, color=c, ls="", zorder=4)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels(order[::-1])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlim(0.45, 0.92)
    ax.set_xlabel("strongest current with $\\leq$5 % failures ($U_c/U$)")
    ax.grid(axis="x", color=fs.GRID, lw=0.5)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=INK, ms=3.2, label="simulated"),
                       Line2D([], [], color=INK, lw=2.2, alpha=0.32, label="95 % interval"),
                       Line2D([], [], marker="o", ls="", mfc="white", mec=INK, ms=5.5, label="closed form")],
              loc="lower left", fontsize=6.6, handletextpad=0.4, borderaxespad=0.1)
    tag(ax, "b", "Operating envelope")
    save(fig, out, "fig_envelope")
    plt.close(fig)


# ------------------------------------------------------------------------------------------------ limits
def fig_limits(out, gms_json=ROOT / "results/v2_local/theory/gms.json",
               tanker_json=ROOT / "results/v2_local/theory/kvlcc2.json"):
    import matplotlib.pyplot as plt
    from paper_figures import shadow_prices
    sp = shadow_prices()

    def series(path, vessel, D=3.0):
        recs = json.load(open(path, encoding="utf-8"))
        rows = []
        for r in recs:
            nm = r.get("scene", "")
            if not nm.startswith(f"{vessel}_D{int(D)}_") or not nm.endswith("_W4"):
                continue
            uc = float(nm.split("_U")[1].split("_")[0])
            b = r.get("budget") or {}
            cur, his = b.get("current"), b.get("history")
            if not cur:
                continue
            al = r.get("allocation") or {}
            lqg = al.get("lqg")
            tuned = al.get("tuned") or {}
            best = max([v["margin"] for v in tuned.values()], default=float("nan"))
            Bi = cur["B_inf"]
            rows.append(dict(uc=uc, rcp=cur["m_zd"] - Bi, nores=cur["m_noreserve"] - Bi,
                             hist=(his["m_zd"] - Bi) if his else float("nan"),
                             lqg=(lqg[0] - Bi) if lqg else float("nan"), tuned=best - Bi))
        return sorted(rows, key=lambda q: q["uc"])

    G, T = series(gms_json, "gms"), series(tanker_json, "kvlcc2")
    setup()
    fig = plt.figure(figsize=(W_FULL, 3.9))
    gs = fig.add_gridspec(2, 2, height_ratios=[0.75, 1.0], hspace=0.85, wspace=0.25, left=0.08, right=0.98,
                          top=0.94, bottom=0.1)
    ax = fig.add_subplot(gs[0, :])
    b2 = sp["b2"]
    for b in (0.0, b2):
        ax.axvspan(b - 12.5 / sp["L"], b + 12.5 / sp["L"], color=BAND, lw=0, zorder=0)
    w = np.diff(sp["x_int"]).mean() * 0.8
    ax.bar(sp["x_int"], sp["mu"], width=w, color=COL["RCP"], alpha=0.35, lw=0, zorder=2, label="rudder reserve $\\mu_k$")
    nz = sp["lam"] > 1e-4
    ax.vlines(sp["x_item"][nz], 0, sp["lam"][nz], color=COL["RCP"], lw=1.2, zorder=3)
    ax.plot(sp["x_item"][nz], sp["lam"][nz], "o", ms=3.4, color=COL["RCP"], zorder=4, label="binding hull point $\\lambda_i$")
    ax.set_xlim(-6.2, 4.4)
    ax.set_ylim(0, max(sp["lam"].max(), sp["mu"].max()) * 1.15)
    ax.set_xlabel("distance from the first bridge axis ($L$)")
    ax.set_ylabel("shadow price")
    for b, lab in zip((0.0, b2), ("B1", "B2")):
        ax.text(b + 0.16, ax.get_ylim()[1] * 0.97, lab, ha="left", va="top", fontsize=6.5, color=INK2)
    ax.legend(loc="upper left", fontsize=6.8, ncol=2, handletextpad=0.4, borderaxespad=0.1)
    ax.grid(axis="y", color=fs.GRID, lw=0.5)
    tag(ax, "a", "Where RCP spends its correction (GMS, $D=3L$, $U_c=0.8U$)")
    for j, (rows, title, xt) in enumerate(((G, "Inland vessel (GMS)", [-0.3, 0, 0.3, 0.6, 0.9]),
                                           (T, "Tanker (KVLCC2)", [-0.3, 0, 0.4, 0.8]))):
        ax = fig.add_subplot(gs[1, j])
        u = np.array([q["uc"] for q in rows])
        ax.axhline(0, color=INK, lw=0.8)
        ax.text(u.min(), 0.15, "perfect-information bound of the measured current", fontsize=6.4, color=INK2, va="bottom")
        spec = [("nores", "RCP without rudder reserve", dict(color=COL["RCP"], ls=(0, (2, 1.5)), lw=1.0)),
                ("rcp", "RCP", dict(color=COL["RCP"], lw=1.5)),
                ("hist", "same design on the drift history", dict(color=COL["HIST-RCP"], lw=1.1)),
                ("tuned", "best hand-tuned H2 weighting", dict(color="#8a8a8a", lw=1.0, ls=(0, (4, 2)))),
                ("lqg", "LQG", dict(color=COL["LQG"], lw=1.3))]
        for key, lab, st in spec:
            y = np.array([q[key] for q in rows])
            if not np.isfinite(y).any():
                continue
            ax.plot(u, y, marker="o", ms=2.4, **st, label=lab)
        ax.set_xticks(xt)
        ax.set_xlabel("current $U_c/U$ ($D=3L$)")
        if j == 0:
            ax.set_ylabel("risk-calibrated clearance\nbelow the bound (m)")
        ax.set_ylim(-7.3, 0.9)
        ax.grid(axis="y", color=fs.GRID, lw=0.5)
        tag(ax, "bc"[j], title)
        if j == 0:
            fig.legend(*ax.get_legend_handles_labels(), loc="center", bbox_to_anchor=(0.53, 0.505), ncol=3,
                       fontsize=6.8, handlelength=2.4, columnspacing=1.3, frameon=False)
    save(fig, out, "fig_limits")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--out", default=str(ROOT / "paper/figs"))
    a = ap.parse_args()
    out = Path(a.out)
    jobs = dict(passages=fig_passages, stl=fig_stl, policy=fig_policy, bench=fig_bench, envelope=fig_envelope,
                limits=fig_limits)
    for k, f in jobs.items():
        if a.names and k not in a.names:
            continue
        f(out)
        print("wrote", k)


if __name__ == "__main__":
    main()
