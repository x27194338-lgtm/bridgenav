"""Risk-calibrated passage planning (RCP).

Plans a passage through consecutive bridge openings as a nominal trajectory TOGETHER with the
feedback policy that will execute it, and maximises the clearance that is kept with a prescribed
probability under a stochastic model of the current error (stochlin.CurrentErrorModel).

Execution policy:  delta = d_k - K_k e + L_k W_hat   (TV-LQR on the plan, plus causal feedback on
the current errors measured at the stations already passed; trackers.PolicyTracker).

Sequential second-order cone programming. Iteration j linearises the planner's spatial ship
model around the current iterate (X^j, d^j) and solves

  max  t - w_e sum_k d_k^2 - w_M |M|^2
  s.t. x_0 given;  x_{k+1} = x^j_{k+1} + Phi_k (x_k - x^j_k) + Gam_k (d_k - d^j_k)
       c_i^j + g_i' (x_{k_i} - x^j_{k_i}) - z sigma_i(M) >= t     clearance items near the piers
       |d_k| <= d_plan,  |d_{k+1} - d_k| <= rate_plan dt_k,  z_d sigma_dk(M) <= d_max - |d_k|
       banks, heading deviation, terminal heading (linearised);  trust region on d, n, psi
with sigma_i(M), sigma_dk(M) the closed-loop standard deviations of clearance item i and of the
rudder (affine in the policy's innovation form M inside a norm, see policyopt). The new rudder
sequence is re-simulated with the planner model (closed loop around the predicted states, so
that long horizons stay well conditioned); the step is accepted on the ratio of actual to
predicted improvement of the merit min_i (c_i - z sigma_i) - regularisation, and the trust region
is adapted. z = 0 and no policy gives a nominal max-min planner.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import cvxpy as cp
import numpy as np
from scipy.linalg import solve_triangular

from .planner import PassagePlanner, PlanResult, T_SCALE
from .sdist import signed_distance
from . import stochlin as sl
from .policyopt import impulse_maps, causal_mask


@dataclass
class RCPConfig:
    ds: float = 15.0
    n_sub: int = 4
    z: float = 2.0                     # clearance quantile (z = 2: 2.3 % per item, one-sided)
    z_d: float = 3.0                   # rudder-reserve quantile (per interval; ~10 % saturation risk per passage)
    eta: float = 0.025                 # std of the measured current error per station (m/s)
    policy: bool = True                # optimise the current-feedback policy (else TV-LQR only)
    lag: int = 1
    block: int = 1                     # stations per measurement/policy block (policy constant per block)
    d_plan_deg: float = 20.0           # nominal rudder limit (as the v1 planner)
    d_max_deg: float = 35.0
    rate_frac: float = 0.5             # nominal rudder rate <= rate_frac * steering-gear rate
    psi_dev_deg: float = 60.0
    term_tol_deg: float = 15.0
    w_e: float = 0.02                  # rudder-effort regularisation (m per rad^2 per station)
    w_M: float = 1e-4
    w_bank: float = 10.0               # exact-penalty weights of the softened constraints (m per m, per rad)
    w_rate: float = 100.0
    w_head: float = 100.0
    iters: int = 15
    tol: float = 0.02                  # m
    tr_d_deg: float = 4.0
    tr_n: float = 8.0
    tr_psi_deg: float = 4.0
    band: float = 8.0                  # items within `band` of the worst get a policy-dependent SOC
    max_items: int = 120
    sub: int = 4                       # clearance sub-stations per interval
    window_extra: float = 60.0
    q: tuple = (1 / 5.0 ** 2, 1 / math.radians(3) ** 2, 1 / 0.2 ** 2, 1 / math.radians(0.3) ** 2)
    r_w: float = 1 / math.radians(8) ** 2
    sensor_noise: dict = field(default_factory=lambda: dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01), v=0.05))
    freeze_plan: bool = False          # risk phase optimises the policy only (two-step ablation POL0)
    fixed_policy: str | None = None    # "h2": plan optimised for the closed loop of the H2 (LQG) current
                                       # feedback, recomputed at every linearisation (stochastic-MPC-style
                                       # tightening with a fixed pre-stabilising feedback; needs policy=False)
    verbose: bool = False


def _wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


class RiskCalibratedPlanner:
    def __init__(self, sc, err: sl.CurrentErrorModel, cfg: RCPConfig | None = None, planner=None):
        self.sc = sc
        self.cfg = cfg or RCPConfig()
        self.err = err
        c = self.cfg
        self.pl = planner or PassagePlanner(sc, ds=c.ds, delta_plan_max_deg=c.d_plan_deg)
        self.N = self.pl.N
        self.s = self.pl.s_grid
        self.f = sl.ext_dynamics(self.pl)
        h = c.ds / c.n_sub
        self.h = h
        # stage data at all RK4 points (path and, for path-coordinate currents, current coefficients)
        self._sd = {}
        self.hv = self.pl.hv
        self.polys = [np.asarray(P, float) for P in sc.piers]
        self.v = sc.vessel

    # ------------------------------------------------------------------ simulation of the planner model
    def _stage(self, s):
        key = round(float(s), 6)
        d = self._sd.get(key)
        if d is None:
            d = self.pl.stage_data(s)
            self._sd[key] = d
        return d

    def _rhs(self, x, s):
        fs, _ = self.f(x, 0.0, self._stage(s), 1.0, np.zeros(2), np.zeros(2))
        return np.array(fs).ravel()

    def shoot(self, x0, d, Xref=None, K=None):
        """Simulate the planner model with rudder d_k held over interval k; with (Xref, K) the rudder
        is corrected at each station by -K_k (x_k - Xref_k) (closed-loop re-simulation). Returns
        (X (N+1, 7), applied rudder (N,))."""
        N, h = self.N, self.h
        X = np.zeros((N + 1, 7))
        X[0] = x0
        X[0, 6] = 0.0
        dapp = np.zeros(N)
        dm = self.v.delta_max
        for k in range(N):
            dk = float(d[k])
            if Xref is not None:
                e = X[k, [0, 1, 3, 4]] - Xref[k, [0, 1, 3, 4]]
                e[1] = _wrap(e[1])
                dk -= float(np.asarray(K[k])[[0, 1, 3, 4]] @ e)
            dk = float(np.clip(dk, -dm, dm))
            dapp[k] = dk
            x = X[k].copy()
            x[5] = dk
            s = self.s[k]
            for i in range(self.cfg.n_sub):
                k1 = self._rhs(x, s)
                k2 = self._rhs(x + 0.5 * h * k1, s + 0.5 * h)
                k3 = self._rhs(x + 0.5 * h * k2, s + 0.5 * h)
                k4 = self._rhs(x + h * k3, s + h)
                x = x + h / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
                s += h
            x[5] = dk
            X[k + 1] = x
        X[N, 5] = dapp[-1]
        return X, dapp

    def plan_result(self, X, d, margin=float("nan"), info=None):
        dt = np.diff(X[:, 6]) * T_SCALE
        U = np.concatenate([[0.0], np.diff(d)]) / np.maximum(dt, 1e-3)
        xy = np.array([self.pl.pos(X[k], self.s[k]) for k in range(self.N + 1)])
        Xp = X.copy()
        Xp[:-1, 5] = d
        Xp[-1, 5] = d[-1]
        return PlanResult(ok=True, status="rcp", margin=margin, s=self.s.copy(), X=Xp, U=U, xy=xy,
                          solve_time=0.0, n_iter=0, stage=2, info=info or {})

    # ------------------------------------------------------------------ geometry
    def _hulls(self, n, psi, s):
        """Hull polygons (m, h, 2) for arrays of (n, psi, s)."""
        x, y, th, _ = self.sc.path.eval(np.asarray(s))
        px = x - n * np.sin(th)
        py = y + n * np.cos(th)
        c, sn = np.cos(psi), np.sin(psi)
        hb = self.hv
        Hx = hb[None, :, 0] * c[:, None] - hb[None, :, 1] * sn[:, None] + px[:, None]
        Hy = hb[None, :, 0] * sn[:, None] + hb[None, :, 1] * c[:, None] + py[:, None]
        return np.stack([Hx, Hy], axis=-1)

    def items(self, X, hn=0.25, hp=math.radians(0.1)):
        """Clearance items: (k, a, pier, c0, g) at sub-stations within each pier's window; signed
        hull-pier distance and its gradient w.r.t. (n, psi) (central differences)."""
        c = self.cfg
        L = self.v.L
        out = []
        for j, (sj, nj, rj) in enumerate(self.pl.pier_s):
            ks = [k for k in range(self.N) if abs(self.s[k] - sj) <= 0.5 * L + rj + c.window_extra]
            if not ks:
                continue
            ka = np.array([(k, i / c.sub) for k in ks for i in range(c.sub)])
            k_i = ka[:, 0].astype(int)
            a = ka[:, 1]
            n = (1 - a) * X[k_i, 0] + a * X[k_i + 1, 0]
            p = (1 - a) * X[k_i, 1] + a * X[k_i + 1, 1]
            s = (1 - a) * self.s[k_i] + a * self.s[k_i + 1]
            nn = np.concatenate([n, n + hn, n - hn, n, n])
            pp = np.concatenate([p, p, p, p + hp, p - hp])
            ss = np.concatenate([s, s, s, s, s])
            sd = signed_distance(self._hulls(nn, pp, ss), self.polys[j])
            m = len(n)
            c0 = sd[:m]
            gn = (sd[m:2 * m] - sd[2 * m:3 * m]) / (2 * hn)
            gp = (sd[3 * m:4 * m] - sd[4 * m:]) / (2 * hp)
            for q in range(m):
                out.append(dict(k=int(k_i[q]), a=float(a[q]), pier=j, c0=float(c0[q]), g=np.array([gn[q], gp[q]])))
        return out

    def bank_rows(self, X):
        """Linearised bank limits per station: lo_k <= n_k + e_k psi_k + f_k <= hi_k form returned as
        (k, coef_n, coef_psi, const, lo, hi) of the extreme hull vertices."""
        sc = self.sc
        if sc.bank_left is None or sc.bank_right is None:
            return []
        rows = []
        th = np.array([self.pl.theta_fun(s) for s in self.s])
        hb = self.hv
        for k in range(self.N + 1):
            al = X[k, 1] - th[k]
            nv = hb[:, 0] * np.sin(al) + hb[:, 1] * np.cos(al)          # lateral offsets of vertices
            dn = hb[:, 0] * np.cos(al) - hb[:, 1] * np.sin(al)          # d nv / d psi
            iL, iR = int(np.argmin(nv)), int(np.argmax(nv))
            lo = float(sc.bank_left(self.s[k])) + sc.m_bank
            hi = float(sc.bank_right(self.s[k])) - sc.m_bank
            rows.append((k, nv[iL] - dn[iL] * X[k, 1], dn[iL], nv[iR] - dn[iR] * X[k, 1], dn[iR], lo, hi))
        return rows

    # ------------------------------------------------------------------ initial guess
    def initial(self, x0, X_init=None, kind="track"):
        """Dynamically consistent initial trajectory. kind "track": the planner model tracking the
        smoothed line through the opening centres (small NLP, no clearance objective); kind "sim": a
        simulated integral-LOS run along that line."""
        if X_init is None and kind == "track":
            try:
                self.pl._ensure_solver(1500, 1e-6, 0)
                tr = self.pl.track(x0, self.pl.initial_guess(x0, crab=True))
                if tr is not None and tr.X is not None and np.all(np.isfinite(tr.X)):
                    th = np.array([self.pl.theta_fun(s) for s in self.s])
                    sane = (np.all(np.abs(_wrap(tr.X[:, 1] - th)) < math.radians(self.cfg.psi_dev_deg) + 0.5)
                            and np.all(tr.X[:, 2] > 0.2 * self.v.U0) and np.all(np.abs(tr.X[:, 2]) < 3.0 * self.v.U0))
                    if sane:                 # a diverged tracking solution is finite but absurd: not a start
                        X_init = tr.X
            except Exception:  # noqa: BLE001
                X_init = None
        if X_init is None:
            X_init = self.pl.simulated_guess(x0)
        d0 = np.clip(X_init[:-1, 5], -math.radians(self.cfg.d_plan_deg), math.radians(self.cfg.d_plan_deg))
        plan0 = self.plan_result(X_init, d0)
        lm = sl.linearize(self.pl, plan0, n_sub=self.cfg.n_sub)
        K, _ = sl.tracker_gains(self.pl, plan0, lm, q=self.cfg.q, r_w=self.cfg.r_w)
        X, d = self.shoot(x0, d0, Xref=X_init, K=K)
        return X, d

    # ------------------------------------------------------------------ one convex subproblem
    def _maps(self, X, d):
        c = self.cfg
        plan = self.plan_result(X, d)
        lm = sl.linearize(self.pl, plan, n_sub=c.n_sub)
        K, _ = sl.tracker_gains(self.pl, plan, lm, q=c.q, r_w=c.r_w)
        T0, U0, Sn, Su = sl.propagate(lm, K, noise=c.sensor_noise)
        C = self.err.cov(lm.P, lm.Vnom, S=self.s, Nn=X[:, 0], theta=lm.theta)
        Psi = impulse_maps(lm, K)
        # interval maps for the nominal (open loop): Phi = A^n_sub, Gam = sum A^(n-1-i) B
        N = self.N
        Phi = np.zeros((N, 5, 5))
        Gm = np.zeros((N, 5))
        for k in range(N):
            P = np.eye(5)
            g = np.zeros(5)
            for i in range(c.n_sub):
                g = lm.A[k] @ g + lm.B[k]
                P = lm.A[k] @ P
            Phi[k], Gm[k] = P, g
        P, H, eta_q, bmask = self.blocks()
        mp = dict(plan=plan, lm=lm, K=K, T0=T0, Sn=Sn, Su=Su, C=C, Psi=Psi, Phi=Phi, Gm=Gm, P=P, H=H,
                  eta_q=eta_q, bmask=bmask)
        if c.fixed_policy == "h2":
            from .policyopt import optimize_policy_h2
            h2 = optimize_policy_h2(lm, K, C, T0, eta=c.eta, q=c.q, r_w=c.r_w, lag=c.lag)
            mp["Lst"] = h2["L"]                # station-level policy on the measured station currents
        return mp

    def blocks(self):
        """Measurement/policy blocks of cfg.block stations: P (2Q, nw) averaging matrix of the station
        current errors, H (N, Q) interval -> policy block indicator, eta_q (2Q,) noise std of each
        block mean, mask (Q, 2Q): policy block q uses measurement blocks p <= q - lag."""
        b = max(1, int(self.cfg.block))
        N = self.N
        nst = N + 1
        Q = int(math.ceil(nst / b))
        P = np.zeros((2 * Q, 2 * nst))
        cnt = np.zeros(Q)
        for j in range(nst):
            q = j // b
            cnt[q] += 1
        for j in range(nst):
            q = j // b
            P[2 * q, 2 * j] = P[2 * q + 1, 2 * j + 1] = 1.0 / cnt[q]
        H = np.zeros((N, Q))
        H[np.arange(N), np.arange(N) // b] = 1.0
        eta_q = np.repeat(self.cfg.eta / np.sqrt(cnt), 2)
        mask = np.zeros((Q, 2 * Q))
        for q in range(Q):
            pmax = q - self.cfg.lag
            if pmax >= 0:
                mask[q, :2 * (pmax + 1)] = 1.0
        return P, H, eta_q, mask

    def _sigma_items(self, its, mp, Lam):
        """Closed-loop std of every item under the block policy Lam (Q, 2Q) (None: TV-LQR only) and of
        the rudder; also the affine data (a, beta_block, sensor-noise variance, U0, Gam_block)."""
        T0, Psi, Sn, C = mp["T0"], mp["Psi"], mp["Sn"], mp["C"]
        P, H, eta_q = mp["P"], mp["H"], mp["eta_q"]
        a = np.array([it["g"] @ ((1 - it["a"]) * T0[it["k"]][:2] + it["a"] * T0[it["k"] + 1][:2]) for it in its])
        beta = np.array([it["g"] @ ((1 - it["a"]) * Psi[it["k"]][:, :2] + it["a"] * Psi[it["k"] + 1][:, :2]).T for it in its])
        bB = beta @ H
        sn = np.array([float(it["g"] @ ((1 - it["a"]) * Sn[it["k"]][:2, :2] + it["a"] * Sn[it["k"] + 1][:2, :2]) @ it["g"])
                       for it in its])
        N = self.N
        K = np.asarray(mp["K"])
        U0 = np.array([-(K[k] @ T0[k]) for k in range(N)])
        Gam = -np.einsum("kjs,ks->kj", Psi[:N], K[:N])
        Gam[np.arange(N), np.arange(N)] += 1.0
        gB = Gam @ H

        def var_of(A0, B0):
            if Lam is None:
                return np.einsum("ij,jk,ik->i", A0, C, A0)
            BL = B0 @ Lam
            Y = A0 + BL @ P
            return np.einsum("ij,jk,ik->i", Y, C, Y) + np.sum((BL * eta_q) ** 2, axis=1)

        def var_fixed(A0, B0st):      # fixed station-level policy on station means (noise eta per station)
            BL = B0st @ mp["Lst"]
            Y = A0 + BL
            return np.einsum("ij,jk,ik->i", Y, C, Y) + self.cfg.eta ** 2 * np.sum(BL ** 2, axis=1)
        if Lam is None and mp.get("Lst") is not None:
            var = var_fixed(a, beta) + sn
            vu = var_fixed(U0, Gam) + mp["Su"]
        else:
            var = var_of(a, bB) + sn
            vu = var_of(U0, gB) + mp["Su"]
        return np.sqrt(np.maximum(var, 0)), np.sqrt(np.maximum(vu, 0)), a, bB, sn, U0, gB

    def violations(self, X, d):
        """Nonlinear violations of the softened constraints: (rate (rad), heading (rad), bank (m))."""
        c = self.cfg
        dt = np.diff(X[:, 6]) * T_SCALE
        rate = c.rate_frac * self.v.delta_rate_max
        vr = np.maximum(np.abs(np.diff(d)) - rate * dt[1:], 0.0).sum()
        th = np.array([self.pl.theta_fun(s) for s in self.s])
        dev = np.abs(_wrap(X[:, 1] - th))
        vh = np.maximum(dev - math.radians(c.psi_dev_deg), 0.0).sum() + max(dev[-1] - math.radians(c.term_tol_deg), 0.0)
        vb = 0.0
        for (k, cL, eL, cR, eR, lo, hi) in self.bank_rows(X):
            vb += max(lo - (X[k, 0] + cL + eL * X[k, 1]), 0.0) + max(X[k, 0] + cR + eR * X[k, 1] - hi, 0.0)
        return float(vr), float(vh), float(vb)

    def merit(self, its, sig, d, mreg=0.0, X=None, sigu=None):
        """min_i (c_i - z sigma_i) - w_e |d|^2 - w_M |M|^2 - exact penalties of the softened
        constraints (|M|^2 of the policy's innovation form is passed in as mreg: the same
        regularisation as in the subproblem objective). With a fixed policy (cfg.fixed_policy) the
        rudder reserve is softened as well: its violation (sigu: rudder std) is penalised like the rate."""
        c = self.cfg
        c0 = np.array([it["c0"] for it in its])
        m = float(np.min(c0 - c.z * sig)) - c.w_e * float(np.sum(d ** 2)) - c.w_M * mreg
        if X is not None:
            vr, vh, vb = self.violations(X, d)
            m -= c.w_rate * vr + c.w_head * vh + c.w_bank * vb
        if c.fixed_policy and sigu is not None:
            dmx = math.radians(c.d_max_deg)
            m -= c.w_rate * float(np.sum(np.maximum(c.z_d * sigu - (dmx - np.abs(d)), 0.0)))
        return m

    def subproblem(self, x0, X, d, mp, its, L_prev, rho):
        c = self.cfg
        N = self.N
        sig, sigu, a, beta, sn, U0, Gam = self._sigma_items(its, mp, L_prev)
        c0 = np.array([it["c0"] for it in its])
        score = c0 - c.z * sig
        sel = np.where((score <= score.min() + c.band) | (c0 <= c0.min() + 0.5 * c.band))[0]
        sel = sel[np.argsort(score[sel])][:c.max_items]
        selset = set(sel.tolist())
        x = cp.Variable((N + 1, 5))
        dv = cp.Variable(N)
        t = cp.Variable()
        cons = [x[0] == X[0, :5]]
        for k in range(N):
            cons.append(x[k + 1] == X[k + 1, :5] + mp["Phi"][k] @ (x[k] - X[k, :5]) + mp["Gm"][k] * (dv[k] - d[k]))
        dpl = math.radians(c.d_plan_deg)
        dmx = math.radians(c.d_max_deg)
        if c.freeze_plan and (c.z > 0 or c.policy):
            # plan fixed: only the policy (and t) are optimised; the plan's rudder already satisfies the
            # planning limit (up to rounding, which would make the equality and the bound inconsistent)
            cons += [dv == d]
        else:
            cons += [cp.abs(dv) <= dpl]
        dt = np.diff(X[:, 6]) * T_SCALE
        rate = c.rate_frac * self.v.delta_rate_max
        # softened constraints (exact penalty, SCvx-style virtual buffers): rudder rate, heading, banks
        sr = cp.Variable(N - 1, nonneg=True)
        sh = cp.Variable(N + 1, nonneg=True)
        cons += [cp.abs(dv[1:] - dv[:-1]) <= rate * dt[1:] + sr]
        th = np.array([self.pl.theta_fun(s) for s in self.s])
        cons += [cp.abs(x[:, 1] - th) <= math.radians(c.psi_dev_deg) + sh,
                 cp.abs(x[N, 1] - th[N]) <= math.radians(c.term_tol_deg) + sh[N]]
        brows = self.bank_rows(X)
        sb = cp.Variable((max(len(brows), 1), 2), nonneg=True)
        for q, (k, cL, eL, cR, eR, lo, hi) in enumerate(brows):
            cons += [x[k, 0] + cL + eL * x[k, 1] >= lo - sb[q, 0], x[k, 0] + cR + eR * x[k, 1] <= hi + sb[q, 1]]
        pen = c.w_rate * cp.sum(sr) + c.w_head * cp.sum(sh) + c.w_bank * cp.sum(sb)
        # trust region
        cons += [cp.abs(dv - d) <= rho[0], cp.abs(x[:, 0] - X[:, 0]) <= rho[1], cp.abs(x[:, 1] - X[:, 1]) <= rho[2]]
        # clearance items: linearised nominal clearance
        k_i = np.array([it["k"] for it in its])
        a_i = np.array([it["a"] for it in its])
        G = np.array([it["g"] for it in its])
        Xn = X[:, :2]
        # c_i + g_i' ((1-a) (x_k - X_k) + a (x_{k+1} - X_{k+1}))[n, psi]
        dxk = x[:, :2] - Xn
        lin_c = c0 + cp.multiply(G[:, 0], cp.multiply(1 - a_i, dxk[k_i, 0]) + cp.multiply(a_i, dxk[k_i + 1, 0])) \
            + cp.multiply(G[:, 1], cp.multiply(1 - a_i, dxk[k_i, 1]) + cp.multiply(a_i, dxk[k_i + 1, 1]))
        other = np.array([i for i in range(len(its)) if i not in selset], int)
        if len(other):
            cons.append(lin_c[other] - c.z * sig[other] >= t)
        obj_reg = c.w_e * cp.sum_squares(dv) + pen
        M = None
        if c.policy:
            # block innovation form: z = P W + e, Cz = P C P' + diag(eta_q^2) = R R', M = Lam R;
            # item variance |M' b_i + R^-1 P C a_i'|^2 + a_i C a_i' - |R^-1 P C a_i'|^2
            C, P, mask = mp["C"], mp["P"], mp["bmask"]
            Cz = P @ C @ P.T + np.diag(mp["eta_q"] ** 2)
            R = np.linalg.cholesky(Cz)
            Q2 = Cz.shape[0]

            def shifted(A0):
                At = solve_triangular(R, P @ C @ A0.T, lower=True).T        # (m, 2Q)
                cst = np.einsum("ij,jk,ik->i", A0, C, A0) - np.sum(At ** 2, axis=1)
                return At, np.maximum(cst, 0.0)
            M = cp.Variable((Q2 // 2, Q2))
            Mm = cp.multiply(mask, M)
            aR, ac = shifted(a[sel])
            for q, i in enumerate(sel):
                cons.append(cp.SOC((lin_c[i] - t) / c.z, cp.hstack([aR[q] + beta[i] @ Mm, np.array([math.sqrt(sn[i] + ac[q])])])))
            U0R, uc = shifted(U0)
            sabs = cp.Variable(N)
            cons += [sabs >= dv, sabs >= -dv]
            for k in range(N):
                cons.append(cp.SOC((dmx - sabs[k]) / c.z_d, cp.hstack([U0R[k] + Gam[k] @ Mm, np.array([math.sqrt(max(mp["Su"][k], 0.0) + uc[k])])])))
            obj_reg = obj_reg + c.w_M * cp.sum_squares(Mm)
        else:
            cons.append(lin_c[sel] - c.z * sig[sel] >= t)
            if c.fixed_policy:     # a fixed gain may not leave the reserve for any plan: exact penalty
                su = cp.Variable(N, nonneg=True)
                cons.append(c.z_d * sigu <= dmx - cp.abs(dv) + su)
                obj_reg = obj_reg + c.w_rate * cp.sum(su)
            else:
                cons.append(c.z_d * sigu <= dmx - cp.abs(dv))
        prob = cp.Problem(cp.Maximize(t - obj_reg), cons)
        t0 = time.time()
        try:
            prob.solve(solver=cp.CLARABEL)
        except Exception as e:  # noqa: BLE001
            try:
                prob.solve(solver=cp.CLARABEL, max_iter=400, tol_gap_abs=1e-6, tol_gap_rel=1e-6, tol_feas=1e-6,
                           static_regularization_constant=1e-7)
            except Exception:  # noqa: BLE001
                return None, dict(status=f"solver error {str(e)[:120]}", time=time.time() - t0)
        info = dict(status=prob.status, time=time.time() - t0, n_sel=len(sel))
        if dv.value is None:
            return None, info
        L, mreg = None, 0.0
        if c.policy:
            Mv = mask * M.value
            L = np.linalg.solve(R.T, Mv.T).T * mask          # block policy Lam (Q, 2Q): Lam R = M
            mreg = float(np.sum(Mv ** 2))
        return dict(x=x.value, d=dv.value, t=float(t.value), L=L, mreg=mreg, obj=float(prob.value)), info

    # ------------------------------------------------------------------ SCP loop
    def _scp(self, x0, X, d, L, mreg, iters, log, t_start, hist, tag):
        c = self.cfg
        mp = self._maps(X, d)
        its = self.items(X)
        sig, sigu, *_ = self._sigma_items(its, mp, L)
        phi = self.merit(its, sig, d, mreg, X, sigu=sigu)
        rho = np.array([math.radians(c.tr_d_deg), c.tr_n, math.radians(c.tr_psi_deg)])
        hist.append(dict(phase=tag, it=0, merit=phi, min_c0=min(i["c0"] for i in its), time=time.time() - t_start))
        if log:
            log(f"RCP {tag} start: merit {phi:.2f} (min clearance {hist[-1]['min_c0']:.2f})")
        for j in range(1, iters + 1):
            sol, info = self.subproblem(x0, X, d, mp, its, L, rho)
            if sol is None:
                rho *= 0.5
                hist.append(dict(phase=tag, it=j, status=info["status"], rho=rho.tolist()))
                if log:
                    log(f"  it {j}: subproblem {info['status']} -> shrink")
                if rho[0] < math.radians(0.05):
                    break
                continue
            pred = sol["obj"]
            Xp = X.copy()
            Xp[:, :5] = sol["x"]
            Xn, dn = self.shoot(x0, sol["d"], Xref=Xp, K=mp["K"])
            its_n = self.items(Xn)
            mp_n = self._maps(Xn, dn)
            sig_n, sigu_n, *_ = self._sigma_items(its_n, mp_n, sol["L"])
            phi_n = self.merit(its_n, sig_n, dn, sol["mreg"], Xn, sigu=sigu_n)
            ratio = (phi_n - phi) / max(pred - phi, 1e-6)
            acc = phi_n > phi - 1e-6 and ratio > 0.1
            hist.append(dict(phase=tag, it=j, merit=phi_n, pred=pred, ratio=ratio, accepted=bool(acc), rho=rho.tolist(),
                             t_sub=info["time"], n_sel=info.get("n_sel"), time=time.time() - t_start))
            if log:
                log(f"  it {j}: merit {phi:.2f} -> {phi_n:.2f} (pred {pred:.2f}, ratio {ratio:.2f}) "
                    f"{'acc' if acc else 'rej'}; rho_d {math.degrees(rho[0]):.1f} deg; sub {info['time']:.1f}s")
            if acc:
                improve = phi_n - phi
                X, d, L, mreg, mp, its, phi = Xn, dn, sol["L"], sol["mreg"], mp_n, its_n, phi_n
                if ratio > 0.7:
                    rho = np.minimum(rho * 1.5, [math.radians(10), 30.0, math.radians(10)])
                if improve < c.tol and pred - phi < 5 * c.tol:
                    break
            else:
                if c.freeze_plan and (c.z > 0 or c.policy):
                    break                 # plan fixed: the next subproblem would be the same
                rho *= 0.5
                if rho[0] < math.radians(0.05):
                    break
        return X, d, L, mreg, mp, its, phi

    def solve(self, x0, X_init=None, log=None, nominal_iters=12, inits=("track", "sim")):
        """Phase 1: nominal max-min (z = 0, no policy) from each initial trajectory (best kept);
        phase 2: risk-calibrated plan + policy from the best nominal plan."""
        c = self.cfg
        t_start = time.time()
        hist = []
        z, pol = c.z, c.policy
        c.z, c.policy = 0.0, False
        best = None
        try:
            for kind in ([None] if X_init is not None else list(inits)):
                try:
                    X, d = self.initial(x0, X_init, kind=kind or "track")
                    if not (np.all(np.isfinite(X)) and np.all(np.isfinite(d))):
                        continue
                    r = self._scp(x0, X, d, None, 0.0, nominal_iters, log, t_start, hist, f"nominal[{kind or 'given'}]")
                except (ValueError, np.linalg.LinAlgError, RuntimeError) as e:     # a start that breaks down
                    hist.append(dict(phase=f"nominal[{kind or 'given'}]", error=repr(e)[:200]))
                    continue
                if not np.isfinite(r[-1]) or not np.all(np.isfinite(r[0])):
                    continue
                if best is None or r[-1] > best[-1]:
                    best = r
        finally:
            c.z, c.policy = z, pol
        if best is None:
            raise RuntimeError("RCP: no finite nominal plan from any initial trajectory")
        X, d, L, mreg, mp, its, phi = best
        t_nom = time.time() - t_start
        if c.z > 0 or c.policy:
            X, d, L, mreg, mp, its, phi = self._scp(x0, X, d, None, 0.0, c.iters, log, t_start, hist, "risk")
        sig, sigu, *_ = self._sigma_items(its, mp, L)
        c0 = np.array([i["c0"] for i in its])
        plan = self.plan_result(X, d, margin=float(c0.min()),
                                info=dict(merit=phi, risk_margin=float(np.min(c0 - c.z * sig)),
                                          max_rudder_sd_deg=float(np.degrees(sigu.max())), history=hist,
                                          cpu=time.time() - t_start, cpu_nominal=t_nom))
        return dict(plan=plan, L=L, K=mp["K"], items=its, sigma=sig, rudder_sd=sigu, maps=mp, history=hist,
                    cpu=time.time() - t_start, cpu_nominal=t_nom)

    def predicted_risk(self, res, n=4000, rng=None):
        """Linear-model Monte Carlo of the minimum clearance of the planned passage + block policy."""
        rng = rng or np.random.default_rng(0)
        mp, its, Lam = res["maps"], res["items"], res["L"]
        _, _, a, bB, sn, _, _ = self._sigma_items(its, mp, Lam)
        C = mp["C"]
        nw = C.shape[0]
        Wz = np.linalg.cholesky(C + 1e-10 * np.eye(nw)) @ rng.standard_normal((nw, n))
        dc = a @ Wz + np.sqrt(sn)[:, None] * rng.standard_normal((len(its), n))
        if Lam is not None:
            BL = bB @ Lam
            Z = mp["P"] @ Wz + mp["eta_q"][:, None] * rng.standard_normal((len(mp["eta_q"]), n))
            dc += BL @ Z
        elif mp.get("Lst") is not None:        # fixed station-level policy (fixed_policy="h2")
            beta = np.array([it["g"] @ ((1 - it["a"]) * mp["Psi"][it["k"]][:, :2] + it["a"] * mp["Psi"][it["k"] + 1][:, :2]).T
                             for it in its])
            BL = beta @ mp["Lst"]
            dc += BL @ (Wz + self.cfg.eta * rng.standard_normal((nw, n)))
        cmin = (np.array([i["c0"] for i in its])[:, None] + dc).min(axis=0)
        return cmin

    def prescient_margin(self, res):
        """min_i (c_i - z sqrt(kappa_i)): the risk-calibrated clearance that no linear feedback on the same
        (block) measurements could exceed with this plan, even knowing all of them in advance
        (Proposition 2: kappa_i is the conditional variance of the clearance given the measurements)."""
        mp, its = res["maps"], res["items"]
        _, _, a, _, sn, _, _ = self._sigma_items(its, mp, None)
        C, P = mp["C"], mp["P"]
        Cz = P @ C @ P.T + np.diag(mp["eta_q"] ** 2)
        R = np.linalg.cholesky(Cz)
        at = solve_triangular(R, P @ C @ a.T, lower=True).T
        kappa = np.maximum(np.einsum("ij,jk,ik->i", a, C, a) - np.sum(at ** 2, axis=1), 0.0) + sn
        c0 = np.array([i["c0"] for i in its])
        return float(np.min(c0 - self.cfg.z * np.sqrt(kappa))) if self.cfg.z > 0 else float(np.min(c0 - 2.0 * np.sqrt(kappa)))

    def station_policy(self, res):
        """Equivalent station-level policy L (N, nw): delta += L_k W_hat (for b = 1 equals Lam)."""
        mp, Lam = res["maps"], res["L"]
        if Lam is None:
            if mp.get("Lst") is not None:      # fixed H2 policy of the final linearisation
                return mp["Lst"]
            return np.zeros((self.N, 2 * (self.N + 1)))
        return mp["H"] @ Lam @ mp["P"]
