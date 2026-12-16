"""Development check of the Galilean-scaling hypothesis (small, local).

Hypothesis: in a uniform along-channel current U_c the ship's manoeuvring is unchanged in the
water frame, so the bridge spacing below which the two openings become coupled grows like
U_g = U + U_c (the time between the openings is what matters, not the distance).

Runs the joint planner (NLP margin only, no certificate) for one vessel/offset/width over a
range of spacings D for a few currents and stores the margins.

Usage: python experiments/v2/dev_sweep_D.py --out results/v2/dev_sweep_D.json --workers 5
"""
import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def one(c):
    from bridgenav.experiment import build_synthetic, plan_joint
    sc, x0, meta = build_synthetic(c)
    t0 = time.time()
    pl, b1, plan, info = plan_joint(sc, x0, ds=c.get("ds", 15.0), kinds=tuple(c.get("starts", ("geo", "geo_crab", "sim"))))
    out = dict(case=c, nlp_ok=info["nlp_ok"], margin=info.get("margin"), exec_margin=info.get("exec_margin"),
               starts=info.get("starts"), cpu=time.time() - t0)
    if b1 is not None:
        out["t_pass"] = float(b1.t[-1])
    print(f"{c}: margin={out['margin']} cpu={out['cpu']:.0f}s", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2/dev_sweep_D.json")
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--vessel", default="gms")
    ap.add_argument("--off", type=float, default=0.5)
    ap.add_argument("--width", type=float, default=4.0)
    a = ap.parse_args()
    cases = []
    for Vc, d in ((0.0, 1), (1.0, 1), (1.0, -1)):
        for D in (1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0):
            cases.append(dict(vessel=a.vessel, D_L=D, off_L=a.off, width_B=a.width, Vc=Vc, direction=d,
                              oblique_deg=0.0))
    cases.sort(key=lambda c: -c["D_L"])
    with Pool(a.workers) as pool:
        res = pool.map(one, cases, chunksize=1)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
