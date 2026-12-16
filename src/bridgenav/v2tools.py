"""v2 helpers (research/v2 branch). The v1 modules are used unchanged; this module only adds

- PassagePlannerV2: the v1 NLP with IPOPT wall/CPU-time limits per solve (robustness on servers:
  the v1 'sim' start can crawl through restoration for strong opposing currents at short spacing),
- plan_joint_v2: v1 plan_joint with that planner,
- gate_kinematics: course, heading, hull-track skew and drift of a plan at a bridge axis,
- crab_terms: the crab decomposition beta_g = beta_w + (U_c/U) chi - V_x/U (notes/v2_theory.md),
- single_opening_margin: margin of a straight, crabbed crossing of one opening (reference m0).
"""
from __future__ import annotations

import math
import time

import numpy as np

from .planner import PassagePlanner


class PassagePlannerV2(PassagePlanner):
    def __init__(self, sc, ds=15.0, wall=300.0, **kw):
        super().__init__(sc, ds=ds, **kw)
        self.wall = float(wall)

    def _ensure_solver(self, max_iter, tol, print_level):
        if self._opti is None:
            self._build_nlp()
        key = (max_iter, tol, print_level)       # same 3-tuple as v1 (track() re-applies it)
        if self._solver_key != key:
            opts = {"print_time": False, "expand": self.expand == "nlp"}
            if self.jit:
                opts.update({"jit": True, "compiler": "shell",
                             "jit_options": {"flags": ["-O1"], "verbose": False}})
            iopts = {"print_level": print_level, "max_iter": max_iter, "tol": tol,
                     "acceptable_tol": 1e-4, "acceptable_iter": 10, "mu_strategy": "adaptive",
                     "linear_solver": "mumps", "sb": "yes",
                     "max_wall_time": self.wall, "max_cpu_time": 2.0 * self.wall}
            self._opti.solver("ipopt", opts, iopts)
            self._solver_key = key


def plan_joint_v2(sc, x0, ds=15.0, kinds=("geo", "geo_crab"), max_iter=1500, wall=300.0, jit=False,
                  **planner_kw):
    pl = PassagePlannerV2(sc, ds=ds, wall=wall, jit=jit, **planner_kw)
    t0 = time.time()
    b1, b2, tab = pl.solve_multistart(x0, kinds=kinds, continuation=False, max_iter=max_iter)
    cpu = time.time() - t0
    conv = [v[0] for v in tab.values() if str(v[1]) in ("Solve_Succeeded", "Solved_To_Acceptable_Level")]
    info = dict(cpu=cpu, starts={k: [float(v[0]), str(v[1]), float(v[2])] for k, v in tab.items()},
                nlp_ok=b1 is not None, n_converged=len(conv),
                start_spread=float(max(conv) - min(conv)) if len(conv) > 1 else 0.0)
    if b1 is None:
        return pl, None, None, info
    plan = b2 if (b2 is not None and b2.ok) else b1
    info.update(margin=float(b1.margin), exec_margin=float(plan.margin), exec_stage=int(plan.stage))
    return pl, b1, plan, info


def gate_kinematics(plan, s_gate, n_centre, path_heading=0.0):
    """Kinematics of a plan where its midship crosses the bridge axis s = s_gate (straight path).

    chi: ground course relative to the channel (slope of the midship track), psi: heading
    relative to the channel, skew = psi - chi (hull-to-track angle), drift_w = atan(-v/u)
    (hydrodynamic drift of the water-relative velocity), r: yaw rate, n_off: lateral offset of
    the midship from the opening centre."""
    s, X = plan.s, plan.X
    n, psi, u, v, r = X[:, 0], X[:, 1] - path_heading, X[:, 2], X[:, 3], X[:, 4]
    dnds = np.gradient(n, s)
    f = lambda a: float(np.interp(s_gate, s, a))  # noqa: E731
    chi = math.atan(f(dnds))
    return dict(n_off=f(n) - n_centre, psi_deg=math.degrees(f(psi)), chi_deg=math.degrees(chi),
                skew_deg=math.degrees(f(psi) - chi), drift_w_deg=math.degrees(math.atan2(-f(v), f(u))),
                r_deg_s=math.degrees(f(r)), u=f(u), v=f(v))


def crab_terms(k, U, Uc, Vx=0.0):
    """Predicted skew (deg) and its three contributions for gate kinematics k (small angles)."""
    rep = (Uc / U) * k["chi_deg"]
    stat = -math.degrees(Vx / U)
    return dict(pred=k["drift_w_deg"] + rep + stat, drift=k["drift_w_deg"], repositioning=rep, static=stat)


def single_opening_margin(L, B, W, U, Uc=0.0, Vx=0.0):
    """Margin of a straight crossing of one opening of clear width W, crabbing into a uniform
    cross-current V_x (rectangle L x B, heading psi with U sin(psi) = -V_x relative to water)."""
    if abs(Vx) >= U:
        return float("-inf")
    psi = math.asin(-Vx / U)
    w = B * math.cos(psi) + L * abs(math.sin(psi))
    return 0.5 * (W - w)
