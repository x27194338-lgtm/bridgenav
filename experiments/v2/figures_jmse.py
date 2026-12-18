"""Manuscript figures (JMSE layout), built on the figure standard of figstd.py.

  fig_problem    (Fig. 1) the passage problem: plan view at true scale with 5-95 % corridors of the midship position,
                 median track, plan, a representative hull pose chosen by one rule for every method (the run at the
                 5th percentile of the minimum clearance, at its closest approach), contacts per bridge; hull-obstacle
                 clearance along the passage (5th percentile and median), aligned with the plan view
  fig_site       (Fig. 2) St. Louis: IENC chart; survey-to-survey direction error (interpolated, colour) and measured
                 minus predicted velocity at ADCP samples of the later survey (arrows); along-reach mean error
  fig_flow       (Fig. 3) ANUGA flow through the benchmark reach: speed/streamlines, cross-flow, forecast error
  fig_mechanism  (Fig. 4) how RCP acts: one realisation in plan view, the measured cross-current error (information),
                 the drift from the plan, the weights of RCP and LQG in one correction, closed-form dispersion
  fig_bench      (Fig. 5) scene-by-navigator matrix of RCP's gain in the 5 % clearance quantile
  fig_envelope   (Fig. 6) failure rate against the following current (log scale) and the 5 % envelope with intervals
  fig_limits     (Fig. 7) clearance relative to the perfect-information bound, inland vessel and tanker

Data: results/v2_local/figdata (made by `python experiments/v2/figdata.py`; re-simulates the 300 benchmark passages of
Fig. 1 on the local machine), results/v2_local/theory and results/v2 summaries (server runs), results/v2/
hydro_fields (ANUGA), data/ (IENC chart, USGS surveys). Style: figstd.py.
Usage: python experiments/v2/figures_jmse.py [names] [--out paper_jmse/figs]; then
       python scripts/build_paper.py --paper paper_jmse
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))
import figstd as S  # noqa: E402
from figures_maritime import silhouette, hull_from_rect  # noqa: E402

FD = ROOT / "results/v2_local/figdata"


def _bare(ax):
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)


def _reach(ax, piers, xf, L, xl, yl, decks=(0.0,), deck_half=5.0):
    """Plan view of the synthetic reach: water, closed spans (hatched), piers, translucent decks."""
    from matplotlib.patches import Polygon, Rectangle
    ax.add_patch(Rectangle((xl[0], yl[0]), xl[1] - xl[0], yl[1] - yl[0], fc=S.REACH, ec="none", zorder=0))
    for P in piers:
        P = np.asarray(P, float)
        if np.ptp(P[:, 0]) < 15.0:
            ax.add_patch(Polygon(np.c_[xf(P[:, 0]), P[:, 1]], closed=True, fc=S.CLOSED, ec=S.INK3, lw=0.3,
                                 hatch="////", zorder=2))
        else:
            ax.add_patch(Polygon(np.c_[xf(P[:, 0]), P[:, 1]], closed=True, fc=S.PIER, ec=S.PIER, lw=0.3, zorder=6))
    for xb in decks:
        ax.add_patch(Rectangle((xb - deck_half / L, yl[0]), 2 * deck_half / L, yl[1] - yl[0], fc=S.DECK, ec="none",
                               alpha=0.28, zorder=5))
    ax.set_xlim(*xl)
    ax.set_ylim(*yl)
    ax.set_aspect(1.0 / L, adjustable="box")


def _pct_band(tracks, xf, grid, q=(5, 50, 95)):
    """Percentiles of the lateral position over the runs on a common along-track grid."""
    Y = []
    for t_ in tracks:
        t_ = np.asarray(t_, float)
        x, y = xf(t_[:, 0]), t_[:, 1]
        o = np.argsort(x)
        Y.append(np.interp(grid, x[o], y[o], left=np.nan, right=np.nan))
    Y = np.array(Y)
    return [np.nanpercentile(Y, qq, axis=0) for qq in q]


def _clr_band(cprof, xf, grid, q=(5, 50, 95)):
    C = []
    for c_ in cprof:
        c_ = np.asarray(c_, float)
        if not len(c_):
            continue
        x, c = xf(c_[:, 0]), np.maximum(c_[:, 1], 0.0)
        o = np.argsort(x)
        C.append(np.interp(grid, x[o], c[o], left=np.nan, right=np.nan))
    C = np.array(C)
    return [np.nanpercentile(C, qq, axis=0) for qq in q], C


# ------------------------------------------------------------------------------------------ Fig. problem
def fig_problem(out):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    S.setup()
    d = np.load(FD / "passages.npz", allow_pickle=True)
    L, B, s1, s2, U = d["meta"]
    piers = [np.asarray(P, float) for P in d["piers"]]
    xf = lambda s: (np.asarray(s, float) - s1) / L      # noqa: E731
    b2 = (s2 - s1) / L
    xl, yl = (-1.4, 4.1), (-31.0, 85.0)
    grid = np.linspace(xl[0], xl[1], 400)
    wp = S.FULL - 0.08
    wa = wp - 0.36                                      # plan strips and clearance panel share one x mapping
    hp = wa * (yl[1] - yl[0]) / ((xl[1] - xl[0]) * L)
    hc = 1.1
    H = 0.1 + 3 * hp + 2 * 0.12 + 0.42 + hc + 0.36
    fig = plt.figure(figsize=(S.FULL, H))
    rows = [("V1", "tracked plan"), ("LQG", "plan + H2 current feedback"), ("RCP", "RCP")]
    ax_c = fig.add_axes([0.42 / S.FULL, 0.36 / H, (wp - 0.36) / S.FULL, hc / H])
    for r, (m, name) in enumerate(rows):
        y0 = 0.36 + hc + 0.42 + (2 - r) * (hp + 0.12)
        ax = fig.add_axes([0.42 / S.FULL, y0 / H, wa / S.FULL, hp / H])
        _reach(ax, piers, xf, L, xl, yl, decks=(0.0, b2))
        c = S.col(m)
        lo, me, hi = _pct_band(d[f"{m}_tracks"], xf, grid)
        ax.fill_between(grid, lo, hi, color=c, alpha=0.22, lw=0, zorder=3)
        ax.plot(grid, me, color=c, lw=1.0, zorder=4)
        pl = d[f"{m}_plan"]
        ax.plot(xf(pl[:, 0]), pl[:, 1], color=S.INK, lw=0.6, ls=(0, (3, 2)), zorder=4)
        # representative hull pose, same rule for every method: the run at the 5th percentile of the minimum
        # clearance, drawn at its closest approach
        clr = d[f"{m}_clr"]
        k5 = int(np.argsort(clr)[int(round(0.05 * (len(clr) - 1)))])
        R = np.asarray(d[f"{m}_cpt"][k5], float)
        cc, u = hull_from_rect(np.c_[xf(R[:, 0]) * L, R[:, 1]], L, B)
        Sh = silhouette(cc, u, L, B)
        ax.add_patch(Polygon(np.c_[Sh[:, 0] / L, Sh[:, 1]], closed=True, fc="white", ec=c, lw=0.9, zorder=7))
        # where the contacts happened: count per bridge, marked at the bridge
        con = d[f"{m}_contact"]
        cx = np.array([hull_from_rect(np.asarray(Rr, float), L, B)[0][0] for Rr in d[f"{m}_cpt"]])
        xb_of = np.where(np.abs(xf(cx) - 0.0) < np.abs(xf(cx) - b2), 0.0, b2)
        for xb, yy in ((0.0, 44.0), (b2, 11.0)):
            n = int(np.sum(con & (xb_of == xb)))
            ax.text(xb + 0.13, yy, f"{n} contact{'s' if n != 1 else ''}", fontsize=7, color=S.INK if n else S.INK3,
                    ha="left", va="center", zorder=9)
        ax.text(0.006, 0.93, m, transform=ax.transAxes, ha="left", va="top", fontsize=8, fontweight="bold",
                color=S.tcol(m), zorder=10)
        ax.text(0.006, 0.72, f"{int(np.sum(con))} of 100 passages\ntouch a bridge", transform=ax.transAxes, ha="left",
                va="top", fontsize=7.0, color=S.INK2, zorder=10, linespacing=1.15)
        _bare(ax)
        if r == 0:
            ax.text(0.0, yl[1] + 2, "B1", fontsize=7.5, ha="center", va="bottom", color=S.INK2)
            ax.text(b2, yl[1] + 2, "B2", fontsize=7.5, ha="center", va="bottom", color=S.INK2)
            ax.annotate("", xy=(1.35, 74), xytext=(0.95, 74), arrowprops=dict(arrowstyle="-|>", color=S.INK2,
                                                                              lw=0.7, mutation_scale=6), zorder=9)
            ax.text(1.4, 74, "current $0.8U$", fontsize=7, color=S.INK2, va="center", zorder=9)
            S.letter(ax, "a", y=1.04)
    # (b) hull-pier clearance along the passage
    for m, _ in rows:
        (lo, me, hi), _C = _clr_band(d[f"{m}_cprof"], xf, grid)
        c = S.col(m)
        ax_c.plot(grid, me, color=c, lw=0.6, ls=(0, (2.5, 1.6)))
        ax_c.plot(grid, lo, color=c, lw=1.5 if m == "RCP" else 1.1)
    ax_c.axhline(0, color=S.INK, lw=0.8)
    for xb in (0.0, b2):
        ax_c.axvspan(xb - 12.5 / L, xb + 12.5 / L, color=S.GUIDE, lw=0, zorder=0)
    ax_c.set_xlim(*xl)
    ax_c.set_ylim(-1, 24)
    ax_c.set_yticks([0, 5, 10, 15, 20])
    ax_c.set_xticks([-1, 0, 1, 2, 3, 4])
    ax_c.set_xlabel("distance from the first bridge axis (ship lengths, $L$ = 105 m)")
    ax_c.set_ylabel("hull\u2013obstacle\nclearance (m)")
    S.letter(ax_c, "b", x=-0.065, y=1.03)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    hd = [Line2D([], [], color=S.col(m), lw=1.3, label=m) for m in ("V1", "LQG", "RCP")]
    hd += [Line2D([], [], color=S.INK2, lw=1.2, label="5th percentile of 100 passages"),
           Line2D([], [], color=S.INK2, lw=0.6, ls=(0, (2.5, 1.6)), label="median")]
    ax_c.legend(handles=hd, loc="lower center", ncol=5, fontsize=7, handlelength=2.0, columnspacing=1.1,
                borderaxespad=0, bbox_to_anchor=(0.5, 1.03))
    ax_c.text(-1.38, 0.6, "contact", fontsize=7, color=S.INK, va="bottom")
    S.save(fig, out, "fig_problem")
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Fig. envelope
def fig_envelope(out):
    import matplotlib.pyplot as plt
    import pandas as pd
    from envelope_ci import crossing
    from envelope_summary import envelope as env_cross
    S.setup()
    LEV = 0.05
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
    fig = plt.figure(figsize=(S.FULL, 2.55))
    gs = fig.add_gridspec(1, 6, width_ratios=[1, 1, 1, 1, 0.42, 1.45], wspace=0.16, left=0.065, right=0.968, top=0.86,
                          bottom=0.19)
    comps = ["LQG", "CC-LQG", "RH-CE", "HFB"]
    floor = 0.4                                         # plotting position of zero failures on the log axis (%)

    def curve(ax, m, z):
        g = E[E.method == m].sort_values("Uc_U")
        c, mk, ls, lw = S.M[m]
        p = 100 * g.fail.to_numpy() / g.n.to_numpy()
        lo, hi = 100 * g.lo.to_numpy(), 100 * g.hi.to_numpy()
        pp = np.where(p > 0, p, floor)
        ax.vlines(g.Uc_U + (0.006 if m == "RCP" else -0.006), np.maximum(lo, floor), np.maximum(hi, floor), color=c,
                  lw=0.6, alpha=0.75, zorder=z - 1)
        ax.plot(g.Uc_U, pp, color=c, lw=lw, ls=ls, marker=mk, ms=3.2, mfc="white" if m != "RCP" else c, mew=0.8,
                zorder=z)
    for j, m in enumerate(comps):
        ax = fig.add_subplot(gs[j])
        ax.axhline(100 * LEV, color=S.INK3, lw=0.7, ls=(0, (4, 2)), zorder=1)
        curve(ax, "RCP", 4)
        curve(ax, m, 3)
        for mm in ("RCP", m):
            if np.isfinite(pt.get(mm, np.nan)):
                ax.plot([pt[mm], pt[mm]], [floor * 0.8, 100 * LEV], color=S.col(mm), lw=0.9, ls=(0, (1, 1.2)), zorder=6)
        ax.set_yscale("log")
        ax.set_ylim(floor * 0.8, 100)
        ax.set_yticks([floor, 1, 5, 10, 50, 100])
        ax.set_yticklabels(["0", "1", "5", "10", "50", "100"] if j == 0 else [])
        ax.set_xlim(0.47, 0.98)
        ax.set_xticks([0.5, 0.7, 0.9])
        if j == 0:
            ax.set_ylabel("failed passages (%)")
        ax.text(0.04, 0.97, m + (" (25 runs)" if m == "RH-CE" else ""), transform=ax.transAxes, fontsize=7.6,
                color=S.tcol(m), va="top", ha="left")
        ax.text(0.04, 0.87, "RCP", transform=ax.transAxes, fontsize=7.6, color=S.tcol("RCP"), va="top", ha="left")
        if j == 0:
            S.letter(ax, "a", y=1.04)
    fig.text(0.38, 0.03, "following current $U_c/U$", ha="center", fontsize=8)
    ax = fig.add_subplot(gs[5])
    order = ["LQG", "CC-LQG", "RH-CE", "HFB", "POL0", "POL", "HIST-RCP", "FUS-RCP", "RCP"]
    for i, m in enumerate(order):
        y = len(order) - 1 - i
        c, mk, _, _ = S.M[m]
        lo, hi = ci[m]
        ax.plot([lo, hi], [y, y], color=c, lw=1.0, solid_capstyle="butt")
        if lo <= 0.5 + 1e-9:                            # censored: the rate exceeds 5 % already at the lowest current run
            ax.plot(lo, y, marker="<", ms=3.6, color=c, ls="", clip_on=False)
        else:
            ax.plot([lo, lo], [y - 0.18, y + 0.18], color=c, lw=0.8)
        ax.plot([hi, hi], [y - 0.18, y + 0.18], color=c, lw=0.8)
        ax.plot(pt[m], y, marker=mk, ms=5.2, color=c, mfc=c, mec="white" if m not in ("POL", "POL0") else S.INK2,
                mew=0.4, ls="", zorder=3)
        if m in pred and np.isfinite(pred[m]):
            ax.plot([pred[m], pred[m]], [y + 0.16, y + 0.42], color=S.INK, lw=1.3, solid_capstyle="butt", zorder=4)
    ax.axvspan(*ci["RCP"], color=S.col("RCP"), alpha=0.08, lw=0)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([m + ("*" if m == "RH-CE" else "") for m in order[::-1]])
    for tl, m in zip(ax.get_yticklabels(), order[::-1]):
        tl.set_color(S.tcol(m))
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlim(0.5, 0.9)
    ax.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9])
    ax.set_xlabel("strongest current with \u2264 5 % failures ($U_c/U$)")
    S.letter(ax, "b", y=1.04, x=-0.3)
    S.save(fig, out, "fig_envelope")
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Fig. benchmark
def fig_bench(out):
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    import cmocean
    from paper_tables import load, runs_by
    from paper_figures import rhce_q05
    S.setup()
    scene = lambda c: (c["vessel"], float(c["D_L"]), float(c["Uc_U"]))  # noqa: E731
    R = runs_by(load("rcp_bench") + load("rcp_info_bench"), scene)
    scenes = sorted((s for s in R["RCP"] if s != ("gms", 2.0, 0.8)), key=lambda s: (s[0] != "gms", s[1], s[2]))
    navs = ["LQG", "CC-LQG", "RH-CE", "HFB", "V1", "POL", "POL0"]
    rh = rhce_q05()
    G = np.full((len(scenes), len(navs)), np.nan)
    Q = np.full(len(scenes), np.nan)
    for i, s in enumerate(scenes):
        ks_r = sorted(R["RCP"][s])
        Q[i] = float(np.percentile([R["RCP"][s][k][1] for k in ks_r], 5))
        for j, m in enumerate(navs):
            if m == "RH-CE":
                if s in rh:
                    G[i, j] = rh[s][0] - rh[s][1]
                continue
            ks = sorted(set(R["RCP"][s]) & set(R[m][s]))
            G[i, j] = float(np.percentile([R["RCP"][s][k][1] for k in ks], 5)) - float(
                np.percentile([R[m][s][k][1] for k in ks], 5))
    fig = plt.figure(figsize=(S.TEXT, 3.9))
    ax = fig.add_axes([0.2, 0.1, 0.62, 0.78])
    norm = TwoSlopeNorm(vcenter=0.0, vmin=-6.0, vmax=6.0)
    cmap = cmocean.cm.balance_r
    im = ax.imshow(np.ma.masked_invalid(G), aspect="auto", cmap=cmap, norm=norm, interpolation="nearest")
    for i in range(len(scenes)):
        for j in range(len(navs)):
            if np.isnan(G[i, j]):
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fc="white", ec=S.GUIDE, hatch="////", lw=0.3))
    ax.set_xticks(range(len(navs)))
    ax.set_xticklabels(navs, rotation=0)
    ax.xaxis.tick_top()
    for tl, m in zip(ax.get_xticklabels(), navs):
        tl.set_color(S.tcol(m) if m not in ("V1", "POL", "POL0") else S.INK)
    sg_ = lambda v: "0.0" if abs(v) < 1e-9 else f"{v:+.1f}".replace("-", "\u2212")  # noqa: E731
    lab = [f"{'GMS' if s[0] == 'gms' else 'KVLCC2'}  {int(s[1])}L  {sg_(s[2])}" for s in scenes]
    ax.set_yticks(range(len(scenes)))
    ax.set_yticklabels(lab, fontsize=6.6)
    ax.tick_params(length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.axvline(3.5, color="white", lw=2.0)
    n_g = sum(1 for s in scenes if s[0] == "gms")
    ax.axhline(n_g - 0.5, color="white", lw=2.0)
    ax.text(1.5, -1.6, "competitors", ha="center", va="bottom", fontsize=7, color=S.INK2, transform=ax.transData)
    ax.text(5.0, -1.6, "baseline, ablations", ha="center", va="bottom", fontsize=7, color=S.INK2)
    # column summaries
    for j, m in enumerate(navs):
        g = G[:, j][np.isfinite(G[:, j])]
        ax.text(j, len(scenes) - 0.1, f"{int(np.sum(g > 0.05))}:{int(np.sum(g < -0.05))}", ha="center", va="top",
                fontsize=6.8, color=S.INK)
    ax.text(-0.6, len(scenes) - 0.1, "higher : lower", ha="right", va="top", fontsize=6.6, color=S.INK2)
    ax.set_ylim(len(scenes) + 0.9, -0.5)
    cax = fig.add_axes([0.86, 0.3, 0.025, 0.4])
    cb = fig.colorbar(im, cax=cax, ticks=[-6, -3, 0, 3, 6], extend="both")
    cb.outline.set_linewidth(0.3)
    cb.ax.tick_params(labelsize=6.8)
    cb.set_label("RCP minus navigator,\n5 % clearance quantile (m)", fontsize=7)
    S.save(fig, out, "fig_bench")
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Fig. limits
def fig_limits(out, gms_json=ROOT / "results/v2_local/theory/gms.json",
               tanker_json=ROOT / "results/v2_local/theory/kvlcc2.json"):
    import matplotlib.pyplot as plt
    S.setup()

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
            lqg = (r.get("allocation") or {}).get("lqg")
            Bi = cur["B_inf"]
            rows.append(dict(uc=float(nm.split("_U")[1].split("_")[0]), rcp=cur["m_zd"] - Bi,
                             nores=cur["m_noreserve"] - Bi, hist=(his["m_zd"] - Bi) if his else np.nan,
                             lqg=(lqg[0] - Bi) if lqg else np.nan))
        return sorted(rows, key=lambda q: q["uc"])

    fig, axs = plt.subplots(1, 2, figsize=(S.FULL, 2.3), sharey=True)
    fig.subplots_adjust(left=0.07, right=0.775, top=0.88, bottom=0.2, wspace=0.08)
    spec = [("nores", "RCP without reserve", dict(color=S.col("RCP"), lw=0.9, ls=(0, (2, 1.6)), marker="o", ms=2.6,
                                                  mfc="white")),
            ("rcp", "RCP", dict(color=S.col("RCP"), lw=1.6, marker="o", ms=3.2)),
            ("hist", "HIST-RCP (drift history)", dict(color=S.col("HIST-RCP"), lw=1.1, ls=(0, (4, 2)),
                                                        marker="h", ms=3.2, mfc="white")),
            ("lqg", "H2 feedback", dict(color=S.col("LQG"), lw=1.1, marker="s", ms=3.0))]
    for ax, (rows, title, xt) in zip(axs, ((series(gms_json, "gms"), "inland vessel (GMS)", [-0.3, 0, 0.3, 0.6, 0.9]),
                                          (series(tanker_json, "kvlcc2"), "tanker (KVLCC2)", [-0.3, 0, 0.4, 0.8]))):
        u = np.array([q["uc"] for q in rows])
        ax.axhline(0, color=S.INK, lw=0.9, zorder=1)
        for key, lab, st in spec:
            ax.plot(u, [q[key] for q in rows], label=lab, zorder=3, **st)
        ax.set_xticks(xt)
        ax.set_xlabel("current $U_c/U$ ($D = 3L$)")
        ax.set_ylim(-7.4, 1.5)
        ax.text(0.02, 0.98, title, transform=ax.transAxes, fontsize=8, va="top")
        for yv in (-2, -4, -6):
            ax.axhline(yv, color=S.GUIDE, lw=0.5, zorder=0)
    axs[0].set_ylabel("risk-calibrated clearance\nminus the bound (m)")
    S.letter(axs[0], "a", y=1.02)
    S.letter(axs[1], "b", y=1.02)
    rows = series(tanker_json, "kvlcc2")
    yend = {"nores": rows[-1]["nores"], "rcp": rows[-1]["rcp"], "hist": rows[-1]["hist"], "lqg": rows[-1]["lqg"]}
    ypos = {"nores": -0.6, "rcp": yend["rcp"], "hist": yend["hist"], "lqg": yend["lqg"]}
    for key, lab, st in spec:
        axs[1].annotate(lab, xy=(0.8, yend[key]), xytext=(0.88, ypos[key]), textcoords="data", fontsize=7,
                        color=S.tcol({"nores": "RCP", "rcp": "RCP", "hist": "HIST-RCP", "lqg": "LQG"}[key]), va="center",
                        ha="left", annotation_clip=False,
                        arrowprops=dict(arrowstyle="-", color=st["color"], lw=0.4) if abs(ypos[key] - yend[key]) > 0.2 else None)
    axs[1].text(0.88, 0.55, "perfect-information bound", fontsize=7, color=S.INK, va="center",
                ha="left", transform=axs[1].transData, clip_on=False)
    S.save(fig, out, "fig_limits")
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Fig. mechanism
def fig_mechanism(out):
    """One realisation (rule: the lowest-numbered benchmark run in which V1 touches the second bridge), the policy
    that acts in it and, for all realisations, the closed-form dispersion on RCP's plan."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    S.setup()
    d = np.load(FD / "passages.npz", allow_pickle=True)
    pol = np.load(FD / "policy.npz", allow_pickle=True)
    L, B, s1, s2, U = d["meta"]
    piers = [np.asarray(P, float) for P in d["piers"]]
    xf = lambda s: (np.asarray(s, float) - s1) / L      # noqa: E731
    b2 = (s2 - s1) / L
    cx = np.array([hull_from_rect(np.asarray(R_, float), L, B)[0][0] for R_ in d["V1_cpt"]])
    at_b2 = np.abs(xf(cx) - b2) < np.abs(xf(cx))
    k = int(np.where(d["V1_contact"] & at_b2)[0][0])
    xl = (-1.5, 4.0)
    wfig = S.FULL
    lm, rm = 0.62, 0.5
    wa = wfig - lm - rm
    yl = (-34.0, 86.0)                                  # lateral range of the plan view (m), shows both B1 piers
    hp = wa * (yl[1] - yl[0]) / ((xl[1] - xl[0]) * L)   # true scale
    hs, gap, top, bot = 0.74, 0.27, 0.2, 0.4
    H = top + hp + 4 * (gap + hs) + bot
    fig = plt.figure(figsize=(wfig, H))
    yy = [H - top - hp]
    for _ in range(4):
        yy.append(yy[-1] - gap - hs)
    ax_p = fig.add_axes([lm / wfig, yy[0] / H, wa / wfig, hp / H])
    axs = [fig.add_axes([lm / wfig, y / H, wa / wfig, hs / H]) for y in yy[1:]]
    # (a) plan view of this realisation
    _reach(ax_p, piers, xf, L, xl, yl, decks=(0.0, b2))
    pl = d["RCP_plan"]
    ax_p.plot(xf(pl[:, 0]), pl[:, 1], color=S.INK, lw=0.6, ls=(0, (3, 2)), zorder=4)
    for m in ("V1", "RCP"):
        tr = np.asarray(d[f"{m}_tracks"][k], float)
        ax_p.plot(xf(tr[:, 0]), tr[:, 1], color=S.col(m), lw=S.M[m][3] + 0.2, zorder=5)
        R_ = np.asarray(d[f"{m}_cpt"][k], float)
        cc, u = hull_from_rect(np.c_[xf(R_[:, 0]) * L, R_[:, 1]], L, B)
        Sh = silhouette(cc, u, L, B)
        ax_p.add_patch(Polygon(np.c_[Sh[:, 0] / L, Sh[:, 1]], closed=True, fc="white", ec=S.col(m), lw=0.9, zorder=7))
    ax_p.text(-1.45, 78, "V1", fontsize=8, fontweight="bold", color=S.col("V1"), va="top")
    ax_p.text(-1.2, 78, "touches bridge 2", fontsize=7, color=S.INK2, va="top")
    ax_p.text(-1.45, 62, "RCP", fontsize=8, fontweight="bold", color=S.col("RCP"), va="top")
    ax_p.text(-1.13, 62, "clears it", fontsize=7, color=S.INK2, va="top")
    xe = 3.55
    ax_p.annotate("RCP's plan", xy=(xe, float(np.interp(xe, xf(pl[:, 0]), pl[:, 1]))), xytext=(xe + 0.05, 8),
                  fontsize=6.8, color=S.INK2, ha="left", va="center",
                  arrowprops=dict(arrowstyle="-", color=S.INK3, lw=0.4))
    _bare(ax_p)
    S.letter(ax_p, "a", y=1.03)
    # (b) information: cross-channel current error met along the track, and the stations measured so far
    tr = np.asarray(d["RCP_tracks"][k], float)
    xs_, wn = xf(tr[:, 0]), np.asarray(d["RCP_wn"][k], float)
    ax = axs[0]
    k_act = int(np.argmin(np.abs(xf(pol["s"][:-1]) - (b2 - 0.5))))
    x_act = float(xf(pol["s"][k_act]))
    ax.axvspan(xl[0], x_act, color=S.GUIDE, alpha=0.55, lw=0, zorder=0)
    ax.axhline(0, color=S.INK3, lw=0.5)
    ax.plot(xs_, wn, color=S.INK, lw=0.9, zorder=3)
    st = xf(pol["s"])
    ax.plot(st[st <= x_act], np.interp(st[st <= x_act], xs_, wn), "o", ms=1.9, color=S.INK, zorder=4)
    ax.set_ylabel("cross-current\nerror (m/s)")
    ax.text(xl[0] + 0.04, 0.95, "measured by the time of the correction", transform=ax.get_xaxis_transform(),
            ha="left", va="top", fontsize=6.8, color=S.INK2)
    S.letter(ax, "b", y=1.03)
    # (c) drift in the same realisation: lateral deviation from each navigator's own plan
    ax = axs[1]
    ax.axhline(0, color=S.INK3, lw=0.5)
    for m in ("V1", "RCP"):
        tr = np.asarray(d[f"{m}_tracks"][k], float)
        plm = d[f"{m}_plan"]
        dev = tr[:, 1] - np.interp(tr[:, 0], plm[:, 0], plm[:, 1])
        c, mk, ls, lw = S.M[m]
        ax.plot(xf(tr[:, 0]), dev, color=c, lw=lw, ls=ls)
        ax.text(4.03, dev[np.argmin(np.abs(xf(tr[:, 0]) - 3.97))], m, color=S.tcol(m), fontsize=7, va="center", ha="left",
                clip_on=False)
    ax.set_ylabel("deviation from\nits plan (m)")
    S.letter(ax, "c", y=1.03)
    # (d) the policy: weights of the measured cross-current in the correction applied at the decision point
    ax = axs[2]
    xm = xf(pol["s"][pol["st"][1::2]])
    keep = xm < x_act
    g = np.degrees(pol["L_rcp"][k_act, 1::2])
    gq = np.degrees(pol["L_lqg"][k_act, 1::2])
    ax.axhline(0, color=S.INK3, lw=0.5)
    ax.vlines(xm[keep], 0, g[keep], color=S.col("RCP"), lw=1.3, zorder=3)
    ax.plot(xm[keep], gq[keep], "s", ms=2.4, mfc="white", mec=S.col("LQG"), mew=0.7, zorder=4)
    lo, hi = min(g[keep].min(), gq[keep].min()), max(g[keep].max(), gq[keep].max())
    ax.plot([x_act, x_act], [lo * 1.1, hi * 1.1], color=S.INK2, lw=0.8, ls=(0, (2, 1.5)))
    ax.text(x_act + 0.04, hi * 1.05, "correction\napplied here", fontsize=6.8, color=S.INK2, va="top", ha="left")
    ax.vlines([3.5], 0.3 * hi, 0.54 * hi, color=S.col("RCP"), lw=1.3)
    ax.text(3.57, 0.42 * hi, "RCP", fontsize=7, color=S.tcol("RCP"), fontweight="bold", va="center")
    ax.plot([3.5], [-0.12 * hi], "s", ms=2.4, mfc="white", mec=S.col("LQG"), mew=0.7)
    ax.text(3.57, -0.12 * hi, "H2", fontsize=7, color=S.tcol("LQG"), fontweight="bold", va="center")
    ax.set_ylabel("feedback weight\n(\u00b0 per m/s)")
    S.letter(ax, "d", y=1.03)
    # (e) all realisations, closed form: dispersion of the lateral offset on RCP's plan for the three feedbacks
    ax = axs[3]
    s = pol["s"]
    for nm, m in (("sd_v1", "V1"), ("sd_lqg", "LQG"), ("sd_rcp", "RCP")):
        c, mk, ls, lw = S.M[m]
        ax.plot(xf(s), pol[nm], color=c, lw=lw, ls=ls)
        lab = {"V1": "tracking", "LQG": "H2", "RCP": "RCP"}[m]
        ax.text(4.03, float(np.interp(4.0, xf(s), pol[nm])), lab, color=S.tcol(m), fontsize=7, va="center", ha="left",
                clip_on=False)
    ax.set_ylim(0, 11)
    ax.set_ylabel("predicted sd of the\nlateral offset (m)")
    ax.set_xlabel("distance from the first bridge axis (ship lengths, $L$ = 105 m)")
    S.letter(ax, "e", y=1.03)
    for ax in axs:
        ax.set_xlim(*xl)
        for xb in (0.0, b2):
            ax.axvline(xb, color=S.INK3, lw=0.6, ls=(0, (1, 1.5)), zorder=1)
        if ax is not axs[-1]:
            ax.set_xticklabels([])
    for xb, lab in ((0.0, "B1"), (b2, "B2")):
        ax_p.text(xb, yl[1] + 1, lab, ha="center", va="bottom", fontsize=7.5, color=S.INK2)
    S.save(fig, out, "fig_mechanism")
    plt.close(fig)
    print("mechanism: run", k, "decision point at", round(x_act, 2), "L;",
          "V1/LQG/RCP contact in this run:", [bool(d[f"{m}_contact"][k]) for m in ("V1", "LQG", "RCP")])


# ------------------------------------------------------------------------------------------ Fig. site
def fig_site(out):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    from matplotlib.colors import TwoSlopeNorm
    from pyproj import Transformer
    import cmocean
    from figures_maritime import _chart_layers, _draw_geom
    from bridgenav.pathref import RefPath
    S.setup()
    lay = _chart_layers()
    site = lay["site"]
    d = np.load(FD / "stl.npz", allow_pickle=True)
    sg, ng = d["sg"], d["ng"]
    keys = [str(k) for k in d["keys"]]
    mean = dict(zip(keys, d["mean"]))
    sl = site.sailing_line[::-1] if site.sailing_line[0, 0] < site.sailing_line[-1, 0] else site.sailing_line
    path = RefPath(sl, ds=2.0, smooth_m=60.0)
    piers = [np.asarray(p_, float) for p_ in site.piers]
    pier_sn = [np.array([path.project(x, y) for x, y in P]) for P in piers]
    near = [k for k, P in enumerate(pier_sn) if sg.min() - 40 < P[:, 0].mean() < sg.max() + 40
            and ng.min() - 40 < P[:, 1].mean() < ng.max() + 40]
    s_ref = float(np.median([pier_sn[k][:, 0].mean() for k in near]))
    pairs = [("2016", "2020"), ("2020", "2024"), ("2016", "2024")]
    fig = plt.figure(figsize=(S.FULL, 3.55))
    # (a) chart
    ax = fig.add_axes([0.024, 0.06, 0.29, 0.9])
    ext = 1700.0
    ax.add_patch(plt.Rectangle((-ext, -ext), 2 * ext, 2 * ext, fc=S.WATER, ec="none", zorder=0))
    _draw_geom(ax, site.land, fc=S.LAND, ec="#cfc9bd", lw=0.3, zorder=1)
    for g, nm, _ in lay["BUAARE"]:
        _draw_geom(ax, g.intersection(site.land), fc=S.BUILT, ec="none", zorder=1.2)
    for g, nm, _ in lay["ROADWY"]:
        _draw_geom(ax, g, color=S.ROAD, lw=0.22, zorder=1.5)
    for g, nm, _ in lay["bridge"]:
        _draw_geom(ax, g, fc=S.DECK, ec=S.DECK, lw=0.6, color=S.DECK, zorder=3)
    for P in piers:
        ax.add_patch(Polygon(P[:, ::-1], closed=True, fc=S.PIER, ec=S.PIER, lw=0.3, zorder=4))
    ax.plot(sl[:, 1], sl[:, 0], color=S.INK2, lw=0.5, ls=(0, (3, 2)), zorder=2.5)
    ss = np.linspace(sg.min(), sg.max(), 25)
    edge = [path.to_xy(s, n) for s, n in [(s, ng.min()) for s in ss] + [(s, ng.max()) for s in ss[::-1]]]
    E = np.array([[float(np.ravel(a)[0]), float(np.ravel(b)[0])] for a, b in edge])
    ax.add_patch(Polygon(E[:, ::-1], closed=True, fc="none", ec=S.INK, lw=0.9, zorder=5))
    north = np.array([P[:, 0].mean() for P in piers])
    order = np.argsort(-north)
    cuts = sorted(np.argsort(np.diff(north[order]))[:3])
    groups, start = [], 0
    for c_ in cuts + [len(order) - 1]:
        groups.append([piers[i] for i in order[start:c_ + 1]])
        start = c_ + 1
    for nm, grp in zip(["MLK", "Eads", "Poplar St.", "MacArthur"], groups):
        Ps = np.vstack(grp)
        ax.annotate(nm, xy=(Ps[:, 1].max() + 20, Ps[:, 0].mean()), xytext=(560, Ps[:, 0].mean()), fontsize=6.8,
                    color=S.INK, va="center", ha="left", zorder=6, arrowprops=dict(arrowstyle="-", color=S.INK3, lw=0.4))
    for g, nm, _ in lay["LNDRGN"]:
        if nm and "Arch" in str(nm):
            c = g.centroid
            ax.plot(c.y, c.x, marker="^", ms=3.2, color=S.INK2, zorder=6)
            ax.text(c.y - 60, c.x, "Gateway Arch", fontsize=6.3, color=S.INK2, ha="right", va="center", zorder=6)
    ax.text(-760, 1180, "St. Louis, MO", fontsize=6.8, color=S.INK2, ha="center", style="italic", zorder=6)
    ax.text(880, 330, "East St. Louis, IL", fontsize=6.8, color=S.INK2, ha="center", style="italic", zorder=6,
            rotation=90)
    ax.text(-330, -1130, "Mississippi", fontsize=6.8, color="#5f7d93", ha="center", va="center", style="italic",
            zorder=6, rotation=72)
    ax.set_xlim(-1100, 1300)
    ax.set_ylim(-ext, ext)
    ax.set_aspect("equal")
    fwd = Transformer.from_crs("EPSG:4326", "EPSG:32615", always_xy=True)
    ax.set_xticks([fwd.transform(lo, 38.622)[0] - site.E0 for lo in (-90.19, -90.17)])
    ax.set_xticklabels(["90.19\u00b0W", "90.17\u00b0W"])
    ax.set_yticks([fwd.transform(-90.18, la)[1] - site.N0 for la in (38.61, 38.62, 38.63)])
    ax.set_yticklabels(["38.61\u00b0N", "38.62\u00b0N", "38.63\u00b0N"], rotation=90, va="center")
    ax.tick_params(length=2, labelsize=6.3)
    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor(S.INK2)
        sp.set_linewidth(0.5)
    ax.plot([-1000, -500], [-ext + 150] * 2, color=S.INK, lw=1.2, solid_capstyle="butt", zorder=7)
    ax.text(-750, -ext + 200, "500 m", fontsize=6.5, ha="center", va="bottom", zorder=7)
    ax.annotate("N", xy=(1100, ext - 150), xytext=(1100, ext - 480), ha="center", va="center", fontsize=7,
                arrowprops=dict(arrowstyle="-|>", color=S.INK, lw=0.8, mutation_scale=7), zorder=7)
    S.letter(ax, "a", y=1.005, x=0.0)
    # (b)-(d) errors: interpolated field (colour) and measured transect samples (arrows)
    norm = TwoSlopeNorm(vcenter=0.0, vmin=-8.0, vmax=8.0)
    cmap = cmocean.cm.balance
    prof, im, n_arrows = {}, None, []
    xw, x0 = 0.205, 0.345
    for r, (i, j) in enumerate(pairs):
        ax = fig.add_axes([x0 + r * (xw + 0.018), 0.47, xw, 0.45])
        ang = np.degrees(d[f"RN_{i}_{j}"] / mean[j])
        prof[(i, j)] = ang
        im = ax.pcolormesh(sg - s_ref, ng, ang.T, cmap=cmap, norm=norm, shading="gouraud", rasterized=True, zorder=1)
        # arrows: the later survey's measured sample minus the earlier survey's field (rescaled) at that sample
        smp = d[f"smp_{j}"]
        sel = (smp[:, 0] > sg.min()) & (smp[:, 0] < sg.max()) & (smp[:, 1] > ng.min() + 5) & (smp[:, 1] < ng.max() - 5)
        P = smp[sel]
        keep, last = [], None
        for q in P[np.lexsort((P[:, 1], np.round(P[:, 0] / 40.0)))]:
            if last is None or abs(q[0] - last[0]) > 30 or abs(q[1] - last[1]) > 42:
                keep.append(q)
                last = q
        K = np.array(keep)
        from scipy.interpolate import RegularGridInterpolator as RGI
        a_ = mean[j] / mean[i]
        prt = RGI((sg, ng), d[f"FT_{i}"], bounds_error=False)(K[:, :2]) * a_
        prn = RGI((sg, ng), d[f"FN_{i}"], bounds_error=False)(K[:, :2]) * a_
        Q = ax.quiver(K[:, 0] - s_ref, K[:, 1], K[:, 2] - prt, K[:, 3] - prn, color=S.INK, scale=2.0,
                      scale_units="inches", width=0.0055, headwidth=3.4, headlength=3.6, headaxislength=3.2, zorder=4)
        n_arrows.append(len(K))
        for k_ in near:
            Pp = pier_sn[k_]
            ax.add_patch(Polygon(np.c_[Pp[:, 0] - s_ref, Pp[:, 1]], closed=True, fc=S.PIER, ec=S.PIER, lw=0.3, zorder=5))
        ax.set_xlim(sg.min() - s_ref, sg.max() - s_ref)
        ax.set_ylim(ng.min(), ng.max())
        ax.set_aspect("equal")
        _bare(ax)
        if r == 0:                                      # length scale of the three panels
            xs0, ys0 = sg.min() - s_ref + 14, ng.min() + 16
            ax.add_patch(plt.Rectangle((xs0 - 6, ys0 - 9), 112, 34, fc="white", ec="none", alpha=0.8, zorder=6))
            ax.plot([xs0, xs0 + 100], [ys0, ys0], color=S.INK, lw=1.2, solid_capstyle="butt", zorder=7)
            ax.text(xs0 + 50, ys0 + 5, "100 m", fontsize=6.5, ha="center", va="bottom", zorder=7)
        ax.text(0.0, 1.02, f"({'bcd'[r]})  {i}\u2013{j}", transform=ax.transAxes, fontsize=7.6, va="bottom")
        ax.text(0.98, 0.03, f"mean {np.mean(ang):+.1f}\u00b0", transform=ax.transAxes, ha="right", va="bottom",
                fontsize=6.8, color=S.INK, bbox=dict(fc="white", ec="none", alpha=0.8, pad=0.8), zorder=6)
    cax = fig.add_axes([x0 + 0.02, 0.405, 0.24, 0.022])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=[-8, -4, 0, 4, 8])
    cb.outline.set_linewidth(0.3)
    cb.ax.tick_params(labelsize=6.5, length=1.8, pad=1)
    fig.text(x0 + 0.27, 0.415, "colour: error of the flow direction (\u00b0), interpolated\narrows: measured minus "
             "predicted,\nat samples of the later survey", fontsize=6.6, va="center", color=S.INK2)
    ax_k = fig.axes[-2]
    ax_k.quiverkey(Q, 0.62, -0.13, 0.2, "0.2 m/s", labelpos="E", coordinates="axes", fontproperties=dict(size=6.6),
                   labelsep=0.04)
    # (e) along-reach mean, with the transect positions marked
    ax = fig.add_axes([x0 + 0.03, 0.08, 3 * xw + 2 * 0.018 - 0.1, 0.22])
    styles = {("2016", "2020"): dict(color="#3e5c76", lw=1.1), ("2020", "2024"): dict(color="#a0522d", lw=1.1),
              ("2016", "2024"): dict(color=S.INK3, lw=1.0, ls=(0, (3, 1.5)))}
    from bridgenav.currents_adcp import cluster_transects
    for (i, j), ang in prof.items():
        y = ang.mean(axis=1)
        smp = d[f"smp_{j}"]
        lab = cluster_transects(smp[:, 0], 25.0)
        tr_s = np.array([np.median(smp[lab == q, 0]) for q in np.unique(lab)])
        tr_s = tr_s[(tr_s > sg.min()) & (tr_s < sg.max())]
        ax.plot(sg - s_ref, y, **styles[(i, j)])
        ax.plot(tr_s - s_ref, np.interp(tr_s, sg, y), "o", ms=2.6, color=styles[(i, j)]["color"])
        xe = sg.max() - s_ref
        ax.text(xe + 4, y[-1] + {("2016", "2020"): 2.2, ("2020", "2024"): -2.2, ("2016", "2024"): 0.0}[(i, j)],
                f"{i}\u2013{j}", fontsize=6.6, color=styles[(i, j)]["color"], va="center", ha="left", clip_on=False)
    ax.axhline(0, color=S.INK3, lw=0.5)
    ax.axvline(0, color=S.PIER, lw=1.0, alpha=0.35)
    ax.set_xlim(sg.min() - s_ref, sg.max() - s_ref)
    ax.set_ylim(-6.5, 6.5)
    ax.set_yticks([-5, 0, 5])
    ax.set_xlabel("distance along the sailing line from the Poplar Street bridge (m)")
    ax.set_ylabel("mean (\u00b0)")
    ax.text(0.0, 1.04, "(e)  mean error across the channel; dots: transects of the later survey",
            transform=ax.transAxes, fontsize=7.6, va="bottom")
    S.save(fig, out, "fig_site")
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Fig. flow
def fig_flow(out, scenario="down_050", member="m01"):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    from matplotlib.colors import TwoSlopeNorm
    import cmocean
    from bridgenav import hydro
    S.setup()
    base = ROOT / "results/v2/hydro_fields/fields"
    f0 = np.load(base / f"{scenario}_pred.npz", allow_pickle=True)
    f1 = np.load(base / f"{scenario}_{member}.npz", allow_pickle=True)
    meta = json.loads(str(f0["meta"]).replace("'", '"').replace("None", "null"))
    reach = hydro.Reach(**meta["reach"])
    xg, yg = f0["xg"], f0["yg"]
    VX, VY = f0["VX"], f0["VY"]
    dry = f0["H"] < 0.5
    spd = np.where(dry, np.nan, np.hypot(VX, VY))
    vy = np.where(dry, np.nan, VY)
    err = np.where(dry, np.nan, np.degrees(np.arctan2(f1["VY"], np.maximum(f1["VX"], 1e-6))
                                            - np.arctan2(VY, np.maximum(VX, 1e-6))))
    piers = [np.asarray(P, float) for P in reach.piers()]
    xl, yl = (0.0, 1100.0), (yg.min(), yg.max())
    wa = S.FULL - 0.95
    ha = wa * (yl[1] - yl[0]) / (xl[1] - xl[0])
    H = 0.12 + 3 * ha + 2 * 0.26 + 0.42
    fig = plt.figure(figsize=(S.FULL, H))
    panels = [(spd, cmocean.cm.tempo, dict(vmin=0.0, vmax=2.2), "speed (m/s)", "time-mean speed of the forecast",
               [0, 0.5, 1.0, 1.5, 2.0]),
              (vy, cmocean.cm.balance, dict(norm=TwoSlopeNorm(0, -0.4, 0.4)), "cross-flow (m/s)", "cross-channel velocity",
               [-0.4, -0.2, 0, 0.2, 0.4]),
              (err, cmocean.cm.balance, dict(norm=TwoSlopeNorm(0, -8, 8)), "error (\u00b0)",
               "forecast error of the flow direction (one ensemble member)", [-8, -4, 0, 4, 8])]
    for r, (Z, cmap, kw, clab, title, cticks) in enumerate(panels):
        y0 = 0.42 + (2 - r) * (ha + 0.26)
        ax = fig.add_axes([0.48 / S.FULL, y0 / H, wa / S.FULL, ha / H])
        im = ax.pcolormesh(xg, yg, Z.T, cmap=cmap, shading="gouraud", rasterized=True, **kw)
        if r == 0:
            sp_ = np.where(dry, np.nan, np.hypot(VX, VY))
            lw_ = 0.12 + 0.55 * np.nan_to_num(sp_.T) / np.nanmax(sp_)
            ax.streamplot(xg, yg, np.where(dry, np.nan, VX).T, np.where(dry, np.nan, VY).T, color="#1f2328",
                          linewidth=lw_, density=(1.3, 0.5), arrowsize=0.5, zorder=3)
        for P in piers:
            ax.add_patch(Polygon(P, closed=True, fc=S.PIER, ec="white", lw=0.4, zorder=5))
        for xb, c in ((reach.s_b1, 0.0), (reach.s_b2, reach.off_L * reach.L)):
            ax.annotate("", xy=(xb - 22, c - reach.width / 2), xytext=(xb - 22, c + reach.width / 2),
                        arrowprops=dict(arrowstyle="|-|", color=S.INK, lw=0.7, mutation_scale=2.2, shrinkA=0,
                                        shrinkB=0), zorder=6)
        ax.set_xlim(*xl)
        ax.set_ylim(*yl)
        ax.set_aspect("equal")
        ax.set_yticks([-100, 0, 100])
        if r < 2:
            ax.set_xticklabels([])
        else:
            ax.set_xlabel("distance along the reach (m)")
        if r == 1:
            ax.set_ylabel("across the reach (m)")
        ax.text(0.0, 1.03, f"({'abc'[r]})  {title}", transform=ax.transAxes, fontsize=7.6, va="bottom")
        if r == 0:
            ax.text(reach.s_b1 - 30, 0, "navigable\nspan", fontsize=6.3, ha="right", va="center", color=S.INK, zorder=7,
                    bbox=dict(fc="white", ec="none", alpha=1.0, pad=0.6))
        cax = fig.add_axes([(0.48 + wa + 0.08) / S.FULL, y0 / H, 0.07 / S.FULL, ha / H])
        cb = fig.colorbar(im, cax=cax, ticks=cticks)
        cb.outline.set_linewidth(0.3)
        cb.ax.tick_params(labelsize=6.5, length=1.6, pad=1)
        cb.set_label(clab, fontsize=6.8, labelpad=2)
    S.save(fig, out, "fig_flow")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--out", default=str(ROOT / "paper_jmse/figs"))
    a = ap.parse_args()
    jobs = dict(problem=fig_problem, site=fig_site, flow=fig_flow, mechanism=fig_mechanism, envelope=fig_envelope,
                bench=fig_bench, limits=fig_limits)
    for k, f in jobs.items():
        if a.names and k not in a.names:
            continue
        f(Path(a.out))
        print("wrote", k)


if __name__ == "__main__":
    main()
