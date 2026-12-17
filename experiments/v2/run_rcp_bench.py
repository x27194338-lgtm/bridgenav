"""V2 experiment B - risk-calibrated passage planning (RCP) vs baselines, synthetic consecutive openings.

One case = (scene, method, chunk of Monte Carlo seeds). Scenes: two bridges with laterally offset
openings (experiment.build_synthetic): vessel, D_L, off_L, width_B, Uc_U (> 0 downbound).
Navigators (plans are computed once per scene and cached in <out>/plans; every V1-based navigator
executes the SAME v1 plan, and RCP0, POL0, CCP and RCP share the same nominal SCP plan):
  ILOS      integral LOS path following through the opening centres (no plan)
  V1        nominal max-min plan (v1 multistart NLP) + TV-LQR tracker
  V1-LQI    V1 plan + TV-LQR with integral action on the lateral offset
  V1-STIFF  V1 plan + stiff TV-LQR (1 m, 1 deg)
  LQG       V1 plan + TV-LQR + H2-optimal causal feedback on the MEASURED current
            (policyopt.optimize_policy_h2: the classical LQG design with the same sensor and error model)
  HFB       V1 plan + TV-LQR + risk-optimal causal feedback on the history of purified STATE measurements,
            no current sensor (policyopt.optimize_policy_meas; covariance-steering-style history feedback)
  POL       V1 plan + TV-LQR + risk-optimal causal current feedback (policyopt.optimize_policy)
  RCP0      nominal max-min plan by sequential convex programming (RCP phase 1) + TV-LQR
  POL0      RCP0 plan + risk-optimal block policy (RCP phase 2 with the plan frozen: two-step design)
  CCP       plan maximising the risk-calibrated clearance under the TV-LQR alone (RCP phase 2, no policy)
  CC-LQG    plan maximising the risk-calibrated clearance under the closed loop of the FIXED H2 (LQG) current
            feedback, recomputed at every linearisation (stochastic-MPC-style tightening with a fixed
            pre-stabilising feedback; RCP phase 2 with RCPConfig.fixed_policy = "h2")
  RCP       joint risk-calibrated plan + policy
  FUS-RCP   RCP's plan + information-robust feedback: measured current AND purified drift history, with the
            speed-log scale and misalignment as uncertain constants (LOG_PRIOR; trackers.FusedPolicyTracker)
  HIST-RCP  RCP's plan + bias-aware feedback on the purified drift history alone (no current sensor)
  FUS-V1    V1's plan + the fused feedback of FUS-RCP
  V1-RH     v1 planner re-planned every `replan_every_L` ship lengths from the measured state (nominal current)
  RH-CE     as V1-RH, re-planning with the current corrected by the on-board estimate (mpcce.RecedingHorizonCE)
Truth: uncertainty.PerturbedCurrent with the calibrated error model (UNC0: amplitudes relative to the mean
current speed, anisotropic squared-exponential field; see resolve_unc); the planner's model `plan_unc`
(default: the same statistics). Robustness cases (`truth`) change the truth only: error statistics,
sensor noise, a speed-log bias (`log_bias`) or the rudder effectiveness (`rudder_gain`).
Paired seeds across navigators (same currents and sensor noise). Every navigator whose execution the
linear closed-loop model describes also reports the predicted risk (calibration).
A run fails on contact with a pier, grounding, or an unfinished passage (experiment.run_closed_loop); a
navigator whose planner returns no plan fails every run of the scene (status "no plan").

Usage:
  python experiments/v2/run_rcp_bench.py --config experiments/configs/v2/rcp_bench.yaml --out results/v2/rcp_bench --workers 32
"""
import hashlib
import json
import math
import os
import pickle
import sys
import tempfile
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

from bridgenav import runner  # noqa: E402

NOISE = dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01), v=0.05)   # v: speed log
# Calibrated current-error model (experiments/v2/calib_current_uncertainty.py -> results/v2/calib_current.json,
# "pooled"): survey-to-survey residuals at known discharge over the six ordered St. Louis survey pairs,
# relative to the mean current speed: RMS 8.2 % along and 4.1 % across the channel; squared-exponential
# correlation length 28 m (cross-channel e-folding 30-50 m; along the channel the residuals of adjacent
# transects 80 m apart are uncorrelated, so the along-channel length is below ~35 m and not resolved:
# isotropic at the resolved scale); direction (uniform cross-channel residual) 2.3 deg; speed scale 10 %
# (discharge uncertainty, assumed: the survey pairs are compared at known discharge); floor 0.02 m/s.
UNC0 = dict(rel=True, sd_scale=0.10, sd_dir_deg=2.3, sd_field=0.082, sd_field_n=0.041, ell=28.0, ell_n=28.0,
            sd_min=0.02, spectrum="se", K=64)
STIFF = dict(q=(1 / 1.0 ** 2, 1 / math.radians(1) ** 2, 1 / 0.2 ** 2, 1 / math.radians(0.3) ** 2))
# Rudder reserve of the optimised policies (POL, POL0, HFB, RCP): z_d standard deviations of the rudder deviation must
# fit between the planned rudder and the physical limit at every control interval. z_d = 3 keeps the probability of
# saturating anywhere along a passage (about 50 effectively independent intervals) near 10 % (Bonferroni); with z_d = 2
# the optimised policies saturated the rudder in many simulated runs, where the linear model no longer holds.
Z_D = 3.0
# HFB: floor of the error of the purified state measurements (linearisation error of the purification), per station:
# lateral offset, heading, sway, yaw rate; multiplied by `hfb_floor`, tuned on development scenes (GMS, D = 2L and 3L,
# U_c/U = -0.3 and +0.4, 30 runs each: failures 16/120 without floor, 7/120 with factor 1, 5/120 with factor 3; see the
# research log). The best factor is used, which favours the competitor.
HFB_FLOOR_SD = (0.5, math.radians(0.5), 0.02, math.radians(0.02))
HFB_FLOOR = 3.0
SCENE_KEYS = ("vessel", "D_L", "off_L", "width_B", "Uc_U", "approach_L", "exit_L", "pier_lat", "pier_long", "ds")
V1_FAMILY = ("V1", "V1-LQI", "V1-STIFF", "LQG", "HFB", "POL")
BIG_KEYS = ("X", "s", "U", "L", "Psi_h")       # plan-record entries not written to results.jsonl
RCP_FAMILY = ("RCP0", "POL0", "CCP", "RCP", "CC-LQG")
INFO_FAMILY = ("FUS-RCP", "HIST-RCP", "FUS-V1")    # information-robust feedback on a frozen plan (bridgenav.infoset)
LOG_PRIOR = (0.02, 1.0)        # design prior of the speed-log scale (fraction) and misalignment (deg), 1 sd
RUN_FIELDS = ["k", "clr", "contact", "grounding", "bank", "max_rudder", "frac_gt20", "time", "finished", "failure",
              "clr_bridge"]


def scene_key(c):
    return json.dumps({k: c.get(k) for k in SCENE_KEYS}, sort_keys=True)


def _sha(*parts):
    return hashlib.sha1("|".join(json.dumps(p, sort_keys=True, default=str) for p in parts).encode()).hexdigest()[:16]


def resolve_unc(u, Vc):
    """Absolute uncertainty.PerturbedCurrent parameters from an `unc` dict (keys of UNC0).

    rel: field amplitudes are fractions of the mean current speed Vc (m/s), floored at sd_min.
    field_factor, ell_factor: multiply the field amplitudes / correlation lengths (robustness).
    iso: isotropic field (RMS amplitude, geometric-mean length) for curved paths (St. Louis).
    A band-limited field (spectrum "band") is isotropic with the RMS amplitude."""
    u = dict(UNC0, **(u or {}))
    st = float(u["sd_field"])
    sn = None if u.get("sd_field_n") is None else float(u["sd_field_n"])
    if u.get("rel"):
        lo = float(u.get("sd_min", 0.0))
        st = max(st * Vc, lo)
        sn = None if sn is None else max(sn * Vc, lo)
    f = float(u.get("field_factor", 1.0))
    st *= f
    sn = None if sn is None else sn * f
    g = float(u.get("ell_factor", 1.0))
    ell = float(u["ell"]) * g
    ell_n = None if u.get("ell_n") is None else float(u["ell_n"]) * g
    spec = u.get("spectrum", "se")
    if (u.get("iso") or spec != "se") and sn is not None:
        st = math.sqrt(0.5 * (st ** 2 + sn ** 2))
        sn = None
        if spec == "se" and ell_n is not None:
            ell = math.sqrt(ell * ell_n)
        ell_n = None
    out = dict(sd_scale=float(u["sd_scale"]), sd_dir_deg=float(u["sd_dir_deg"]), sd_field=st, sd_field_n=sn,
               ell=ell, ell_n=ell_n, K=int(u.get("K", 64)), spectrum=spec)
    if float(u.get("sd_dir_mid_deg") or 0.0) > 0.0:     # mid-scale direction error (only when used: plan-cache keys)
        out.update(sd_dir_mid_deg=float(u["sd_dir_mid_deg"]), ell_dir=float(u.get("ell_dir", 200.0)) * g)
    for key in ("ell_cross", "ell_cross_n"):             # own lengths of the cross component (only when given)
        if u.get(key) is not None and out["spectrum"] == "se" and out["sd_field_n"] is not None:
            out[key] = float(u[key]) * g
    return out


def error_model(ua):
    """The planner's current-error model (stochlin.CurrentErrorModel) from resolved parameters."""
    from bridgenav.stochlin import CurrentErrorModel
    mid = dict(sd_dir_mid_deg=float(ua.get("sd_dir_mid_deg", 0.0)), ell_dir=float(ua.get("ell_dir", 200.0)))
    if ua["spectrum"] == "se" and ua.get("sd_field_n") is not None:
        return CurrentErrorModel(kind="se", sd_scale=ua["sd_scale"], sd_dir_deg=ua["sd_dir_deg"], sd_t=ua["sd_field"],
                                 sd_n=ua["sd_field_n"], ell_s=ua["ell"], ell_n=ua["ell_n"] or ua["ell"],
                                 ell_s_n=ua.get("ell_cross"), ell_n_n=ua.get("ell_cross_n"), **mid)
    kind = "se_iso" if ua["spectrum"] == "se" else "fourier"
    return CurrentErrorModel(kind=kind, sd_scale=ua["sd_scale"], sd_dir_deg=ua["sd_dir_deg"], sd_field=ua["sd_field"],
                             ell=ua["ell"], **mid)


def merged_unc(c):
    """(truth unc, planner unc) of a case; robustness `truth` entries modify the truth only."""
    tr = c.get("truth") or {}
    base = dict(c.get("unc") or {})
    truth = dict(base, **(tr.get("unc") or {}))
    plan = dict(c.get("plan_unc") or base, **(tr.get("plan_unc") or {}))
    return truth, plan


def eta_of(c):
    """Std of the station-mean measured current error assumed by the planner (m/s)."""
    sd = float(c.get("plan_sensor_sd") or c.get("sensor_sd", 0.07))
    return sd / math.sqrt(float(c.get("samples_per_station", 8.0)))


def _atomic_pickle(obj, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".pkl", dir=str(path.parent))
    with os.fdopen(fd, "wb") as f:
        pickle.dump(obj, f)
    os.replace(tmp, path)


def cached_plan(path, compute, wait=3600.0):
    """Plan cache shared by parallel workers: the first worker takes a lock file and computes, the
    others wait for the result (or compute themselves after `wait` seconds, e.g. if the first died)."""
    path = Path(path)
    if path.exists():
        with open(path, "rb") as f:
            return pickle.load(f), True
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(".lock")
    try:
        fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
        owner = True
    except FileExistsError:
        owner = False
    if not owner:
        t0 = time.time()
        while time.time() - t0 < wait:
            if path.exists():
                time.sleep(0.5)
                with open(path, "rb") as f:
                    return pickle.load(f), True
            time.sleep(2.0)
    try:
        rec = compute()
        _atomic_pickle(rec, path)
    finally:
        if owner:
            try:
                os.remove(lock)
            except OSError:
                pass
    return rec, False


# ----------------------------------------------------------------------------- plans and policies
def compute_v1(c, sc, x0):
    from bridgenav.v2tools import plan_joint_v2
    t0 = time.time()
    pl, b1, plan, info = plan_joint_v2(sc, x0, ds=float(c.get("ds", 15.0)), wall=float(c.get("wall", 300.0)))
    return dict(kind="v1", X=None if plan is None else plan.X, s=None if plan is None else plan.s,
                U=None if plan is None else plan.U, info=dict(info), cpu_plan=time.time() - t0)


def plan_objects(rec, sc, ds):
    from bridgenav.planner import PassagePlanner, PlanResult
    pl = PassagePlanner(sc, ds=ds)
    plan = PlanResult(ok=True, status=rec.get("kind"), margin=float("nan"), s=rec["s"], X=rec["X"], U=rec["U"],
                      xy=np.array([pl.pos(rec["X"][k], rec["s"][k]) for k in range(len(rec["s"]))]),
                      solve_time=0.0, n_iter=0)
    return pl, plan


def risk_summary(c0, sig, cm):
    """Predicted risk: joint (linear-Gaussian Monte Carlo of the minimum clearance), the union (Boole)
    bound sum_i Phi(-c_i / sigma_i) and the largest per-item probability."""
    from scipy.stats import norm
    pi = norm.cdf(-np.asarray(c0) / np.maximum(np.asarray(sig), 1e-9))
    return dict(p_contact=float(np.mean(cm <= 0)), p_boole=float(min(1.0, pi.sum())), p_item_max=float(pi.max()),
                q05=float(np.percentile(cm, 5)), q10=float(np.percentile(cm, 10)), q50=float(np.percentile(cm, 50)))


def derive_v1(m, base, c, sc, ua):
    """TV-LQR gains / current-feedback policy and the predicted risk of a V1-based navigator."""
    from bridgenav import stochlin as sl
    from bridgenav.policyopt import optimize_policy, optimize_policy_h2, optimize_policy_meas, item_mc
    ds = float(c.get("ds", 15.0))
    pl, plan = plan_objects(base, sc, ds)
    em = error_model(ua)
    eta = eta_of(c)
    t0 = time.time()
    lm = sl.linearize(pl, plan)
    cs = sl.clearance_sensitivities(pl, plan)
    K, _ = sl.tracker_gains(pl, plan, lm, **(STIFF if m == "V1-STIFF" else {}))
    T0, U0, Sn, Su = sl.propagate(lm, K, noise=NOISE)
    C = em.cov(lm.P, lm.Vnom, S=lm.s, Nn=plan.X[:, 0], theta=lm.theta)
    rec = dict(L=None)
    if m == "POL":
        pol = optimize_policy(lm, K, cs, C, T0, Sn, Su, plan.X[:-1, 5], z=float(c.get("z", 2.0)),
                              z_d=float(c.get("z_d", Z_D)), eta=eta)
        rec["policy_status"] = pol.get("status")
        rec["L"] = pol["L"] if pol.get("ok") else None
    elif m == "LQG":
        pol = optimize_policy_h2(lm, K, C, T0, eta=eta)
        rec["policy_status"] = pol.get("status")
        rec["L"] = pol["L"]
        rec["h2_cost"] = [pol["cost0"], pol["cost"]]
    H = Nv = None
    if m == "HFB":
        # purified state measurements (n, psi, v, r) per station: window means of the deviation from the
        # plan (sensor noise of position, heading, speed log and yaw rate / samples per station) plus the
        # deviation caused by sensor noise through the tracker (Sn), treated as white across stations
        idx = (0, 1, 3, 4)
        ns = float(c.get("samples_per_station", 8.0))
        sd = (NOISE["pos"], NOISE["psi"], NOISE["v"], NOISE["r"])
        fl = float(c.get("hfb_floor", HFB_FLOOR)) * np.array(HFB_FLOOR_SD)   # model-error floor of the purified outputs
        nst = len(lm.s)
        H = np.zeros((4 * nst, C.shape[0]))
        Nv = np.zeros(4 * nst)
        for j in range(nst):
            for q, ci in enumerate(idx):
                H[4 * j + q] = T0[j][ci]
                Nv[4 * j + q] = sd[q] ** 2 / ns + float(Sn[j][ci, ci]) + fl[q] ** 2
        pol = optimize_policy_meas(lm, K, cs, C, T0, Sn, Su, plan.X[:-1, 5], H, Nv, np.repeat(np.arange(nst), 4),
                                   z=float(c.get("z", 2.0)), z_d=float(c.get("z_d", Z_D)))
        rec["policy_status"] = pol.get("status")
        if pol.get("ok"):
            rec["L"] = pol["L"]
            rec["Psi_h"] = pol["Psi"][:, :, list(idx)]
    c0, sig, cm = item_mc(lm, K, cs, C, T0, Sn, rec["L"], eta, H=H, Nv=Nv)
    rec["pred"] = risk_summary(c0, sig, cm)
    rec["cpu_policy"] = time.time() - t0
    return rec


def compute_rcp(m, c, sc, x0, ua, X_init=None):
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    z = float(c.get("z", 2.0))
    cfg = RCPConfig(ds=float(c.get("ds", 15.0)), z=0.0 if m == "RCP0" else z, policy=(m in ("RCP", "POL0")),
                    eta=eta_of(c), block=int(c.get("block", 1)), iters=int(c.get("iters", 15)),
                    freeze_plan=(m == "POL0"), z_d=float(c.get("z_d", Z_D)),
                    fixed_policy=("h2" if m == "CC-LQG" else None))
    rp = RiskCalibratedPlanner(sc, error_model(ua), cfg)
    t0 = time.time()
    try:     # a given plan (RCP0's, for CCP / POL0 / RCP) is used as it is: no further nominal iterations
        res = rp.solve(x0, X_init=X_init, nominal_iters=0 if X_init is not None else 12)
    except RuntimeError as e:                     # no finite plan: the navigator cannot sail (counted as failures)
        return dict(kind="rcp", X=None, s=None, U=None, L=None, info=dict(error=str(e)[:200]), cpu_plan=time.time() - t0)
    p = res["plan"]
    if m == "RCP0":       # risk of the nominal plan under its TV-LQR (for calibration), at the common z
        rp.cfg.z = z
    cm = rp.predicted_risk(res)
    c0 = np.array([i["c0"] for i in res["items"]])
    return dict(kind="rcp", X=p.X, s=p.s, U=p.U, L=rp.station_policy(res) if m in ("RCP", "POL0", "CC-LQG") else None,
                info=dict(margin=p.margin, risk_margin=float(np.min(c0 - z * res["sigma"])),
                          prescient_margin=rp.prescient_margin(res),
                          max_rudder_sd_deg=p.info.get("max_rudder_sd_deg"), cpu_nominal=res["cpu_nominal"],
                          history=[{k: v for k, v in h.items() if k != "rho"} for h in res["history"]]),
                cpu_plan=res["cpu"], pred=risk_summary(c0, res["sigma"], cm))


def get_plan(c, sc, x0, out_dir, ua, sk=None):
    """Plan record of a plan-based navigator (cached; shared plans, see the module docstring).
    sk: scene key of the plan cache (default: scene_key(c))."""
    m = c["method"]
    plans = Path(out_dir) / "plans"
    sk = sk or scene_key(c)
    ds = float(c.get("ds", 15.0))
    model = dict(unc=ua, eta=eta_of(c), z=c.get("z", 2.0), block=c.get("block", 1), iters=c.get("iters", 15), noise=NOISE,
                 z_d=c.get("z_d", Z_D), hfb_floor=c.get("hfb_floor", HFB_FLOOR))
    if m in V1_FAMILY:
        kb = _sha(sk, "V1", ds, c.get("wall", 300.0))
        base, cached = cached_plan(plans / f"V1_{kb}.pkl", lambda: compute_v1(c, sc, x0))
        if base.get("X") is None:
            return base, cached
        md = "V1" if m in ("V1", "V1-LQI") else m          # V1-LQI: V1's plan and TV-LQR prediction
        der, _ = cached_plan(plans / f"{md}_{_sha(kb, md, model)}.pkl", lambda: derive_v1(md, base, c, sc, ua))
        rec = dict(base, **der)
        rec["calib"] = m != "V1-LQI"        # the TV-LQR prediction does not describe the integral tracker
        return rec, cached
    if m in RCP_FAMILY:
        k0 = _sha(sk, "RCP0", model)
        r0, cached = cached_plan(plans / f"RCP0_{k0}.pkl", lambda: compute_rcp("RCP0", c, sc, x0, ua))
        if m == "RCP0":
            return dict(r0, calib=True), cached
        # CCP, POL0 and RCP start from the RCP0 plan (shared nominal plan); without one they plan from scratch
        rec, cached = cached_plan(plans / f"{m}_{_sha(k0, m, model)}.pkl",
                                  lambda: compute_rcp(m, c, sc, x0, ua, X_init=r0.get("X")))
        return dict(rec, calib=True), cached
    if m in INFO_FAMILY:
        base_m = "V1" if m.endswith("V1") else "RCP"
        base, cached = get_plan(dict(c, method=base_m), sc, x0, out_dir, ua, sk=sk)
        if base.get("X") is None:
            return base, cached
        kb = _sha(sk, base_m, model, "base")
        der, _ = cached_plan(plans / f"{m}_{_sha(kb, m, model, c.get('log_prior', LOG_PRIOR))}.pkl",
                             lambda: derive_info(m, base, c, sc, ua))
        rec = {k: v for k, v in base.items() if k not in ("L", "pred", "policy_status", "Psi_h")}
        rec.update(der, base_kind=base.get("kind"), calib=True)
        return rec, cached
    raise ValueError(m)


def derive_info(m, base, c, sc, ua):
    """Information-robust risk-optimal feedback on a frozen base plan (V1's or RCP's): the measured current
    with the speed-log scale and misalignment as uncertain constants (prior LOG_PRIOR) fused with the purified
    drift history (FUS-*), or the drift history alone (HIST-*); bridgenav.infoset, trackers.FusedPolicyTracker."""
    from bridgenav import stochlin as sl
    from bridgenav import infoset as ins
    ds = float(c.get("ds", 15.0))
    pl, plan = plan_objects(base, sc, ds)
    em = error_model(ua)
    t0 = time.time()
    lm = sl.linearize(pl, plan)
    cs = sl.clearance_sensitivities(pl, plan)
    K, _ = sl.tracker_gains(pl, plan, lm)
    T0, U0, Sn, Su = ins.augmented_maps(lm, plan, K, NOISE)
    C = em.cov(lm.P, lm.Vnom, S=lm.s, Nn=plan.X[:, 0], theta=lm.theta)
    sd_b, sd_e = c.get("log_prior", LOG_PRIOR)
    Ca = ins.augmented_cov(C, sd_b=float(sd_b), sd_eps_deg=float(sd_e))
    hist = ins.history_rows(plan, T0, Sn, NOISE, samples=float(c.get("samples_per_station", 8.0)),
                            floor=float(c.get("hfb_floor", HFB_FLOOR)) * np.array(HFB_FLOOR_SD))
    meas = hist if m.startswith("HIST") else ins.stack(ins.current_rows(plan, C.shape[0], eta_of(c)), hist)
    r = ins.design(lm, K, cs, Ca, T0, Sn, Su, plan.X[:-1, 5], meas, z=float(c.get("z", 2.0)),
                   z_d=float(c.get("z_d", Z_D)))
    rec = dict(policy_status=r.get("status"), L=None, Psi_h=None, cpu_policy=None)
    if r.get("ok"):
        rec["L"] = r["L"]
        rec["Psi_h"] = r["Psi"][:, :, list(ins.HIST_IDX)]
        e = ins.evaluate(lm, K, cs, T0, Sn, C, r["L"], meas)
        rec["pred"] = dict(p_contact=e["p_contact"], q05=e["q05"], risk_margin=e["margin"],
                           prescient_margin=ins.prescient(lm, K, cs, T0, Sn, Ca, meas))
    rec["cpu_policy"] = time.time() - t0
    return rec


def controller_factory(c, sc, x0, rec, ua, log_bias=None):
    from bridgenav.closedloop import PlanTracker, ILOSFollower
    from bridgenav.trackers import PolicyTracker, PlanTrackerI
    from bridgenav.pathref import RefPath
    from bridgenav.planner import PassagePlanner
    m = c["method"]
    ds = float(c.get("ds", 15.0))
    sensor_sd = float(c.get("sensor_sd", 0.07))           # true sensor noise of the run
    every = float(c.get("replan_every_L", 1.0)) * sc.vessel.L
    if m == "ILOS":
        path = RefPath(PassagePlanner(sc, ds=ds).guess_path_xy(x0), ds=2.0)
        return lambda: ILOSFollower(sc.vessel, path)
    if m == "V1-RH":
        from bridgenav.rh import RecedingHorizon
        return lambda: RecedingHorizon(sc, horizon=math.inf, replan_every=every, ds=ds)
    if m == "RH-CE":
        from bridgenav.mpcce import RecedingHorizonCE
        em = error_model(ua)
        return lambda: RecedingHorizonCE(sc, em, sensor_sd=sensor_sd, est_sd=float(c.get("plan_sensor_sd") or 0.07),
                                         log_bias=log_bias, horizon=math.inf, replan_every=every, ds=ds)
    if rec is None or rec.get("X") is None:
        return None
    pl, plan = plan_objects(rec, sc, ds)
    if m in INFO_FAMILY:
        from bridgenav.trackers import FusedPolicyTracker, HistoryPolicyTracker
        hold = rec.get("base_kind") == "rcp"
        if rec.get("L") is None:          # design failed: the base plan's tracker alone
            return lambda: PlanTracker(pl, plan)
        if m.startswith("HIST"):
            return lambda: HistoryPolicyTracker(pl, plan, rec["L"], rec["Psi_h"], hold_rudder=hold)
        return lambda: FusedPolicyTracker(pl, plan, rec["L"], rec["Psi_h"], sensor_sd=sensor_sd, hold_rudder=hold,
                                          log_bias=log_bias)
    if m == "V1":
        return lambda: PlanTracker(pl, plan)
    if m == "V1-STIFF":
        return lambda: PlanTracker(pl, plan, **STIFF)
    if m == "V1-LQI":
        return lambda: PlanTrackerI(pl, plan)
    if m == "HFB":
        from bridgenav.trackers import HistoryPolicyTracker
        if rec.get("L") is None:          # policy optimisation failed: TV-LQR alone
            return lambda: PlanTracker(pl, plan)
        return lambda: HistoryPolicyTracker(pl, plan, rec["L"], rec["Psi_h"])
    L = rec.get("L")
    if L is None:
        L = np.zeros((pl.N, 2 * (pl.N + 1)))
    hold = rec["kind"] == "rcp"          # RCP plans: rudder held over each station interval (as planned)
    return lambda: PolicyTracker(pl, plan, L, sensor_sd=sensor_sd, hold_rudder=hold, log_bias=log_bias)


def run_record(r):
    return [r.get("k"), round(r["min_clearance"], 3), int(r["contact"]), int(r["grounding"]),
            round(min(r["min_bank_clearance"], 1e4), 2), round(r["max_rudder_deg"], 2), round(r["frac_rudder_gt20"], 4),
            round(r["time"], 1), int(r["finished"]), int(r["failure"]), r.get("clr_bridge")]


def run_case(c):
    from run_spacing import build_case
    from bridgenav.experiment import run_closed_loop
    from bridgenav.uncertainty import PerturbedCurrent  # noqa: F401  (truth model, via run_closed_loop)
    tr = c.get("truth") or {}
    if tr.get("sensor_sd") is not None:
        c = dict(c, sensor_sd=float(tr["sensor_sd"]))
    out_dir = os.environ.get("RCP_OUT", "results/v2/rcp_bench")
    sc, x0, meta = build_case(c)
    Vc = abs(float(meta["Uc"]))
    u_truth, u_plan = merged_unc(c)
    ua_truth, ua_plan = resolve_unc(u_truth, Vc), resolve_unc(u_plan, Vc)
    n_mc = int(c.get("n_mc", 25))
    base = int(c.get("seed_base", 0))
    res = dict(meta={k: (float(v) if isinstance(v, (int, float, np.floating)) else v) for k, v in meta.items()},
               unc_truth=ua_truth, unc_plan=ua_plan, runs=[], run_fields=RUN_FIELDS, n_expected=n_mc)
    rec, cached = None, None
    if c["method"] not in ("ILOS", "V1-RH", "RH-CE"):
        rec, cached = get_plan(c, sc, x0, out_dir, ua_plan)
    res["plan"] = None if rec is None else {k: v for k, v in rec.items() if k not in BIG_KEYS}
    res["plan_cached"] = cached
    fac = controller_factory(c, sc, x0, rec, ua_plan, log_bias=tr.get("log_bias"))
    if fac is None:
        res["status"] = "no plan"          # the navigator cannot sail: every run of this case fails
        return res
    sim_sc = sc
    if tr.get("rudder_gain") is not None:  # model mismatch: the simulated ship's rudder differs from the planner's
        from dataclasses import replace as _replace
        from bridgenav.vessels import mismatched
        sim_sc = _replace(sc, vessel=mismatched(sc.vessel, float(tr["rudder_gain"])))
    sk = scene_key(c)
    noise = dict(NOISE, **(tr.get("log_bias") or {}))     # a biased speed log affects every navigator's (u, v)
    if c.get("nominal_run", base == 0):
        r = run_closed_loop(sim_sc, fac(), noise=None)
        res["nominal"] = dict(clr=r["min_clearance"], contact=r["contact"], ground=r["grounding"], failure=r["failure"],
                              max_rudder=r["max_rudder_deg"], time=r["time"], clr_bridge=r["clr_bridge"])
    rh = []
    for k in range(base, base + n_mc):
        sd = zlib.crc32(f"{sk}|{k}".encode()) & 0x7FFFFFFF
        r = run_closed_loop(sim_sc, fac(), mc_seed=sd, unc=ua_truth, noise=noise)
        r["k"] = k
        res["runs"].append(run_record(r))
        if "rh" in r:
            rh.append({q: r["rh"].get(q) for q in ("n_replans", "n_fail", "n_fallback", "fallback_path_steps", "cpu")})
    if rh:
        res["rh"] = rh
    return res


def cost(c):
    m = c.get("method")
    w = {"V1-RH": 25.0, "RH-CE": 25.0, "RCP": 2.0, "HFB": 1.8, "POL": 1.5, "POL0": 1.5, "CCP": 1.3, "LQG": 1.1, "CC-LQG": 1.5, "FUS-RCP": 3.0, "HIST-RCP": 2.5, "FUS-V1": 2.0}.get(m, 1.0)
    return w * (2.5 if c.get("vessel") == "kvlcc2" else 1.0) * int(c.get("n_mc", 25)) / 25.0


if __name__ == "__main__":
    if "--out" in sys.argv:          # plan cache next to the results (inherited by the workers)
        os.environ["RCP_OUT"] = sys.argv[sys.argv.index("--out") + 1]
    runner.main(run_case, __doc__, cost=cost)
