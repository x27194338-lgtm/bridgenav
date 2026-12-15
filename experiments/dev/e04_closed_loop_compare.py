"""E04: closed-loop comparison on synthetic misaligned two-bridge scenes (first evidence for H1).

Methods (same vessel, current and steering gear; true current used in simulation):
  CL-ILOS : geometric centreline through the opening centres (smoothed), integral LOS + PID
  BLIND   : kinodynamic plan computed WITHOUT current, tracked by the spatial TV-LQR
  OURS    : kinodynamic plan computed WITH the current field, tracked by the spatial TV-LQR
  OURS-LOS: our planned path followed geometrically by ILOS (tracker ablation)
Usage: python e04_closed_loop_compare.py <out.json> [Vc] [direction +1 down/-1 up] [oblique_deg]
       [D] [offset] [width]
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).absolute().parents[2] / "src"))
from bridgenav.vessels import gms  # noqa: E402
from bridgenav.scenes import two_bridge_scene  # noqa: E402
from bridgenav.currents import PathAligned  # noqa: E402
from bridgenav.planner import Scenario, PassagePlanner  # noqa: E402
from bridgenav.pathref import RefPath  # noqa: E402
from bridgenav.closedloop import simulate, ILOSFollower, PlanTracker  # noqa: E402

out = sys.argv[1]
Vc = float(sys.argv[2]) if len(sys.argv) > 2 else 1.5
direction = int(float(sys.argv[3])) if len(sys.argv) > 3 else 1
oblique = float(sys.argv[4]) if len(sys.argv) > 4 else 15.0
D = float(sys.argv[5]) if len(sys.argv) > 5 else 400.0
off = float(sys.argv[6]) if len(sys.argv) > 6 else 60.0
width = float(sys.argv[7]) if len(sys.argv) > 7 else 70.0

ves = gms(depth=10.0)
s_b1 = 1200.0
total = s_b1 + D + 700.0
path, piers, openings = two_bridge_scene(D=D, offset=off, width1=width, width2=width, s_b1=s_b1,
                                         total=total)
zone = (s_b1 + D / 2, D / 2 + 250.0)
cur = PathAligned(Vc, theta0=0.0, oblique_deg=oblique, downstream=direction, oblique_zone=zone) \
    if Vc > 0 else None
banks = dict(bank_left=lambda s: -250.0, bank_right=lambda s: 250.0 + off)
x0 = np.array([0.0, 0.0, ves.U0, 0.0, 0.0, 0.0, 0.0])
s_end = total - 10.0
res = dict(Vc=Vc, direction=direction, oblique=oblique, D=D, offset=off, width=width, methods={})


def run_cl(name, controller):
    t0 = time.time()
    st0 = np.array([0.0, 0.0, 0.0, ves.U0, 0.0, 0.0, 0.0])
    r = simulate(ves, st0, controller, piers, path, s_end, current=cur, T_max=3000.0, dt=0.5)
    res["methods"][name] = dict(min_clearance=r.min_clearance, contact=bool(r.contact),
                                finished=bool(r.finished),
                                max_rudder_deg=float(np.degrees(np.max(np.abs(r.X[:, 6])))),
                                time=float(r.t[-1]), sim_s=time.time() - t0)
    print(f"{name:9s}: min clearance {r.min_clearance:7.2f} m, contact={r.contact}, "
          f"max rudder {np.degrees(np.max(np.abs(r.X[:, 6]))):5.1f} deg, finished={r.finished}")
    return r


# --- centreline through opening centres
sc = Scenario(vessel=ves, path=path, piers=piers, current=cur, openings=openings, **banks)
pl = PassagePlanner(sc, ds=10.0)
cl_path = RefPath(pl.guess_path_xy(x0), ds=2.0)
run_cl("CL-ILOS", ILOSFollower(ves, cl_path))

# --- ours (current-aware)
r1, r2, starts = pl.solve_multistart(x0, verbose=True)
plan = r2 if (r2 is not None and r2.ok) else r1
res["plan_margin_ours"] = float(r1.margin)
res["plan_time_ours"] = float(sum(v[2] for v in starts.values()) + (r2.solve_time if r2 else 0))
res["starts_ours"] = {k: [float(v[0]), v[1]] for k, v in starts.items()}
print(f"plan (current-aware): margin* {r1.margin:.2f} m [{r1.status}], exec plan margin {plan.margin:.2f}")
run_cl("OURS", PlanTracker(pl, plan))
run_cl("OURS-LOS", ILOSFollower(ves, RefPath(plan.xy, ds=2.0)))

# --- current-blind plan
scb = Scenario(vessel=ves, path=path, piers=piers, current=None, openings=openings, **banks)
plb = PassagePlanner(scb, ds=10.0)
b1, b2, _ = plb.solve_multistart(x0, kinds=("sim", "geo"), verbose=True)
planb = b2 if (b2 is not None and b2.ok) else b1
res["plan_margin_blind"] = float(b1.margin)
print(f"plan (blind): margin* {b1.margin:.2f} m [{b1.status}]")
run_cl("BLIND", PlanTracker(plb, planb))

Path(out).parent.mkdir(parents=True, exist_ok=True)
json.dump(res, open(out, "w"), indent=1)
print("saved", out)
