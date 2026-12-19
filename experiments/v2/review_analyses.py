"""Read-only analyses of existing results for the JMSE manuscript (review of 7abcd61, 2026-12-20); no simulation.

(a) RCP against POL0 (same feedback design on the SCP max-min plan fixed first) in the feasible downbound benchmark
    scenes, by bridge spacing: tail clearance difference, predicted gain, failures (results/v2/rcp_summary).
(b) Per-scene share of passages whose peak rudder reached the limit (>= 34.9 deg) and share of passages whose minimum
    clearance occurred at the second bridge, from the per-run records (results/v2/rcp_bench/results.jsonl).
(c) Objective -> prediction -> simulation for RCP: risk-calibrated clearance of the design (plan cache), predicted
    5 % quantile of the minimum clearance (closed form) and simulated tail clearance.
(d) Running example: planned rudder and geometry by segment for the tracked plan, the SCP max-min plan and RCP's plan.

Usage: python experiments/v2/review_analyses.py <plan-cache dir, e.g. results/v2_local/info>"""
import sys, json, pickle
from pathlib import Path
import numpy as np
import pandas as pd
ROOT = Path(r"C:/jmse"); sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "experiments/v2"))
import run_rcp_bench as rb
from run_spacing import build_case
import info_value as iv

PL = Path(sys.argv[1]) / "plans"
S = pd.read_csv(ROOT / "results/v2/rcp_summary/rcp_bench_summary.csv")
SCENES = [(v, D, u) for v in ("gms", "kvlcc2") for D in (2.0, 3.0, 4.0) for u in (-0.3, 0.0, 0.4, 0.8)
          if (v, D, u) != ("gms", 2.0, 0.8)]
DOWN = [s for s in SCENES if s[2] > 0]


def row(v, D, u, m):
    return S[(S.vessel == v) & (S.D_L == D) & (S.Uc_U == u) & (S.method == m)].iloc[0]


def keys(v, D, u):
    c = iv.scene_case(D, u, "RCP", vessel=v, width_B=4.0)
    sc, x0, meta = build_case(c)
    _, up = rb.merged_unc(c)
    ua = rb.resolve_unc(up, abs(float(meta["Uc"])))
    sk = rb.scene_key(c)
    model = dict(unc=ua, eta=rb.eta_of(c), z=c.get("z", 2.0), block=c.get("block", 1), iters=c.get("iters", 15),
                 noise=rb.NOISE, z_d=c.get("z_d", rb.Z_D), hfb_floor=c.get("hfb_floor", rb.HFB_FLOOR))
    k0 = rb._sha(sk, "RCP0", model)
    return dict(V1=PL / f"V1_{rb._sha(sk, 'V1', 15.0, c.get('wall', 300.0))}.pkl", RCP0=PL / f"RCP0_{k0}.pkl",
                RCP=PL / f"RCP_{rb._sha(k0, 'RCP', model)}.pkl")


print("(a) RCP vs POL0, downbound, by spacing (tail clearance difference > 0.05 m counts)")
T = []
for (v, D, u) in DOWN:
    r, p = row(v, D, u, "RCP"), row(v, D, u, "POL0")
    T.append((v, D, u, r.clr_q05 - p.clr_q05, r.pred_q05 - p.pred_q05, int(r.failures), int(p.failures)))
T = pd.DataFrame(T, columns=["vessel", "D", "Uc", "gain_sim", "gain_pred", "fail_RCP", "fail_POL0"])
print(T.round(2).to_string(index=False))
for D, g in T.groupby("D"):
    print(f"  D={D}: higher {(g.gain_sim > 0.05).sum()}, equal {((g.gain_sim.abs()) <= 0.05).sum()}, "
          f"lower {(g.gain_sim < -0.05).sum()}, median {g.gain_sim.median():+.2f} m")

print("\n(b) per scene: share of passages at the rudder limit and share decided at bridge 2")
runs = {}
for line in open(ROOT / "results/v2/rcp_bench/results.jsonl", encoding="utf-8"):
    r = json.loads(line)
    c = r["case"]
    if r.get("ok") and c.get("width_B", 4.0) == 4.0:
        runs.setdefault((c["vessel"], c["D_L"], c["Uc_U"], c["method"]), []).extend(r["result"]["runs"])
for (v, D, u) in DOWN:
    out = []
    for m in ("V1", "LQG", "POL", "POL0", "RCP"):
        x = runs.get((v, D, u, m))
        if not x:
            continue
        sat = np.mean([q[5] >= 34.9 for q in x])
        b2 = np.mean([q[10][1] < q[10][0] for q in x if q[10]])
        out.append(f"{m} sat {sat:.2f} B2 {b2:.2f}")
    print(f"  {v} {D} {u}: " + "; ".join(out))

print("\n(c) RCP: risk-calibrated clearance (design), predicted and simulated tail clearance")
C = []
for (v, D, u) in SCENES:
    rec = pickle.load(open(keys(v, D, u)["RCP"], "rb"))
    r = row(v, D, u, "RCP")
    C.append((v, D, u, r.plan_margin, rec["info"]["risk_margin"], r.pred_q05, r.clr_q05))
C = pd.DataFrame(C, columns=["vessel", "D", "Uc", "nominal", "m2", "pred_q05", "sim_q05"])
print(C.round(2).to_string(index=False))
for v, g in C.groupby("vessel"):
    print(f"  {v}: m2 - pred {(g.m2 - g.pred_q05).min():.2f}..{(g.m2 - g.pred_q05).max():.2f}; "
          f"pred - sim median {(g.pred_q05 - g.sim_q05).median():.2f}, max {(g.pred_q05 - g.sim_q05).max():.2f}")

print("\n(d) running example (GMS, D = 3L, +0.8U): planned rudder and geometry by segment")
L, b1, b2 = 105.0, 630.0, 945.0
for m, f in keys("gms", 3.0, 0.8).items():
    rec = pickle.load(open(f, "rb"))
    X, s = np.asarray(rec["X"]), np.asarray(rec["s"])
    n = min(len(s), len(X) - 1)
    s, d, psi, y = s[:n], np.degrees(np.abs(X[:n, 5])), np.degrees(X[:n, 1]), X[:n, 0]
    seg = {"approach": s < b1 - L, "near B1": abs(s - b1) <= L, "between": (s > b1 + L) & (s < b2 - L),
           "near B2": abs(s - b2) <= L}
    txt = "; ".join(f"{k} {d[mk].mean():.1f} deg ({np.mean(d[mk] >= 19.5):.2f} at 20)" for k, mk in seg.items())
    i1, i2 = np.argmin(abs(s - b1)), np.argmin(abs(s - b2))
    print(f"  {m}: {txt}; n at B1 {y[i1]:.2f} m, heading at B1/B2 {psi[i1]:.1f}/{psi[i2]:.1f} deg")
