"""v2 experiment E1 - spacing, offset and current on synthetic two-bridge scenes (theory test).

Tests the predictions of notes/v2_theory.md with the v1 joint planner (best of the 'geo' and
'geo_crab' starts) and the v1 closed-loop certificate:
  - optimal margin m*(D, Delta, W, U_c/U) for two validated hulls (GMS inland ship, KVLCC2 form),
  - crossing kinematics at both bridge axes and the crab decomposition of the hull-track skew,
  - the certified lower bound m_lo of every reported margin.
Optional E1b keys put a cross-flow change at the second bridge only (aligned spans, Delta = 0).

Case keys: vessel, D_L, off_L, width_B, Uc_U (U_c/U, > 0 downbound), xflow2_deg (optional),
certify (bool), outer_bound (bool), starts, max_iter, wall.
Usage:
  python experiments/v2/run_spacing.py --config experiments/configs/v2/spacing.yaml --out results/v2/spacing --workers 32
"""
import math

import numpy as np
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from bridgenav.experiment import build_synthetic, make_vessel, assess, envelope_for, bound_case, _clean  # noqa: E402
from bridgenav.currents import PathAligned  # noqa: E402
from bridgenav.planner import T_SCALE  # noqa: E402
from bridgenav.v2tools import plan_joint_v2, gate_kinematics, crab_terms, single_opening_margin  # noqa: E402
from bridgenav import runner  # noqa: E402


def build_case(c):
    v = make_vessel(c)
    U = v.U0
    Uc = float(c.get("Uc_U", 0.0)) * U
    cfg = dict(c)
    cfg["Vc"] = abs(Uc)
    cfg["direction"] = 1 if Uc >= 0 else -1
    cfg["oblique_deg"] = 0.0
    sc, x0, meta = build_synthetic(cfg)
    xf = float(c.get("xflow2_deg", 0.0))
    if xf and abs(Uc) > 0:
        L = meta["L"]
        cur = PathAligned(abs(Uc), theta0=0.0, oblique_deg=xf, downstream=cfg["direction"],
                          oblique_zone=(meta["s_b2"], c.get("xflow_half_L", 1.5) * L))
        sc = replace(sc, current=cur)
    meta.update(U=U, Uc=Uc, Ug=U + Uc, xflow2_deg=xf)
    return sc, x0, meta


def run_case(c):
    sc, x0, meta = build_case(c)
    L, B, W, U, Uc = meta["L"], meta["B"], meta["width"], meta["U"], meta["Uc"]
    pl, b1, plan, info = plan_joint_v2(sc, x0, ds=c.get("ds", 15.0), kinds=tuple(c.get("starts", ("geo", "geo_crab"))),
                                       max_iter=int(c.get("max_iter", 1500)), wall=float(c.get("wall", 300.0)))
    out = dict(meta=meta, joint=dict(info))
    # reference: straight crossing of a single opening (upstream and downstream cross-flow)
    Vx2 = Uc * math.sin(math.radians(meta["xflow2_deg"]))
    out["m0"] = min(single_opening_margin(L, B, W, U, Uc, 0.0), single_opening_margin(L, B, W, U, Uc, Vx2))
    if b1 is None:
        return _clean(out)
    out["joint"]["passage_time"] = float(b1.X[-1, 6] * T_SCALE)
    # transit diagnostics: near-zero ground speed with large heading = ferry glide (strong opposing
    # current); such plans are valid but hard to track, so they are reported separately
    tt = b1.X[:, 6] * T_SCALE
    sd = np.diff(b1.s) / np.maximum(np.diff(tt), 1e-9)
    out["joint"]["min_ground_speed"] = float(sd.min())
    out["joint"]["max_heading_deg"] = float(np.degrees(np.abs(b1.X[:, 1]).max()))
    gates = {}
    for g, (sg, nc) in (("gate1", (meta["s_b1"], 0.0)), ("gate2", (meta["s_b2"], meta["off"]))):
        k = gate_kinematics(b1, sg, nc)
        # local current at the midship crossing point (straight path along x: x = s, y = n)
        if sc.current is not None:
            vcx, vcy = sc.current.velocity(float(sg), float(k["n_off"] + nc))
        else:
            vcx, vcy = 0.0, 0.0
        k["Uc_local"], k["Vx_local"] = float(vcx), float(vcy)
        k["crab"] = crab_terms(k, U, float(vcx), float(vcy))
        gates[g] = k
    out["gates"] = gates
    if c.get("certify", True):
        cert = assess(pl, b1)
        out["joint"]["cert1"] = cert
        out["joint"]["m_lo"] = cert.get("m_lo") if cert.get("certified") else None
    if c.get("outer_bound", False):
        env = envelope_for(sc.vessel, c.get("delta_plan_deg", 20.0), sc=sc)
        out["outer"] = bound_case(sc, x0, env, **(c.get("bound_kw") or {}))
    return _clean(out)


def cost(c):
    return (2.5 if c.get("vessel") == "kvlcc2" else 1.0) * (1.0 + c.get("D_L", 3.0) / 6.0) * (1.5 if c.get("Uc_U", 0) < -0.4 else 1.0)


if __name__ == "__main__":
    runner.main(run_case, __doc__, cost=cost)
