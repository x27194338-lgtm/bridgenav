"""Tests added in the critical review of the v2 package: baselines (LQG, history feedback, current
estimation), the failure definition, the calibrated error model and the completeness check."""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments" / "v2"))


def _coarse_case():
    """Coarse two-bridge downbound case (ds = 30 m) with its nominal SCP plan and linear model."""
    from run_spacing import build_case
    from bridgenav import stochlin as sl
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    c = dict(vessel="gms", off_L=0.5, width_B=4.0, approach_L=4.0, exit_L=2.0, pier_lat=12.0, pier_long=25.0,
             D_L=3.0, Uc_U=0.4, ds=30.0)
    sc, x0, meta = build_case(c)
    em = sl.CurrentErrorModel(kind="se", sd_scale=0.10, sd_dir_deg=2.3, sd_t=0.09, sd_n=0.045, ell_s=28.0, ell_n=28.0)
    rp = RiskCalibratedPlanner(sc, em, RCPConfig(ds=30.0, z=0.0, policy=False))
    plan = rp.solve(x0)["plan"]
    lm = sl.linearize(rp.pl, plan)
    cs = sl.clearance_sensitivities(rp.pl, plan)
    K, _ = sl.tracker_gains(rp.pl, plan, lm)
    noise = dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01), v=0.05)
    T0, U0, Sn, Su = sl.propagate(lm, K, noise=noise)
    C = em.cov(lm.P, lm.Vnom, S=lm.s, Nn=plan.X[:, 0], theta=lm.theta)
    return dict(sc=sc, rp=rp, plan=plan, lm=lm, cs=cs, K=K, T0=T0, Sn=Sn, Su=Su, C=C)


_CASE = {}


def case():
    if not _CASE:
        _CASE.update(_coarse_case())
    return _CASE


def test_h2_policy_lowers_quadratic_cost_and_is_causal():
    from bridgenav.policyopt import optimize_policy_h2, causal_mask
    d = case()
    res = optimize_policy_h2(d["lm"], d["K"], d["C"], d["T0"], eta=0.025)
    assert res["cost"] <= res["cost0"] + 1e-9
    N, nw = res["L"].shape
    assert np.all(res["L"][causal_mask(N, nw, 1) == 0] == 0.0)


def test_measurement_policy_with_identity_equals_current_policy():
    """optimize_policy_meas with y = W + white noise (H = I) is the current-feedback SOCP."""
    from bridgenav.policyopt import optimize_policy, optimize_policy_meas
    d = case()
    eta = 0.025
    nw = d["C"].shape[0]
    a = optimize_policy(d["lm"], d["K"], d["cs"], d["C"], d["T0"], d["Sn"], d["Su"], d["plan"].X[:-1, 5], z=2.0,
                        eta=eta, max_items=40)
    b = optimize_policy_meas(d["lm"], d["K"], d["cs"], d["C"], d["T0"], d["Sn"], d["Su"], d["plan"].X[:-1, 5],
                             np.eye(nw), np.full(nw, eta ** 2), np.repeat(np.arange(nw // 2), 2), z=2.0, max_items=40)
    assert a["ok"] and b["ok"]
    assert abs(a["t"] - b["t"]) <= 1e-2 * max(1.0, abs(a["t"]))


def test_unfinished_passage_is_a_failure():
    from bridgenav.experiment import run_closed_loop, make_vessel
    from bridgenav.pathref import RefPath
    from bridgenav.planner import Scenario
    v = make_vessel(dict(vessel="gms"))
    path = RefPath(np.array([[0.0, 0.0], [2000.0, 0.0]]), ds=2.0)
    sc = Scenario(vessel=v, path=path, piers=[], current=None, s0=0.0, s1=1500.0)
    r = run_closed_loop(sc, lambda t, st: math.radians(20.0), T_max=120.0)      # turns in circles
    assert not r["finished"] and r["failure"] and r["reason"] == "unfinished"


def test_relative_and_isotropic_error_model():
    import run_rcp_bench as rb
    u = rb.resolve_unc(None, 1.5)
    assert abs(u["sd_field"] - 0.082 * 1.5) < 1e-9 and abs(u["sd_field_n"] - 0.041 * 1.5) < 1e-9
    assert rb.resolve_unc(None, 0.0)["sd_field"] == 0.02                     # floor (slack water)
    iso = rb.resolve_unc(dict(iso=True), 1.0)
    assert iso["sd_field_n"] is None and abs(iso["sd_field"] - math.sqrt(0.5 * (0.082 ** 2 + 0.041 ** 2))) < 1e-9
    assert rb.error_model(rb.resolve_unc(None, 1.0)).kind == "se"
    assert rb.resolve_unc(dict(field_factor=0.0), 1.0)["sd_field"] == 0.0


def test_current_estimator_recovers_a_uniform_cross_error():
    """GP conditioning (RH-CE baseline): after measuring a uniform cross-current error along the track,
    the posterior mean at the last measured point is close to it."""
    from bridgenav.mpcce import CurrentEstimator, CorrectedCurrent
    from bridgenav.currents import Uniform
    from bridgenav.stochlin import CurrentErrorModel
    em = CurrentErrorModel(kind="se", sd_scale=0.10, sd_dir_deg=2.3, sd_t=0.09, sd_n=0.045, ell_s=28.0, ell_n=28.0)
    nom = Uniform(1.1, 0.0)                     # along +x (north)
    est = CurrentEstimator(em, nom, sd_sample=0.01, ds=15.0)       # quiet sensor: the estimate must follow the data
    rng = np.random.default_rng(0)
    for s in np.arange(0.0, 400.0, 2.0):
        est.add(s, s, 0.0, np.array([1.1, 0.05]) + rng.normal(0, 0.01, 2))
    es, ed, cen, A, _mid = est.posterior()
    cur = CorrectedCurrent(nom, es, ed, cen, A, 28.0, 28.0)
    vx, vy = cur.velocity(390.0, 0.0)
    assert abs(vy - 0.05) < 0.01 and abs(vx - 1.1) < 0.01


def test_completeness_check_detects_missing_and_failed(tmp_path):
    import check_complete as cc
    from bridgenav.experiment import case_id
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text("fixed: {n_mc: 2}\ngrid:\n  method: [A, B, C]\n", encoding="utf-8")
    cases = cc.expected_cases(cfg)
    out = tmp_path / "exp"
    out.mkdir()
    recs = [dict(id=case_id(cases[0]), ok=True, case=cases[0], result=dict(runs=[[0], [1]])),
            dict(id=case_id(cases[1]), ok=False, case=cases[1], error="boom"),
            dict(id=case_id(cases[2]), ok=True, case=cases[2], result=dict(status="no plan", runs=[]))]
    (out / "results.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")
    r = cc.check(tmp_path, "exp", cfg)
    assert not r["ok"] and len(r["failed"]) == 1 and r["no_plan"] == 1 and r["complete"] == 2
    recs[1] = dict(id=case_id(cases[1]), ok=True, case=cases[1], result=dict(runs=[[0]]))       # one run short
    (out / "results.jsonl").write_text("\n".join(json.dumps(x) for x in recs) + "\n", encoding="utf-8")
    r = cc.check(tmp_path, "exp", cfg)
    assert not r["ok"] and len(r["short"]) == 1


def test_prescient_bound_dominates_the_causal_policy():
    """Proposition 2: no feedback on the measurements, causal or not, can beat min_i (c_i - z sqrt(kappa_i)); the
    risk-calibrated clearance of the optimised causal block policy must not exceed it (same plan)."""
    from run_spacing import build_case
    from bridgenav.stochlin import CurrentErrorModel
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    c = dict(vessel="gms", off_L=0.5, width_B=4.0, approach_L=4.0, exit_L=2.0, pier_lat=12.0, pier_long=25.0,
             D_L=3.0, Uc_U=0.4, ds=30.0)
    sc, x0, meta = build_case(c)
    em = CurrentErrorModel(kind="se", sd_scale=0.10, sd_dir_deg=2.3, sd_t=0.09, sd_n=0.045, ell_s=28.0, ell_n=28.0)
    rp = RiskCalibratedPlanner(sc, em, RCPConfig(ds=30.0, z=2.0, policy=True, eta=0.025, block=1, iters=3,
                                                 freeze_plan=True))
    res = rp.solve(x0)
    c0 = np.array([i["c0"] for i in res["items"]])
    achieved = float(np.min(c0 - 2.0 * res["sigma"]))
    assert res["L"] is not None
    assert rp.prescient_margin(res) >= achieved - 1e-6
