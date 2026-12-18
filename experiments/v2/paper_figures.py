"""Main-text figures of the manuscript, from the archived results (no simulation).

Entity colours are fixed across the paper (validated categorical slots 1-3 of figstyle):
  RCP = slot 1 (blue), LQG = slot 2 (orange), FUS-RCP = slot 3 (aqua);
  every other navigator in the secondary ink, told apart by line style and direct labels.

Figures (PDF + PNG in --out, default paper/figs):
  fig_bench_gain   gain in 5 % clearance quantile of RCP over each competitor, per benchmark scene
  fig_envelope     operating envelope: failure rate vs current and vs opening width; envelope at 1 %
                   (simulated vs closed-form prediction)
  fig_budget       margin budget against current, and where RCP spends its correction (shadow prices)
  fig_log_tiers    failures under speed-log error tiers

Sources: results/v2/info_summary (A_*, B_*, C_* CSV), results/v2/rcp_bench_extra (RH-CE runs),
manuscript/evidence/envelope_D3_summary.csv (closed-form envelope), results/v2_local/theory/gms.json
(margin budget, experiments/v2/method_theory.py), RCP plans in results/v2_local/info/plans.

  python experiments/v2/paper_figures.py --out paper/figs
"""
import argparse
import csv
import glob
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

import figstyle as fs  # noqa: E402

COL = {"RCP": fs.CAT[0], "LQG": fs.CAT[1], "FUS-RCP": fs.CAT[2]}
GREY = fs.INK2
DASH = {"V1": (0, (1.2, 1.6)), "CC-LQG": (0, (5, 2)), "RH-CE": (0, (2, 1.5, 0.6, 1.5)), "HFB": (0, (6, 1.5, 1, 1.5)),
        "HIST-RCP": (0, (3, 1.5)), "POL": (0, (1, 1))}


def style(m):
    if m in COL:
        return dict(color=COL[m], ls="-", lw=fs.LW, zorder=3)
    return dict(color=GREY, ls=DASH.get(m, "-"), lw=1.1, zorder=2)


def read_csv(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(fig, out, name):
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"{name}.{ext}")


# ------------------------------------------------------------------------------------------- benchmark gain
def rhce_q05():
    """q05 of RH-CE and of RCP on the same 25 seeds, 7 feasible GMS scenes of rcp_bench_extra."""
    def load(d):
        last = {}
        for f in glob.glob(str(ROOT / f"results/v2/{d}/results*.jsonl")):
            for line in open(f, encoding="utf-8"):
                r = json.loads(line)
                if r.get("ok"):
                    last[r["id"]] = r
        return list(last.values())

    def runs(R, meth):
        out = defaultdict(dict)
        for r in R:
            c = r["case"]
            if c["method"] != meth:
                continue
            fl = r["result"]["run_fields"]
            ik, ic = fl.index("k"), fl.index("clr")
            for run in r["result"].get("runs") or []:
                out[(c["vessel"], float(c["D_L"]), float(c["Uc_U"]))][run[ik]] = run[ic]
        return out
    rh = runs(load("rcp_bench_extra"), "RH-CE")
    rc = runs(load("rcp_bench"), "RCP")
    res = {}
    for s, d in rh.items():
        if s == ("gms", 2.0, 0.8):
            continue
        ks = sorted(d)
        res[s] = (float(np.percentile([rc[s][k] for k in ks], 5)), float(np.percentile([d[k] for k in ks], 5)))
    return res


def fig_bench_gain(out):
    import matplotlib.pyplot as plt
    # per-scene 5 % clearance quantiles from the raw runs, paired by run index (as paper_tables.py)
    from paper_tables import load, runs_by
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
    comps = ["V1", "RH-CE", "LQG", "CC-LQG", "HFB", "POL", "POL0"]
    labels = {"V1": "V1 (plan + tracking)", "RH-CE": "RH-CE (re-planning)", "LQG": "LQG (H2 feedback)",
              "CC-LQG": "CC-LQG (tightening)", "HFB": "HFB (drift history)", "POL": "POL (V1 plan + RCP feedback)",
              "POL0": "POL0 (two-step design)"}
    rh = rhce_q05()
    fs.setup()
    fig, ax = plt.subplots(figsize=(fs.DOUBLE_IN, 3.0))
    rng = np.random.default_rng(1)
    for j, m in enumerate(comps):
        y = len(comps) - 1 - j
        if m == "RH-CE":
            pts = [(s[0], a - b) for s, (a, b) in rh.items()]
        else:
            pts = [(r["vessel"], r["RCP"] - r[m]) for r in rows]
        g = np.array([v for _, v in pts])
        for vessel, mk, fc in (("gms", "o", fs.INK), ("kvlcc2", "o", "white")):
            v = np.array([d for ves, d in pts if ves == vessel])
            if not len(v):
                continue
            ax.scatter(v, y + rng.uniform(-0.18, 0.18, len(v)), s=16, marker=mk, facecolor=fc, edgecolor=fs.INK,
                       linewidth=0.7, zorder=3, clip_on=True)
        med = float(np.median(g))
        ax.plot([med, med], [y - 0.32, y + 0.32], color=COL["RCP"], lw=2.2, zorder=4, solid_capstyle="butt")
        n_hi, n_lo = int(np.sum(g > 0.05)), int(np.sum(g < -0.05))
        ax.text(1.0, y, f"  {n_hi} / {n_lo}", transform=ax.get_yaxis_transform(), va="center", ha="left",
                fontsize=7, color=fs.INK)
    ax.axvline(0, color=fs.AXIS, lw=0.8, zorder=1)
    ax.set_yticks(range(len(comps)))
    ax.set_yticklabels([labels[m] for m in comps[::-1]])
    ax.set_xlabel("gain of RCP in the 5 % quantile of the minimum clearance (m)")
    ax.set_xlim(-4.2, 13.8)
    ax.grid(axis="y", visible=False)
    ax.text(1.0, len(comps) - 0.45, "  scenes:\n  higher / lower", transform=ax.get_yaxis_transform(), ha="left",
            va="bottom", fontsize=6.3, color=fs.INK2)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker="o", ls="", mfc=fs.INK, mec=fs.INK, ms=4, label="GMS scene"),
         Line2D([], [], marker="o", ls="", mfc="white", mec=fs.INK, ms=4, label="KVLCC2 scene"),
         Line2D([], [], color=COL["RCP"], lw=2.2, label="median")]
    ax.legend(handles=h, loc="lower left", bbox_to_anchor=(0.0, 1.0), fontsize=6.5, ncol=3)
    fig.tight_layout()
    save(fig, out, "fig_bench_gain")
    plt.close(fig)


# ------------------------------------------------------------------------------------------------ envelope
def fig_envelope(out):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    import pandas as pd
    from envelope_ci import crossing
    from envelope_summary import envelope as env_cross
    LEV = 0.05
    env = read_csv(ROOT / "results/v2/info_summary/C_envelope.csv")
    cross = {r["method"]: float(r[str(LEV)]) for r in read_csv(ROOT / "results/v2/info_summary/C_envelope_crossings.csv")}
    cf = pd.read_csv(ROOT / "manuscript/evidence/envelope_D3.csv")          # closed-form study (before the simulations)
    pred = {("V1" if d.startswith("V1") else d): env_cross(g.sort_values("Uc_U").Uc_U.to_numpy(), g.sort_values("Uc_U").p.to_numpy(), LEV)
            for d, g in cf.groupby("design")}
    ci = {}                                                                   # Jeffreys-posterior 95 % interval (envelope_ci.py)
    E = pd.read_csv(ROOT / "results/v2/info_summary/C_envelope.csv")
    rng = np.random.default_rng(1)
    for m, g in E[E.width_B == 4.0].groupby("method"):
        g = g.sort_values("Uc_U")
        u, f, n = g.Uc_U.to_numpy(), g.fail.to_numpy(), g.n.to_numpy()
        P = rng.beta(f[None, :] + 0.5, n[None, :] - f[None, :] + 0.5, size=(20000, len(u)))
        ci[m] = np.percentile([crossing(u, q, LEV) for q in P], [2.5, 97.5])
    fs.setup()
    fig = plt.figure(figsize=(fs.DOUBLE_IN, 3.0))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.1, 1.0, 1.0], wspace=0.45)
    axa, axb, axc = fig.add_subplot(gs[0]), fig.add_subplot(gs[1]), fig.add_subplot(gs[2])
    show = ["V1", "RH-CE", "CC-LQG", "HFB", "LQG", "FUS-RCP", "RCP"]
    handles = []
    for ax, key in ((axa, "Uc_U"), (axb, "width_B")):
        for m in show:
            pts = sorted((float(r[key]), float(r["pct"]), float(r["lo"]) * 100, float(r["hi"]) * 100) for r in env
                         if r["method"] == m and ((key == "Uc_U" and float(r["width_B"]) == 4.0)
                                                  or (key == "width_B" and abs(float(r["Uc_U"]) - 0.8) < 1e-9)))
            if len(pts) < 2:
                continue
            x, y, lo, hi = map(np.array, zip(*pts))
            st = style(m)
            ln, = ax.plot(x, y, marker="o", ms=3.2 if m in COL else 2.2, **st)
            if m in COL:
                ax.vlines(x, lo, hi, color=st["color"], lw=0.8, alpha=0.7, zorder=2)
            if ax is axa:
                handles.append((m, ln))
        ax.set_ylim(-2, 100)
        ax.axhline(100 * LEV, color=fs.INK2, lw=0.6, ls=(0, (4, 3)), zorder=1)
    axa.set_xlabel("following current $U_c/U$ ($W=4B$)")
    axa.set_ylabel("failed passages (%)")
    axa.set_xlim(0.47, 0.97)
    axa.set_title("(a)", loc="left", fontsize=8)
    axb.set_xlabel("opening width $W/B$ ($U_c=0.8U$)")
    axb.set_xlim(2.9, 5.1)
    axb.set_title("(b)", loc="left", fontsize=8)
    axb.text(3.62, 97, "at $3B$ the perfect-\ninformation bound is\nnegative: no linear\nfeedback can keep\nthe margin",
             fontsize=5.8, color=fs.INK2, va="top", ha="left")
    order = ["V1", "RH-CE", "LQG", "CC-LQG", "HFB", "HIST-RCP", "POL", "FUS-RCP", "RCP"]
    for i, m in enumerate(order):
        col = COL.get(m, fs.INK)
        if m == "V1":
            axc.annotate("", xy=(0.44, i), xytext=(0.5, i), arrowprops=dict(arrowstyle="-|>", color=fs.INK, lw=0.8))
            axc.text(0.505, i, "below 0.5", fontsize=6, va="center", color=fs.INK2)
            continue
        lo, hi = ci[m]
        axc.plot([lo, hi], [i, i], color=col, lw=1.6, alpha=0.35, solid_capstyle="butt", zorder=2)
        pv = pred.get(m)
        if pv and np.isfinite(pv):
            axc.plot([pv], [i], marker="o", ms=6.4, mfc="white", mec=col, mew=1.0, zorder=3, ls="")
        axc.plot([cross[m]], [i], marker="o", ms=3.2, color=col, zorder=4, ls="")
    axc.set_yticks(range(len(order)))
    axc.set_yticklabels(order)
    axc.set_xlim(0.42, 0.90)
    axc.set_xlabel("current with $\\leq$5 % failures ($U_c/U$)")
    axc.grid(axis="y", visible=False)
    axc.set_title("(c)", loc="left", fontsize=8)
    axc.legend(handles=[Line2D([], [], marker="o", ls="", color=fs.INK, ms=3.0, label="simulated"),
                        Line2D([], [], color=fs.INK, lw=1.6, alpha=0.35, label="95 % interval"),
                        Line2D([], [], marker="o", ls="", mfc="white", mec=fs.INK, ms=6.4, label="closed form")],
               loc="upper left", fontsize=6.0, bbox_to_anchor=(-0.02, 1.0))
    fig.legend([h for _, h in handles], [m for m, _ in handles], loc="upper center", ncol=len(handles), fontsize=6.6,
               bbox_to_anchor=(0.36, 1.06), handlelength=2.6, columnspacing=1.2)
    save(fig, out, "fig_envelope")
    plt.close(fig)


# -------------------------------------------------------------------------------------------- margin budget
def shadow_prices(scene=("gms", 3.0, 0.8, 4.0)):
    """Clearance multipliers (per item) and rudder-reserve multipliers (per interval) of RCP's policy, with
    positions in ship lengths from the first bridge axis."""
    import method_theory as mt
    from allocation_duality import risk_policy
    S = mt.setup(*scene, str(ROOT / "results/v2_local/info"))
    d = mt.design(S, S["meas"]["current"], S["Ca"], S["z_d"])
    H, Nv, st = S["meas"]["current"]
    sel = np.asarray(d["sel"], int)
    rp = risk_policy(S["beta"], S["a"], S["s"], S["c0"], S["Ca"], H, Nv, st, S["U0"], S["Gam"], S["Su"],
                     S["delta0"], S["N"], sel, S["z"], S["z_d"])
    meta, plan = S["meta"], S["plan"]
    L, s1, s2 = float(meta["L"]), float(meta["s_b1"]), float(meta["s_b2"])
    ds = float(np.diff(plan.s).mean())
    s_item = np.array([plan.s[it["k"]] + it["a"] * ds for it in S["cs"]])
    lam = np.zeros(len(S["c0"]))
    lam[sel] = rp["u"] / S["z"]
    s_int = np.asarray(plan.s, float)[:S["N"]] + 0.5 * ds
    return dict(x_item=(s_item - s1) / L, lam=lam, x_int=(s_int - s1) / L, mu=rp["ud"] / S["z_d"],
                b2=(s2 - s1) / L, L=L)


def fig_budget(out, theory_json):
    import matplotlib.pyplot as plt
    rows = json.loads(Path(theory_json).read_text(encoding="utf-8"))
    pts = []
    for r in rows:
        if "error" in r or not r["scene"].startswith("gms_D3_") or not r["scene"].endswith("_W4"):
            continue
        u = float(r["scene"].split("_U")[1].split("_W")[0])
        b = r["budget"]
        pts.append((u, b["current"]["m_zd"], b["current"]["B_inf"], r["allocation"]["lqg"][0], b["history"]["m_zd"],
                    b["current"]["tracker"]))
    pts.sort()
    u, rcp, bound, lqg, hist, trk = map(np.array, zip(*pts))
    sp = shadow_prices()
    fs.setup()
    fig = plt.figure(figsize=(fs.DOUBLE_IN, 2.9))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.0, 1.05], height_ratios=[1, 1], hspace=0.15, wspace=0.42)
    ax = fig.add_subplot(gs[:, 0])
    ax.fill_between(u, rcp, bound, color=fs.BLUE[150], lw=0, zorder=1)
    ax.plot(u, bound, color=fs.INK, ls=(0, (5, 2)), lw=1.1, zorder=3)
    ax.plot(u, rcp, marker="o", ms=3, **style("RCP"))
    ax.plot(u, lqg, marker="o", ms=3, **style("LQG"))
    ax.plot(u, hist, marker="o", ms=2.4, **style("HIST-RCP"))
    ax.axhline(0, color=fs.AXIS, lw=0.6)
    ax.annotate("prescient bound", (u[-1], bound[-1]), xytext=(3, 6), textcoords="offset points", fontsize=6.3,
                color=fs.INK, va="center")
    ax.annotate("RCP", (u[-1], rcp[-1]), xytext=(3, -3), textcoords="offset points", fontsize=6.3, color=fs.INK,
                va="center")
    ax.annotate("H2 weights,\nsame plan", (u[-1], lqg[-1]), xytext=(3, -2), textcoords="offset points", fontsize=6.3,
                color=fs.INK, va="center")
    ax.annotate("drift history", (u[-1], hist[-1]), xytext=(3, 0), textcoords="offset points", fontsize=6.3,
                color=fs.INK, va="center")
    i8 = int(np.argmin(np.abs(u - 0.6)))
    i9 = int(np.argmin(np.abs(u - 0.85)))
    ax.annotate("cost of the\nrudder reserve", (u[i9], 0.5 * (rcp[i9] + bound[i9])), xytext=(0.62, 7.6),
                fontsize=6.3, color=fs.INK2, ha="left",
                arrowprops=dict(arrowstyle="-", color=fs.INK2, lw=0.6))
    ax.set_xlabel("current $U_c/U$ (GMS, $D=3L$, $W=4B$)")
    ax.set_ylabel("risk-calibrated clearance $m$ (m)")
    ax.set_xlim(-0.35, 1.32)
    ax.set_xticks([-0.3, 0.0, 0.3, 0.6, 0.9])
    ax.set_ylim(-6, 13.5)
    ax.set_title("(a)", loc="left", fontsize=8)
    ax1 = fig.add_subplot(gs[0, 1])
    ax2 = fig.add_subplot(gs[1, 1], sharex=ax1)
    m = sp["lam"] > 1e-4
    ax1.vlines(sp["x_item"][m], 0, sp["lam"][m], color=COL["RCP"], lw=1.6)
    ax1.plot(sp["x_item"][m], sp["lam"][m], "o", color=COL["RCP"], ms=3)
    ax1.set_ylabel("clearance\nweight $\\lambda_i$")
    ax1.set_ylim(0, max(sp["lam"]) * 1.25)
    ax1.set_title("(b) shadow prices of RCP's policy ($U_c=0.8U$)", loc="left", fontsize=8)
    w = float(np.diff(sp["x_int"]).mean()) * 0.85
    ax2.bar(sp["x_int"], sp["mu"], width=w, color=COL["RCP"], lw=0)
    ax2.set_ylabel("rudder-reserve\nweight $\\mu_k$")
    ax2.set_xlabel("distance from the first bridge axis ($L$)")
    for a in (ax1, ax2):
        for xb in (0.0, sp["b2"]):
            a.axvspan(xb - 0.12, xb + 0.12, color=fs.GRID, lw=0, zorder=0)
        a.grid(axis="x", visible=False)
    ax1.set_xlim(min(sp["x_int"]) - 0.1, sp["b2"] + 1.2)
    plt.setp(ax1.get_xticklabels(), visible=False)
    fig.tight_layout()
    save(fig, out, "fig_budget")
    plt.close(fig)


# -------------------------------------------------------------------------------------------- log tiers
def fig_log_tiers(out):
    import matplotlib.pyplot as plt
    rows = {r["truth"]: r for r in read_csv(ROOT / "results/v2/info_summary/B_info_failures_by_truth.csv")}
    tiers = [("nominal", "exact\nlog"), ("log_cal", "calibrated\n0.3 %, 0.2°"), ("log_imo", "IMO limit\n3.7 %, 0°"),
             ("log_neg", "day-to-day\n−2 %, −1°"), ("log_day", "day-to-day\n2 %, 1°"), ("log_gyro", "misaligned\n2 %, 3°")]
    show = ["LQG", "CC-LQG", "HIST-RCP", "RCP", "FUS-RCP"]
    off = {"LQG": -0.24, "CC-LQG": -0.12, "HIST-RCP": 0.0, "RCP": 0.12, "FUS-RCP": 0.24}
    marker = {"LQG": "o", "CC-LQG": "s", "HIST-RCP": "^", "RCP": "o", "FUS-RCP": "D"}
    fs.setup()
    fig, ax = plt.subplots(figsize=(fs.DOUBLE_IN * 0.62, 2.5))
    for m in show:
        y = np.array([float(rows[t][m]) for t, _ in tiers])
        x = np.arange(len(tiers)) + off[m]
        st = style(m)
        if m in COL:
            ax.plot(x, y, ls="", marker=marker[m], ms=4.2, color=st["color"], zorder=3, label=m)
        else:
            ax.plot(x, y, ls="", marker=marker[m], ms=3.6, mfc="white", mec=GREY, mew=0.9, zorder=2, label=m)
    ax.set_yscale("symlog", linthresh=1.0)
    ax.set_yticks([0, 1, 3, 10, 30, 100, 300])
    ax.set_yticklabels(["0", "1", "3", "10", "30", "100", "300"])
    ax.set_ylim(-0.3, 420)
    ax.set_xticks(range(len(tiers)))
    ax.set_xticklabels([lbl for _, lbl in tiers], fontsize=6.3)
    ax.set_ylabel("failed runs of 300 (symlog)")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", fontsize=6.3, ncol=2)
    fig.tight_layout()
    save(fig, out, "fig_log_tiers")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "paper/figs"))
    ap.add_argument("--theory", default=str(ROOT / "results/v2_local/theory/gms.json"))
    ap.add_argument("--only", nargs="*", default=None)
    a = ap.parse_args()
    out = Path(a.out)
    jobs = {"bench_gain": lambda: fig_bench_gain(out), "envelope": lambda: fig_envelope(out),
            "budget": lambda: fig_budget(out, a.theory), "log_tiers": lambda: fig_log_tiers(out)}
    for k, f in jobs.items():
        if a.only and k not in a.only:
            continue
        f()
        print("wrote", k)


if __name__ == "__main__":
    main()
