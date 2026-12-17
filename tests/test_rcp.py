"""Tests of the v2 risk-calibrated planning machinery (linear risk model, policy algebra)."""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _straight_plan(vessel="gms", ds=15.0, length_L=6.0):
    """Still-water straight run along a straight path (no current): the trivial plan n = psi = 0."""
    from bridgenav.experiment import make_vessel
    from bridgenav.pathref import RefPath
    from bridgenav.planner import Scenario, PassagePlanner, PlanResult, T_SCALE
    v = make_vessel(dict(vessel=vessel))
    Lp = length_L * v.L
    path = RefPath(np.array([[0.0, 0.0], [Lp + 50.0, 0.0]]), ds=2.0)
    sc = Scenario(vessel=v, path=path, piers=[], current=None, s0=0.0, s1=Lp)
    pl = PassagePlanner(sc, ds=ds)
    X = np.zeros((pl.N + 1, 7))
    X[:, 2] = v.U0
    X[:, 6] = pl.s_grid / v.U0 / T_SCALE
    plan = PlanResult(ok=True, status="test", margin=0.0, s=pl.s_grid, X=X, U=np.zeros(pl.N),
                      xy=np.column_stack([pl.s_grid, 0 * pl.s_grid]), solve_time=0.0, n_iter=0)
    return pl, plan


def test_linear_model_uniform_crossflow_is_pure_drift():
    """Galilean property in the linear model: a uniform cross-current error w (no feedback) displaces
    the ship laterally by w * t and changes nothing else (heading, sway, yaw rate)."""
    from bridgenav import stochlin as sl
    pl, plan = _straight_plan()
    lm = sl.linearize(pl, plan)
    N = len(lm.A)
    K = np.zeros((N, 5))
    T, U, Sn, Su = sl.propagate(lm, K)
    w = np.zeros(2 * (N + 1))
    w[1::2] = 0.05                     # +y (path normal) everywhere: uniform error, zero gradient
    dx = np.einsum("kij,j->ki", T, w)
    t = plan.t
    assert np.allclose(dx[:, 0], 0.05 * t, rtol=2e-3, atol=1e-3)
    assert np.max(np.abs(dx[:, 1])) < 1e-6 and np.max(np.abs(dx[:, 3])) < 1e-6 and np.max(np.abs(dx[:, 4])) < 1e-6


def test_block_policy_variance_identity():
    """The innovation-form norm of the policy SOC equals the direct closed-loop variance."""
    rng = np.random.default_rng(1)
    nw, Q, m = 24, 6, 5
    A = rng.normal(size=(nw, nw))
    C = A @ A.T / nw + 0.1 * np.eye(nw)
    P = np.zeros((2 * Q, nw))
    b = nw // (2 * Q)
    for q in range(Q):
        for j in range(b):
            P[2 * q, 2 * (q * b + j)] = P[2 * q + 1, 2 * (q * b + j) + 1] = 1.0 / b
    eta = 0.3 * np.ones(2 * Q)
    a = rng.normal(size=(m, nw))
    beta = rng.normal(size=(m, Q))
    Lam = np.tril(rng.normal(size=(Q, 2 * Q)), -1)
    # direct: deviation = a W + beta Lam (P W + e)
    Y = a + beta @ Lam @ P
    direct = np.einsum("ij,jk,ik->i", Y, C, Y) + np.sum((beta @ Lam * eta) ** 2, axis=1)
    # innovation form (rcp.subproblem): Cz = P C P' + diag(eta^2) = R R', M = Lam R
    Cz = P @ C @ P.T + np.diag(eta ** 2)
    R = np.linalg.cholesky(Cz)
    At = np.linalg.solve(R, P @ C @ a.T).T
    cst = np.einsum("ij,jk,ik->i", a, C, a) - np.sum(At ** 2, axis=1)
    M = Lam @ R
    soc = np.sum((At + beta @ M) ** 2, axis=1) + cst
    assert np.allclose(direct, soc, rtol=1e-10, atol=1e-10)
    assert np.all(cst >= -1e-12)


def test_policy_never_worse_than_tracker():
    """The optimised current-feedback policy contains the TV-LQR (L = 0): its risk-calibrated
    margin is never smaller (linear model), on a coarse two-bridge downbound case."""
    sys.path.insert(0, str(ROOT / "experiments" / "v2"))
    from run_spacing import build_case
    from bridgenav import stochlin as sl
    from bridgenav.policyopt import optimize_policy
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    c = dict(vessel="gms", off_L=0.5, width_B=4.0, approach_L=4.0, exit_L=2.0, pier_lat=12.0, pier_long=25.0,
             D_L=3.0, Uc_U=0.4, ds=30.0)
    sc, x0, meta = build_case(c)
    em = sl.CurrentErrorModel(kind="fourier", ell=300.0)
    rp = RiskCalibratedPlanner(sc, em, RCPConfig(ds=30.0, z=0.0, policy=False))
    res = rp.solve(x0)
    plan = res["plan"]
    lm = sl.linearize(rp.pl, plan)
    cs = sl.clearance_sensitivities(rp.pl, plan)
    K, _ = sl.tracker_gains(rp.pl, plan, lm)
    T0, U0, Sn, Su = sl.propagate(lm, K)
    C = em.cov(lm.P, lm.Vnom)
    pol = optimize_policy(lm, K, cs, C, T0, Sn, Su, plan.X[:-1, 5], z=2.0, eta=0.025, max_items=40)
    assert pol["ok"]
    assert pol["worst"] >= pol["worst0"] - 1e-3
