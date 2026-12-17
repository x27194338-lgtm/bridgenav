"""Maximum-likelihood fit of the along-channel structure of the flow-direction error.

Lane-mean direction errors a_pl(s) (pair or ensemble member p, ship lane l, station s) are modelled as

    a_pl(s) = g_p + m_p(s) + e_pl(s),   g_p ~ N(0, sd_g^2)                     global rotation,
                                        m_p ~ GP(0, sd_m^2 exp(-ds^2 / 2 ell^2))  mid-scale, shared by the lanes,
                                        e_pl(s) ~ N(0, sd_e^2) iid               local part.

Used for the St. Louis surveys (experiments/v2/calib_rotation_scale.py) and the shallow-water ensembles
(bridgenav.hydro.calibrate). sd_* are in the units of the data (radians for direction errors).
"""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import minimize

ELLS = np.array([20, 30, 40, 60, 80, 100, 125, 150, 200, 250, 300, 400, 600, 1000, 3000], float)


def nll(theta, data, ell):
    """Negative log-likelihood of the stacked profiles; theta = log(sd_g, sd_m, sd_e); data: [(s (K,), A (K, n_lanes))].

    Exact factorisation: in the orthonormal basis of each station's lanes (the scaled lane mean
    z = sqrt(n) mean_l A and n - 1 deviations) the deviations are iid N(0, sd_e^2) and
    z ~ N(0, n (sd_g^2 11' + sd_m^2 K_ell) + sd_e^2 I), so only a K x K matrix is factorised."""
    sg, sm, se = np.exp(theta)
    tot = 0.0
    for s, A in data:
        K, nl = A.shape
        Ks = np.exp(-0.5 * ((s[:, None] - s[None, :]) / ell) ** 2)
        z = math.sqrt(nl) * A.mean(axis=1)
        ss = float(np.sum((A - A.mean(axis=1, keepdims=True)) ** 2))
        dof = K * (nl - 1)
        C = nl * (sg ** 2 * np.ones((K, K)) + sm ** 2 * Ks) + se ** 2 * np.eye(K)
        try:
            L = np.linalg.cholesky(C + 1e-12 * np.eye(K))
        except np.linalg.LinAlgError:          # a degenerate trial point of the search: reject it
            return 1e12
        w = np.linalg.solve(L, z)
        tot += (0.5 * w @ w + np.log(np.diag(L)).sum() + 0.5 * ss / se ** 2 + dof * math.log(se)
                + 0.5 * K * nl * math.log(2 * math.pi))
    return tot


def fit(data, mid=True, ells=ELLS):
    """ML fit; returns dict(sd_g, sd_m, sd_e, ell, nll, profile). mid=False: the global-only (V2) model."""
    best, prof = None, []
    x0 = np.log([0.02, 0.02, 0.02])
    for ell in (ells if mid else [1e6]):
        if mid:
            r = minimize(lambda th: nll(th, data, ell), x0, method="Nelder-Mead",
                         options=dict(xatol=1e-4, fatol=1e-6, maxiter=4000))
            th, val = r.x, r.fun
        else:
            r = minimize(lambda th: nll(np.array([th[0], -30.0, th[1]]), data, ell), x0[[0, 2]], method="Nelder-Mead",
                         options=dict(xatol=1e-4, fatol=1e-6, maxiter=4000))
            th, val = np.array([r.x[0], -30.0, r.x[1]]), r.fun
        prof.append(dict(ell=float(ell), nll=float(val)))
        if best is None or val < best[1]:
            best = (ell, val, th)
    ell, val, th = best
    sg, sm, se = np.exp(th)
    return dict(sd_g=float(sg), sd_m=float(sm) if mid else 0.0, sd_e=float(se), ell=float(ell) if mid else None,
                nll=float(val), profile=prof)
