"""Risk-calibrated passage policies: optimal causal feedback on the measured current.

Given a plan, its linearised deviation model (stochlin.LinModel), a tracking feedback K (TV-LQR) and
the covariance C of the stacked current error W along the plan, the policy adds to the rudder in
station interval k the term v_k = L_k W_hat, a linear function of the current errors measured at
the stations already passed (W_hat = W + measurement noise; causal: L_k uses stations <= k - lag).
Every deviation remains linear in W, so with C = R R' (Cholesky, station order) and the innovation
form M_k = L_k R (same causal support) the standard deviation of a clearance item i is
|| a_i R + sum_j beta_ij M_j ||, affine in M inside a Euclidean norm. The policy maximises the
risk-calibrated minimum clearance

    max_M  t   s.t.  c0_i - z || [a_i R + beta_i' M, s_i] || >= t      (all critical items i)
                     |delta0_k| + z_d || [u_k R + gamma_k' M, su_k] || <= delta_max   (all k)

a second-order cone program (solved with Clarabel via cvxpy); s_i, su_k are the fixed sensor-noise
standard deviations. With M = 0 the policy is the TV-LQR tracker alone.
"""
from __future__ import annotations

import math
import time

import cvxpy as cp
import numpy as np
from scipy.linalg import solve_triangular


def impulse_maps(lm, K):
    """Psi (N+1, N, 5): state deviation at station k from a unit feed-forward rudder applied during
    the whole station interval j, under the closed loop with K."""
    N = len(lm.A)
    Psi = np.zeros((N + 1, N, 5))
    X = np.zeros((N, 5))                 # state of every impulse response (one per j)
    for k in range(N):
        Kk = np.asarray(K[k])
        for i in range(lm.n_sub):
            u = -(X @ Kk)                # (N,)
            u[k] += 1.0                   # impulse j = k active during interval k
            X = X @ lm.A[k].T + np.outer(u, lm.B[k])
        X[k + 1:] = 0.0                   # responses of impulses not yet started stay zero
        Psi[k + 1] = X
    return Psi


def _item_rows(cs, T0, Psi, Sn):
    """a (n_items, nw), beta (n_items, N), s (n_items,): affine maps of the clearance deviation."""
    a, beta, s = [], [], []
    for it in cs:
        k, al = it["k"], it["a"]
        g = it["g"]
        a.append(g @ ((1 - al) * T0[k][:2] + al * T0[k + 1][:2]))
        beta.append(g @ ((1 - al) * Psi[k][:, :2] + al * Psi[k + 1][:, :2]).T)
        S = (1 - al) * Sn[k][:2, :2] + al * Sn[k + 1][:2, :2]
        s.append(math.sqrt(max(float(g @ S @ g), 0.0)))
    return np.array(a), np.array(beta), np.array(s)


def causal_mask(N, nw, lag=1):
    """(N, nw) mask: policy of interval k may use the current at stations j <= k - lag."""
    m = np.zeros((N, nw))
    for k in range(N):
        c = 2 * (k - lag + 1)
        if c > 0:
            m[k, :min(c, nw)] = 1.0
    return m


def optimize_policy(lm, K, cs, C, T0, Sn, Su, delta0, z=2.0, z_d=2.0, delta_max=math.radians(35.0),
                    lag=1, max_items=120, band=8.0, reg=1e-4, eta=0.0, verbose=False):
    """Returns dict(L (N, nw), M, t, sigma_items, info). delta0 (N,): planned rudder angles."""
    t0 = time.time()
    N = len(lm.A)
    nw = C.shape[0]
    # the policy acts on the MEASURED current W + eta (eta white, std eta per component and station):
    # factor C_eta = C + eta^2 I = R R'; innovation form M = L R. With y = a + beta'L the variance
    # y C y' + eta^2 |y - a|^2 = |y R - eta^2 (R^-1 a')'|^2 + eta^2 a (I - eta^2 C_eta^-1) a'.
    eta2 = max(eta, 1e-4) ** 2
    R = np.linalg.cholesky(C + eta2 * np.eye(nw))
    Psi = impulse_maps(lm, K)
    a, beta, s = _item_rows(cs, T0, Psi, Sn)

    def shifted(A0):
        Ri = solve_triangular(R, A0.T, lower=True)            # R^-1 a'
        At = A0 @ R - eta2 * Ri.T
        cst = eta2 * (np.sum(A0 ** 2, axis=1) - eta2 * np.sum(Ri ** 2, axis=0))
        return At, np.maximum(cst, 0.0)
    c0 = np.array([it["c0"] for it in cs])
    sig0 = np.sqrt(np.einsum("ij,jk,ik->i", a, C, a) + s ** 2)
    score = c0 - z * sig0
    # critical items: within `band` of the worst risk-calibrated clearance, or of the smallest c0
    sel = np.where((score <= score.min() + band) | (c0 <= c0.min() + 0.5 * band))[0]
    sel = sel[np.argsort(score[sel])][:max_items]
    mask = causal_mask(N, nw, lag)
    M = cp.Variable((N, nw))
    Mm = cp.multiply(mask, M)
    tt = cp.Variable()
    cons = []
    aR, ac = shifted(a[sel])
    for q, i in enumerate(sel):
        vec = aR[q] + beta[i] @ Mm
        cons.append(cp.SOC((c0[i] - tt) / z, cp.hstack([vec, np.array([math.sqrt(s[i] ** 2 + ac[q])])])))
    # rudder: delta_k - delta0_k = -K_k T_k W + v_k  ->  u_k R + gamma_k' M
    U0 = np.array([-(np.asarray(K[k]) @ T0[k]) for k in range(N)])
    U0R, uc = shifted(U0)
    Gam = -np.einsum("kjs,ks->kj", Psi[:N], np.asarray(K)[:N])   # (N, N): rudder at k from impulse j
    Gam[np.arange(N), np.arange(N)] += 1.0
    for k in range(N):
        cap = (delta_max - abs(float(delta0[k]))) / z_d
        vec = U0R[k] + Gam[k] @ Mm
        cons.append(cp.SOC(cp.Constant(max(cap, 1e-3)), cp.hstack([vec, np.array([math.sqrt(max(Su[k], 0.0) + uc[k])])])))
    obj = cp.Maximize(tt - reg * cp.sum_squares(Mm))
    prob = cp.Problem(obj, cons)
    t1 = time.time()
    try:
        prob.solve(solver=cp.CLARABEL, verbose=verbose)
    except Exception as e:  # noqa: BLE001
        return dict(ok=False, status=str(e)[:200])
    t2 = time.time()
    if M.value is None:
        return dict(ok=False, status=prob.status)
    Mv = mask * M.value
    L = np.linalg.solve(R.T, Mv.T).T          # L R = M  ->  L = M R^{-1}
    L *= mask                                  # exact zeros outside the causal support
    # all items, with the policy (exact: W and the measurement noise)
    Y = a + beta @ L
    sig = np.sqrt(np.einsum("ij,jk,ik->i", Y, C, Y) + eta2 * np.sum((beta @ L) ** 2, axis=1) + s ** 2)
    Yu = U0 + Gam @ L
    rud = np.sqrt(np.einsum("ij,jk,ik->i", Yu, C, Yu) + eta2 * np.sum((Gam @ L) ** 2, axis=1) + Su)
    return dict(ok=prob.status in ("optimal", "optimal_inaccurate"), status=prob.status, L=L, M=Mv, R=R,
                t=float(tt.value), sel=sel, sigma=sig, sigma0=sig0, c0=c0, rudder_sd=rud,
                worst=float(np.min(c0 - z * sig)), worst0=float(np.min(score)),
                time_build=t1 - t0, time_solve=t2 - t1, n_items=len(sel), Psi=Psi, Gam=Gam, beta=beta, a=a, s=s)


def optimize_policy_h2(lm, K, C, T0, eta=0.0, q=(1 / 5.0 ** 2, 1 / math.radians(3) ** 2, 1 / 0.2 ** 2,
                                                  1 / math.radians(0.3) ** 2), r_w=1 / math.radians(8) ** 2,
                       idx=(0, 1, 3, 4), lag=1, reg=1e-9):
    """H2 (LQG) optimal causal feedback on the measured current errors for the tracker K.

    Minimises sum_k E[xi_k' Q xi_k] + r_w E[(delta_k - delta0_k)^2] over causal L (same information as
    optimize_policy: the current errors measured at the stations already passed, with white noise eta),
    where xi_k is the deviation (n, psi, v, r) from the plan at station k and Q, r_w are the weights of
    the TV-LQR tracker. With full state measurement this is the LQG controller of the linearised
    passage with the current error as a correlated disturbance: the tracker plus the optimal preview
    feed-forward of the conditional mean of the current error. Every squared term is |At + b M|^2 + const
    in the innovation form M = L R, so the problem separates into one least-squares problem per
    measurement entry (column of M) over the intervals allowed to use it."""
    t0 = time.time()
    N = len(lm.A)
    nw = C.shape[0]
    eta2 = max(eta, 1e-4) ** 2
    R = np.linalg.cholesky(C + eta2 * np.eye(nw))
    Psi = impulse_maps(lm, K)
    Kn = np.asarray(K)
    rows_a, rows_b, w = [], [], []
    for k in range(1, N + 1):
        for c, qc in zip(idx, q):
            rows_a.append(T0[k][c])
            rows_b.append(Psi[k][:, c])
            w.append(qc)
    U0 = np.array([-(Kn[k] @ T0[k]) for k in range(N)])
    Gam = -np.einsum("kjs,ks->kj", Psi[:N], Kn[:N])
    Gam[np.arange(N), np.arange(N)] += 1.0
    rows_a += list(U0)
    rows_b += list(Gam)
    w += [r_w] * N
    A = np.array(rows_a)
    B = np.array(rows_b)
    sw = np.sqrt(np.array(w))[:, None]
    Ri = solve_triangular(R, A.T, lower=True)
    At = (A @ R - eta2 * Ri.T) * sw
    Bw = B * sw
    mask = causal_mask(N, nw, lag)
    M = np.zeros((N, nw))
    for col in range(nw):
        free = np.where(mask[:, col] > 0)[0]
        if not len(free):
            continue
        Bf = Bw[:, free]
        G = Bf.T @ Bf + reg * np.eye(len(free))
        M[free, col] = -np.linalg.solve(G, Bf.T @ At[:, col])
    L = np.linalg.solve(R.T, M.T).T * mask
    J0 = float(np.sum(At ** 2))
    J = float(np.sum((At + Bw @ M) ** 2))
    return dict(ok=True, status="optimal", L=L, M=M, R=R, cost0=J0, cost=J, Psi=Psi, Gam=Gam,
                time_solve=time.time() - t0)


def item_mc(lm, K, cs, C, T0, Sn, L=None, eta=0.0, n=4000, rng=None, H=None, Nv=None):
    """Closed-loop clearance statistics of a plan under the tracker K and an optional station policy L
    (None: tracker alone) acting on measurements y = H W + nu (default H = I, nu white with std eta:
    the measured current errors; see optimize_policy_meas for other measurements): nominal clearances
    c0, standard deviations sigma (current error, measurement noise, position/heading sensor noise) and
    a linear-Gaussian Monte Carlo sample of the passage's minimum clearance (n draws; the sensor-noise
    part independent across items, as in rcp.RiskCalibratedPlanner.predicted_risk)."""
    rng = rng or np.random.default_rng(0)
    Psi = impulse_maps(lm, K)
    a, beta, s = _item_rows(cs, T0, Psi, Sn)
    c0 = np.array([it["c0"] for it in cs])
    nw = C.shape[0]
    if H is None:
        H = np.eye(nw)
        Nv = np.full(nw, max(eta, 0.0) ** 2)
    BL = np.zeros((len(a), H.shape[0])) if L is None else beta @ L
    Y = a + BL @ H
    sig = np.sqrt(np.einsum("ij,jk,ik->i", Y, C, Y) + np.sum(BL ** 2 * Nv, axis=1) + s ** 2)
    Wz = np.linalg.cholesky(C + 1e-10 * np.eye(nw)) @ rng.standard_normal((nw, n))
    dc = Y @ Wz + s[:, None] * rng.standard_normal((len(c0), n))
    if L is not None:
        dc += BL @ (np.sqrt(Nv)[:, None] * rng.standard_normal((len(Nv), n)))
    return c0, sig, (c0[:, None] + dc).min(axis=0)


def optimize_policy_meas(lm, K, cs, C, T0, Sn, Su, delta0, H, Nv, st_idx, z=2.0, z_d=2.0,
                         delta_max=math.radians(35.0), lag=1, max_items=120, band=8.0, reg=1e-4, sel=None):
    """optimize_policy for a general linear measurement y = H W + nu, nu ~ N(0, diag(Nv)), whose row r
    becomes available after station st_idx[r] (rows sorted by station). Used for the history-feedback
    baseline (purified state measurements, no current sensor). Same risk objective and constraints:
    with C_y = H C H' + diag(Nv) = R R' and M = L R, an item's variance is |a~ + beta M|^2 + kappa with
    a~ = (R^-1 H C a')' and kappa = a C a' - |a~|^2 + s^2 (the affine closed loop makes it a cone program)."""
    t0 = time.time()
    N = len(lm.A)
    m = H.shape[0]
    R = np.linalg.cholesky(H @ C @ H.T + np.diag(Nv) + 1e-10 * np.eye(m))
    Psi = impulse_maps(lm, K)
    a, beta, s = _item_rows(cs, T0, Psi, Sn)

    def shifted(A0):
        At = solve_triangular(R, H @ C @ A0.T, lower=True).T
        cst = np.einsum("ij,jk,ik->i", A0, C, A0) - np.sum(At ** 2, axis=1)
        return At, np.maximum(cst, 0.0)
    c0 = np.array([it["c0"] for it in cs])
    sig0 = np.sqrt(np.einsum("ij,jk,ik->i", a, C, a) + s ** 2)
    score = c0 - z * sig0
    if sel is None:          # critical items under the tracker alone (a caller may pass its own selection)
        sel = np.where((score <= score.min() + band) | (c0 <= c0.min() + 0.5 * band))[0]
        sel = sel[np.argsort(score[sel])][:max_items]
    sel = np.asarray(sel, int)
    mask = (np.asarray(st_idx)[None, :] <= np.arange(N)[:, None] - lag).astype(float)
    M = cp.Variable((N, m))
    Mm = cp.multiply(mask, M)
    tt = cp.Variable()
    cons = []
    aR, ac = shifted(a[sel])
    for q, i in enumerate(sel):
        cons.append(cp.SOC((c0[i] - tt) / z, cp.hstack([aR[q] + beta[i] @ Mm, np.array([math.sqrt(s[i] ** 2 + ac[q])])])))
    Kn = np.asarray(K)
    U0 = np.array([-(Kn[k] @ T0[k]) for k in range(N)])
    U0R, uc = shifted(U0)
    Gam = -np.einsum("kjs,ks->kj", Psi[:N], Kn[:N])
    Gam[np.arange(N), np.arange(N)] += 1.0
    for k in range(N):
        cap = (delta_max - abs(float(delta0[k]))) / z_d
        cons.append(cp.SOC(cp.Constant(max(cap, 1e-3)), cp.hstack([U0R[k] + Gam[k] @ Mm,
                                                                     np.array([math.sqrt(max(Su[k], 0.0) + uc[k])])])))
    prob = cp.Problem(cp.Maximize(tt - reg * cp.sum_squares(Mm)), cons)
    try:
        prob.solve(solver=cp.CLARABEL)
    except Exception as e:  # noqa: BLE001
        try:     # numerically harder instances (e.g. near-collinear measurements): conservative settings
            prob.solve(solver=cp.CLARABEL, max_iter=400, tol_gap_abs=1e-6, tol_gap_rel=1e-6, tol_feas=1e-6,
                       static_regularization_constant=1e-7)
        except Exception:  # noqa: BLE001
            return dict(ok=False, status=str(e)[:200])
    if M.value is None:
        return dict(ok=False, status=prob.status)
    Mv = mask * M.value
    L = np.linalg.solve(R.T, Mv.T).T * mask
    return dict(ok=prob.status in ("optimal", "optimal_inaccurate"), status=prob.status, L=L, M=Mv, t=float(tt.value),
                Psi=Psi, sel=sel, time_solve=time.time() - t0)


def policy_mc(res, cs, C, eta, n=4000, rng=None):
    """Linear-model Monte Carlo of the minimum clearance under the policy (W and measurement noise)."""
    rng = rng or np.random.default_rng(0)
    nw = C.shape[0]
    Wz = np.linalg.cholesky(C + 1e-10 * np.eye(nw)) @ rng.standard_normal((nw, n))
    Ez = max(eta, 0.0) * rng.standard_normal((nw, n))
    L = res["L"]
    dc = (res["a"] + res["beta"] @ L) @ Wz + (res["beta"] @ L) @ Ez
    c = res["c0"][:, None] + dc
    return c.min(axis=0)
