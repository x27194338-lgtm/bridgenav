"""Information sets of passage policies, with systematic speed-log errors as uncertain constants.

A feedback policy may use (i) the current measured on board, GNSS velocity over ground minus the speed
log's velocity through the water, (ii) the history of the ship's own deviations from the plan (GNSS
position, heading, log sway velocity, yaw rate), "purified" of the policy's own past feed-forward, or
(iii) both. A Doppler log reports (1 + b) R(eps) nu_r instead of the water-relative velocity nu_r: a
scale error b and a misalignment eps that are constant over a passage. To first order

    log error             d_nu = [[u, -v], [v, u]] (b, eps)'            (body axes)
    measured current      y_c,j = W_j - R(psi_j) [[u_j, -v_j], [v_j, u_j]] (b, eps)' + noise
    tracker sway input    v_meas = v + b v + eps u   (a constant rudder offset -K_v (b v_j + eps u_j))
    history, sway row     y_h,j[v] = (closed-loop v deviation) + b v_j + eps u_j + noise

so every measurement, and the closed loop under any linear policy, stays linear in the augmented error
vector W' = (W, b, eps) with covariance blkdiag(C, sd_b^2, sd_eps^2). A design that includes the bias in
its model hedges against it; a design that does not (sd_b = sd_eps = 0) is evaluated against the true
measurement map. In the measured current alone, a log misalignment is nearly indistinguishable from a
coherent rotation of the flow; the drift history separates them, because only a real current moves the
ship over ground.

Used by experiments/v2/info_value.py (analytic value of information) and trackers.FusedPolicyTracker.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.linalg import solve_triangular

from . import stochlin as sl
from .policyopt import impulse_maps, _item_rows, optimize_policy_meas

HIST_IDX = (0, 1, 3, 4)          # purified history rows: n, psi, v, r


def log_loading(plan):
    """(N+1, 2, 2) map of (b, eps) on the measured-current error at each station (earth frame) and
    (N+1, 2) map of (b, eps) on the measured sway velocity."""
    X = np.asarray(plan.X)
    psi, u, v = X[:, 1], X[:, 2], X[:, 3]
    c, s = np.cos(psi), np.sin(psi)
    Lc = np.zeros((len(X), 2, 2))
    for j in range(len(X)):
        R = np.array([[c[j], -s[j]], [s[j], c[j]]])
        Lc[j] = -R @ np.array([[u[j], -v[j]], [v[j], u[j]]])
    Lv = np.stack([v, u], 1)
    return Lc, Lv


def augmented_maps(lm, plan, K, noise):
    """Closed loop of the TV-LQR tracker K in the augmented error W' = (W, b, eps): T0 (N+1, 5, nw+2),
    U0 rudder map, sensor-noise covariances Sn, Su (stochlin.propagate with the log bias acting on the
    tracker's sway input as a constant rudder offset in each station interval)."""
    D = sl.disturbance_maps(lm)
    N, _, nw = D.shape
    Da = np.zeros((N, 5, nw + 2))
    Da[:, :, :nw] = D
    _, Lv = log_loading(plan)
    Kn = np.asarray(K)
    for k in range(N):
        # rudder offset per unit (b, eps): -K_v * (v_k, u_k), applied at every sub-step like D
        Da[k][:, nw:] = -np.outer(lm.B[k], Kn[k, 3] * Lv[k])
    T0, U0, Sn, Su = sl.propagate(lm, K, D=Da, noise=noise)
    return T0, U0, Sn, Su


def augmented_cov(C, sd_b=0.0, sd_eps_deg=0.0):
    nw = C.shape[0]
    Ca = np.zeros((nw + 2, nw + 2))
    Ca[:nw, :nw] = C
    Ca[nw, nw] = max(sd_b, 1e-9) ** 2
    Ca[nw + 1, nw + 1] = max(math.radians(sd_eps_deg), 1e-9) ** 2
    return Ca


def current_rows(plan, nw, eta):
    """Measured-current rows (2 per station, station means) with the TRUE log-bias loading:
    H (2 nst, nw+2), noise variances, station index. A design that ignores the bias uses the same H with
    zero bias variance in its covariance (augmented_cov)."""
    nst = len(plan.s)
    H = np.zeros((2 * nst, nw + 2))
    Lc, _ = log_loading(plan)
    for j in range(nst):
        H[2 * j, 2 * j] = H[2 * j + 1, 2 * j + 1] = 1.0
        H[2 * j:2 * j + 2, nw:] = Lc[j]
    return H, np.full(2 * nst, max(eta, 1e-4) ** 2), np.repeat(np.arange(nst), 2)


def history_rows(plan, T0, Sn, noise, samples=8.0, floor=(0.0, 0.0, 0.0, 0.0)):
    """Purified history rows (n, psi, v, r per station): the closed-loop deviation under the tracker
    (T0, augmented: includes the bias acting through the tracker), plus the log bias on the measured sway
    velocity; noise = sensor noise / samples + the tracker's noise-driven deviation + a model-error floor
    (as the HFB baseline)."""
    nst, _, nwa = T0.shape
    nw = nwa - 2
    _, Lv = log_loading(plan)
    sd = (noise["pos"], noise["psi"], noise["v"], noise["r"])
    H = np.zeros((4 * nst, nwa))
    Nv = np.zeros(4 * nst)
    for j in range(nst):
        for q, ci in enumerate(HIST_IDX):
            H[4 * j + q] = T0[j][ci]
            Nv[4 * j + q] = sd[q] ** 2 / samples + float(Sn[j][ci, ci]) + floor[q] ** 2
        H[4 * j + 2, nw:] += Lv[j]
    return H, Nv, np.repeat(np.arange(nst), 4)


def stack(*parts):
    """Stack measurement blocks (H, Nv, st) and sort the rows by availability."""
    H = np.vstack([p[0] for p in parts])
    Nv = np.concatenate([p[1] for p in parts])
    st = np.concatenate([p[2] for p in parts])
    o = np.argsort(st, kind="stable")
    return H[o], Nv[o], st[o]


def design(lm, K, cs, Ca, T0, Sn, Su, delta0, meas, z=2.0, z_d=3.0, rounds=5, tol=0.05, max_items=240):
    """Risk-optimal causal policy on the measurements meas = (H, Nv, st) under the model covariance Ca.

    The SOCP constrains only a selection of critical items; a policy can make other items binding, so the
    selection is enlarged by the items whose risk-calibrated clearance under the new policy falls below the
    optimum (plus a 0.5 m band) and the problem re-solved, until no item outside the selection is binding."""
    H, Nv, st = meas
    c0, a, beta, s = item_affine(lm, K, cs, T0, Sn)
    sel = None
    res = None
    for _ in range(rounds):
        res = optimize_policy_meas(lm, K, cs, Ca, T0, Sn, Su, delta0, H, Nv, st, z=z, z_d=z_d, sel=sel,
                                   max_items=120)
        if not res.get("ok"):
            return res
        BL = beta @ res["L"]
        Y = a + BL @ H
        sig = np.sqrt(np.einsum("ij,jk,ik->i", Y, Ca, Y) + np.sum(BL ** 2 * Nv, axis=1) + s ** 2)
        score = c0 - z * sig
        cur = set(np.asarray(res["sel"]).tolist())
        new = [i for i in np.argsort(score) if score[i] < res["t"] + 0.5 and i not in cur]
        res["margin_all"] = float(score.min())
        if score.min() >= res["t"] - tol or not new:
            break
        sel = np.array(sorted(cur | set(new[:max(10, max_items - len(cur))])), int)
        if len(sel) > max_items:
            keep = np.argsort(score[sel])[:max_items]
            sel = sel[keep]
    return res


def item_affine(lm, K, cs, T0, Sn):
    Psi = impulse_maps(lm, K)
    a, beta, s = _item_rows(cs, T0, Psi, Sn)
    c0 = np.array([it["c0"] for it in cs])
    return c0, a, beta, s


def evaluate(lm, K, cs, T0, Sn, C, L, meas_true, bias_true=(0.0, 0.0), z=2.0, n_mc=4000, rng=None):
    """Clearance statistics of a policy L acting on the TRUE measurements meas_true = (H, Nv, st)
    (H with the true bias loading), for the field covariance C (nw x nw) and a FIXED log bias
    (b, eps rad): risk margin min_i(c0_i + shift_i - z sigma_i), the per-item shifts, and a linear
    Monte Carlo of the passage's minimum clearance (contact probability, 5 % quantile)."""
    rng = rng or np.random.default_rng(0)
    c0, a, beta, s = item_affine(lm, K, cs, T0, Sn)
    nw = C.shape[0]
    H, Nv, _ = meas_true
    if L is None:
        BL = np.zeros((len(c0), 1))
        Hm = np.zeros((1, a.shape[1]))
        Nvm = np.zeros(1)
    else:
        BL, Hm, Nvm = beta @ L, H, Nv
    Y = a + BL @ Hm                            # (items, nw+2)
    shift = Y[:, nw:] @ np.asarray(bias_true, float)
    Yw = Y[:, :nw]
    sig = np.sqrt(np.einsum("ij,jk,ik->i", Yw, C, Yw) + np.sum(BL ** 2 * Nvm, axis=1) + s ** 2)
    Wz = np.linalg.cholesky(C + 1e-10 * np.eye(nw)) @ rng.standard_normal((nw, n_mc))
    dc = Yw @ Wz + s[:, None] * rng.standard_normal((len(c0), n_mc))
    if L is not None:
        dc += BL @ (np.sqrt(Nvm)[:, None] * rng.standard_normal((len(Nvm), n_mc)))
    cmin = (c0[:, None] + shift[:, None] + dc).min(axis=0)
    return dict(margin=float(np.min(c0 + shift - z * sig)), shift=shift, sigma=sig, c0=c0,
                p_contact=float(np.mean(cmin <= 0)), q05=float(np.percentile(cmin, 5)))


def prescient(lm, K, cs, T0, Sn, Ca, meas, z=2.0):
    """min_i(c0_i - z sqrt(kappa_i)), kappa_i the conditional variance of item i given ALL measurements
    (Proposition 2): the risk-calibrated clearance that no linear feedback on these measurements, causal
    or not, can exceed with this plan, under the model covariance Ca."""
    c0, a, beta, s = item_affine(lm, K, cs, T0, Sn)
    H, Nv, _ = meas
    R = np.linalg.cholesky(H @ Ca @ H.T + np.diag(Nv) + 1e-10 * np.eye(len(Nv)))
    at = solve_triangular(R, H @ Ca @ a.T, lower=True).T
    kappa = np.maximum(np.einsum("ij,jk,ik->i", a, Ca, a) - np.sum(at ** 2, axis=1), 0.0) + s ** 2
    return float(np.min(c0 - z * np.sqrt(kappa)))
