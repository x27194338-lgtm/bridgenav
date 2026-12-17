"""v2 experiment E3 - St. Louis harbour with measured currents (three USGS surveys).

Real geometry (USACE IENC U37UM155: MLK, Eads, Poplar Street, MacArthur bridges, official sailing
line) and depth-averaged ADCP currents of May 2016, August 2020 and May 2024 at the Poplar Street
(I-55) / MacArthur pair, optionally scaled. Per case (survey, scale, direction, navigator):
  OURS       full-passage plan (v1 planner, best of geo / geo_crab starts) with its closed-loop
             certificate, and the crossing kinematics + crab decomposition at every bridge axis
             computed with the LOCAL measured current (tests notes/v2_theory.md in a
             non-uniform field);
  SAIL-ILOS  integral-LOS tracking of the official sailing line (current practice in fast-time
             simulation studies);
  L<k>/T<s>  receding-horizon navigator with a distance (k ship lengths) or time (s seconds of
             ground travel at the mean along-path ground speed) look-ahead;
  Linf       the same receding-horizon navigator with the whole passage in view (reference).
Each navigator runs in closed loop once in the nominal field and n_mc times in perturbed fields
(paired seeds across navigators).
Usage:
  python experiments/v2/run_site.py --config experiments/configs/v2/site.yaml --out results/v2/site --workers 32
Requires data/usgs_stl_2016 (prepared by scripts/v2_prepare_data.py) and the bundled 2020/2024 data.
"""
import math
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import bridgenav.site_stlouis as site_stlouis  # noqa: E402
from bridgenav.site_stlouis import build_stlouis  # noqa: E402
from bridgenav.vessels import gms  # noqa: E402
from bridgenav.experiment import run_closed_loop, assess, _clean  # noqa: E402
from bridgenav.closedloop import ILOSFollower, PlanTracker  # noqa: E402
from bridgenav.rh import RecedingHorizon  # noqa: E402
from bridgenav.planner import T_SCALE  # noqa: E402
from bridgenav.v2tools import plan_joint_v2, crab_terms  # noqa: E402
from bridgenav import runner  # noqa: E402

site_stlouis.SURVEYS.setdefault("2016", "data/usgs_stl_2016")
NAMES_DOWN = ["MLK", "Eads", "Poplar Street", "MacArthur"]


def local_current(sc, x, y, th):
    vx, vy = sc.current.velocity(x, y)
    return float(vx * math.cos(th) + vy * math.sin(th)), float(-vx * math.sin(th) + vy * math.cos(th))


def bridge_kinematics(sc, plan, openings, U, direction):
    """Crossing kinematics at each bridge axis (curved path: angles relative to the local tangent)."""
    s, X = plan.s, plan.X
    n, psi, u, v, r = X[:, 0], X[:, 1], X[:, 2], X[:, 3], X[:, 4]
    dnds = np.gradient(n, s)
    names = NAMES_DOWN if direction > 0 else NAMES_DOWN[::-1]
    out = []
    for name, (sb, nl, nr) in zip(names, openings):
        f = lambda a: float(np.interp(sb, s, a))  # noqa: E731
        x, y, th, kap = sc.path.eval(sb)
        nn = f(n)
        chi = math.atan(f(dnds) / max(1.0 - kap * nn, 0.05))
        psi_rel = math.atan2(math.sin(f(psi) - th), math.cos(f(psi) - th))
        px, py = sc.path.to_xy(sb, nn)
        Uc, Vx = local_current(sc, float(px), float(py), th)
        k = dict(bridge=name, s=sb, width=nr - nl, n_off=nn - 0.5 * (nl + nr), chi_deg=math.degrees(chi),
                 psi_deg=math.degrees(psi_rel), skew_deg=math.degrees(psi_rel - chi),
                 drift_w_deg=math.degrees(math.atan2(-f(v), f(u))), r_deg_s=math.degrees(f(r)), u=f(u),
                 Uc=Uc, Vx=Vx)
        k["crab"] = crab_terms(k, U, Uc, Vx)
        out.append(k)
    return out


def mean_ground_speed(sc, U):
    ss = np.linspace(sc.s0, sc.s1 or sc.path.length, 200)
    vals = []
    for s in ss:
        x, y, th, _ = sc.path.eval(s)
        vals.append(U + local_current(sc, x, y, th)[0])
    return float(np.mean(vals))


def run_case(c):
    v = gms(depth=c.get("depth", 10.0))
    direction = int(c["direction"])
    sc, x0, meta, site = build_stlouis(ROOT, v, direction=direction, survey=str(c["survey"]),
                                       scale=float(c["scale"]), depth=c.get("depth", 10.0))
    U, L = v.U0, v.L
    Ug = mean_ground_speed(sc, U)
    nav = str(c["nav"])
    out = dict(meta=meta, nav=nav, U=U, Ug_mean=Ug)
    unc = c.get("uncertainty", dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15, ell=300.0))
    noise = c.get("noise", dict(pos=0.5, psi=np.radians(0.2), r=np.radians(0.01)))
    if nav == "OURS":
        pl, b1, plan, info = plan_joint_v2(sc, x0, ds=c.get("ds", 15.0), kinds=tuple(c.get("starts", ("geo", "geo_crab"))),
                                           wall=float(c.get("wall", 600.0)))
        out["plan"] = dict(info)
        if b1 is not None:
            out["plan"]["passage_time"] = float(b1.X[-1, 6] * T_SCALE)
            out["bridges"] = bridge_kinematics(sc, b1, meta["openings"], U, direction)
            if c.get("certify", True):
                cert = assess(pl, b1)
                out["plan"]["cert1"] = cert
                out["plan"]["m_lo"] = cert.get("m_lo") if cert.get("certified") else None
        fac = (lambda: PlanTracker(pl, plan)) if plan is not None else None
    elif nav == "SAIL-ILOS":
        fac = lambda: ILOSFollower(sc.vessel, sc.path)  # noqa: E731
    else:
        if nav == "Linf":
            H = math.inf
        else:
            H = float(nav[1:]) * L if nav.startswith("L") else max(Ug, 0.1) * float(nav[1:])
        out["H"], out["H_L"] = H, (H / L if math.isfinite(H) else None)
        kw = dict(replan_every=float(c.get("replan_every_L", 1.5)) * L, ds=c.get("ds", 15.0))
        fac = lambda: RecedingHorizon(sc, horizon=H, **kw)  # noqa: E731
    scen = f"{c['survey']}|{c['scale']}|{direction}"
    n_mc = int(c.get("n_mc_rh", 5) if nav.startswith(("L", "T")) else c.get("n_mc", 0))
    seeds = [None] + [zlib.crc32(f"{scen}|{k}".encode()) & 0x7FFFFFFF for k in range(n_mc)]
    runs = []
    for sd in seeds:
        if fac is None:
            runs.append(dict(seed=sd, failure=True, note="no plan"))
            continue
        r = (run_closed_loop(sc, fac()) if sd is None else
             run_closed_loop(sc, fac(), mc_seed=sd, unc=unc, noise=noise))
        r["seed"] = sd
        runs.append(r)
    out["nominal"] = runs[0]
    out["mc"] = runs[1:]
    return _clean(out)


def cost(c):
    nav = str(c.get("nav"))
    rh = nav.startswith(("L", "T"))
    return (1 + int(c.get("n_mc_rh", 5) if rh else c.get("n_mc", 0))) * (6.0 if rh else 1.0) * (1.0 + float(c.get("scale", 1.0)))


if __name__ == "__main__":
    runner.main(run_case, __doc__, cost=cost)
