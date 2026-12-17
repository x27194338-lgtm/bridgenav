"""St. Louis figure for the RCP experiments: executed passages with a REAL current mismatch and the
distribution of the minimum clearance per navigator.

(a) Survey swap, downbound: plan with the 2020 survey (rescaled to the 2024 mean speed), sail in the
    measured 2024 field; executed midship tracks of the nominal plan (V1) and RCP (one sensor-noise
    seed), on the IENC chart at the Poplar Street and MacArthur bridges.
(b) Minimum clearance of every run per navigator, statistical test and survey swap (from results.jsonl).
Uses the plans cached by run_rcp_site.py (<root>/rcp_site_swap/plans) and the result files.

Usage: python experiments/v2/fig_rcp_site.py --root results/v2 --out results/v2/rcp_summary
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

ORDER = ["ILOS", "V1", "RCP0", "CCP", "RCP"]
SHORT = {"ILOS": "ILOS", "V1": "V1", "RCP0": "RCP0", "CCP": "CCP", "RCP": "RCP"}


def load_runs(d):
    f = Path(d) / "results.jsonl"
    out = {}
    if not f.exists():
        return out
    for line in open(f, encoding="utf-8"):
        r = json.loads(line)
        if not r.get("ok"):
            continue
        m = r["case"]["method"]
        out.setdefault(m, []).extend(x[1] for x in r["result"].get("runs", []))
    return out


def executed_track(case, method, plans_dir):
    import run_rcp_site as rs
    from bridgenav.planner import PassagePlanner, PlanResult
    from bridgenav.closedloop import PlanTracker, simulate
    from bridgenav.trackers import PolicyTracker
    from bridgenav.uncertainty import PerturbedCurrent
    c = dict(case, method=method)
    truth, plan_sc, x0, meta = rs.scenes(c)
    f = Path(plans_dir) / f"{method}_{rs.plan_key(c)}.pkl"
    from run_rcp_bench import cached_plan
    rec, _ = cached_plan(f, lambda: rs.compute_plan(c, plan_sc, x0))    # normally cached by the rcp_swap step
    pl = PassagePlanner(plan_sc, ds=15.0)
    plan = PlanResult(ok=True, status=method, margin=float("nan"), s=rec["s"], X=rec["X"], U=rec["U"],
                      xy=np.array([pl.pos(rec["X"][k], rec["s"][k]) for k in range(len(rec["s"]))]), solve_time=0.0, n_iter=0)
    if method == "V1":
        ctrl = PlanTracker(pl, plan)
    else:
        L = rec.get("L") if rec.get("L") is not None else np.zeros((pl.N, 2 * (pl.N + 1)))
        ctrl = PolicyTracker(pl, plan, L, sensor_sd=0.07, hold_rudder=True)
    rng = np.random.default_rng(12345)
    cur = PerturbedCurrent(truth.current, rng, sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.0, ell=50.0, K=64, spectrum="se")
    if hasattr(ctrl, "bind_current"):
        ctrl.bind_current(cur, np.random.default_rng(12345 + 7919))
    v = truth.vessel
    xs = np.array([0.0, 0.0, float(truth.path.eval(truth.s0)[2]), v.U0, 0.0, 0.0, 0.0])
    px, py = truth.path.to_xy(truth.s0, 0.0)
    xs[0], xs[1] = float(np.ravel(px)[0]), float(np.ravel(py)[0])
    r = simulate(v, xs, ctrl, truth.piers, truth.path, (truth.s1 or truth.path.length) - 5.0, current=cur,
                 T_max=8000.0, dt=0.5, noise=dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01)), rng=rng,
                 land=truth.land, bank_left=truth.bank_left, bank_right=truth.bank_right)
    return dict(X=r.X, clr=float(r.min_clearance)), meta, truth


def main():
    import matplotlib.pyplot as plt
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="results/v2")
    ap.add_argument("--out", default="results/v2/rcp_summary")
    a = ap.parse_args()
    root, out = Path(a.root), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    case = dict(survey="2024", prior="2020", scale=1.0, direction=1, ds=15.0, sensor_sd=0.07, z=2.0, block=3, iters=10,
                unc=dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.0, ell=50.0, spectrum="se", K=64),
                plan_unc=dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15, ell=50.0, spectrum="se", K=64))
    plans = root / "rcp_site_swap" / "plans"
    tracks = {}
    meta = truth = None
    for m in ("V1", "RCP"):
        tr, meta, truth = executed_track(case, m, plans)
        if tr is not None:
            tracks[m] = tr
    stat = load_runs(root / "rcp_site")
    swap = load_runs(root / "rcp_site_swap")
    fs.setup()
    fig, axs = plt.subplots(1, 2, figsize=(fs.DOUBLE_IN, 3.0), gridspec_kw=dict(width_ratios=[1.4, 1.0]))
    ax = axs[0]
    if meta is not None:
        # corridor view in path coordinates: obstacles (piers, closed spans) and executed tracks
        for P in truth.piers:
            SN = np.array([truth.path.project(float(x), float(y)) for x, y in np.asarray(P)])
            if np.abs(SN[:, 1]).min() < 260:
                ax.fill(SN[:, 0] / 1000.0, SN[:, 1], color=fs.INK, lw=0, zorder=3)
        for m, col in (("V1", fs.CAT[1]), ("RCP", fs.CAT[0])):
            if m in tracks:
                X = tracks[m]["X"]
                SN = np.array([truth.path.project(float(x), float(y)) for x, y in X[:, :2]])
                ax.plot(SN[:, 0] / 1000.0, SN[:, 1], color=col, lw=1.1, zorder=4,
                        label=f"{'nominal plan (V1)' if m == 'V1' else 'RCP'}: min. clearance {tracks[m]['clr']:.0f} m")
        for k, (name, o) in enumerate(zip(("MLK", "Eads", "Poplar St.", "MacArthur"), meta["openings"])):
            ax.text(o[0] / 1000.0 + (-0.04 if k % 2 == 0 else 0.04), 250, name, ha="right" if k % 2 == 0 else "left",
                    va="bottom", fontsize=6.5, color=fs.INK)
        ax.set_ylim(-250, 285)
        ax.set_xlabel("distance along the sailing line (km)")
        ax.set_ylabel("lateral offset $n$ (m)")
        ax.legend(loc="lower left", fontsize=6, frameon=True, facecolor="white", edgecolor="none")
    ax.set_title("(a) survey swap: plan 2020, sail 2024 (downbound)", loc="left", fontsize=8)
    ax = axs[1]
    xs = []
    for k, (name, data) in enumerate((("statistical", stat), ("survey swap", swap))):
        for j, m in enumerate([m for m in ORDER if m in data]):
            y = np.asarray(data[m], float)
            x = j + (k - 0.5) * 0.36
            col = fs.CAT[0] if m == "RCP" else fs.BLUE[300] if k == 0 else fs.INK2
            ax.scatter(x + np.random.default_rng(j).uniform(-0.12, 0.12, len(y)), y, s=3, color=col, alpha=0.45, lw=0)
            q = np.percentile(y, [5, 50]) if len(y) else [np.nan, np.nan]
            ax.plot([x - 0.15, x + 0.15], [q[1], q[1]], color=fs.INK, lw=1.2)
            ax.plot([x - 0.15, x + 0.15], [q[0], q[0]], color=fs.INK, lw=0.8, ls=(0, (2, 1)))
            xs.append(m)
    ms = [m for m in ORDER if m in stat or m in swap]
    ax.set_xticks(range(len(ms)))
    ax.set_xticklabels([SHORT[m] for m in ms])
    ax.set_ylabel("minimum clearance (m)")
    ax.set_ylim(bottom=0)
    ax.set_title("(b) left: statistical error, right: survey swap; bar: median, dashed: 5 %", loc="left", fontsize=7.5)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig_rcp_site.{ext}")
    plt.close(fig)
    print("wrote", out / "fig_rcp_site.pdf", {m: round(t["clr"], 1) for m, t in tracks.items()})


if __name__ == "__main__":
    main()
