"""Experiment building blocks shared by the server scripts (scenarios, methods, metrics).

All functions take plain dictionaries (picklable) so that they can run in worker processes.

Outcome of a planning problem (one per method and case), see certify.py and bounds.py:
  CERTIFIED          an admissible trajectory with positive clearance exists and was verified by
                     re-simulating the exact model (constructive proof, lower bound m_lo > 0);
  PROVEN_INFEASIBLE  the kinematic outer bound m_hi < 0: no admissible trajectory is collision-free
                     (under the stated envelope assumption);
  SOLVER_FAILURE     no multi-start converged and the outer bound does not decide the case;
  NO_CERTIFICATE     the NLP converged (locally) but its trajectory has no positive verified
                     clearance, and the outer bound does not decide the case.
Only the first two are mathematical statements about the problem; the last two are statements
about the algorithm.
"""
from __future__ import annotations

from dataclasses import replace
import hashlib
import json
import math
import time
from pathlib import Path
import numpy as np

from .vessels import gms, kvlcc2
from .scenes import two_bridge_scene
from .currents import PathAligned
from .planner import Scenario, PassagePlanner, PlanResult, T_SCALE
from .pathref import RefPath
from .closedloop import simulate, ILOSFollower, PlanTracker
from .uncertainty import PerturbedCurrent
from .certify import certify
from .bounds import estimate_envelope, outer_bound, check_trajectory

CACHE = Path(__file__).absolute().parents[2] / "results" / "cache"
STATUSES = ("CERTIFIED", "PROVEN_INFEASIBLE", "NO_CERTIFICATE", "SOLVER_FAILURE")


# ----------------------------------------------------------------------------- helpers
def case_id(d: dict) -> str:
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:12]


def seed_of(cid: str, k: int = 0) -> int:
    return (int(cid, 16) + 7919 * k) % (2 ** 31 - 1)


def make_vessel(cfg):
    if cfg.get("vessel", "gms") == "gms":
        return gms(depth=cfg.get("depth", 10.0), rudder_rate_deg=cfg.get("rudder_rate", 5.0))
    return kvlcc2(L=cfg.get("L", 200.0), U0=cfg.get("U0", 4.0),
                  rudder_rate_deg=cfg.get("rudder_rate", 2.32))


def classify(cert_ok: bool, nlp_ok: bool, m_hi=None) -> str:
    if cert_ok:
        return "CERTIFIED"
    if m_hi is not None and np.isfinite(m_hi) and m_hi < 0.0:
        return "PROVEN_INFEASIBLE"
    return "NO_CERTIFICATE" if nlp_ok else "SOLVER_FAILURE"


def _clean(d):
    """JSON-safe floats (inf/nan -> None)."""
    if isinstance(d, dict):
        return {k: _clean(v) for k, v in d.items()}
    if isinstance(d, (list, tuple)):
        return [_clean(v) for v in d]
    if isinstance(d, (float, np.floating)):
        return float(d) if np.isfinite(d) else None
    if isinstance(d, (np.integer,)):
        return int(d)
    if isinstance(d, np.bool_):
        return bool(d)
    return d


# ----------------------------------------------------------------------------- synthetic scenes
def build_synthetic(cfg):
    """Two-bridge scene in ship-length units.

    cfg: vessel, D_L (axis spacing / L), off_L (lateral offset of opening centres / L), width_B
    (clear opening width / B), Vc (m/s), direction (+1 downbound: current along travel; -1 upbound),
    oblique_deg (flow angle to the channel in the bridge zone), pier_lat, pier_long (m).
    """
    v = make_vessel(cfg)
    L, B = v.L, v.B
    D = cfg["D_L"] * L
    off = cfg["off_L"] * L
    width = cfg["width_B"] * B
    s_b1 = cfg.get("approach_L", 6.0) * L
    total = s_b1 + D + cfg.get("exit_L", 4.0) * L
    path, piers, openings, kinds, (bl, br) = two_bridge_scene(
        D=D, offset=off, width1=width, width2=width, s_b1=s_b1, total=total,
        pier_lat=cfg.get("pier_lat", 12.0), pier_long=cfg.get("pier_long", 25.0),
        skew_deg=cfg.get("skew_deg", 0.0), return_kinds=True,
        bank_left=-(cfg.get("river_half_L", 3.0) * L + width),
        bank_right=cfg.get("river_half_L", 3.0) * L + width + max(off, 0.0))
    zone = (s_b1 + D / 2, D / 2 + 2.0 * L)
    Vc = cfg.get("Vc", 0.0)
    cur = PathAligned(Vc, theta0=0.0, oblique_deg=cfg.get("oblique_deg", 0.0),
                      downstream=int(cfg.get("direction", 1)), oblique_zone=zone) if Vc > 0 else None
    sc = Scenario(vessel=v, path=path, piers=piers, current=cur, openings=openings,
                  bank_left=lambda s, b=bl: b, bank_right=lambda s, b=br: b, name="synthetic")
    x0 = np.array([0.0, 0.0, v.U0, 0.0, 0.0, 0.0, 0.0])
    meta = dict(L=L, B=B, D=D, off=off, width=width, s_b1=s_b1, s_b2=s_b1 + D, total=total)
    return sc, x0, meta


# ----------------------------------------------------------------------------- planning methods
def plan_joint(sc, x0, ds=15.0, kinds=("geo", "geo_crab", "sim"), continuation=False, jit=False,
               max_iter=1500):
    pl = PassagePlanner(sc, ds=ds, jit=jit)
    t0 = time.time()
    b1, b2, tab = pl.solve_multistart(x0, kinds=kinds, continuation=continuation, max_iter=max_iter)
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


def plan_blind(sc, x0, **kw):
    scb = replace(sc, current=None)
    return plan_joint(scb, x0, continuation=False, **kw)


def concat_plans(p1: PlanResult, p2: PlanResult) -> PlanResult:
    """Sequential plan as one rudder schedule (window 2 starts at the end state of window 1)."""
    X2 = p2.X.copy()
    X2[:, 6] += p1.X[-1, 6]
    return PlanResult(ok=p1.ok and p2.ok, status=f"{p1.status}|{p2.status}", margin=min(p1.margin, p2.margin),
                      s=np.concatenate([p1.s, p2.s[1:]]), X=np.vstack([p1.X, X2[1:]]),
                      U=np.concatenate([p1.U, p2.U]), xy=np.vstack([p1.xy, p2.xy[1:]]),
                      solve_time=p1.solve_time + p2.solve_time, n_iter=p1.n_iter + p2.n_iter, stage=2, kc=1.0)


def plan_sequential(sc, x0, meta, ds=15.0, jit=False, max_iter=1500):
    """Myopic sequential planning: window 1 sees bridge 1 (and bridge-2 piers within reach of its
    hull); window 2 starts from the end state of window 1. Returns NLP margins and the concatenated
    plan (or None)."""
    L = sc.vessel.L
    s_cut = meta["s_b1"] + 0.5 * L + 60.0
    reach = 0.5 * L + 60.0
    sc1 = replace(sc, s1=s_cut, openings=[o for o in sc.openings if o[0] < s_cut + reach])
    pl1 = PassagePlanner(sc1, ds=ds, jit=jit, terminal_heading_tol_deg=30.0)
    a1, a2, _ = pl1.solve_multistart(x0, kinds=("geo", "geo_crab"), continuation=sc.current is not None,
                                     max_iter=max_iter)
    if a1 is None:
        return dict(m1=None, m2=None, margin=None, nlp_ok=False), None
    p1 = a2 if (a2 is not None and a2.ok) else a1
    xe = p1.X[-1].copy()
    xe[6] = 0.0
    xe[5] = float(np.clip(xe[5], -pl1.delta_plan, pl1.delta_plan))
    sc2 = replace(sc, s0=float(p1.s[-1]), openings=[o for o in sc.openings if o[0] > s_cut])
    pl2 = PassagePlanner(sc2, ds=ds, jit=jit)
    c1, c2, _ = pl2.solve_multistart(xe, kinds=("geo", "geo_crab"), continuation=sc.current is not None,
                                     max_iter=max_iter)
    if c1 is None:
        return dict(m1=float(a1.margin), m2=None, margin=None, nlp_ok=False), None
    p2 = c2 if (c2 is not None and c2.ok) else c1
    return (dict(m1=float(a1.margin), m2=float(c1.margin), margin=float(min(a1.margin, c1.margin)), nlp_ok=True),
            concat_plans(p1, p2))


# ----------------------------------------------------------------------------- certificates / bounds
def envelope_for(vessel, delta_plan_deg=20.0, sc=None):
    """Assumption A for the vessel; with `sc`, the battery also runs inside the scenario current."""
    return estimate_envelope(vessel, math.radians(delta_plan_deg), cache_dir=CACHE, sc=sc)


def assess(pl, plan, current="nominal", env=None, mode="closed"):
    """Certificate of a plan (+ envelope/progress check of the certified trajectory).
    mode "closed": the deployed controller (feed-forward + TV-LQR, rudder <= delta_plan) - the
    certificate; mode "open": replay of the rudder schedule alone (diagnostic of the prediction)."""
    if plan is None:
        return dict(certified=False, admissible=False, m_lo=None, reason="no plan", mode=mode)
    c = (certify(pl, plan, mode=mode) if current == "nominal"
         else certify(pl, plan, current=current, mode=mode))
    d = c.as_dict()
    if env is not None and c.traj is not None:
        T, Y = c.traj
        tc = check_trajectory(env, pl.sc, Y)
        d["traj_check"] = tc
        # admissible set of the planning problem: P progresses monotonically and the heading stays
        # within the deviation bound (enforced at the NLP nodes; 1 deg tolerance between nodes)
        adm = bool(d["admissible"] and tc["p_progress_ok"]
                   and (tc["max_heading_dev_deg"] or 0.0) <= math.degrees(pl.psi_dev) + 1.0)
        if not adm and d["admissible"]:
            d["reason"] = (d["reason"] + "; " if d["reason"] != "certified" else "") + "progress/heading"
        d["admissible"] = adm
        d["certified"] = bool(d["certified"] and adm)
        d["m_lo"] = d["m_lo"] if adm else None
        d["envelope_ok"] = bool(tc["ok"])        # Assumption A on this trajectory
    return d


def bound_case(sc, x0, env, **kw):
    try:
        return outer_bound(sc, x0, env, **kw)
    except Exception as e:  # noqa: BLE001
        return dict(m_hi=None, error=repr(e)[:300])


# ----------------------------------------------------------------------------- closed loop
def run_closed_loop(sc, controller, mc_seed=None, unc=None, noise=None, s_end=None, dt=0.5,
                    T_max=6000.0):
    """One closed-loop run; the true current is the nominal one perturbed (if mc_seed given)."""
    rng = np.random.default_rng(mc_seed) if mc_seed is not None else None
    cur = sc.current
    if mc_seed is not None:
        cur = PerturbedCurrent(sc.current, rng, **(unc or {}))
    if hasattr(controller, "bind_current"):      # controllers that measure the current (v2); seeded (reproducible)
        controller.bind_current(cur, np.random.default_rng(7919 if mc_seed is None else mc_seed + 7919))
    v = sc.vessel
    x0 = np.array([0.0, 0.0, 0.0, v.U0, 0.0, 0.0, 0.0])
    px, py = sc.path.to_xy(sc.s0, 0.0)
    x0[0], x0[1] = px, py
    x0[2] = float(sc.path.eval(sc.s0)[2])
    t0 = time.time()
    r = simulate(v, x0, controller, sc.piers, sc.path, (s_end or sc.s1 or sc.path.length) - 5.0, current=cur,
                 T_max=T_max, dt=dt, depth_fn=sc.depth, noise=noise, rng=rng, land=sc.land,
                 bank_left=sc.bank_left, bank_right=sc.bank_right)
    d = np.abs(np.degrees(r.X[:, 6]))
    out = dict(min_clearance=float(r.min_clearance), contact=bool(r.contact), finished=bool(r.finished),
               min_bank_clearance=float(r.info.get("min_bank_clearance", np.inf)),
               grounding=bool(r.info.get("grounding", False)),
               max_rudder_deg=float(d.max()), frac_rudder_gt20=float(np.mean(d > 20.0)),
               time=float(r.t[-1]), sim_cpu=time.time() - t0)
    # failure: contact with a pier or closed span, grounding (hull touches land/bank), or a passage
    # that is not completed within T_max (e.g. a ship that stalls or turns away)
    out["failure"] = bool(out["contact"] or out["grounding"] or not out["finished"])
    out["reason"] = ("contact" if out["contact"] else "grounding" if out["grounding"]
                     else "unfinished" if not out["finished"] else "")
    out["clr_bridge"] = bridge_clearances(sc, r)
    if hasattr(controller, "summary"):
        out["rh"] = controller.summary()
    return out


def bridge_clearances(sc, r, extra=60.0):
    """Minimum hull-obstacle clearance while the midship is within L/2 + `extra` m of each bridge
    axis (sc.openings arc lengths; one value per distinct axis, upstream first along the path)."""
    s = np.asarray(r.info.get("s", []), float)
    C = np.asarray(r.clearance, float)
    if not len(s) or not getattr(sc, "openings", None):
        return []
    axes = sorted({round(float(o[0]), 1) for o in sc.openings})
    half = 0.5 * sc.vessel.L + extra
    out = []
    for a in axes:
        m = np.abs(s - a) <= half
        out.append(round(float(np.min(C[m])), 3) if m.any() else None)
    return out


RH_METHODS = ("OURS-RH", "BLIND-RH")


def is_rh(method):
    return method.startswith("RH-") or method in RH_METHODS


def controller_for(method, sc, x0, meta, cache, ds=15.0, jit=False, rh_kw=None):
    """Return a fresh controller for one run (plans are cached per scenario/method).

    CL-ILOS   : ILOS + PID autopilot on the geometric path through the opening centres
    OURS      : full-passage certified plan (computed once) + spatial TV-LQR tracker
    OURS-LOS  : the same plan's path followed by ILOS (ablation of the feed-forward)
    BLIND     : current-blind full-passage plan + TV-LQR
    OURS-RH   : full-horizon (shrinking) replanning every 1.5 L with the same planner and tracker
    BLIND-RH  : OURS-RH with a current-blind planning model
    RH-<k>L   : receding horizon of k ship lengths, otherwise identical to OURS-RH
    """
    from .rh import RecedingHorizon
    if method == "CL-ILOS":
        if "cl_path" not in cache:
            pl = PassagePlanner(sc, ds=ds)
            cache["cl_path"] = RefPath(pl.guess_path_xy(x0), ds=2.0)
        return ILOSFollower(sc.vessel, cache["cl_path"])
    if method in ("OURS", "OURS-LOS"):
        if "ours" not in cache:
            cache["ours"] = plan_joint(sc, x0, ds=ds, jit=jit)
        pl, b1, plan, info = cache["ours"]
        if plan is None:
            return None
        if method == "OURS":
            return PlanTracker(pl, plan)
        return ILOSFollower(sc.vessel, RefPath(plan.xy, ds=2.0))
    if method == "BLIND":
        if "blind" not in cache:
            cache["blind"] = plan_blind(sc, x0, ds=ds, jit=jit)
        pl, b1, plan, info = cache["blind"]
        return None if plan is None else PlanTracker(pl, plan)
    if is_rh(method):
        kw = dict(replan_every=1.5 * sc.vessel.L, ds=ds)
        kw.update(rh_kw or {})
        if method == "OURS-RH":
            return RecedingHorizon(sc, horizon=math.inf, **kw)
        if method == "BLIND-RH":
            return RecedingHorizon(sc, horizon=math.inf, plan_scenario=replace(sc, current=None), **kw)
        H = float(method.split("-")[1].rstrip("L")) * sc.vessel.L
        return RecedingHorizon(sc, horizon=H, **kw)
    raise ValueError(method)


def plan_info(method, cache, sc=None, certify_plan=True, env=None):
    """Planning record of a plan-based method, with the certificate of the plan in the nominal
    (true) current: for BLIND this shows the gap between the planned and the real clearance."""
    key = {"OURS": "ours", "OURS-LOS": "ours", "BLIND": "blind"}.get(method)
    if not key or key not in cache:
        return {}
    pl, b1, plan, info = cache[key]
    out = dict(info)
    if certify_plan and plan is not None:
        if key == "blind":
            out["cert"] = assess(pl, plan, current=sc.current if sc is not None else None, env=env)
        else:
            out["cert"] = assess(pl, plan, env=env)
            if b1 is not None and b1 is not plan:
                out["cert1"] = assess(pl, b1, env=env)
        out["status"] = classify(bool(out["cert"].get("certified")), b1 is not None)
    elif plan is None:
        out["status"] = classify(False, False)
    return _clean(out)
