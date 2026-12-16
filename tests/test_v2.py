"""Tests of the v2 theory as implemented (Proposition 1, crab decomposition) and of the v2 bug fix."""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _f_t(pl, xi, s=500.0):
    """Time derivatives (n, psi, u, v, r, delta, tau) and s_dot of the planner dynamics."""
    dd = np.array([s, 0.0, 0.0, 0.0])          # straight path along x: position, heading, curvature
    fs, sdot = pl.f_s(xi, 0.0, dd, 1.0)
    return np.array(fs).ravel() * float(sdot), float(sdot)


def test_galilean_uniform_current_planner_dynamics():
    """Proposition 1 in the implementation: a uniform current leaves the water-relative
    accelerations unchanged and only adds the current to the ground velocity."""
    from dataclasses import replace
    from bridgenav.experiment import build_synthetic
    from bridgenav.currents import PathAligned
    from bridgenav.planner import PassagePlanner
    for ves in ("gms", "kvlcc2"):
        cfg = dict(vessel=ves, D_L=3.0, off_L=0.5, width_B=4.0, Vc=0.0, direction=1, oblique_deg=0.0)
        sc0, x0, meta = build_synthetic(cfg)
        Uc, Vx = 1.3, 0.4
        cur = PathAligned(math.hypot(Uc, Vx), theta0=0.0, oblique_deg=math.degrees(math.atan2(Vx, Uc)), downstream=1)
        sc1 = replace(sc0, current=cur)
        p0, p1 = PassagePlanner(sc0, ds=15.0), PassagePlanner(sc1, ds=15.0)
        rng = np.random.default_rng(0)
        for _ in range(5):
            xi = np.array([rng.uniform(-20, 20), rng.uniform(-0.3, 0.3), x0[2] * rng.uniform(0.7, 1.0),
                           rng.uniform(-0.3, 0.3), rng.uniform(-0.01, 0.01), rng.uniform(-0.3, 0.3), 1.0])
            f0, s0 = _f_t(p0, xi)
            f1, s1 = _f_t(p1, xi)
            assert np.allclose(f1[2:5], f0[2:5], rtol=1e-12, atol=1e-12)     # u_dot, v_dot, r_dot
            assert abs(f1[1] - f0[1]) < 1e-12                                 # psi_dot = r
            assert abs((s1 - s0) - Uc) < 1e-9                                 # ground speed + U_c
            assert abs((f1[0] - f0[0]) - Vx) < 1e-9                           # lateral speed + V_x


def test_crab_decomposition_first_order():
    """beta_g = beta_w + (U_c/U) chi - V_x/U with the truncation bound quoted in the paper."""
    worst = 0.0
    for eps in np.linspace(-0.6, 0.8, 15):
        for eta in np.linspace(-0.15, 0.15, 7):
            a = np.radians(np.linspace(-35, 35, 141))
            chi = np.arctan2(np.sin(a) + eta, np.cos(a) + eps)
            ok = np.abs(np.degrees(chi)) <= 20.0
            err = np.abs(np.degrees((a - chi) - (eps * chi - eta)))[ok]
            worst = max(worst, float(err.max()))
    assert worst < 0.52


def test_path_current_random_access():
    """v2 fix: queries far from the previous one return the same value as a fresh evaluation."""
    import bridgenav.site_stlouis as S
    from bridgenav.vessels import gms
    sc, x0, meta, site = S.build_stlouis(ROOT, gms(), direction=1, survey="2024", scale=1.0)
    cur = sc.current
    for s, n in [(3300, 0), (678.3, 0.7), (2500, 10), (100, -20), (2162, 5), (678.3, 0.7)]:
        x, y = sc.path.to_xy(s, n)
        x, y = float(np.ravel(x)[0]), float(np.ravel(y)[0])
        v1 = np.array(cur.velocity(x, y))
        prev = cur._s_prev
        cur._s_prev = None
        v2 = np.array(cur.velocity(x, y))
        cur._s_prev = prev
        assert np.allclose(v1, v2, atol=1e-12)
