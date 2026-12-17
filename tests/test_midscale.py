"""Mid-scale direction error: covariance model and truth sampler agree; old behaviour unchanged when off."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "src"))

from bridgenav.currents import Uniform  # noqa: E402
from bridgenav.stochlin import CurrentErrorModel  # noqa: E402
from bridgenav.uncertainty import PerturbedCurrent  # noqa: E402


def _points():
    P = np.array([[0.0, 0.0], [100.0, 0.0], [200.0, 0.0], [400.0, 0.0]])
    V = np.tile([1.5, 0.0], (len(P), 1))
    return P, V


def test_long_mid_scale_equals_global():
    """With an infinite correlation length the mid-scale term is a second global rotation."""
    P, V = _points()
    a = CurrentErrorModel(kind="se_iso", sd_scale=0.1, sd_dir_deg=1.0, sd_field=0.0, ell=30.0,
                          sd_dir_mid_deg=2.0, ell_dir=1e9).cov(P, V, S=P[:, 0])
    b = CurrentErrorModel(kind="se_iso", sd_scale=0.1, sd_dir_deg=math.sqrt(5.0), sd_field=0.0, ell=30.0).cov(P, V, S=P[:, 0])
    assert np.allclose(a, b, atol=1e-12)


def test_off_is_unchanged():
    P, V = _points()
    a = CurrentErrorModel(kind="se_iso", sd_scale=0.1, sd_dir_deg=2.3, sd_field=0.1, ell=30.0).cov(P, V, S=P[:, 0])
    b = CurrentErrorModel(kind="se_iso", sd_scale=0.1, sd_dir_deg=2.3, sd_field=0.1, ell=30.0,
                          sd_dir_mid_deg=0.0, ell_dir=200.0).cov(P, V, S=P[:, 0])
    assert np.array_equal(a, b)


def test_sampler_matches_covariance():
    """Empirical covariance of the cross-flow error of PerturbedCurrent vs the model (field off)."""
    P, V = _points()
    em = CurrentErrorModel(kind="se_iso", sd_scale=0.0, sd_dir_deg=1.0, sd_field=0.0, ell=30.0,
                           sd_dir_mid_deg=2.0, ell_dir=200.0)
    C = em.cov(P, V, S=P[:, 0])[1::2, 1::2]              # cross (y) components
    nom = Uniform(1.5, 0.0)
    Y = []
    for k in range(4000):
        rng = np.random.default_rng(1000 + k)
        cur = PerturbedCurrent(nom, rng, sd_scale=0.0, sd_dir_deg=1.0, sd_field=0.0, ell=30.0, K=8, spectrum="se",
                               sd_dir_mid_deg=2.0, ell_dir=200.0, K_dir=64)
        Y.append([cur.velocity(x, y)[1] for x, y in P])
    E = np.cov(np.array(Y).T)
    assert np.allclose(E, C, rtol=0.12, atol=2e-5), (E, C)


def test_old_random_stream_kept():
    """Switching the mid-scale term on does not change the global and field draws of a seed."""
    nom = Uniform(1.5, 0.0)
    kw = dict(sd_scale=0.1, sd_dir_deg=2.3, sd_field=0.1, ell=30.0, K=16, spectrum="se")
    a = PerturbedCurrent(nom, np.random.default_rng(7), **kw)
    b = PerturbedCurrent(nom, np.random.default_rng(7), **kw, sd_dir_mid_deg=2.0, ell_dir=200.0)
    assert a.es == b.es and a.ed == b.ed
    assert np.array_equal(a.amp, b.amp) and np.array_equal(a.kx, b.kx) and np.array_equal(a.ph, b.ph)
    c = PerturbedCurrent(nom, np.random.default_rng(7), **kw)
    assert a.velocity(50.0, 3.0) == c.velocity(50.0, 3.0)


def test_cross_component_lengths_default_and_effect():
    from bridgenav.stochlin import CurrentErrorModel as M
    rng = np.random.default_rng(0)
    P = np.column_stack([np.linspace(0, 600, 12), rng.normal(0, 20, 12)])
    V = np.tile([1.6, 0.1], (12, 1))
    kw = dict(S=P[:, 0], Nn=P[:, 1], theta=np.zeros(12))
    a = M(kind="se", sd_t=0.09, sd_n=0.04, ell_s=50, ell_n=30).cov(P, V, **kw)
    b = M(kind="se", sd_t=0.09, sd_n=0.04, ell_s=50, ell_n=30, ell_s_n=20, ell_n_n=10).cov(P, V, **kw)
    assert np.array_equal(a, M(kind="se", sd_t=0.09, sd_n=0.04, ell_s=50, ell_n=30, ell_s_n=None).cov(P, V, **kw))
    assert np.allclose(a[0::2, 0::2], b[0::2, 0::2]) and not np.allclose(a[1::2, 1::2], b[1::2, 1::2])
    assert np.linalg.eigvalsh(b).min() > -1e-12


def test_completeness_expects_rh_runs_inside_nav():
    sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "experiments" / "v2"))
    from check_complete import expected_runs
    assert expected_runs(dict(nav=dict(method="RH-CE"), n_mc=10, n_mc_rh=4)) == 4
    assert expected_runs(dict(nav=dict(method="RCP"), n_mc=10, n_mc_rh=4)) == 10
    assert expected_runs(dict(method="RH-CE", n_mc=25)) == 25
