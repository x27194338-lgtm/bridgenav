"""Rudder-reserve check of the accepted RCP policies in a plan cache (read-only; closed form, no simulation).

The SCP enforces |d_k| + z_d sigma_delta_k <= 35 deg in every subproblem, but its acceptance test (rcp.py,
RiskCalibratedPlanner.merit) does not impose the reserve again after the re-linearisation of the accepted plan. For
each cached RCP plan this script rebuilds the planner's linearisation at the accepted plan, applies the deployed
station-level policy (record "L"), and reports the excess of the reserve, the effective reserve level
min_k (35 deg - |d_k|) / sigma_delta_k and, as a consistency check, the risk-calibrated clearance against the value
stored at planning time. Used for Section 4.3 and Appendix "Rudder reserve of the accepted policies" of the JMSE
manuscript (manuscript/evidence/review_checks.md).

Usage: python experiments/v2/reserve_check.py <plan-cache dir, e.g. results/v2_local/info>"""
import sys, math, pickle, itertools
from pathlib import Path
import numpy as np
ROOT = Path(r"C:/jmse"); sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "experiments/v2"))
import run_rcp_bench as rb
from run_spacing import build_case
import info_value as iv
from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
PL = Path(sys.argv[1]) / "plans"
cands = []
for v in ("gms", "kvlcc2"):
    for D in (2.0, 3.0, 4.0):
        for u in (-0.3, 0.0, 0.4, 0.8):
            cands.append((v, D, u, 4.0))
for u in (0.5, 0.6, 0.7, 0.85, 0.9, 0.95):
    cands.append(("gms", 3.0, u, 4.0))
for w in (3.0, 3.5, 4.5, 5.0):
    cands.append(("gms", 3.0, 0.8, w))
out = []
for (v, D, u, w) in cands:
    c = iv.scene_case(D, u, "RCP", vessel=v, width_B=w)
    sc, x0, meta = build_case(c)
    _, up = rb.merged_unc(c); ua = rb.resolve_unc(up, abs(float(meta["Uc"]))); sk = rb.scene_key(c)
    model = dict(unc=ua, eta=rb.eta_of(c), z=c.get("z", 2.0), block=c.get("block", 1), iters=c.get("iters", 15),
                 noise=rb.NOISE, z_d=c.get("z_d", rb.Z_D), hfb_floor=c.get("hfb_floor", rb.HFB_FLOOR))
    k0 = rb._sha(sk, "RCP0", model)
    f = PL / f"RCP_{rb._sha(k0, 'RCP', model)}.pkl"
    if not f.exists():
        continue
    rec = pickle.load(open(f, "rb"))
    if rec.get("X") is None or rec.get("L") is None:
        out.append((v, D, u, w, "no plan")); continue
    cfg = RCPConfig(ds=float(c.get("ds", 15.0)), z=float(c.get("z", 2.0)), policy=True, eta=rb.eta_of(c),
                    block=int(c.get("block", 1)), iters=int(c.get("iters", 15)), z_d=float(c.get("z_d", rb.Z_D)))
    rp = RiskCalibratedPlanner(sc, rb.error_model(ua), cfg)
    X = np.asarray(rec["X"]); d = X[:-1, 5].copy()
    its = rp.items(X); mp = rp._maps(X, d); mp["Lst"] = np.asarray(rec["L"])
    sig, sigu, *_ = rp._sigma_items(its, mp, None)
    c0 = np.array([i["c0"] for i in its]); risk = float(np.min(c0 - cfg.z * sig))
    slack = math.radians(cfg.d_max_deg) - np.abs(d) - cfg.z_d * sigu
    zeff = (math.radians(cfg.d_max_deg) - np.abs(d)) / np.maximum(sigu, 1e-9)
    sd = np.degrees(slack)
    out.append((v, D, u, w, cfg.block, float(sd.min()), int((sd < -0.1).sum()), int((sd < -1.0).sum()), len(sd),
                float(zeff.min()), risk, rec["info"].get("risk_margin")))
print("vessel D Uc W | min slack deg | n(<-0.1) n(<-1) / N | min z_eff | risk recon vs stored")
import collections
agg = collections.defaultdict(list)
for r in out:
    if len(r) == 5: print(*r); continue
    v, D, u, w, b, ms, n1, n2, N, ze, rr, rs = r
    agg[v].append((ms, n1, n2, N, ze))
    print(f"{v:6s} {D} {u:+.2f} {w} | {ms:7.2f} | {n1:3d} {n2:3d} / {N} | {ze:5.3f} | {rr:7.2f} vs {rs:7.2f}")
for v, L in agg.items():
    a = np.array(L, float)
    print(v, "plans", len(a), "worst slack", a[:,0].min().round(2), "intervals <-0.1:", int(a[:,1].sum()), "of", int(a[:,3].sum()),
          "<-1:", int(a[:,2].sum()), "min z_eff", a[:,4].min().round(3), "median min z_eff", np.median(a[:,4]).round(3))
