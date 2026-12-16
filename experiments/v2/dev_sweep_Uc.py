"""Development check: margin vs signed along-channel current, with gate-crossing kinematics.

For each case the best stage-1 plan is analysed at both bridge axes: ground course chi (slope of
the midship track), heading psi, hull-track skew beta_g = psi - chi, hydrodynamic drift beta_w,
yaw rate r and lateral offset from the opening centre.  Tests the two current effects predicted by
the Galilean decomposition (notes/v2_theory.md): time compression (ground speed) and
repositioning-induced crab (beta_g ~ chi * U_c / U).

Usage: python experiments/v2/dev_sweep_Uc.py --out results/v2/dev_sweep_Uc.json --workers 5
"""
import argparse
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def gate_kinematics(plan, s_gate, n_centre):
    s, X = plan.s, plan.X
    n, psi, u, v, r = X[:, 0], X[:, 1], X[:, 2], X[:, 3], X[:, 4]
    dnds = np.gradient(n, s)
    f = lambda a: float(np.interp(s_gate, s, a))  # noqa: E731
    chi = math.atan(f(dnds))
    out = dict(n_off=f(n) - n_centre, psi_deg=math.degrees(f(psi)), chi_deg=math.degrees(chi),
               skew_deg=math.degrees(f(psi) - chi), drift_w_deg=math.degrees(math.atan2(-f(v), f(u))),
               r_deg_s=math.degrees(f(r)), u=f(u))
    return out


def one(c):
    from bridgenav.experiment import build_synthetic, plan_joint
    sc, x0, meta = build_synthetic(c)
    t0 = time.time()
    pl, b1, plan, info = plan_joint(sc, x0, ds=c.get("ds", 15.0), max_iter=c.get("max_iter", 1500),
                                    kinds=tuple(c.get("starts", ("geo", "geo_crab", "sim"))))
    out = dict(case=c, nlp_ok=info["nlp_ok"], margin=info.get("margin"), cpu=time.time() - t0,
               starts={k: v[0] for k, v in (info.get("starts") or {}).items()})
    if b1 is not None:
        out["t_pass"] = float(b1.X[-1, 6])
        out["gate1"] = gate_kinematics(b1, meta["s_b1"], 0.0)
        out["gate2"] = gate_kinematics(b1, meta["s_b2"], meta["off"])
        out["max_rudder_deg"] = float(np.degrees(np.abs(b1.X[:, 5]).max()))
        out["max_psi_deg"] = float(np.degrees(np.abs(b1.X[:, 1]).max()))
    print(f"Uc={c['Vc'] * c['direction']:+.1f} D={c['D_L']}L margin={out['margin']}", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2/dev_sweep_Uc.json")
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--vessel", default="gms")
    ap.add_argument("--off", type=float, default=0.5)
    ap.add_argument("--width", type=float, default=4.0)
    ap.add_argument("--D", type=float, nargs="+", default=[2.0, 3.0, 4.0])
    ap.add_argument("--Uc", type=float, nargs="+", default=[-2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2])
    ap.add_argument("--max_iter", type=int, default=500)
    ap.add_argument("--starts", nargs="+", default=["geo", "geo_crab"])
    a = ap.parse_args()
    cases = [dict(vessel=a.vessel, D_L=D, off_L=a.off, width_B=a.width, Vc=abs(u),
                  direction=(1 if u >= 0 else -1), oblique_deg=0.0, max_iter=a.max_iter, starts=a.starts) for D in a.D for u in a.Uc]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    done = set()
    jl = Path(a.out).with_suffix(".jsonl")
    if jl.exists():
        for line in jl.read_text().splitlines():
            done.add(json.dumps(json.loads(line)["case"], sort_keys=True))
    todo = [c for c in cases if json.dumps(c, sort_keys=True) not in done]
    with Pool(a.workers) as pool, open(jl, "a") as fh:
        for r in pool.imap_unordered(one, todo, chunksize=1):
            fh.write(json.dumps(r, default=str) + "\n")
            fh.flush()
    res = [json.loads(line) for line in jl.read_text().splitlines()]
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
