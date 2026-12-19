"""Manuscript figures, third design (visual identity in figid.py; 3D scenes rendered by Blender from
experiments/v2/blender/*.py with the data of scene_export.py).

  fig1   the problem: 3D view of the passage (render) + true-scale hull-occupancy envelopes + clearance per passage
Usage: python experiments/v2/figures_v3.py [names] [--out paper_jmse/figs]
Renders: results/v2_local/renders/fig1_hero.png (blender -b -P experiments/v2/blender/scene_fig1.py -- ... final)
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))
import figid as S  # noqa: E402

FD = ROOT / "results/v2_local/figdata"
RD = ROOT / "results/v2_local/renders"


def _rgba_on_white(path, crop=None):
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    if crop:
        w, h = im.size
        im = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    bg = Image.new("RGB", im.size, "white")
    bg.paste(im, mask=im.split()[3])
    return np.asarray(bg)


def _bare(ax):
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)


def _plan_geometry(ax, piers, xb2):
    from matplotlib.patches import Polygon
    for P in piers:
        P = np.asarray(P, float)
        if np.ptp(P[:, 0]) > 15:                     # main piers (simulation footprint)
            ax.add_patch(Polygon(P, closed=True, fc=S.PIER, ec="none", zorder=6))
        else:                                        # closed spans
            ax.add_patch(Polygon(P, closed=True, fc="#d5dadd", ec="none", zorder=1))


# ------------------------------------------------------------------------------------------ Figure 1
def fig1(out):
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    S.setup()
    d = np.load(FD / "scene3d.npz")
    L, B, xb2, U = [float(v) for v in d["meta"]]
    import os
    hname = os.environ.get("FIG1_HERO", "fig1_hero")
    hero = _rgba_on_white(RD / f"{hname}.png", crop=(0.02, 0.0, 0.92, 1.0))
    anc = json.loads((RD / f"{hname}_anchors.json").read_text())["anchors"]
    W = S.FULL
    h_hero = W * hero.shape[0] / hero.shape[1]
    h_low = 1.8
    H = h_hero + h_low + 0.12
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, (h_low + 0.12) / H, 1, h_hero / H])
    ax.imshow(hero, interpolation="lanczos")
    _bare(ax)

    def lab(key, text, dx=0.0, dy=0.0, **kw):
        x, y = anc[key]
        x = (x - 0.02) / 0.90                         # anchors refer to the uncropped render
        ax.text(x * hero.shape[1] + dx, y * hero.shape[0] + dy, text, fontsize=9, color=S.INK, **kw)

    lab("B1", "B1", dx=0, dy=-70, ha="center", va="bottom")
    lab("B2", "B2", dx=0, dy=-60, ha="center", va="bottom")
    S.letter(fig, "a", 0.004, 1.0)

    # (b) true-scale plan of the passage: hull occupancy of the tracked plan and of RCP
    ox, oy = d["ox"], d["oy"]
    xl, yl = (-125.0, 435.0), (-42.0, 100.0)
    wb = 0.64
    hb = wb * W * (yl[1] - yl[0]) / (xl[1] - xl[0])
    axb = fig.add_axes([0.035, (0.32 + (h_low - 0.32 - hb) * 0.45) / H, wb, hb / H])
    occ_r, occ_v = d["RCP_occ"], d["V1_occ"]
    blues = ListedColormap([S.RCP_PALE, S.RCP_LIGHT, S.RCP_MID])
    axb.contourf(ox, oy, occ_r, levels=[0.05, 0.5, 0.95, 1.01], cmap=blues, zorder=2, antialiased=True)
    axb.contour(ox, oy, occ_v, levels=[0.05], colors=[S.TRACKED], linewidths=0.9, linestyles=[(0, (3, 1.6))], zorder=4)
    _plan_geometry(axb, d["piers"], xb2)
    cp = _contact_points(d)
    axb.scatter(cp[:, 0], cp[:, 1], s=9, color=S.ACCENT, lw=0, zorder=7)
    pl = d["RCP_plan"]
    axb.plot(pl[:, 0], pl[:, 1], color=S.RCP, lw=0.7, zorder=5)
    axb.set_xlim(*xl)
    axb.set_ylim(*yl)
    axb.set_aspect("equal")
    _bare(axb)
    axb.plot([xl[0] + 8, xl[0] + 58], [yl[1] - 12] * 2, color=S.INK, lw=1.0, solid_capstyle="butt")
    axb.text(xl[0] + 33, yl[1] - 9, "50 m", fontsize=8, ha="center", va="bottom", color=S.INK)
    for xb, yc, t in ((0.0, 0.0, "B1"), (xb2, 52.5, "B2")):
        axb.text(xb, yl[1] - 2, t, fontsize=8.5, ha="center", va="top", color=S.INK2)
    axb.text(205, -30, "RCP", fontsize=8.5, color=S.RCP, ha="left", va="center", fontweight="bold")
    axb.text(125, 62, "tracked plan", fontsize=8.5, color=S.TRACKED, ha="right", va="center")
    S.letter(fig, "b", 0.004, (0.07 + h_low * 0.98) / H)

    # (c) minimum hull-obstacle clearance of every passage
    axc = fig.add_axes([0.745, 0.36 / H, 0.2, (h_low - 0.62) / H])
    rng = np.random.default_rng(3)
    rows = [("V1", "tracked plan", S.TRACKED), ("LQG", "LQG", S.COMP), ("RCP", "RCP", S.RCP)]
    for i, (m, name, c) in enumerate(rows):
        clr = d[f"{m}_clr"]
        con = d[f"{m}_contact"]
        y = i + rng.uniform(-0.26, 0.26, len(clr))
        axc.scatter(np.where(con, 0.0, clr), y, s=7, color=np.where(con, S.ACCENT, c).tolist(), lw=0, alpha=0.9,
                    zorder=3)
        axc.text(8.6, i, f"{int(con.sum())}", fontsize=8.5, color=S.ACCENT if con.sum() else S.INK3, ha="right",
                 va="center", clip_on=False)
    axc.set_yticks(range(3))
    axc.set_yticklabels([r[1] for r in rows])
    axc.tick_params(axis="y", length=0)
    axc.spines["left"].set_visible(False)
    axc.axvline(0, color=S.INK3, lw=0.6, zorder=1)
    axc.set_xlim(-0.4, 7.6)
    axc.set_xticks([0, 2, 4, 6])
    axc.set_xlabel("minimum clearance (m)")
    axc.text(8.6, 2.55, "contacts", fontsize=8, color=S.INK2, ha="right", va="bottom", clip_on=False)
    S.letter(fig, "c", 0.712, (0.07 + h_low * 0.98) / H)
    S.save(fig, out, "fig1", tight=False)
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Figure 5 (benchmark)
def _bench_gains():
    from paper_tables import load, runs_by
    from paper_figures import rhce_q05
    scene = lambda c: (c["vessel"], float(c["D_L"]), float(c["Uc_U"]))  # noqa: E731
    R = runs_by(load("rcp_bench") + load("rcp_info_bench"), scene)
    scenes = sorted((s for s in R["RCP"] if s != ("gms", 2.0, 0.8)), key=lambda s: (s[0] != "gms", s[1], s[2]))
    rh = rhce_q05()
    out = {}
    for m in ["LQG", "CC-LQG", "RH-CE", "HFB", "V1", "POL", "POL0"]:
        rows = []
        for s in scenes:
            if m == "RH-CE":
                if s in rh:
                    rows.append((s, rh[s][0] - rh[s][1]))
                continue
            ks = sorted(set(R["RCP"][s]) & set(R[m][s]))
            q = lambda mm: float(np.percentile([R[mm][s][k][1] for k in ks], 5))  # noqa: E731
            rows.append((s, q("RCP") - q(m)))
        out[m] = rows
    return scenes, out


def fig5(out):
    import matplotlib.pyplot as plt
    S.setup()
    scenes, G = _bench_gains()
    comps = ["LQG", "CC-LQG", "RH-CE", "HFB"]
    fig = plt.figure(figsize=(S.TEXT, 2.6))
    ax = fig.add_axes([0.135, 0.105, 0.7, 0.7])
    ax.axhspan(-0.05, 0.05, color=S.GUIDE, lw=0, zorder=0)
    ax.axhline(0, color=S.INK3, lw=0.6, zorder=1)
    for j, m in enumerate(comps):
        v = np.array([g for _, g in G[m]])
        ves = np.array([s[0] for s, _ in G[m]])
        o = np.argsort(v)
        # beeswarm-like offsets: alternate sides within bins of 0.6 m
        off = np.zeros(len(v))
        for b in np.unique(np.floor(v / 0.6)):
            idx = [i for i in o if np.floor(v[i] / 0.6) == b]
            for r, i in enumerate(idx):
                off[i] = (r // 2 + (r % 2) * 0.5) * 0.085 * (1 if r % 2 == 0 else -1)
        for i in range(len(v)):
            up = v[i] > 0.05
            c = S.RCP if up else (S.COMP if v[i] < -0.05 else S.INK3)
            ax.scatter(j + off[i], v[i], s=20, marker="o", facecolor=c if ves[i] == "gms" else "white",
                       edgecolor=c, linewidth=0.9, zorder=3)
        med = np.median(v)
        ax.plot([j - 0.28, j + 0.28], [med, med], color=S.INK, lw=1.2, zorder=4, solid_capstyle="butt")
        hi, lo = int(np.sum(v > 0.05)), int(np.sum(v < -0.05))
        ax.text(j, 14.6, f"{hi} : {lo}", ha="center", va="bottom", fontsize=8.5, color=S.INK)
    ax.set_xticks(range(len(comps)))
    ax.set_xticklabels(["LQG", "CC-LQG", "RH-CE$^*$", "HFB"])
    ax.tick_params(axis="x", length=0)
    ax.spines["bottom"].set_visible(False)
    ax.set_xlim(-0.55, len(comps) - 0.45)
    ax.set_ylim(-5.0, 14.5)
    ax.set_yticks([-4, 0, 4, 8, 12])
    ax.set_ylabel("RCP minus competitor,\n5% clearance quantile (m)")
    fig.text(0.135, 0.895, "scenes with RCP higher : lower", ha="left", va="bottom", fontsize=8, color=S.INK2)
    # key, right of the axes
    for yk, fc, lab in ((0.3, S.INK3, "GMS"), (0.21, "white", "KVLCC2")):
        fig.add_artist(plt.Line2D([0.862], [yk], marker="o", ms=4.6, mfc=fc, mec=S.INK3, mew=0.9, ls="",
                                  transform=fig.transFigure))
        fig.text(0.88, yk, lab, fontsize=8, va="center", color=S.INK2)
    S.save(fig, out, "fig5", tight=False)
    plt.close(fig)


def figA_bench(out):
    """Appendix: the full scene-by-navigator matrix of RCP's gain in the 5 % clearance quantile."""
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    S.setup()
    scenes, G = _bench_gains()
    navs = ["LQG", "CC-LQG", "RH-CE", "HFB", "V1", "POL", "POL0"]
    M = np.full((len(scenes), len(navs)), np.nan)
    for j, m in enumerate(navs):
        for s, g in G[m]:
            M[scenes.index(s), j] = g
    fig = plt.figure(figsize=(S.TEXT, 4.1))
    ax = fig.add_axes([0.2, 0.05, 0.6, 0.86])
    norm = TwoSlopeNorm(vcenter=0.0, vmin=-6.0, vmax=6.0)
    im = ax.imshow(np.ma.masked_invalid(M), aspect="auto", cmap=S.DIVERGE.reversed(), norm=norm,
                   interpolation="nearest")
    for i in range(len(scenes)):
        for j in range(len(navs)):
            if np.isnan(M[i, j]):
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fc="white", ec="none"))
    ax.set_xticks(range(len(navs)))
    ax.set_xticklabels(navs)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    fmt = lambda v: "0.0" if abs(v) < 1e-9 else f"{v:+.1f}".replace("-", "\u2212")  # noqa: E731
    ax.set_yticks(range(len(scenes)))
    ax.set_yticklabels([f"{'GMS' if s[0] == 'gms' else 'KVLCC2'}  {int(s[1])}L  {fmt(s[2])}" for s in scenes],
                       fontsize=8)
    for sp in ax.spines.values():
        sp.set_visible(False)
    for y in np.arange(-0.5, len(scenes), 1):
        ax.axhline(y, color="white", lw=0.6)
    for x in np.arange(-0.5, len(navs), 1):
        ax.axvline(x, color="white", lw=0.6)
    ax.axhline(10.5, color=S.INK, lw=0.8)
    cax = fig.add_axes([0.84, 0.3, 0.02, 0.4])
    cb = fig.colorbar(im, cax=cax, ticks=[-6, -3, 0, 3, 6], extend="both")
    cb.outline.set_linewidth(0.3)
    cb.set_label("RCP minus navigator (m)", fontsize=8.5)
    S.save(fig, out, "figA_bench")
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Figure 6 (envelope)
def fig6(out):
    import matplotlib.pyplot as plt
    import pandas as pd
    from envelope_ci import crossing
    from envelope_summary import envelope as env_cross
    from scipy.stats import beta as Beta
    S.setup()
    LEV = 0.05
    E = pd.read_csv(ROOT / "results/v2/info_summary/C_envelope.csv")
    E = E[E.width_B == 4.0]
    cf = pd.read_csv(ROOT / "manuscript/evidence/envelope_D3.csv")
    pred = {k: env_cross(g.sort_values("Uc_U").Uc_U.to_numpy(), g.sort_values("Uc_U").p.to_numpy(), LEV)
            for k, g in cf.groupby("design")}
    rng = np.random.default_rng(1)
    pt, ci = {}, {}
    for m, g in E.groupby("method"):
        g = g.sort_values("Uc_U")
        u, f, n = g.Uc_U.to_numpy(), g.fail.to_numpy(), g.n.to_numpy()
        pt[m] = crossing(u, f / n, LEV)
        P = rng.beta(f[None, :] + 0.5, n[None, :] - f[None, :] + 0.5, size=(20000, len(u)))
        ci[m] = np.percentile([crossing(u, q, LEV) for q in P], [2.5, 97.5])
    Ush = 2.777
    rows = [("RCP", "RCP", S.RCP, 1.0), ("FUS-RCP", "FUS-RCP", S.VARIANT, 0.0), ("HIST-RCP", "HIST-RCP", S.VARIANT, 0.0),
            (None, None, None, 0.6), ("HFB", "HFB", S.COMP, 0.0), ("RH-CE", "RH-CE$^*$", S.COMP, 0.0),
            ("CC-LQG", "CC-LQG", S.COMP, 0.0), ("LQG", "LQG", S.COMP, 0.0), (None, None, None, 0.6),
            ("POL", "POL", S.BASE, 0.0), ("POL0", "POL0", S.BASE, 0.0)]
    fig = plt.figure(figsize=(S.FULL, 2.75))
    ax = fig.add_axes([0.085, 0.24, 0.5, 0.64])
    y = 0.0
    ticks, labs = [], []
    lo_x = 0.5
    for m, name, c, gap in rows:
        if m is None:
            y += gap
            continue
        y += 1.0
        lwid = 0.5 if m == "RCP" else 0.34
        ax.barh(y, pt[m] - lo_x, left=lo_x, height=lwid, color=c, alpha=1.0 if m == "RCP" else 0.55, lw=0,
                zorder=2)
        lo, hi = ci[m]
        cens = lo <= 0.5 + 1e-9
        ax.plot([max(lo, lo_x), hi], [y, y], color=S.INK if m == "RCP" else S.INK2, lw=1.0, zorder=3,
                solid_capstyle="butt")
        ax.plot([hi, hi], [y - 0.16, y + 0.16], color=S.INK if m == "RCP" else S.INK2, lw=1.0, zorder=3)
        if not cens:
            ax.plot([lo, lo], [y - 0.16, y + 0.16], color=S.INK if m == "RCP" else S.INK2, lw=1.0, zorder=3)
        if m in pred and np.isfinite(pred[m]):
            ax.plot(pred[m], y, marker="d", ms=5.0, mfc="white", mec=S.INK, mew=0.9, zorder=4, ls="")
        ticks.append(y)
        labs.append(name)
    ax.fill_betweenx([0.45, ticks[-1] + 0.55], *ci["RCP"], color=S.RCP_PALE, lw=0, zorder=0)
    ax.set_ylim(ticks[-1] + 1.6, 0.45)
    ax.set_yticks(ticks)
    ax.set_yticklabels(labs)
    for tl, (m, _, c, _) in zip(ax.get_yticklabels(), [r for r in rows if r[0]]):
        tl.set_fontweight("bold" if m == "RCP" else "normal")
        tl.set_color(S.RCP if m == "RCP" else S.INK)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlim(lo_x, 0.9)
    ax.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9])
    ax.set_xlabel("strongest following current with at most 5 % failures, $U_c/U$")
    sec = ax.secondary_xaxis("top", functions=(lambda v: v * Ush, lambda v: v / Ush))
    sec.set_xticks([1.4, 1.6, 1.8, 2.0, 2.2, 2.4])
    sec.set_xlabel("m/s", fontsize=8.5, labelpad=2)
    sec.tick_params(labelsize=8)
    ax.plot([0.615], [ticks[-1] + 1.15], marker="d", ms=5.0, mfc="white", mec=S.INK, mew=0.9, ls="", clip_on=False)
    ax.text(0.623, ticks[-1] + 1.15, "closed-form prediction", fontsize=8, va="center", color=S.INK2, clip_on=False)
    ax.plot([0.775, 0.81], [ticks[-1] + 1.15] * 2, color=S.INK2, lw=1.0, clip_on=False)
    ax.text(0.817, ticks[-1] + 1.15, "95 % interval", fontsize=8, va="center", color=S.INK2, clip_on=False)
    S.letter(fig, "a", 0.004, 0.985)

    # (b) failure rate against the current: RCP and the four competitors
    axb = fig.add_axes([0.68, 0.24, 0.3, 0.64])
    axb.axhline(5, color=S.INK3, lw=0.7, ls=(0, (3, 2)), zorder=1)
    for m in ["LQG", "CC-LQG", "HFB", "RH-CE"]:
        g = E[E.method == m].sort_values("Uc_U")
        p = 100 * g.fail.to_numpy() / g.n.to_numpy()
        axb.plot(g.Uc_U, p, color=S.COMP, lw=0.9, ls=(0, (4, 2)) if m == "RH-CE" else "-", zorder=2, alpha=0.9)
    g = E[E.method == "RCP"].sort_values("Uc_U")
    u, f, n = g.Uc_U.to_numpy(), g.fail.to_numpy(), g.n.to_numpy()
    lo = 100 * np.where(f > 0, Beta.ppf(0.025, f, n - f + 1), 0.0)
    hi = 100 * Beta.ppf(0.975, f + 1, n - f)
    axb.fill_between(u, lo, hi, color=S.RCP_LIGHT, lw=0, alpha=0.7, zorder=2)
    axb.plot(u, 100 * f / n, color=S.RCP, lw=1.9, zorder=3, marker="o", ms=3.2)
    axb.set_xlim(0.48, 0.97)
    axb.set_ylim(-1, 52)
    axb.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9])
    axb.set_yticks([0, 5, 20, 40])
    axb.set_xlabel("following current $U_c/U$")
    axb.set_ylabel("failed passages (%)")
    axb.text(0.905, 9.5, "RCP", color=S.RCP, fontsize=8.5, fontweight="bold", ha="left", va="center")
    axb.text(0.765, 34, "four\ncompetitors", color=S.INK2, fontsize=8.5, ha="right", va="center", linespacing=1.1)
    S.letter(fig, "b", 0.625, 0.985)
    S.save(fig, out, "fig6")
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Figure 8 (limits)
def _limit_series(path, vessel, D=3.0):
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
        rows.append(dict(uc=float(nm.split("_U")[1].split("_")[0]), bound=cur["B_inf"], rcp=cur["m_zd"],
                         nores=cur["m_noreserve"], hist=his["m_zd"] if his else np.nan,
                         h2=lqg[0] if lqg else np.nan))
    return sorted(rows, key=lambda q: q["uc"])


def fig8(out):
    import matplotlib.pyplot as plt
    S.setup()
    T = ROOT / "results/v2_local/theory"
    fig = plt.figure(figsize=(S.FULL, 2.55))
    panels = [(_limit_series(T / "gms.json", "gms"), "inland vessel (GMS)", [-0.3, 0, 0.3, 0.6, 0.9], (-6.0, 13.5),
               [-5, 0, 5, 10]),
              (_limit_series(T / "kvlcc2.json", "kvlcc2"), "tanker (KVLCC2)", [-0.3, 0, 0.4, 0.8], (18.0, 54.0),
               [20, 30, 40, 50])]
    for p, (rows, title, xt, yl, yt) in enumerate(panels):
        ax = fig.add_axes([0.075 + p * 0.47, 0.19, 0.33, 0.7])
        u = np.array([q["uc"] for q in rows])
        get = lambda k: np.array([q[k] for q in rows])  # noqa: E731
        bnd, rcp, hist, h2 = get("bound"), get("rcp"), get("hist"), get("h2")
        if yl[0] < 0:
            ax.axhspan(yl[0], 0, color="#f1f1ef", lw=0, zorder=0)
            ax.axhline(0, color=S.INK3, lw=0.6, zorder=1)
        ax.fill_between(u, rcp, bnd, color=S.RCP_LIGHT, lw=0, alpha=0.8, zorder=2)
        ax.plot(u, bnd, color=S.INK, lw=0.9, zorder=4)
        ax.plot(u, rcp, color=S.RCP, lw=1.9, zorder=5)
        ax.plot(u, hist, color=S.VARIANT, lw=1.1, ls=(0, (4, 2)), zorder=3)
        ax.plot(u, h2, color=S.COMP, lw=1.1, zorder=3)
        xe = u[-1]
        dx = 0.03 * (xt[-1] - xt[0])
        labs = [(bnd[-1], "bound", S.INK), (rcp[-1], "RCP", S.RCP), (hist[-1], "HIST-RCP", S.VARIANT),
                (h2[-1], "H2", S.COMP)]
        labs.sort(key=lambda q: -q[0])
        span = yl[1] - yl[0]
        last = None
        for yv, t, c in labs:
            yy = yv if last is None else min(yv, last - 0.075 * span)
            ax.text(xe + dx, yy, t, color=c, fontsize=8.5, va="center", ha="left",
                    fontweight="bold" if t == "RCP" else "normal")
            last = yy
        ax.set_xlim(xt[0] - 0.05, xe + 0.02)
        ax.set_ylim(*yl)
        ax.set_yticks(yt)
        ax.set_xticks(xt)
        ax.set_xlabel("current $U_c/U$")
        if p == 0:
            ax.set_ylabel("risk-calibrated clearance (m)")
        ax.text(0.0, 1.03, title, transform=ax.transAxes, fontsize=8.5, color=S.INK, va="bottom")
        S.letter(fig, "ab"[p], 0.004 + p * 0.47, 0.985)
    S.save(fig, out, "fig8")
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Figure 4 (concept)
def fig4(out):
    """The RCP concept: the final Blender render of scene_fig4.py with two bridge labels and a three-entry key."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    import os
    S.setup()
    hname = os.environ.get("FIG4_HERO", "fig4_concept")
    crop = (0.0, 0.04, 1.0, 0.9)
    img = _rgba_on_white(RD / f"{hname}.png", crop=crop)
    anc = json.loads((RD / f"{hname}_anchors.json").read_text())["anchors"]
    h, w = img.shape[:2]
    a = img[..., :3].astype(float)
    # swatch colours sampled from the render on a vertical line between the ship and B2
    col = a[:, int(0.62 * w), :]
    blue = np.where(col[:, 2] - col[:, 0] > 60)[0]
    c_rcp = np.median(col[blue], axis=0) / 255.0
    c_trk = a[blue.min() - int(0.03 * h), int(0.62 * w)] / 255.0
    W = S.FULL
    fig = plt.figure(figsize=(W, W * h / w))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(img, interpolation="lanczos")
    _bare(ax)

    def frac(x, y):                                # render fraction (y down) -> axes fraction (y up)
        return x, 1.0 - (y - crop[1]) / (crop[3] - crop[1])

    x, y = anc["B2"]
    ax.text(*frac(x, y - 0.072), "B2", transform=ax.transAxes, fontsize=9, ha="left", va="center", color=S.INK)
    ax.text(*frac(0.138, 0.472), "B1", transform=ax.transAxes, fontsize=9, ha="right", va="center", color=S.INK)
    # key in the faded sky between the bridges
    kx, ky, dy, sw, sh = 0.262, 0.915, 0.096, 0.034, 0.047
    tr = ax.transAxes
    ax.add_patch(Rectangle((kx, ky - sh / 2), sw, sh, transform=tr, fc=c_rcp, ec="none"))
    ax.text(kx + sw + 0.012, ky, r"$\pm2\sigma$ with RCP's feedback", transform=tr, fontsize=8.5, va="center",
            color=S.INK)
    y2 = ky - dy
    ax.add_patch(Rectangle((kx, y2 - sh / 2), sw, sh, transform=tr, fc=c_trk, ec="none"))
    for yy in (y2 - sh / 2, y2 + sh / 2):
        ax.plot([kx, kx + sw], [yy, yy], transform=tr, color=S.INK, lw=0.6, ls=(0, (2.2, 1.4)))
    ax.text(kx + sw + 0.012, y2, r"$\pm2\sigma$ under tracking alone", transform=tr, fontsize=8.5, va="center",
            color=S.INK)
    y3 = ky - 2 * dy
    ax.annotate("", xy=(kx + sw / 2, y3 + sh * 0.65), xytext=(kx + sw / 2, y3 - sh * 0.65), xycoords=tr,
                arrowprops=dict(arrowstyle="-|>", color=S.INK, lw=0.9, mutation_scale=6, shrinkA=0, shrinkB=0))
    ax.text(kx + sw + 0.012, y3, r"current error at the stations ($\times$100)", transform=tr, fontsize=8.5,
            va="center", color=S.INK)
    S.save(fig, out, "fig4", tight=False)
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Figure 7 (policy anatomy)
def fig7(out):
    """Information, drift, feedback weights and closed-form dispersion of the realisation and policy of Figure 4."""
    import matplotlib.pyplot as plt
    S.setup()
    d = np.load(FD / "scene3d.npz")
    pol = np.load(FD / "policy.npz", allow_pickle=True)
    L, B, xb2, U = [float(v) for v in d["meta"]]
    xg = d["xg"]
    b2 = xb2 / L
    xl = (-1.5, 4.0)
    s_pol = d["sd_s"] / L
    k_act = int(np.argmin(np.abs(s_pol[:-1] - (b2 - 0.5))))
    x_act = float(s_pol[k_act])
    st = pol["st"][1::2]
    xm = s_pol[st]
    g_r = np.degrees(pol["L_rcp"][k_act, 1::2])        # RCP's deployed feedback (the simulated policy)
    g_h = np.degrees(pol["L_lqg"][k_act, 1::2])        # H2 design with the tracking weights on RCP's plan
    used = np.abs(g_r) > 1e-9                          # stations whose measured means enter the correction
    keep = xm < x_act
    x_used = float(xm[used].max())
    fig = plt.figure(figsize=(S.FULL, 3.9))
    hs = [0.15, 0.15, 0.17, 0.17]
    gaps = 0.055
    axs = []
    y = 0.95
    for hh in hs:
        y -= hh
        axs.append(fig.add_axes([0.11, y, 0.8, hh]))
        y -= gaps
    # (a) information: cross-channel current error at the ship, stations measured before the correction
    ax = axs[0]
    wn = d["hero_RCP_wn"]
    xx = xg / L
    ax.axvspan(xl[0], x_used, color=S.GUIDE, lw=0, zorder=0)
    ax.axhline(0, color=S.INK3, lw=0.5)
    ax.plot(xx, wn, color=S.INK, lw=1.0, zorder=3)
    xs_st = xm[used & (xm >= xl[0])]
    ax.plot(xs_st, np.interp(xs_st, xx, wn), "o", ms=2.6, color=S.INK, zorder=4)
    ax.set_ylabel("$w_n$ (m/s)")
    ax.set_ylim(-0.25, 0.4)
    ax.set_yticks([-0.2, 0, 0.2])
    # (b) drift: deviation of each navigator from its own plan in the same realisation
    ax = axs[1]
    ax.axhline(0, color=S.INK3, lw=0.5)
    for m, c, lw_ in (("V1", S.TRACKED, 1.1), ("RCP", S.RCP, 1.9)):
        pl = d[f"{m}_plan"]
        dev = d[f"hero_{m}_y"] - np.interp(xg, pl[:, 0], pl[:, 1])
        ax.plot(xx, dev, color=c, lw=lw_)
        i = np.nanargmin(np.abs(xx - 3.95))
        ax.text(4.04, dev[i] + (2.2 if m == "V1" else -2.2), "tracked plan" if m == "V1" else "RCP", color=c,
                fontsize=8.5, va="center",
                fontweight="bold" if m == "RCP" else "normal", clip_on=False)
    ax.set_ylabel("drift (m)")
    ax.set_ylim(-2, 19)
    ax.set_yticks([0, 10])
    # (c) feedback weights of the correction applied at x_act
    ax = axs[2]
    ax.axhline(0, color=S.INK3, lw=0.5)
    ax.vlines(xm[keep], 0, g_r[keep], color=S.RCP, lw=1.5, zorder=3)
    ax.plot(xm[keep], g_h[keep], "s", ms=2.8, mfc="white", mec=S.COMP, mew=0.8, zorder=4)
    ax.set_ylabel("weight\n(° per m/s)")
    ax.set_ylim(-22, 34)
    ax.set_yticks([-20, 0, 20])
    ax.text(3.3, 22, "RCP", color=S.RCP, fontsize=8.5, fontweight="bold", va="center")
    ax.plot([3.25], [6], "s", ms=2.8, mfc="white", mec=S.COMP, mew=0.8)
    ax.text(3.3, 6, "H2", color=S.INK2, fontsize=8.5, va="center")
    # (d) closed-form standard deviation of the lateral offset on RCP's plan
    ax = axs[3]
    for nm, c, lw_, lab in (("sd_v1", S.TRACKED, 1.1, "tracking"), ("sd_lqg", S.COMP, 1.1, "H2"),
                            ("sd_rcp", S.RCP, 1.9, "RCP")):
        ax.plot(d["sd_s"] / L, d[nm], color=c, lw=lw_)
        dyl = {"tracking": 0.0, "H2": -0.75, "RCP": 0.45}[lab]
        ax.text(4.04, float(np.interp(4.0, d["sd_s"] / L, d[nm])) + dyl, lab, color=c, fontsize=8.5, va="center",
                fontweight="bold" if lab == "RCP" else "normal", clip_on=False)
    ax.set_ylabel("$\\sigma_n$ (m)")
    ax.set_ylim(0, 10.5)
    ax.set_yticks([0, 5, 10])
    ax.set_xlabel("distance from the first bridge axis (ship lengths)")
    for i, ax in enumerate(axs):
        ax.set_xlim(*xl)
        for xb in (0.0, b2):
            ax.axvline(xb, color=S.INK3, lw=0.6, ls=(0, (1, 1.5)), zorder=1)
        ax.axvline(x_act, color=S.INK2, lw=0.8, ls=(0, (3, 2)), zorder=1) if i < 3 else None
        if i < 3:
            ax.set_xticklabels([])
        S.letter(fig, "abcd"[i], 0.004, ax.get_position().y1 + 0.03)
    axs[0].text(0.0, 0.42, "B1", ha="center", va="bottom", fontsize=8.5, color=S.INK2, clip_on=False)
    axs[0].text(b2, 0.42, "B2", ha="center", va="bottom", fontsize=8.5, color=S.INK2, clip_on=False)
    axs[0].text(x_act, 0.42, "correction", ha="center", va="bottom", fontsize=8.5, color=S.INK2, clip_on=False)
    S.save(fig, out, "fig7")
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Figure 2 (site)
def fig2(out):
    """Chart of the St. Louis reach and the survey-to-survey direction errors at the Poplar Street bridge.

    Measured and interpolated values are drawn apart: the cross-sections measured by the later survey are drawn
    along their actual ADCP tracks in full colour (each smoothed across the channel as in the error model, 15 m),
    the linear interpolation between them is muted. Vectors: measured minus predicted velocity on the tracks.
    Context: bed-elevation contours of the May 2024 USGS multibeam survey and the Poplar Street piers.

    The site arrays are (north, east) while the path frame treats them as (x, y), so +n points to the right of the
    direction of travel on the chart. The maps are drawn with n increasing to the left and s downwards: a proper
    rotation of the chart (by the bearing of the sailing line), not a mirror image. Colour: positive where the
    measured flow is turned anticlockwise from the predicted one, seen from above (as Figure 3)."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, ConnectionPatch, Rectangle
    from matplotlib.colors import TwoSlopeNorm, LightSource, LinearSegmentedColormap
    import matplotlib.patheffects as pe
    from figures_maritime import _chart_layers, _draw_geom
    from bridgenav.pathref import RefPath
    from bridgenav.currents_adcp import cluster_transects
    from scipy.interpolate import RegularGridInterpolator as RGI
    S.setup()
    lay = _chart_layers()
    site = lay["site"]
    d = np.load(FD / "stl.npz", allow_pickle=True)
    bt = np.load(FD / "stl_bathy.npz")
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
    pn = np.ravel(path.to_xy(s_ref, 10.0)).astype(float) - np.ravel(path.to_xy(s_ref, 0.0)).astype(float)
    p0 = np.ravel(path.to_xy(s_ref - 5.0, 0.0)).astype(float)
    p1 = np.ravel(path.to_xy(s_ref + 5.0, 0.0)).astype(float)
    tx, ty = (p1 - p0)[1], (p1 - p0)[0]                # chart frame: x = east, y = north
    assert tx * pn[0] - ty * pn[1] < 0, "expected +n to the right of travel on the chart"
    pairs = [("2016", "2020"), ("2020", "2024"), ("2016", "2024")]
    sty = {("2016", "2020"): dict(ls="-", marker="o"), ("2020", "2024"): dict(ls=(0, (4, 1.6)), marker="s"),
           ("2016", "2024"): dict(ls=(0, (1, 1.3)), marker="^")}
    # bed elevation (May 2024 multibeam, NAVD88) in the chart frame and on the (s, n) grid of the maps
    from scipy.ndimage import gaussian_filter
    zm = np.isfinite(bt["Z"])
    num = gaussian_filter(np.where(zm, bt["Z"], 0.0), 5.0)
    den = gaussian_filter(zm.astype(float), 5.0)
    Zs = np.where(zm & (den > 0.3), num / np.maximum(den, 1e-9), np.nan)
    zr = RGI((bt["N"] - site.N0, bt["E"] - site.E0), Zs, bounds_error=False, fill_value=np.nan)
    sf = np.arange(sg.min(), sg.max() + 0.1, 2.5)
    nf = np.arange(ng.min(), ng.max() + 0.1, 2.5)
    SS, NN = np.meshgrid(sf, nf, indexing="ij")
    xs_, ys_ = path.to_xy(SS.ravel(), NN.ravel())
    Zsn = zr(np.c_[np.asarray(xs_, float), np.asarray(ys_, float)]).reshape(SS.shape)
    W, H = S.FULL, 2.66
    fig = plt.figure(figsize=(W, H))
    I = lambda x, y, w, h: [x / W, y / H, w / W, h / H]  # noqa: E731
    # ---------------------------------------------------------------- (a) chart
    ca_w, ca_h = 1.55, 2.42
    ax = fig.add_axes(I(0.02, 0.06, ca_w, ca_h))
    north = np.array([P[:, 0].mean() for P in piers])
    y0, y1 = north.min() - 330.0, north.max() + 230.0
    xspan = (y1 - y0) * ca_w / ca_h
    xc = -60.0
    ax.add_patch(plt.Rectangle((-5e3, -5e3), 1e4, 1e4, fc=S.WATER, ec="none", zorder=0))
    # multibeam bed: depth tint (darker = deeper) with a soft hillshade, under the land
    Zb = bt["Z"]
    ls_ = LightSource(azdeg=315, altdeg=40)
    hs = ls_.hillshade(np.nan_to_num(Zb, nan=np.nanmedian(Zb)), vert_exag=2.5, dx=2.0, dy=2.0)
    tint = LinearSegmentedColormap.from_list("bed", ["#5f7f96", "#a9bfcd", "#e4ecf1"])
    zc = np.clip((Zb - 103.0) / (116.0 - 103.0), 0, 1)
    rgb = tint(zc)[..., :3] * (0.72 + 0.36 * hs[..., None])
    rgba = np.dstack([np.clip(rgb, 0, 1), np.where(np.isfinite(Zb), 1.0, 0.0)])
    eb, nb = bt["E"] - site.E0, bt["N"] - site.N0
    ax.imshow(rgba, extent=(eb[0] - 1, eb[-1] + 1, nb[0] - 1, nb[-1] + 1), origin="lower", interpolation="bilinear",
              zorder=0.5)
    _draw_geom(ax, site.land, fc=S.LAND, ec="#cfc9bd", lw=0.4, zorder=1)
    for g, nm, _ in lay["bridge"]:
        _draw_geom(ax, g, fc="#8a9297", ec="#8a9297", lw=0.8, color="#8a9297", zorder=3)
    for P in piers:
        ax.add_patch(Polygon(P[:, ::-1], closed=True, fc=S.PIER, ec=S.PIER, lw=0.3, zorder=4))
    ax.plot(sl[:, 1], sl[:, 0], color=S.INK3, lw=0.6, ls=(0, (3, 2)), zorder=2.5)
    ss = np.linspace(sg.min(), sg.max(), 25)
    edge = [path.to_xy(s, n) for s, n in [(s, ng.min()) for s in ss] + [(s, ng.max()) for s in ss[::-1]]]
    Ed = np.array([[float(np.ravel(a)[0]), float(np.ravel(b)[0])] for a, b in edge])
    # ADCP transects of the May 2024 survey inside the section
    smp24 = d["smp_2024"]
    lab24 = cluster_transects(smp24[:, 0], 25.0)
    for q in np.unique(lab24):
        m = lab24 == q
        P = smp24[m][np.argsort(smp24[m, 1])]
        xx_, yy_ = path.to_xy(P[:, 0], P[:, 1])
        ax.plot(np.asarray(yy_), np.asarray(xx_), color=S.INK, lw=0.45, alpha=0.8, zorder=4.5)
    ax.add_patch(Polygon(Ed[:, ::-1], closed=True, fc="none", ec=S.INK, lw=1.0, zorder=5))
    order = np.argsort(-north)
    cuts = sorted(np.argsort(np.diff(north[order]))[:3])
    groups, start = [], 0
    for c_ in cuts + [len(order) - 1]:
        groups.append([piers[i] for i in order[start:c_ + 1]])
        start = c_ + 1
    for nm, grp in zip(["MLK", "Eads", "Poplar St.", "MacArthur"], groups):
        Ps = np.vstack(grp)
        if nm in ("MLK", "Eads"):
            ax.text(Ps[:, 1].min() - 60, Ps[:, 0].mean(), nm, fontsize=8, color=S.INK, va="center", ha="right",
                    zorder=6)
        else:
            ax.text(Ps[:, 1].max() + 60, Ps[:, 0].mean() + (55 if nm == "Poplar St." else -10), nm, fontsize=8,
                    color=S.INK, va="center", ha="left", zorder=6)
    ax.set_xlim(xc - xspan / 2, xc + xspan / 2)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    _bare(ax)
    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_linewidth(0.6)
        sp.set_edgecolor(S.INK3)
    xl0 = xc - xspan / 2
    ax.plot([xl0 + 80, xl0 + 580], [y0 + 110] * 2, color=S.INK, lw=1.2, solid_capstyle="butt", zorder=7)
    ax.text(xl0 + 330, y0 + 150, "500 m", fontsize=8, ha="center", va="bottom", zorder=7)
    ax.annotate("N", xy=(xc + xspan / 2 - 110, y1 - 90), xytext=(xc + xspan / 2 - 110, y1 - 380), ha="center",
                va="center", fontsize=8.5, arrowprops=dict(arrowstyle="-|>", color=S.INK, lw=0.8, mutation_scale=8),
                zorder=7)
    y_lab = 0.5 * (north[order][1] + Ed[:, 0].max())
    x_lab = float(np.interp(y_lab, sl[::-1, 0], sl[::-1, 1])) - 80.0
    ax.text(x_lab, y_lab, "Mississippi", fontsize=8, color="#55718a", ha="center", va="center", style="italic",
            zorder=6, rotation=78)
    S.letter(fig, "a", 0.004, 0.985)
    # ---------------------------------------------------------------- (b)-(d) maps
    wm = 1.2
    hm = wm * (sg.max() - sg.min()) / (ng.max() - ng.min())
    xm0, gapm, ytop = 1.84, 0.075, H - 0.2
    norm = TwoSlopeNorm(vcenter=0.0, vmin=-8.0, vmax=8.0)
    cmap = S.DIVERGE
    prof, axm, im, Q, trs = {}, [], None, None, {}
    for r, (i, j) in enumerate(pairs):
        axp = fig.add_axes(I(xm0 + r * (wm + gapm), ytop - hm, wm, hm))
        ang = -np.degrees(d[f"RN_{i}_{j}"] / mean[j])          # positive: anticlockwise, seen from above
        prof[(i, j)] = ang
        im = axp.pcolormesh(ng, sg - s_ref, ang, cmap=cmap, norm=norm, shading="gouraud", rasterized=True, zorder=1)
        axp.add_patch(Rectangle((ng.min() - 50, sg.min() - s_ref - 50), np.ptp(ng) + 100, np.ptp(sg) + 100,
                                fc="white", ec="none", alpha=0.4, zorder=1.5))
        axp.contour(nf, sf - s_ref, Zsn, levels=np.arange(102.0, 121.0, 2.0), colors="#2b3237", linewidths=0.4,
                    alpha=0.55, zorder=2)
        a_ = mean[j] / mean[i]
        f_ang = RGI((sg, ng), ang, bounds_error=False)
        f_rt = RGI((sg, ng), d[f"RT_{i}_{j}"], bounds_error=False)
        f_rn = RGI((sg, ng), d[f"RN_{i}_{j}"], bounds_error=False)
        smp = d[f"smp_{j}"]
        lab = cluster_transects(smp[:, 0], 25.0)
        tr_list = []
        for q in np.unique(lab):
            m = lab == q
            sc = float(np.median(smp[m, 0]))
            if not (sg.min() <= sc <= sg.max()):
                continue
            P = smp[m][np.argsort(smp[m, 1])]
            P = P[(P[:, 1] >= ng.min()) & (P[:, 1] <= ng.max())]
            v = f_ang(np.c_[np.full(len(P), sc), P[:, 1]])
            tr_list.append((sc, P))
            axp.plot(P[:, 1], P[:, 0] - s_ref, color=S.INK2, lw=3.5, solid_capstyle="round", zorder=3)
            axp.scatter(P[:, 1], P[:, 0] - s_ref, c=v, cmap=cmap, norm=norm, s=9.5, lw=0, zorder=3.1)
            nk = np.arange(np.ceil((P[:, 1].min() + 10) / 45) * 45, P[:, 1].max() - 10, 45.0)
            sk = np.interp(nk, P[:, 1], P[:, 0])
            U_ = f_rn(np.c_[np.full(len(nk), sc), nk])
            V_ = f_rt(np.c_[np.full(len(nk), sc), nk])
            Q = axp.quiver(nk, sk - s_ref, U_, V_, angles="xy", scale_units="inches", scale=2.2, units="inches",
                           width=0.0085, headwidth=3.6, headlength=4.0, headaxislength=3.6, color=S.INK, zorder=4)
        trs[(i, j)] = tr_list
        for k_ in near:
            Pp = pier_sn[k_]
            axp.add_patch(Polygon(np.c_[Pp[:, 1], Pp[:, 0] - s_ref], closed=True, fc=S.PIER, ec="white", lw=0.4,
                                  zorder=5))
        axp.set_xlim(ng.max(), ng.min())
        axp.set_ylim(sg.max() - s_ref, sg.min() - s_ref)
        axp.set_aspect("equal")
        _bare(axp)
        for sp in axp.spines.values():
            sp.set_visible(True)
            sp.set_edgecolor(S.INK)
            sp.set_linewidth(0.8)
        # survey pair, in a box inside the map, with the line style and marker of panel (e)
        axp.text(0.035, 0.972, f"         {i}\u2013{j}", transform=axp.transAxes, fontsize=8, va="top", ha="left",
                 color=S.INK, zorder=7, bbox=dict(fc="white", ec=S.INK3, lw=0.4, pad=1.5, alpha=0.95))
        axp.plot([0.06, 0.19], [0.935, 0.935], transform=axp.transAxes, color=S.INK, lw=0.9, ls=sty[(i, j)]["ls"],
                 zorder=8, clip_on=False)
        axp.plot([0.125], [0.935], transform=axp.transAxes, color=S.INK, marker=sty[(i, j)]["marker"], ms=3.2,
                 mfc="white", mew=0.8, ls="", zorder=9, clip_on=False)
        S.letter(fig, "bcd"[r], (xm0 + r * (wm + gapm)) / W, (ytop + 0.19) / H)
        axm.append(axp)
    # north arrow and scale bar in (b)
    north_sn = np.array([np.ravel(path.to_xy(s_ref + 5.0, 0.0))[0] - np.ravel(path.to_xy(s_ref - 5.0, 0.0))[0],
                         pn[0] / np.hypot(*pn)])
    north_sn[0] /= 10.0
    b0 = axm[0]
    from matplotlib.patches import FancyArrowPatch
    # north arrow above the top-right corner of (b): display direction of north in the rotated map
    dn = np.array([-north_sn[1], -north_sn[0]])
    dn /= np.hypot(*dn)
    tail = np.array([xm0 + wm - 0.1, ytop + 0.025])
    tipn = tail + 0.14 * dn
    fig.add_artist(FancyArrowPatch(tuple(tail / [W, H]), tuple(tipn / [W, H]), transform=fig.transFigure,
                                   arrowstyle="-|>", mutation_scale=5.5, color=S.INK, lw=0.8))
    fig.text((tipn[0] - 0.05) / W, (tipn[1] - 0.03) / H, "N", fontsize=7.5, ha="right", va="center", color=S.INK)
    b0.plot([ng.max() - 20, ng.max() - 120], [sg.max() - s_ref - 16] * 2, color=S.INK, lw=1.2,
            solid_capstyle="butt", zorder=8, path_effects=[pe.withStroke(linewidth=2.6, foreground="white")])
    b0.text(ng.max() - 70, sg.max() - s_ref - 22, "100 m", fontsize=7.5, ha="center", va="bottom", zorder=8,
            path_effects=[pe.withStroke(linewidth=2.0, foreground="white")])
    # connectors from the surveyed section in (a) to (b)
    for k_, xy in ((len(Ed) - 1, (0.0, 1.0)), (len(ss) - 1, (1.0, 0.0))):
        fig.add_artist(ConnectionPatch(xyA=(Ed[k_, 1], Ed[k_, 0]), coordsA="data", axesA=ax, xyB=xy,
                                       coordsB="axes fraction", axesB=axm[0], color=S.INK3, lw=0.5, zorder=10))
    # ---------------------------------------------------------------- keys below the maps
    ky = ytop - hm - 0.3
    cax = fig.add_axes(I(xm0 + 0.45, ky, 1.6, 0.07))
    cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=[-8, -4, 0, 4, 8], extend="both",
                      extendfrac=0.06)
    cb.outline.set_linewidth(0.3)
    cb.ax.tick_params(labelsize=7.5, length=2, pad=1)
    cb.set_label("direction error (\u00b0)", fontsize=8, labelpad=2)
    kx = xm0 + 2 * (wm + gapm) + 0.02                      # under (d)
    rows_k = [ytop - hm - 0.13 - 0.15 * k for k in range(4)]
    kc = tuple(np.array(cmap(0.8)[:3]))
    fig.add_artist(plt.Line2D([(kx + 0.02) / W, (kx + 0.2) / W], [rows_k[0] / H] * 2, color=S.INK2, lw=3.5,
                              solid_capstyle="round", transform=fig.transFigure))
    fig.add_artist(plt.Line2D([(kx + 0.02) / W, (kx + 0.2) / W], [rows_k[0] / H] * 2, color=kc, lw=3.0,
                              solid_capstyle="round", transform=fig.transFigure))
    fig.text((kx + 0.27) / W, rows_k[0] / H, "measured cross-section", fontsize=7.5, color=S.INK2, va="center")
    fig.add_artist(Rectangle(((kx + 0.0) / W, (rows_k[1] - 0.04) / H), 0.22 / W, 0.08 / H,
                             fc=tuple(0.4 + 0.6 * np.array(kc)), ec="none", transform=fig.transFigure))
    fig.text((kx + 0.27) / W, rows_k[1] / H, "interpolated between", fontsize=7.5, color=S.INK2, va="center")
    qk_x = (kx + 0.01 - (xm0 + 2 * (wm + gapm))) / wm
    axm[2].quiverkey(Q, qk_x, (rows_k[2] - (ytop - hm)) / hm, 0.2, "", labelpos="E", coordinates="axes",
                     labelsep=0.03)
    fig.text((kx + 0.27) / W, rows_k[2] / H, "0.2 m/s", fontsize=7.5, color=S.INK2, va="center")
    fig.add_artist(plt.Line2D([(kx + 0.0) / W, (kx + 0.22) / W], [rows_k[3] / H] * 2, color="#2b3237", lw=0.5,
                              alpha=0.8, transform=fig.transFigure))
    fig.text((kx + 0.27) / W, rows_k[3] / H, "bed elevation, 2 m", fontsize=7.5, color=S.INK2, va="center")
    # ---------------------------------------------------------------- (e) cross-section mean and spread
    xe = xm0 + 3 * wm + 2 * gapm + 0.24
    axe = fig.add_axes(I(xe, ytop - hm, 0.78, hm))
    for xv in (-5, 5):
        axe.axvline(xv, color=S.GUIDE, lw=0.5, zorder=0)
    axe.axvline(0, color=S.INK3, lw=0.6, zorder=1)
    axe.axhspan(-6, 6, color="#e9ecee", lw=0, zorder=0)
    axe.text(-8.6, 0, "bridge", fontsize=7, color=S.INK3, va="center", ha="left")
    for k, ((i, j), ang) in enumerate(prof.items()):
        y = ang.mean(axis=1)
        axe.plot(y, sg - s_ref, color=S.INK, lw=0.9, ls=sty[(i, j)]["ls"], zorder=3)
        dz = (k - 1) * 7.0
        for sc, P in trs[(i, j)]:
            row = RGI((sg, ng), ang, bounds_error=False)(np.c_[np.full(len(ng), sc), ng])
            q1, md, q3 = np.nanpercentile(row, [25, 50, 75])
            mu = float(np.interp(sc, sg, y))
            axe.plot([q1, q3], [sc - s_ref + dz] * 2, color=S.INK, lw=0.8, zorder=4, solid_capstyle="butt")
            axe.plot([mu], [sc - s_ref + dz], marker=sty[(i, j)]["marker"], ms=3.6, mfc="white", mec=S.INK, mew=0.9,
                     ls="", zorder=5)
    axe.set_ylim(sg.max() - s_ref, sg.min() - s_ref)
    axe.set_xlim(-9, 9)
    axe.set_xticks([-5, 0, 5])
    axe.yaxis.tick_right()
    axe.yaxis.set_label_position("right")
    axe.spines["left"].set_visible(False)
    axe.spines["right"].set_visible(True)
    axe.set_ylabel("distance from the bridge (m)", labelpad=3)
    axe.set_xlabel("across-section\nmean, IQR (\u00b0)", labelpad=2, linespacing=1.1)
    S.letter(fig, "e", xe / W - 0.01, (ytop + 0.19) / H)
    S.save(fig, out, "fig2", tight=False)
    plt.close(fig)


# ------------------------------------------------------------------------------------------ Figure 3 (flow)
def fig3(out, scenario="down_050", member="m01"):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    from matplotlib.colors import TwoSlopeNorm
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
    sc3 = np.load(FD / "scene3d.npz")
    plan = sc3["RCP_plan"].copy()
    plan[:, 0] += reach.s_b1                       # benchmark plan in the reach frame (B1 at s_b1)
    xl, yl = (0.0, 1100.0), (yg.min(), yg.max())
    lm, rm = 0.55, 0.95
    wa = S.FULL - lm - rm
    ha = wa * (yl[1] - yl[0]) / (xl[1] - xl[0])
    gap = 0.3
    H = 0.3 + 3 * ha + 2 * gap + 0.45
    fig = plt.figure(figsize=(S.FULL, H))
    panels = [(spd, S.SPEED, dict(vmin=0.0, vmax=2.2), "speed (m/s)", [0, 1, 2]),
              (vy, S.DIVERGE, dict(norm=TwoSlopeNorm(0, -0.4, 0.4)), "cross-flow (m/s)", [-0.4, 0, 0.4]),
              (err, S.DIVERGE, dict(norm=TwoSlopeNorm(0, -8, 8)), "direction error (\u00b0)", [-8, 0, 8])]
    for r, (Z, cmap, kw, clab, cticks) in enumerate(panels):
        y0 = 0.45 + (2 - r) * (ha + gap)
        ax = fig.add_axes([lm / S.FULL, y0 / H, wa / S.FULL, ha / H])
        im = ax.pcolormesh(xg, yg, Z.T, cmap=cmap, shading="gouraud", rasterized=True, **kw)
        if r == 0:
            sp_ = np.nan_to_num(np.hypot(VX, VY))
            lw_ = 0.15 + 0.6 * sp_.T / sp_.max()
            ax.streamplot(xg, yg, np.where(dry, np.nan, VX).T, np.where(dry, np.nan, VY).T, color="#13262b",
                          linewidth=lw_ * 0.8, density=(1.0, 0.42), arrowsize=0.5, zorder=3)
        for P in piers:
            ax.add_patch(Polygon(P, closed=True, fc=S.PIER, ec="none", zorder=5))
        ax.plot(plan[:, 0], plan[:, 1], color="white" if r == 0 else S.INK, lw=0.9, ls=(0, (4, 2)), zorder=6,
                alpha=0.95)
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
        S.letter(fig, "abc"[r], 0.004, (y0 + ha + 0.2) / H)
        cax = fig.add_axes([(lm + wa + 0.1) / S.FULL, (y0 + 0.08 * ha) / H, 0.08 / S.FULL, 0.84 * ha / H])
        cb = fig.colorbar(im, cax=cax, ticks=cticks)
        cb.outline.set_linewidth(0.3)
        cb.ax.tick_params(labelsize=8, length=2, pad=1.5)
        cb.set_label(clab, fontsize=8.5, labelpad=3)
    S.save(fig, out, "fig3", tight=False)
    plt.close(fig)


def _contact_points(d):
    """Point of each contact of the tracked plan: the pier point nearest to the hull footprint at contact."""
    piers = [np.asarray(P, float) for P in d["piers"]]
    out = []
    for j in np.where(d["V1_contact"])[0]:
        Rh = d["V1_cpt"][j]
        best = (1e9, None)
        for P in piers:
            for a in Rh:
                for i in range(len(P)):
                    p0, p1 = P[i], P[(i + 1) % len(P)]
                    t = np.clip(np.dot(a - p0, p1 - p0) / np.dot(p1 - p0, p1 - p0), 0, 1)
                    q = p0 + t * (p1 - p0)
                    dd = np.linalg.norm(a - q)
                    if dd < best[0]:
                        best = (dd, q)
        out.append(best[1])
    return np.array(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--out", default=str(ROOT / "paper_jmse/figs"))
    a = ap.parse_args()
    jobs = dict(fig1=fig1, fig2=fig2, fig3=fig3, fig4=fig4, fig5=fig5, figA_bench=figA_bench, fig6=fig6, fig7=fig7, fig8=fig8)
    for k, f in jobs.items():
        if a.names and k not in a.names:
            continue
        f(Path(a.out))
        print("wrote", k)


if __name__ == "__main__":
    main()
