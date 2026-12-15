"""Fast verification tests (run: python -m pytest -q tests). Total runtime: a few minutes."""
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bridgenav import mmg  # noqa: E402
from bridgenav import abkowitz as ab  # noqa: E402
from bridgenav.vessels import gms, kvlcc2  # noqa: E402
from bridgenav.pathref import straight_path  # noqa: E402
from bridgenav.currents import PathAligned  # noqa: E402
from bridgenav.planner import Scenario, PassagePlanner  # noqa: E402
from bridgenav.closedloop import rhs  # noqa: E402


def _turning_L7(delta_deg):
    """KVLCC2 L7 model, settings of Yasukawa & Yoshimura (2015) Sect. 5.1."""
    s = 45.7
    U0 = 15.5 * 0.5144 / math.sqrt(s)
    p = replace(mmg.KVLCC2_MODEL, R0_=0.0169, wP0=0.40, rho=1000.0,
                delta_rate_max=math.radians(1.76 * math.sqrt(s)), T_delta=0.01)
    n0 = mmg.propeller_rps_for_speed(p, U0)
    dt = 0.05 * p.L / U0
    st = np.array([0, 0, 0, U0, 0, 0, 0, n0], float)
    tr = [st]
    for _ in range(int(20 / 0.05)):
        st = mmg.rk4_step(p, st, np.array([math.radians(delta_deg), n0]), dt)
        tr.append(st)
    tr = np.array(tr)
    psi = np.unwrap(tr[:, 2]) * np.sign(delta_deg)
    i90, i180 = np.argmax(psi >= math.pi / 2), np.argmax(psi >= math.pi)
    return tr[i90, 0] / p.L, abs(tr[i180, 1]) / p.L


def test_mmg_kvlcc2_turning_matches_published():
    AD, DT = _turning_L7(35)
    assert abs(AD - 3.31) / 3.31 < 0.05      # paper Table 4 (Cal.): A_D' = 3.31
    assert abs(DT - 3.36) / 3.36 < 0.05      # D_T' = 3.36


def test_gms_matches_pymaneuvering():
    pm = pytest.importorskip("pymaneuvering")
    ref = pm.Vessel(new_from=pm.VTYPE.GMS_LIKE)
    rng = np.random.default_rng(1)
    for _ in range(200):
        u, v, r = rng.uniform(1, 4), rng.uniform(-0.5, 0.5), rng.uniform(-0.03, 0.03)
        d, h = math.radians(rng.uniform(-35, 35)), ab.GMS.T * rng.uniform(1.2, 10)
        ours = np.array(ab.accelerations(ab.GMS, u, v, r, d, h))
        theirs = np.array(ref.step(X=np.array([u, v, r]), delta=-d, psi=0.0, water_depth=h))
        assert np.allclose(ours, theirs, rtol=1e-9, atol=1e-12)


@pytest.mark.parametrize("vessel", [gms(depth=10.0), kvlcc2(200.0, U0=4.0)])
def test_planner_model_matches_simulator(vessel):
    path = straight_path(1500.0)
    cur = PathAligned(1.5, theta0=0.0, oblique_deg=15.0, downstream=1, oblique_zone=(750.0, 300.0))
    pl = PassagePlanner(Scenario(vessel=vessel, path=path, piers=[], current=cur), ds=10.0, nsub=2)
    sg = pl.s_grid
    X = np.zeros((pl.N + 1, 7))
    X[0] = [0, 0, vessel.U0, 0, 0, 0, 0]
    for k in range(pl.N):
        X[k + 1] = pl.step(X[k], math.radians(0.3) * math.cos(2 * math.pi * sg[k] / 700.0), sg[k])
    t_s, d_s = X[:, 6] * 100.0, X[:, 5]
    xy = np.array([pl.pos(X[i], sg[i]) for i in range(pl.N + 1)])
    st, t, dt = np.array([0.0, 0.0, 0.0, vessel.U0, 0.0, 0.0]), 0.0, 0.25

    def f6(z, tt):
        full = np.concatenate([z, [np.interp(tt, t_s, d_s)]])
        return rhs(vessel, full, full[6], cur)[:6]
    err = 0.0
    while t < t_s[-1] - dt:
        k1 = f6(st, t)
        k2 = f6(st + dt / 2 * k1, t + dt / 2)
        k3 = f6(st + dt / 2 * k2, t + dt / 2)
        k4 = f6(st + dt * k3, t + dt)
        st = st + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t += dt
        err = max(err, math.hypot(st[0] - np.interp(t, t_s, xy[:, 0]), st[1] - np.interp(t, t_s, xy[:, 1])))
    assert err < 0.5


def _small_case(**kw):
    from bridgenav.experiment import build_synthetic
    c = dict(vessel="gms", D_L=3.0, off_L=0.5, width_B=5.0, Vc=1.5, direction=1, oblique_deg=15.0,
             approach_L=4.0, exit_L=2.0)
    c.update(kw)
    return build_synthetic(c)


def test_small_plan_is_certified():
    from bridgenav.certify import certify
    sc, x0, meta = _small_case()
    pl = PassagePlanner(sc, ds=15.0)
    b1, b2, _ = pl.solve_multistart(x0, kinds=("geo",))
    assert b1 is not None and b1.ok
    assert 5.0 < b1.margin < (meta["width"] - 9.5) / 2 + 0.5     # physically bounded by the opening
    c = certify(pl, b2)                                           # plan + TV-LQR (the certificate)
    assert c.certified and c.admissible and c.mode == "closed"
    assert c.plan_dev_spatial < 1.0                               # tracker with steering-gear lag
    assert abs(c.clearance_sampled - b2.margin) < 0.5             # swept separation is tight
    assert c.clearance_lb <= c.clearance_sampled                  # continuous-time bound is a lower bound
    co = certify(pl, b2, mode="open")                             # replay of the rudder schedule
    assert co.certified and co.plan_dev < 0.2                     # NLP model ~ exact model
    # the current-blind plan is NOT certified in the true current (it is in its own model)
    scb = replace(sc, current=None)
    plb = PassagePlanner(scb, ds=15.0)
    a1, a2, _ = plb.solve_multistart(x0, kinds=("geo",))
    assert certify(plb, a2).certified
    assert certify(plb, a2, current=sc.current).clearance_lb < a2.margin - 5.0


def test_signed_distance_exact():
    from shapely.geometry import Polygon
    from bridgenav.sdist import signed_distance, body_to_world, sd_rect_poly
    rng = np.random.default_rng(3)
    a, b = 52.5, 4.75
    Vb = np.array([[a, b], [-a, b], [-a, -b], [a, -b]])
    O = np.array([[0, 0], [30, -5], [40, 10], [20, 25], [-5, 12]], float) + [90, 10]
    x, y, psi = rng.uniform(0, 200, 3000), rng.uniform(-80, 90, 3000), rng.uniform(-np.pi, np.pi, 3000)
    H = body_to_world(Vb, x, y, psi)
    sd = signed_distance(H, O)
    assert np.allclose(sd, sd_rect_poly(x, y, psi, a, b, O), atol=1e-9)
    Op = Polygon(O)
    U = np.stack([np.cos(np.linspace(0, np.pi, 1800, endpoint=False)), np.sin(np.linspace(0, np.pi, 1800, endpoint=False))], 1)
    for i in range(0, 3000, 7):
        d = Polygon(H[i]).distance(Op)
        if d > 0:
            assert abs(d - sd[i]) < 1e-9
        else:   # penetration depth = min overlap over ALL directions; a finite direction set
            ph, po = H[i] @ U.T, O @ U.T           # over-estimates it by < 0.06 m at 0.1 deg spacing
            pen = np.minimum(ph.max(0) - po.min(0), po.max(0) - ph.min(0)).min()
            assert -pen - 1e-9 <= sd[i] <= -pen + 0.06


def test_outer_bound_brackets_certified_margin():
    """m_lo (certified) <= m_hi (outer bound) on a small case; a too-narrow opening is proven infeasible."""
    from bridgenav.certify import certify
    from bridgenav.bounds import estimate_envelope, outer_bound
    sc, x0, meta = _small_case(approach_L=3.0, exit_L=1.0)
    env = estimate_envelope(sc.vessel, math.radians(20.0), cache_dir=ROOT / "results" / "cache")
    pl = PassagePlanner(sc, ds=15.0)
    b1, b2, _ = pl.solve_multistart(x0, kinds=("geo",))
    m_lo = certify(pl, b1).m_lo
    ob = outer_bound(sc, x0, env, dn=2.0, dpsi_deg=1.0)
    assert m_lo > 0 and ob["m_hi"] >= m_lo - 1e-9
    sc2, x02, _ = _small_case(approach_L=3.0, exit_L=1.0, width_B=0.5, off_L=0.0)   # opening < beam
    assert outer_bound(sc2, x02, env, dn=2.0, dpsi_deg=1.0)["m_hi"] < 0.0


def test_clopper_pearson():
    sys.path.insert(0, str(ROOT / "experiments"))
    from aggregate import cp_upper
    assert abs(cp_upper(0, 50) - (1 - 0.05 ** (1 / 50))) < 1e-9
    assert cp_upper(3, 50) > cp_upper(0, 50)


def test_gauss_path_current_symbolic_equals_numeric():
    import casadi as ca
    from bridgenav.currents_path import GaussBasisPathCurrent
    path = straight_path(1000.0)
    rng = np.random.default_rng(0)
    cur = GaussBasisPathCurrent(path, [0, 300, 600, 1000], np.linspace(-200, 200, 9), 40.0,
                                rng.normal(0, 0.5, (4, 9)), rng.normal(0, 0.1, (4, 9)))
    for _ in range(20):
        s, n = rng.uniform(50, 950), rng.uniform(-150, 150)
        x, y = path.to_xy(s, n)
        vnum = np.array(cur.velocity(x, y))
        vt, vn = cur._profiles(ca.DM(s), ca.DM(n), ca)
        th = path.eval(s)[2]
        vsym = np.array([float(vt) * math.cos(th) - float(vn) * math.sin(th),
                         float(vt) * math.sin(th) + float(vn) * math.cos(th)])
        assert np.allclose(vnum, vsym, atol=1e-9)


def test_gauss_path_current_analytic_jacobian():
    """Analytic Jacobian of the path-coordinate field equals a fine finite difference away from hat
    knots. A straight path at 30 deg is used, where the numerical projection is exact (on curved
    paths the projection omits the 1 - kappa n metric, so the analytic Jacobian is the reference)."""
    from bridgenav.currents_path import GaussBasisPathCurrent
    path = straight_path(1500.0, heading=math.radians(30.0))
    rng = np.random.default_rng(1)
    cur = GaussBasisPathCurrent(path, [0, 400, 800, 1200, path.length], np.linspace(-200, 200, 9), 40.0,
                                rng.normal(0, 0.5, (5, 9)), rng.normal(0, 0.1, (5, 9)))
    for _ in range(30):
        s, n = rng.uniform(50, 1400), rng.uniform(-150, 150)
        if min(abs(s - k) for k in cur.s_knots) < 5.0:
            continue
        x, y = path.to_xy(s, n)
        J = cur.jacobian(x, y)
        h = 0.05
        fd = np.column_stack([(np.array(cur.velocity(x + h, y)) - np.array(cur.velocity(x - h, y))) / (2 * h),
                              (np.array(cur.velocity(x, y + h)) - np.array(cur.velocity(x, y - h))) / (2 * h)])
        assert np.allclose(J, fd, atol=1e-6)
