"""Current fields represented in path coordinates (s, n) of a reference path.

V(x, y) = V_t(s, n) T(s) + V_n(s, n) N(s), with (s, n) the path coordinates of (x, y), T the unit
tangent and N the starboard normal. V_t and V_n are tensor-product cubic B-splines on a compact
(s, n) grid (e.g., built on measured ADCP transects). The planner, whose state already contains
(s, n), evaluates the field without any projection (`casadi_sn`); the simulator projects (x, y)
numerically. Both use the identical representation.
"""
from __future__ import annotations

import math
import numpy as np
import casadi as ca

from .currents import CaCurrent
from .pathref import RefPath


def _robust_project(path, x, y, s_prev, window=300.0, accept=250.0):
    """Projection with a warm start that cannot get stuck: the windowed search around the
    previous arc length is accepted only if its result lies well inside the window; otherwise
    (first call, or a query far from the previous one) the search is global.
    v2 fix (2026-12-16): the windowed search alone returned points of the wrong part of the path
    for queries more than ~300 m (along the path) from the previous one - e.g. the first steps of
    a new simulation started after a previous run had ended at the other end of the reach."""
    if s_prev is not None:
        s, n = path.project(x, y, s_hint=s_prev, window=window)
        if abs(s - s_prev) <= accept:
            return s, n
    return path.project(x, y)


class PathGridCurrent(CaCurrent):
    def __init__(self, path: RefPath, s_knots, n_knots, VT, VN, scale=1.0):
        self.path = path
        self.s_knots = np.asarray(s_knots, float)
        self.n_knots = np.asarray(n_knots, float)
        self.VT = np.asarray(VT, float) * scale
        self.VN = np.asarray(VN, float) * scale
        g = [self.s_knots, self.n_knots]
        self.ft = ca.interpolant("cvt", "bspline", g, self.VT.ravel(order="F"))
        self.fn = ca.interpolant("cvn", "bspline", g, self.VN.ravel(order="F"))
        self._s_prev = None

    # ---- planner: evaluation from path coordinates (CasADi) ----
    def casadi_sn(self, s, n, theta):
        sc = ca.fmin(ca.fmax(s, self.s_knots[0]), self.s_knots[-1])
        nc = ca.fmin(ca.fmax(n, self.n_knots[0]), self.n_knots[-1])
        P = ca.vertcat(sc, nc)
        vt, vn = self.ft(P), self.fn(P)
        return vt * ca.cos(theta) - vn * ca.sin(theta), vt * ca.sin(theta) + vn * ca.cos(theta)

    # ---- simulator: evaluation from earth coordinates (NumPy) ----
    def _sn(self, x, y):
        s, n = _robust_project(self.path, x, y, self._s_prev)
        self._s_prev = s
        return s, n

    def velocity(self, x, y):
        s, n = self._sn(x, y)
        sc = float(np.clip(s, self.s_knots[0], self.s_knots[-1]))
        nc = float(np.clip(n, self.n_knots[0], self.n_knots[-1]))
        vt, vn = float(self.ft([sc, nc])), float(self.fn([sc, nc]))
        _, _, th, _ = self.path.eval(s)
        return vt * math.cos(th) - vn * math.sin(th), vt * math.sin(th) + vn * math.cos(th)

    def jacobian(self, x, y, h=1.0):
        s_prev = self._s_prev
        vxp = np.array(self.velocity(x + h, y))
        vxm = np.array(self.velocity(x - h, y))
        vyp = np.array(self.velocity(x, y + h))
        vym = np.array(self.velocity(x, y - h))
        self._s_prev = s_prev
        return np.column_stack(((vxp - vxm) / (2 * h), (vyp - vym) / (2 * h)))

    def _expr(self, x, y, M):
        if M is np:
            return self.velocity(x, y)
        raise NotImplementedError("use casadi_sn for symbolic evaluation")

    # ---- construction helpers ----
    @staticmethod
    def from_adcp_field(field, path: RefPath, n_step=10.0, pad=None, scale=1.0):
        """Build from an ADCPField defined on `path` (transect profiles; constant outside)."""
        ss = [t[0] for t in field.transects]
        L = path.length
        s_knots = np.unique(np.concatenate([[0.0, ss[0] - 150.0], ss, [ss[-1] + 150.0, L]]))
        s_knots = s_knots[(s_knots >= 0) & (s_knots <= L)]
        n_knots = np.arange(field.n_grid[0], field.n_grid[-1] + 1e-9, n_step)
        VT = np.zeros((len(s_knots), len(n_knots)))
        VN = np.zeros_like(VT)
        for i, s in enumerate(s_knots):
            pt, pn = field.profile_at(s)
            VT[i] = np.interp(n_knots, field.n_grid, pt)
            VN[i] = np.interp(n_knots, field.n_grid, pn)
        return PathGridCurrent(path, s_knots, n_knots, VT, VN, scale=scale)

    def reversed(self, path_rev: RefPath):
        """Same physical field expressed on the reversed path (s' = L - s, n' = -n)."""
        L = self.path.length
        s_k = (L - self.s_knots)[::-1]
        n_k = (-self.n_knots)[::-1]
        VT = -self.VT[::-1, ::-1]
        VN = -self.VN[::-1, ::-1]
        return PathGridCurrent(path_rev, s_k, n_k, VT, VN)


class GaussBasisPathCurrent(CaCurrent):
    """Compact smooth field in path coordinates (planner-friendly):

        V_t(s, n) = sum_k Lambda_k(s) sum_j CT[k, j] exp(-(n - c_j)^2 / (2 sigma^2)),  same for V_n,

    with piecewise-linear hat functions Lambda_k on s-knots (constant outside) and M Gaussian
    bumps across the channel. Since s is a fixed constant at every planner node, only the smooth
    n-dependence is differentiated; evaluation costs O(K M) multiply-adds (SX-cheap).
    """

    def __init__(self, path: RefPath, s_knots, centers, sigma, CT, CN, scale=1.0):
        self.path = path
        self.s_knots = np.asarray(s_knots, float)
        self.centers = np.asarray(centers, float)
        self.sigma = float(sigma)
        self.CT = np.asarray(CT, float) * scale
        self.CN = np.asarray(CN, float) * scale
        self._s_prev = None

    def _hats(self, s, M):
        sk = self.s_knots
        K = len(sk)
        if M is np:
            s = float(np.clip(s, sk[0], sk[-1]))
            w = np.zeros(K)
            i = int(np.clip(np.searchsorted(sk, s) - 1, 0, K - 2))
            a = (s - sk[i]) / (sk[i + 1] - sk[i])
            w[i], w[i + 1] = 1 - a, a
            return w
        sc = ca.fmin(ca.fmax(s, sk[0]), sk[-1])
        out = []
        for k in range(K):
            left = sk[k - 1] if k > 0 else sk[k] - 1.0
            right = sk[k + 1] if k < K - 1 else sk[k] + 1.0
            up = (sc - left) / (sk[k] - left)
            dn = (right - sc) / (right - sk[k])
            out.append(ca.fmax(0.0, ca.fmin(up, dn)) if 0 < k < K - 1 else
                       (ca.fmax(0.0, ca.fmin(1.0, dn)) if k == 0 else ca.fmax(0.0, ca.fmin(1.0, up))))
        return out

    def _profiles(self, s, n, M):
        hats = self._hats(s, M)
        if M is np:
            phi = np.exp(-0.5 * ((n - self.centers) / self.sigma) ** 2)
            return float(hats @ self.CT @ phi), float(hats @ self.CN @ phi)
        phi = [ca.exp(-0.5 * ((n - c) / self.sigma) ** 2) for c in self.centers]
        vt, vn = 0.0, 0.0
        for k, h in enumerate(hats):
            if np.all(self.CT[k] == 0) and np.all(self.CN[k] == 0):
                continue
            pt = sum(self.CT[k, j] * phi[j] for j in range(len(phi)))
            pn = sum(self.CN[k, j] * phi[j] for j in range(len(phi)))
            vt = vt + h * pt
            vn = vn + h * pn
        return vt, vn

    def coeffs_at(self, s):
        """Hat-weighted coefficients and their s-derivatives at arc length s (numeric)."""
        sk = self.s_knots
        K = len(sk)
        sc = float(np.clip(s, sk[0], sk[-1]))
        i = int(np.clip(np.searchsorted(sk, sc) - 1, 0, K - 2))
        a = (sc - sk[i]) / (sk[i + 1] - sk[i])
        cT = (1 - a) * self.CT[i] + a * self.CT[i + 1]
        cN = (1 - a) * self.CN[i] + a * self.CN[i + 1]
        inside = sk[0] < s < sk[-1]
        dT = (self.CT[i + 1] - self.CT[i]) / (sk[i + 1] - sk[i]) if inside else np.zeros_like(cT)
        dN = (self.CN[i + 1] - self.CN[i]) / (sk[i + 1] - sk[i]) if inside else np.zeros_like(cN)
        return cT, cN, dT, dN

    def casadi_sn(self, s, n, theta):
        vt, vn = self._profiles(s, n, ca)
        return vt * ca.cos(theta) - vn * ca.sin(theta), vt * ca.sin(theta) + vn * ca.cos(theta)

    def velocity(self, x, y):
        s, n = _robust_project(self.path, x, y, self._s_prev)
        self._s_prev = s
        vt, vn = self._profiles(s, n, np)
        _, _, th, _ = self.path.eval(s)
        return vt * math.cos(th) - vn * math.sin(th), vt * math.sin(th) + vn * math.cos(th)

    def jacobian(self, x, y, h=None):
        """Analytic spatial Jacobian d(V_x, V_y)/d(x, y), identical to the planner's formula
        (hat-function s-derivatives, Gaussian n-derivatives, rotating path frame). A finite
        difference of the projected field (the previous implementation) differs by ~1e-7 in the
        accelerations, which the heading-neutral open-loop dynamics integrate to ~1 deg over 3 km."""
        s, n = _robust_project(self.path, x, y, self._s_prev)
        cT, cN, dT, dN = self.coeffs_at(s)
        z = (n - self.centers) / self.sigma
        phi = np.exp(-0.5 * z * z)
        dphi = -z / self.sigma * phi
        vt, vn = float(cT @ phi), float(cN @ phi)
        vt_n, vn_n = float(cT @ dphi), float(cN @ dphi)
        vt_s, vn_s = float(dT @ phi), float(dN @ phi)
        _, _, th, kap = self.path.eval(s)
        c, sn = math.cos(th), math.sin(th)
        T = np.array([c, sn])
        Nv = np.array([-sn, c])
        dVds = vt_s * T + vt * kap * Nv + vn_s * Nv - vn * kap * T
        dVdn = vt_n * T + vn_n * Nv
        dsdp = np.array([[c / (1 - kap * n), sn / (1 - kap * n)], [-sn, c]])
        return np.column_stack([dVds, dVdn]) @ dsdp

    def _expr(self, x, y, M):
        if M is np:
            return self.velocity(x, y)
        raise NotImplementedError("use casadi_sn for symbolic evaluation")

    @staticmethod
    def fit(field, path: RefPath, n_basis=14, ridge=1e-3, scale=1.0):
        """Least-squares fit of the lateral profiles of an ADCPField at its transects (+ ends)."""
        ss = [t[0] for t in field.transects]
        L = path.length
        s_knots = np.unique(np.concatenate([[0.0], ss, [L]]))
        ng = field.n_grid
        centers = np.linspace(ng[0] + 30.0, ng[-1] - 30.0, n_basis)
        sigma = 0.8 * (centers[1] - centers[0])
        Phi = np.exp(-0.5 * ((ng[:, None] - centers[None, :]) / sigma) ** 2)
        A = Phi.T @ Phi + ridge * np.eye(n_basis)
        CT = np.zeros((len(s_knots), n_basis))
        CN = np.zeros_like(CT)
        for k, s in enumerate(s_knots):
            pt, pn = field.profile_at(s)
            CT[k] = np.linalg.solve(A, Phi.T @ pt)
            CN[k] = np.linalg.solve(A, Phi.T @ pn)
        return GaussBasisPathCurrent(path, s_knots, centers, sigma, CT, CN, scale=scale)

    def reversed(self, path_rev: RefPath):
        L = self.path.length
        return GaussBasisPathCurrent(path_rev, (L - self.s_knots)[::-1], -self.centers, self.sigma,
                                     -self.CT[::-1], -self.CN[::-1])
