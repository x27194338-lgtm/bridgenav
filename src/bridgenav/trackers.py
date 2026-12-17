"""Plan trackers for v2.

PlanTrackerI: the v1 spatial TV-LQR (src/bridgenav/closedloop.PlanTracker) augmented with integral
action on the lateral offset (LQI). An unknown cross-current V_x requires a crab angle of about
asin(V_x/U); a proportional tracker holds it only with a persistent lateral error, the integral
state removes that error. Gains from a backward Riccati recursion on the plan's spatial dynamics
linearised with the rudder angle as input, augmented with z' = n - n_ref.
"""
from __future__ import annotations

import math

import casadi as ca
import numpy as np

from .closedloop import PlanTracker
from .sim import wrap


class PlanTrackerI(PlanTracker):
    def __init__(self, planner, plan, q=(1 / 5.0 ** 2, 1 / math.radians(3) ** 2, 1 / 0.2 ** 2,
                                          1 / math.radians(0.3) ** 2), q_int=1 / 400.0 ** 2,
                 r_w=1 / math.radians(8) ** 2, window=400.0, z_max=2000.0):
        # base class computes the proportional gains (kept for reference) and helpers
        super().__init__(planner, plan, q=q, r_w=r_w, window=window)
        N = planner.N
        Q = np.diag(list(q) + [q_int])
        R = np.array([[r_w]])
        P = Q.copy()
        K = np.zeros((N + 1, 5))
        ds = planner.ds
        for k in range(N, -1, -1):
            Ac, Bc = self.lin(plan.X[k], plan.s[k])
            Ad = np.zeros((5, 5))
            Ad[:4, :4] = np.eye(4) + np.array(Ac) * ds
            Ad[4, 0] = ds            # z_{k+1} = z_k + e_n ds
            Ad[4, 4] = 1.0
            Bd = np.zeros((5, 1))
            Bd[:4, 0] = np.array(Bc).ravel() * ds
            G = R + Bd.T @ P @ Bd
            Kk = np.linalg.solve(G, Bd.T @ P @ Ad)
            K[k] = Kk.ravel()
            P = Q + Ad.T @ P @ (Ad - Bd @ Kk)
            P = 0.5 * (P + P.T)
        self.KI = K
        self.z = 0.0
        self.z_max = z_max
        self.s_last = None

    def __call__(self, t, st):
        x, y, psi, u, v, r, d = st
        s, n = self.path.project(x, y, s_hint=self.s_prev,
                                 window=self.window if self.s_prev is not None else None)
        self.s_prev = s
        pl = self.plan
        sg = pl.s
        if s <= sg[0]:
            ref, Kk = pl.X[0], self.KI[0]
        elif s >= sg[-1]:
            ref, Kk = pl.X[-1], self.KI[-1]
        else:
            i = int((s - sg[0]) // (sg[1] - sg[0]))
            a = (s - sg[i]) / (sg[i + 1] - sg[i])
            ref = (1 - a) * pl.X[i] + a * pl.X[i + 1]
            Kk = (1 - a) * self.KI[i] + a * self.KI[i + 1]
        en = n - ref[0]
        if self.s_last is not None:          # integrate in arc length (progress only)
            self.z = float(np.clip(self.z + en * max(s - self.s_last, 0.0), -self.z_max, self.z_max))
        self.s_last = s
        e = np.array([en, wrap(psi - ref[1]), v - ref[3], r - ref[4], self.z])
        dcmd = ref[5] - Kk @ e
        return float(np.clip(dcmd, -self.pl.sc.vessel.delta_max, self.pl.sc.vessel.delta_max))


class PlanTrackerCO(PlanTrackerI):
    """LQI tracker with an online current observer (crab feed-forward).

    The local current is estimated as the difference between the velocity over ground (slope of a
    least-squares line through the measured positions of the last `t_win` seconds, as from GNSS)
    and the water-relative velocity from the speed log (u, v) rotated by the measured heading.
    Its component normal to the path that the plan did not expect, dc_n, needs an additional crab
    of -asin(dc_n / U); the heading reference is shifted by that angle, so the tracker turns into
    the unexpected current before a lateral error has built up.
    """

    def __init__(self, planner, plan, t_win=20.0, gain=1.0, max_crab_deg=12.0, **kw):
        super().__init__(planner, plan, **kw)
        self.t_win = t_win
        self.gain = gain
        self.max_crab = math.radians(max_crab_deg)
        self.buf = []
        cur = planner.sc.current
        sg = plan.s
        if cur is not None:
            V = []
            for k in range(len(sg)):
                x, y, th, _ = self.path.eval(sg[k])
                px, py = x - plan.X[k, 0] * math.sin(th), y + plan.X[k, 0] * math.cos(th)
                V.append(cur.velocity(float(px), float(py)))
            self.Vplan = np.array(V, float)
        else:
            self.Vplan = np.zeros((len(sg), 2))
        self.last_dpsi = 0.0

    def __call__(self, t, st):
        x, y, psi, u, v, r, d = st
        self.buf.append((t, x, y, psi, u, v))
        while self.buf and self.buf[0][0] < t - self.t_win:
            self.buf.pop(0)
        dpsi = 0.0
        if len(self.buf) >= 8:
            B = np.array(self.buf)
            tt = B[:, 0] - B[:, 0].mean()
            den = float(np.sum(tt * tt))
            if den > 1e-6:
                vgx = float(np.sum(tt * (B[:, 1] - B[:, 1].mean())) / den)
                vgy = float(np.sum(tt * (B[:, 2] - B[:, 2].mean())) / den)
                c, s_ = np.cos(B[:, 3]), np.sin(B[:, 3])
                vwx = float(np.mean(B[:, 4] * c - B[:, 5] * s_))
                vwy = float(np.mean(B[:, 4] * s_ + B[:, 5] * c))
                chat = np.array([vgx - vwx, vgy - vwy])
                # planned current at the current arc length
                sp = self.s_prev if self.s_prev is not None else self.plan.s[0]
                Vp = np.array([np.interp(sp, self.plan.s, self.Vplan[:, 0]),
                               np.interp(sp, self.plan.s, self.Vplan[:, 1])])
                th = float(self.path.eval(sp)[2])
                dcn = float((chat - Vp) @ np.array([-math.sin(th), math.cos(th)]))
                U = max(math.hypot(u, v), 0.5)
                dpsi = float(np.clip(-math.asin(np.clip(self.gain * dcn / U, -0.99, 0.99)),
                                     -self.max_crab, self.max_crab))
        self.last_dpsi = dpsi
        # shift the heading reference by the crab correction, then the LQI law of the base class
        return super().__call__(t, (x, y, psi - dpsi, u, v, r, d))


class CurrentSensor:
    """Measured current = (GNSS ground velocity - speed-log water velocity) at the ship: modelled as the
    true field at the measured position plus white noise of std `sd` (m/s, per component, per sample).

    Optional systematic speed-log errors: a scale error `log_scale` (fraction) and a misalignment
    `log_misalign_deg` of the log axis. The log then reports (1 + b) R(eps) nu_r instead of the
    water-relative velocity nu_r, and the measured current is off by -R(psi) [(1 + b) R(eps) - I] nu_r
    (about -b U along the ship and -eps U athwartships)."""

    def __init__(self, field, sd=0.07, rng=None, log_scale=0.0, log_misalign_deg=0.0):
        self.field = field
        self.sd = sd
        self.rng = rng or np.random.default_rng()
        self.b = float(log_scale)
        self.eps = math.radians(float(log_misalign_deg))

    def __call__(self, x, y, psi=None, u=None, v=None):
        vc = np.ravel(self.field.velocity(x, y)) if self.field is not None else np.zeros(2)
        m = vc + self.rng.normal(0.0, self.sd, 2)
        if (self.b or self.eps) and psi is not None:
            ce, se = math.cos(self.eps), math.sin(self.eps)
            du = (1 + self.b) * (ce * u - se * v) - u          # log error in body axes
            dv = (1 + self.b) * (se * u + ce * v) - v
            cp_, sp_ = math.cos(psi), math.sin(psi)
            m = m - np.array([cp_ * du - sp_ * dv, sp_ * du + cp_ * dv])
        return m


class HistoryPolicyTracker(PlanTracker):
    """TV-LQR tracking plus an optimised causal feedback on PURIFIED state measurements (no current
    sensor): the history-feedback baseline in the spirit of chance-constrained covariance steering in
    random fields (state-history feedback). Per station j, the measured deviation from the plan
    (n, psi, v, r), averaged over the station window, minus the deviation that the policy's own past
    feed-forward explains by the linear model (Psi), y_j = xi_j - sum_i Psi[j, i] v_i, depends (to first
    order) only on the current error and the sensor noise; delta = delta_ref - K e + L_k y."""

    def __init__(self, planner, plan, L, Psi, hold_rudder=False, **kw):
        super().__init__(planner, plan, **kw)
        self.L = np.asarray(L)
        self.Psi = np.asarray(Psi)              # (N+1, N, 4): station deviation (n, psi, v, r) per unit v_i
        self.hold = hold_rudder
        self.s0 = float(plan.s[0])
        self.ds = float(plan.s[1] - plan.s[0])
        self.nst = len(plan.s)
        self.acc = np.zeros((self.nst, 5))
        self.done = np.zeros(self.nst, bool)
        self.Y = np.zeros(4 * self.nst)
        self.vh = np.zeros(max(self.nst - 1, 1))       # effective feed-forward per interval (mean)
        self.vsum = np.zeros_like(self.vh)
        self.vcnt = np.zeros_like(self.vh)
        self.last_v = 0.0

    def bind_current(self, field, rng):     # no current sensor
        pass

    def __call__(self, t, st):
        super().__call__(t, st)
        s = self.s_prev
        j = int(round((s - self.s0) / self.ds))
        if 0 <= j < self.nst:
            self.acc[j, :4] += self.last_e
            self.acc[j, 4] += 1.0
        jdone = int(np.floor((s - self.s0) / self.ds - 0.5))
        for q in range(0, min(jdone, self.nst - 1) + 1):
            if self.done[q]:
                continue
            xi = self.acc[q, :4] / self.acc[q, 4] if self.acc[q, 4] > 0 else np.zeros(4)
            nq = min(q, len(self.vh))
            y = xi - (self.Psi[q, :nq, :].T @ self.vh[:nq] if nq > 0 else 0.0)
            self.Y[4 * q:4 * q + 4] = y
            self.done[q] = True
        k = int(np.clip(np.floor((s - self.s0) / self.ds), 0, len(self.L) - 1))
        vff = float(self.L[k] @ self.Y) if s >= self.s0 else 0.0
        if self.hold:
            vff += float(self.plan.X[k, 5] - np.interp(s, self.plan.s, self.plan.X[:, 5]))
        self.last_v = vff
        dm = self.pl.sc.vessel.delta_max
        out = float(np.clip(self._unclipped + vff, -dm, dm))
        if k < len(self.vh):          # purification uses the feed-forward actually applied (after saturation)
            self.vsum[k] += out - self._unclipped
            self.vcnt[k] += 1.0
            self.vh[k] = self.vsum[k] / self.vcnt[k]
        return out


class FusedPolicyTracker(PlanTracker):
    """TV-LQR tracking plus an optimised causal feedback on BOTH information sources (bridgenav.infoset):
    per station j, the mean measured current error (2 rows, as PolicyTracker) followed by the purified
    deviation history (n, psi, v, r; 4 rows, as HistoryPolicyTracker); delta = delta_ref - K e + L_k y.
    The policy L (N, 6 nst) is designed with the speed-log scale and misalignment as uncertain constants,
    so it can weigh the log-based current against the ship's actual drift over ground."""

    def __init__(self, planner, plan, L, Psi, sensor_sd=0.07, hold_rudder=False, log_bias=None, **kw):
        super().__init__(planner, plan, **kw)
        self.L = np.asarray(L)
        self.Psi = np.asarray(Psi)              # (N+1, N, 4): station deviation (n, psi, v, r) per unit v_i
        self.hold = hold_rudder
        self.sensor = None
        self.sensor_sd = sensor_sd
        self.log_bias = dict(log_bias or {})
        self.nom = planner.sc.current
        self.s0 = float(plan.s[0])
        self.ds = float(plan.s[1] - plan.s[0])
        self.nst = len(plan.s)
        self.accc = np.zeros((self.nst, 3))     # current sums (x, y, count)
        self.acch = np.zeros((self.nst, 5))     # deviation sums (n, psi, v, r, count)
        self.done = np.zeros(self.nst, bool)
        self.Y = np.zeros(6 * self.nst)
        self.vh = np.zeros(max(self.nst - 1, 1))
        self.vsum = np.zeros_like(self.vh)
        self.vcnt = np.zeros_like(self.vh)
        self.last_v = 0.0

    def bind_current(self, field, rng):
        self.sensor = CurrentSensor(field, self.sensor_sd, rng, **self.log_bias)

    def __call__(self, t, st):
        x, y, psi, u, v, r, d = st
        super().__call__(t, st)                 # TV-LQR part; sets s_prev, last_e, _unclipped
        s = self.s_prev
        j = int(round((s - self.s0) / self.ds))
        if 0 <= j < self.nst:
            if self.sensor is not None:
                m = self.sensor(x, y, psi, u, v)
                vn = np.ravel(self.nom.velocity(x, y)) if self.nom is not None else np.zeros(2)
                self.accc[j] += (m[0] - vn[0], m[1] - vn[1], 1.0)
            self.acch[j, :4] += self.last_e
            self.acch[j, 4] += 1.0
        jdone = int(np.floor((s - self.s0) / self.ds - 0.5))
        for q in range(0, min(jdone, self.nst - 1) + 1):
            if self.done[q]:
                continue
            if self.accc[q, 2] > 0:
                self.Y[6 * q:6 * q + 2] = self.accc[q, :2] / self.accc[q, 2]
            xi = self.acch[q, :4] / self.acch[q, 4] if self.acch[q, 4] > 0 else np.zeros(4)
            nq = min(q, len(self.vh))
            self.Y[6 * q + 2:6 * q + 6] = xi - (self.Psi[q, :nq, :].T @ self.vh[:nq] if nq > 0 else 0.0)
            self.done[q] = True
        k = int(np.clip(np.floor((s - self.s0) / self.ds), 0, len(self.L) - 1))
        vff = float(self.L[k] @ self.Y) if s >= self.s0 else 0.0
        base = self._unclipped              # plan rudder + TV-LQR feedback
        if self.hold:                       # plan rudder held over the interval: part of the nominal input
            base += float(self.plan.X[k, 5] - np.interp(s, self.plan.s, self.plan.X[:, 5]))
        self.last_v = vff
        dm = self.pl.sc.vessel.delta_max
        out = float(np.clip(base + vff, -dm, dm))
        if k < len(self.vh):          # purification uses the policy feed-forward actually applied (after saturation)
            self.vsum[k] += out - base
            self.vcnt[k] += 1.0
            self.vh[k] = self.vsum[k] / self.vcnt[k]
        return out


class PolicyTracker(PlanTracker):
    """TV-LQR tracking plus the optimised causal current feedback of policyopt:
    delta = delta_ref(s) - K(s) e + L_k W_hat, k = station interval of s.

    W_hat collects, per station j, the mean measured current error (measured current minus the nominal
    current at the measured position) over the window [s_j - ds/2, s_j + ds/2); a station's value is
    used once its window is complete (the policy is causal with lag >= 1)."""

    def __init__(self, planner, plan, L, sensor=None, sensor_sd=0.07, hold_rudder=False, log_bias=None, **kw):
        super().__init__(planner, plan, **kw)
        self.hold = hold_rudder
        self.L = np.asarray(L)
        self.sensor = sensor
        self.sensor_sd = sensor_sd
        self.log_bias = dict(log_bias or {})       # systematic speed-log error of the run (robustness tests)
        self.nom = planner.sc.current
        self.s0 = float(plan.s[0])
        self.ds = float(plan.s[1] - plan.s[0])
        self.nst = len(plan.s)
        self.W = np.zeros(2 * self.nst)
        self.acc = np.zeros((self.nst, 3))
        self.done = np.zeros(self.nst, bool)
        self.last_v = 0.0

    def bind_current(self, field, rng):
        """Called by experiment.run_closed_loop with the true (perturbed) current of the run."""
        self.sensor = CurrentSensor(field, self.sensor_sd, rng, **self.log_bias)

    def __call__(self, t, st):
        x, y, psi, u, v, r, d = st
        super().__call__(t, st)                 # TV-LQR part; updates self.s_prev, self._unclipped
        s = self.s_prev
        j = int(round((s - self.s0) / self.ds))
        if 0 <= j < self.nst:
            m = self.sensor(x, y, psi, u, v)
            vn = np.ravel(self.nom.velocity(x, y)) if self.nom is not None else np.zeros(2)
            self.acc[j] += (m[0] - vn[0], m[1] - vn[1], 1.0)
        # finalise stations whose window is complete
        jdone = int(np.floor((s - self.s0) / self.ds - 0.5))
        for q in range(min(jdone, self.nst - 1), -1, -1):
            if self.done[q]:
                break
            if self.acc[q, 2] > 0:
                self.W[2 * q:2 * q + 2] = self.acc[q, :2] / self.acc[q, 2]
            self.done[q] = True
        k = int(np.clip(np.floor((s - self.s0) / self.ds), 0, len(self.L) - 1))
        vff = float(self.L[k] @ self.W) if s >= self.s0 else 0.0
        if self.hold:          # plan rudder held over the interval (replace the interpolated reference)
            vff += float(self.plan.X[k, 5] - np.interp(s, self.plan.s, self.plan.X[:, 5]))
        self.last_v = vff
        dm = self.pl.sc.vessel.delta_max
        # base is already clipped; recompute unclipped command + feed-forward, then clip
        return float(np.clip(self._unclipped + vff, -dm, dm))
