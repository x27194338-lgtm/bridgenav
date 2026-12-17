"""v2 experiment E2 - look-ahead needed by a receding-horizon navigator (theory prediction T4).

Same synthetic two-bridge scenes as E1 (run_spacing.py). A navigator that only plans over a
horizon H ahead of the ship (v1 RecedingHorizon: identical planner, tracker, terminal set and
replanning rules as the full-horizon reference) is simulated in closed loop. The horizon is set
either as a distance (horizon_L, in ship lengths) or as a time (horizon_T, in seconds; distance
H = U_g * horizon_T). Prediction (notes/v2_theory.md): with distance horizons the look-ahead
needed grows with the ground speed U_g; with time horizons it is roughly current-independent.

Case keys: vessel, D_L, off_L, width_B, Uc_U, nav ("FULL" plan once + TV-LQR | "Linf" receding horizon
with the whole passage in view - the reference for the horizon study, identical to the other
receding-horizon navigators except for the look-ahead | "L<k>" distance horizon of k ship lengths |
"T<s>" time horizon of s seconds) [or method FULL|RH with horizon_L / horizon_T],
replan_every_L, n_mc (perturbed runs, paired seeds), uncertainty, noise.
Usage:
  python experiments/v2/run_lookahead.py --config experiments/configs/v2/lookahead.yaml --out results/v2/lookahead --workers 32
"""
import math
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from bridgenav.experiment import run_closed_loop, _clean  # noqa: E402
from bridgenav.closedloop import PlanTracker  # noqa: E402
from bridgenav.rh import RecedingHorizon  # noqa: E402
from bridgenav.v2tools import plan_joint_v2  # noqa: E402
from bridgenav import runner  # noqa: E402
sys.path.insert(0, str(ROOT / "experiments" / "v2"))
from run_spacing import build_case  # noqa: E402


def scenario_seed(c, k):
    key = f"{c.get('vessel')}|{c.get('D_L')}|{c.get('off_L')}|{c.get('width_B')}|{c.get('Uc_U')}|{k}"
    return zlib.crc32(key.encode()) & 0x7FFFFFFF


def controller_factory(c, sc, x0, meta):
    """Returns (factory, info): factory() builds a fresh controller for one closed-loop run."""
    L = meta["L"]
    nav = str(c.get("nav", c.get("method", "FULL")))
    if nav == "Linf":                      # full-horizon receding horizon: the reference of the
        kw = dict(replan_every=float(c.get("replan_every_L", 1.5)) * L, ds=c.get("ds", 15.0))
        return (lambda: RecedingHorizon(sc, horizon=math.inf, **kw)), dict(H=math.inf, H_L=math.inf)
    if nav.startswith("L"):
        c = dict(c, method="RH", horizon_L=float(nav[1:]), horizon_T=None)
    elif nav.startswith("T"):
        c = dict(c, method="RH", horizon_T=float(nav[1:]))
    elif nav == "FULL":
        c = dict(c, method="FULL")
    if c["method"] == "FULL":
        pl, b1, plan, info = plan_joint_v2(sc, x0, ds=c.get("ds", 15.0), kinds=tuple(c.get("starts", ("geo", "geo_crab"))),
                                           wall=float(c.get("wall", 300.0)))
        fac = (lambda: PlanTracker(pl, plan)) if plan is not None else None
        return fac, dict(plan_margin=info.get("margin"), H=None, H_L=None)
    if c.get("horizon_T") is not None:
        H = max(meta["Ug"], 0.1) * float(c["horizon_T"])
    else:
        H = float(c["horizon_L"]) * L
    kw = dict(replan_every=float(c.get("replan_every_L", 1.5)) * L, ds=c.get("ds", 15.0))
    return (lambda: RecedingHorizon(sc, horizon=H, **kw)), dict(H=H, H_L=H / L)


def run_case(c):
    sc, x0, meta = build_case(c)
    out = dict(meta=meta)
    unc = c.get("uncertainty", dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15, ell=300.0))
    noise = c.get("noise", dict(pos=0.5, psi=np.radians(0.2), r=np.radians(0.01)))
    fac, hinfo = controller_factory(c, sc, x0, meta)
    out.update(hinfo)
    runs = []
    # perturbed runs perturb the current field (v1 uncertainty model) and add measurement noise;
    # in still water there is no field to perturb, so only the nominal run is made
    n_mc = int(c.get("n_mc", 0)) if sc.current is not None else 0
    seeds = [None] + [scenario_seed(c, k) for k in range(n_mc)]
    for sd in seeds:
        if fac is None:
            runs.append(dict(seed=sd, failure=True, note="no plan"))
            continue
        if sd is None:
            r = run_closed_loop(sc, fac())
        else:
            r = run_closed_loop(sc, fac(), mc_seed=sd, unc=unc, noise=noise)
        r["seed"] = sd
        runs.append(r)
    out["nominal"] = runs[0]
    out["mc"] = runs[1:]
    return _clean(out)


def cost(c):
    base = 2.5 if c.get("vessel") == "kvlcc2" else 1.0
    return base * (1 + int(c.get("n_mc", 0))) * (1.0 if str(c.get("nav", "FULL")) == "FULL" else 2.0)


if __name__ == "__main__":
    runner.main(run_case, __doc__, cost=cost)
