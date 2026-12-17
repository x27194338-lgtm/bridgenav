"""Information sets with systematic speed-log errors (bridgenav.infoset), the fused tracker and the
fixed-H2-feedback chance-constrained planner (RCPConfig.fixed_policy)."""
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments" / "v2"))

from test_rcp_review import case  # noqa: E402

NOISE = dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01), v=0.05)


def test_log_loading_matches_the_simulated_sensor():
    """The linear (b, eps) loading of the measured current agrees with trackers.CurrentSensor to first order."""
    from bridgenav.trackers import CurrentSensor
    from bridgenav import infoset as ins

    class Zero:
        def velocity(self, x, y):
            return np.zeros(2)
    rng = np.random.default_rng(1)
    for _ in range(50):
        psi, u, v = rng.uniform(-math.pi, math.pi), rng.uniform(1, 4), rng.uniform(-0.3, 0.3)
        m = CurrentSensor(Zero(), sd=0.0, rng=rng, log_scale=0.01, log_misalign_deg=0.5)(0, 0, psi, u, v)
        Lc, _ = ins.log_loading(SimpleNamespace(X=np.array([[0, psi, u, v, 0, 0, 0.0]])))
        lin = Lc[0] @ np.array([0.01, math.radians(0.5)])
        assert np.allclose(m, lin, atol=0.02 * np.abs(m).max() + 1e-6)


def test_augmented_maps_reduce_to_propagate_without_bias():
    from bridgenav import stochlin as sl
    from bridgenav import infoset as ins
    d = case()
    T0a, U0a, Sna, Sua = ins.augmented_maps(d["lm"], d["plan"], d["K"], NOISE)
    nw = d["C"].shape[0]
    assert np.allclose(T0a[:, :, :nw], d["T0"])
    assert np.allclose(Sna, d["Sn"]) and np.allclose(Sua, d["Su"])


def test_more_information_never_lowers_the_prescient_bound():
    """Adding measurement rows can only reduce the conditional variance of every item (bound monotone)."""
    from bridgenav import infoset as ins
    d = case()
    T0a, _, Sn, _ = ins.augmented_maps(d["lm"], d["plan"], d["K"], NOISE)
    Ca = ins.augmented_cov(d["C"], sd_b=0.02, sd_eps_deg=1.0)
    cur = ins.current_rows(d["plan"], d["C"].shape[0], 0.025)
    hist = ins.history_rows(d["plan"], T0a, Sn, NOISE)
    fus = ins.stack(cur, hist)
    b_cur = ins.prescient(d["lm"], d["K"], d["cs"], T0a, Sn, Ca, cur)
    b_hist = ins.prescient(d["lm"], d["K"], d["cs"], T0a, Sn, Ca, hist)
    b_fus = ins.prescient(d["lm"], d["K"], d["cs"], T0a, Sn, Ca, fus)
    assert b_fus >= max(b_cur, b_hist) - 1e-6


def test_bias_aware_fused_policy_is_robust_to_the_log_bias():
    """In the linear model, the fused bias-aware policy loses far less margin under a 2 % / 1 deg log error
    than the current-feedback policy designed without the bias."""
    from bridgenav import infoset as ins
    d = case()
    T0a, _, Sn, Su = ins.augmented_maps(d["lm"], d["plan"], d["K"], NOISE)
    nw = d["C"].shape[0]
    cur = ins.current_rows(d["plan"], nw, 0.025)
    hist = ins.history_rows(d["plan"], T0a, Sn, NOISE)
    fus = ins.stack(cur, hist)
    delta0 = d["plan"].X[:-1, 5]
    args = (d["lm"], d["K"], d["cs"])
    r0 = ins.design(*args, ins.augmented_cov(d["C"]), T0a, Sn, Su, delta0, cur)
    rf = ins.design(*args, ins.augmented_cov(d["C"], sd_b=0.02, sd_eps_deg=1.0), T0a, Sn, Su, delta0, fus)
    bias = (0.02, math.radians(1.0))
    e0 = ins.evaluate(*args, T0a, Sn, d["C"], r0["L"], cur, bias_true=bias)
    ef = ins.evaluate(*args, T0a, Sn, d["C"], rf["L"], fus, bias_true=bias)
    n0 = ins.evaluate(*args, T0a, Sn, d["C"], r0["L"], cur)
    nf = ins.evaluate(*args, T0a, Sn, d["C"], rf["L"], fus)
    assert (nf["margin"] - ef["margin"]) < 0.5 * (n0["margin"] - e0["margin"])


def test_fixed_h2_policy_sigma_matches_station_policy_evaluation():
    """RCPConfig.fixed_policy='h2': the planner's closed-loop sigma equals the H2 station policy evaluated
    directly (same model)."""
    from bridgenav import infoset as ins
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    d = case()
    rp = RiskCalibratedPlanner(d["sc"], d["rp"].err, RCPConfig(ds=30.0, z=2.0, policy=False, fixed_policy="h2"))
    X = d["plan"].X
    dd = X[:-1, 5]
    mp = rp._maps(X, dd)
    its = rp.items(X)
    sig, *_ = rp._sigma_items(its, mp, None)
    assert mp.get("Lst") is not None and np.all(np.isfinite(sig))
    Ls = rp.station_policy(dict(maps=mp, L=None))
    assert np.allclose(Ls, mp["Lst"])
    # the policy reduces the dispersion of the worst items relative to the tracker alone
    rp0 = RiskCalibratedPlanner(d["sc"], d["rp"].err, RCPConfig(ds=30.0, z=2.0, policy=False))
    sig0, *_ = rp0._sigma_items(its, rp0._maps(X, dd), None)
    c0 = np.array([i["c0"] for i in its])
    worst = np.argsort(c0 - 2 * sig0)[:10]
    assert np.mean(sig[worst]) < np.mean(sig0[worst])
