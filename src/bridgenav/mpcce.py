"""Receding-horizon re-planning with an on-board current estimate (certainty-equivalent NMPC baseline).

The vessel measures the current at its position (GNSS minus speed log, as for RCP) and, at every
re-planning instant, conditions the error model of the predicted current on all errors measured so
far: the posterior mean of the error field (Gaussian-process regression with the covariance of
stochlin.CurrentErrorModel, including the speed-scale and direction terms) corrects the prediction,
and the nominal max-min passage plan of the v1 planner is re-solved from the measured state over the
remaining passage with the corrected current (rh.RecedingHorizon machinery: same ship model, hull
constraints, rudder reserve, warm start, TV-LQR tracking between re-plans). It has the same
information as RCP (prediction, error statistics, current measurements) but uses it by re-planning
online with the best current estimate instead of by a precomputed feedback policy.

Only straight reference paths along the x axis (synthetic scenes) are supported: there the path
components of the error model are the earth components.
"""
from __future__ import annotations

from dataclasses import replace
import math

import numpy as np

from .currents import CaCurrent
from .rh import RecedingHorizon
from .trackers import CurrentSensor


class CorrectedCurrent(CaCurrent):
    """V(p) = V_pred(p) (1 + e_s) + e_d R90 V_pred(p) + sum_j k(p, p_j) A_j  (posterior mean)."""

    def __init__(self, base, es, ed, centers, A, ell_s, ell_n, mid=None, cross=None):
        """mid: optional (x_j, w_j, ell_dir): posterior mean of the mid-scale direction error,
        ed_mid(x) = sum_j w_j exp(-(x - x_j)^2 / 2 ell_dir^2), added to the global angle ed.
        cross: optional (ell_s, ell_n) of the cross (y) component's field when it differs from the along one."""
        self.base = base
        self.es, self.ed = float(es), float(ed)
        self.cen = np.asarray(centers, float).reshape(-1, 2)
        self.A = np.asarray(A, float).reshape(-1, 2)
        self.ls, self.ln = float(ell_s), float(ell_n)
        self.cross = None if cross is None else (float(cross[0]), float(cross[1]))
        self.mid = None
        if mid is not None and len(mid[0]):
            self.mid = (np.asarray(mid[0], float), np.asarray(mid[1], float), float(mid[2]))

    def _expr(self, x, y, M):
        if self.base is not None:
            vx, vy = self.base._expr(x, y, M)
        else:
            vx, vy = 0.0 * x, 0.0 * x
        ed = self.ed
        if self.mid is not None:
            xm, wm, lm = self.mid
            for xj, wj in zip(xm, wm):
                ed = ed + wj * M.exp(-0.5 * ((x - xj) / lm) ** 2)
        ox = vx * (1.0 + self.es) - ed * vy
        oy = vy * (1.0 + self.es) + ed * vx
        for (cx, cy), (ax, ay) in zip(self.cen, self.A):
            w = M.exp(-0.5 * ((x - cx) / self.ls) ** 2 - 0.5 * ((y - cy) / self.ln) ** 2)
            wy = w if self.cross is None else M.exp(-0.5 * ((x - cx) / self.cross[0]) ** 2
                                                    - 0.5 * ((y - cy) / self.cross[1]) ** 2)
            ox = ox + ax * w
            oy = oy + ay * wy
        return ox, oy


class CurrentEstimator:
    """Gaussian-process posterior mean of the current-prediction error from station-averaged measured
    errors. err: stochlin.CurrentErrorModel (kinds 'se' with theta = 0, or 'se_iso')."""

    def __init__(self, err, nominal, sd_sample=0.07, ds=15.0, n_keep=12):
        self.err = err
        self.nom = nominal
        self.sd = sd_sample
        self.ds = ds
        self.n_keep = n_keep
        self.acc = {}            # station index -> [sum x, sum y, sum ex, sum ey, count]
        self.obs = []            # finished stations: (x, y, ex, ey, n)
        self.j_open = None

    def _nominal(self, x, y):
        return np.ravel(self.nom.velocity(x, y)) if self.nom is not None else np.zeros(2)

    def add(self, s, x, y, meas):
        j = int(math.floor(s / self.ds))
        if self.j_open is not None and j > self.j_open:          # stations passed: finalise
            for q in sorted(k for k in self.acc if k < j):
                a = self.acc.pop(q)
                if a[4] > 0:
                    self.obs.append((a[0] / a[4], a[1] / a[4], a[2] / a[4], a[3] / a[4], a[4]))
        self.j_open = j
        e = np.asarray(meas) - self._nominal(x, y)
        a = self.acc.setdefault(j, [0.0, 0.0, 0.0, 0.0, 0])
        a[0] += x
        a[1] += y
        a[2] += e[0]
        a[3] += e[1]
        a[4] += 1

    def _cross_lengths(self):
        """Lengths of the cross component's field, or None when they are those of the along component."""
        em = self.err
        if em.kind == "se" and (getattr(em, "ell_s_n", None) is not None or getattr(em, "ell_n_n", None) is not None):
            return (em.ell_s_n or em.ell_s, em.ell_n_n or em.ell_n)
        return None

    def _lengths(self):
        em = self.err
        if em.kind == "se":
            return em.sd_t, em.sd_n, em.ell_s, em.ell_n
        return em.sd_field, em.sd_field, em.ell, em.ell

    def posterior(self):
        """(es, ed, centers, A, mid): posterior means of the scale and direction errors, the weights of the
        field part (the most recent n_keep stations; older ones do not reach the plan ahead) and, for an error
        model with a mid-scale direction term, mid = (x_j, w_j, ell_dir) of its posterior mean (stations within
        3 ell_dir of the last one), else None."""
        if not self.obs:
            return 0.0, 0.0, np.zeros((0, 2)), np.zeros((0, 2)), None
        O = np.array(self.obs)
        P = O[:, :2]
        z = O[:, 2:4].reshape(-1)
        n = O[:, 4]
        V = np.array([self._nominal(px, py) for px, py in P])
        sd_t, sd_n, ls, ln = self._lengths()
        em = self.err
        C = em.cov(P, V, S=P[:, 0], Nn=P[:, 1], theta=np.zeros(len(P)))
        D = np.repeat(self.sd ** 2 / np.maximum(n, 1.0), 2)
        alpha = np.linalg.solve(C + np.diag(D) + 1e-10 * np.eye(len(z)), z)
        al = alpha.reshape(-1, 2)
        es = em.sd_scale ** 2 * float(np.sum(V * al))
        rv = np.stack([-V[:, 1], V[:, 0]], 1)
        ed = math.radians(em.sd_dir_deg) ** 2 * float(np.sum(rv * al))
        A = al * np.array([sd_t ** 2, sd_n ** 2])
        keep = slice(max(0, len(P) - self.n_keep), len(P))
        mid = None
        sm = float(getattr(em, "sd_dir_mid_deg", 0.0) or 0.0)
        if sm > 0.0:
            lm = float(em.ell_dir)
            w = math.radians(sm) ** 2 * np.sum(rv * al, axis=1)
            near = P[:, 0] >= P[-1, 0] - 3.0 * lm
            mid = (P[near, 0], w[near], lm)
        return es, ed, P[keep], A[keep], mid


class RecedingHorizonCE(RecedingHorizon):
    """rh.RecedingHorizon whose planner sails the predicted current corrected by the on-board estimate."""

    def __init__(self, sc, err, sensor_sd=0.07, est_sd=0.07, log_bias=None, **kw):
        """sensor_sd: true noise of the current measurement (per sample); est_sd: the value assumed by
        the estimator (as RCP's planner assumes plan_sensor_sd)."""
        super().__init__(sc, **kw)
        self.err = err
        self.sensor_sd = sensor_sd
        self.log_bias = dict(log_bias or {})
        self.est = CurrentEstimator(err, sc.current, sd_sample=est_sd, ds=self.ds)
        self.sensor = None
        self.estimates = []

    def bind_current(self, field, rng):
        self.sensor = CurrentSensor(field, self.sensor_sd, rng, **self.log_bias)

    def _replan(self, st, s_now, n_now):
        es, ed, cen, A, mid = self.est.posterior()
        cur = CorrectedCurrent(self.base.current, es, ed, cen, A, *self.est._lengths()[2:], mid=mid,
                               cross=self.est._cross_lengths())
        self.plan_sc = replace(self.base, current=cur)
        self.estimates.append(dict(s=float(s_now), es=float(es), ed_deg=float(math.degrees(ed)), n_obs=len(self.est.obs)))
        super()._replan(st, s_now, n_now)

    def __call__(self, t, st):
        x, y, psi, u, v = st[0], st[1], st[2], st[3], st[4]
        s, _ = self.base.path.project(x, y, s_hint=self.s_prev, window=400.0 if self.s_prev is not None else None)
        if self.sensor is not None:
            self.est.add(s, x, y, self.sensor(x, y, psi, u, v))
        return super().__call__(t, st)

    def summary(self):
        out = super().summary()
        out["estimates"] = self.estimates[-3:]
        return out
