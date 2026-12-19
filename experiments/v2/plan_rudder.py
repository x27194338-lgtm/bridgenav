"""Nominal rudder use of the planned passages (V1, RCP0 = SCP max-min plan, RCP = joint plan) in the 23 feasible
benchmark scenes, from a plan cache with the benchmark's keys (read-only: a missing plan is reported, not computed).

Per plan: largest nominal rudder angle (deg), share of control intervals at the 20-deg planning limit (>= 19.5 deg)
and mean nominal rudder angle (deg). Used for Section 6.2 of the JMSE manuscript (manuscript/evidence/review_checks.md).

Usage: python experiments/v2/plan_rudder.py <plan-cache dir, e.g. results/v2_local/info or results/v2/rcp_bench>"""
import sys, math, pickle
from pathlib import Path
import numpy as np
ROOT = Path(r"C:/jmse")
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "experiments/v2"))
import run_rcp_bench as rb
from run_spacing import build_case
import info_value as iv

PL = Path(sys.argv[1]) / "plans"
rows = []
for vessel in ("gms", "kvlcc2"):
    for D in (2.0, 3.0, 4.0):
        for u in (-0.3, 0.0, 0.4, 0.8):
            if (vessel, D, u) == ("gms", 2.0, 0.8):
                continue
            c = iv.scene_case(D, u, "V1", vessel=vessel, width_B=4.0)
            sc, x0, meta = build_case(c)
            _, up = rb.merged_unc(c)
            ua = rb.resolve_unc(up, abs(float(meta["Uc"])))
            sk = rb.scene_key(c)
            ds = float(c.get("ds", 15.0))
            model = dict(unc=ua, eta=rb.eta_of(c), z=c.get("z", 2.0), block=c.get("block", 1), iters=c.get("iters", 15),
                         noise=rb.NOISE, z_d=c.get("z_d", rb.Z_D), hfb_floor=c.get("hfb_floor", rb.HFB_FLOOR))
            kb = rb._sha(sk, "V1", ds, c.get("wall", 300.0))
            k0 = rb._sha(sk, "RCP0", model)
            files = {"V1": PL / f"V1_{kb}.pkl", "RCP0": PL / f"RCP0_{k0}.pkl", "RCP": PL / f"RCP_{rb._sha(k0, 'RCP', model)}.pkl"}
            out = dict(scene=(vessel, D, u))
            for m, f in files.items():
                if not f.exists():
                    out[m] = None
                    continue
                rec = pickle.load(open(f, "rb"))
                X = rec.get("X")
                if X is None:
                    out[m] = None
                    continue
                d = np.degrees(np.abs(np.asarray(X)[:-1, 5]))
                out[m] = (float(d.max()), float(np.mean(d >= 19.5)), float(np.mean(d)))
            rows.append(out)
for r in rows:
    print(r["scene"], {m: (None if r[m] is None else tuple(round(x, 2) for x in r[m])) for m in ("V1", "RCP0", "RCP")})
