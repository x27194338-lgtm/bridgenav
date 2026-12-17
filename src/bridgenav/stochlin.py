"""Linearised stochastic analysis of a passage plan under current uncertainty.

Along a plan of PassagePlanner the deviation x = [n, psi, u, v, r] from the plan obeys, to first
order, the spatial (arc-length indexed) linear model

    x_{k+1} = A_k x_k + B_k d_k + E_k w_k + G_k a_k ,

with d_k the rudder-angle deviation, w_k the error of the current velocity (earth frame) at the
planned position of station k and a_k the error of the encountered-current acceleration (rate of
change of the current along the track, the term R^T grad(V) pdot of the ship model). The current
error is a Gaussian random field with a global speed-scale part, a global direction part and a
spatially correlated part (CurrentErrorModel); a_k is the finite-difference rate of w along the
planned track, so every disturbance is a linear function of the stacked vector W = (w_0..w_N).

For a linear policy d_k = -K_k x_k + (L W)_k (TV-LQR feedback K; optional causal feedback L on the
measured current) every deviation is a linear map of W (plus white sensor noise), so the standard
deviation of every hull-pier clearance and of the rudder follow in closed form.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import casadi as ca
import numpy as np
from scipy.linalg import expm
from scipy.special import j0
from shapely.geometry import Polygon

from .planner import T_SCALE

IDX = [0, 1, 2, 3, 4]          # deviation states: n, psi, u, v, r (rudder angle = input)


# ----------------------------------------------------------------------------- error model
@dataclass
class CurrentErrorModel:
    """V_true(p) = (1 + e_s) R(e_d) V_nom(p) + f(p).

    kind "fourier": f as in uncertainty.PerturbedCurrent (independent earth-frame components,
        isotropic covariance sd^2 E_m[J0(2 pi m d / ell)], m ~ U(0.5, 1.5)).
    kind "se_iso": independent earth-frame components with the isotropic squared-exponential
        covariance sd_field^2 exp(-d^2 / 2 ell^2) (PerturbedCurrent with spectrum "se").
    kind "se": f in path components (along, cross) with standard deviations sd_t, sd_n and the
        anisotropic squared-exponential correlation exp(-ds^2/2 ell_s^2 - dn^2/2 ell_n^2)
        (calibrated from repeated ADCP surveys, experiments/v2/calib_current_uncertainty.py).

    Mid-scale direction error (optional, sd_dir_mid_deg > 0): the rotation angle is e_d + m(s), with m a
    zero-mean process along the path (arc length s) of standard deviation sd_dir_mid_deg and squared-exponential
    correlation of length ell_dir, i.e. a rotation of the flow that changes along the reach (calibrated on the
    St. Louis surveys, experiments/v2/calib_rotation_scale.py: ~2 deg, ~200 m).
    """
    sd_scale: float = 0.10
    sd_dir_deg: float = 3.0
    kind: str = "fourier"
    sd_field: float = 0.15
    ell: float = 300.0
    sd_t: float = 0.10
    sd_n: float = 0.07
    ell_s: float = 70.0
    ell_n: float = 40.0
    sd_dir_mid_deg: float = 0.0
    ell_dir: float = 200.0
    ell_s_n: float | None = None       # kind "se": lengths of the CROSS component's field (default: ell_s, ell_n)
    ell_n_n: float | None = None

    def field_corr(self, d):
        if self.kind == "fourier":
            m = np.linspace(0.5, 1.5, 41)
            return np.mean(j0(2 * math.pi * np.multiply.outer(d, m) / self.ell), axis=-1)
        if self.kind == "se_iso":
            return np.exp(-0.5 * (np.asarray(d) / self.ell) ** 2)
        raise ValueError(self.kind)

    def cov(self, P, Vnom, S=None, Nn=None, theta=None):
        """Covariance (2N x 2N) of the stacked earth-frame error at positions P (N, 2).
        Vnom (N, 2): nominal current there; S, Nn, theta: path coordinates and path heading
        (needed for kind "se")."""
        N = len(P)
        C = np.zeros((2 * N, 2 * N))
        if self.kind in ("fourier", "se_iso"):
            d = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1])
            R = self.sd_field ** 2 * self.field_corr(d)
            C[0::2, 0::2] = R
            C[1::2, 1::2] = R
        else:
            dS, dN = S[:, None] - S[None, :], Nn[:, None] - Nn[None, :]
            k = np.exp(-0.5 * (dS / self.ell_s) ** 2 - 0.5 * (dN / self.ell_n) ** 2)
            if self.ell_s_n is None and self.ell_n_n is None:
                kn = k
            else:
                kn = np.exp(-0.5 * (dS / (self.ell_s_n or self.ell_s)) ** 2 - 0.5 * (dN / (self.ell_n_n or self.ell_n)) ** 2)
            c, s = np.cos(theta), np.sin(theta)
            # earth = R(theta) [t, n]: t-dir (c, s), n-dir (-s, c)
            T = np.stack([c, s], 1)
            Nv = np.stack([-s, c], 1)
            for a in range(2):
                for b in range(2):
                    C[a::2, b::2] = (k * self.sd_t ** 2 * np.outer(T[:, a], T[:, b])
                                     + kn * self.sd_n ** 2 * np.outer(Nv[:, a], Nv[:, b]))
        v = Vnom.reshape(-1)
        rv = np.stack([-Vnom[:, 1], Vnom[:, 0]], 1).reshape(-1)
        C += self.sd_scale ** 2 * np.outer(v, v) + math.radians(self.sd_dir_deg) ** 2 * np.outer(rv, rv)
        if self.sd_dir_mid_deg > 0.0:
            s = np.asarray(S if S is not None else P[:, 0], float)
            Km = np.exp(-0.5 * ((s[:, None] - s[None, :]) / self.ell_dir) ** 2)
            C += math.radians(self.sd_dir_mid_deg) ** 2 * np.kron(Km, np.ones((2, 2))) * np.outer(rv, rv)
        return C


# ----------------------------------------------------------------------------- dynamics
def ext_dynamics(planner):
    """f_s(xi, w, dd, kc, dv, da): the planner's spatial dynamics with an additive current error dv
    (earth frame) and an additive encountered-current acceleration error da (earth frame)."""
    sc, v = planner.sc, planner.sc.vessel
    xi = ca.MX.sym("xi", 7)
    w = ca.MX.sym("w", 1)
    dd = ca.MX.sym("d", planner.nd)
    kc = ca.MX.sym("kc", 1)
    dv = ca.MX.sym("dv", 2)
    da = ca.MX.sym("da", 2)
    n, psi, u, vv, r, d = xi[0], xi[1], xi[2], xi[3], xi[4], xi[5]
    px0, py0, th, kap = dd[0], dd[1], dd[2], dd[3]
    cth, sth = ca.cos(th), ca.sin(th)
    px = px0 - n * sth
    py = py0 + n * cth
    if planner._pcflag:
        M = len(sc.current.centers)
        cen = ca.DM(sc.current.centers)
        sig = sc.current.sigma
        cT, cN, dT, dN = dd[4:4 + M], dd[4 + M:4 + 2 * M], dd[4 + 2 * M:4 + 3 * M], dd[4 + 3 * M:4 + 4 * M]
        z = (n - cen) / sig
        phi = ca.exp(-0.5 * z * z)
        dphi = -z / sig * phi
        vt, vn = ca.dot(cT, phi), ca.dot(cN, phi)
        vt_n, vn_n = ca.dot(cT, dphi), ca.dot(cN, dphi)
        vt_s, vn_s = ca.dot(dT, phi), ca.dot(dN, phi)
        T = ca.vertcat(cth, sth)
        Nv = ca.vertcat(-sth, cth)
        Vv = vt * T + vn * Nv
        dVds = vt_s * T + vt * kap * Nv + vn_s * Nv - vn * kap * T
        dVdn = vt_n * T + vn_n * Nv
        Jsn = ca.horzcat(dVds, dVdn)
        dsdp = ca.vertcat(ca.horzcat(cth / (1 - kap * n), sth / (1 - kap * n)), ca.horzcat(-sth, cth))
        Jxy = ca.mtimes(Jsn, dsdp)
        vcx, vcy = kc * Vv[0], kc * Vv[1]
    elif sc.current is not None:
        Xs = ca.SX.sym("Xs", 2)
        vx_s, vy_s = sc.current.casadi(Xs[0], Xs[1])
        Vs = ca.vertcat(vx_s, vy_s)
        Vf = ca.Function("Vc", [Xs], [Vs])
        Jf = ca.Function("Jc", [Xs], [ca.jacobian(Vs, Xs)])
        Vxy = Vf(ca.vertcat(px, py))
        Jxy = Jf(ca.vertcat(px, py))
        vcx, vcy = kc * Vxy[0], kc * Vxy[1]
    else:
        vcx, vcy, Jxy = 0.0 * kc, 0.0 * kc, None
    xd = u * ca.cos(psi) - vv * ca.sin(psi) + vcx + dv[0]
    yd = u * ca.sin(psi) + vv * ca.cos(psi) + vcy + dv[1]
    sdot = (xd * cth + yd * sth) / (1 - kap * n)
    ndot = -xd * sth + yd * cth
    if Jxy is not None:
        ae = kc * ca.mtimes(Jxy, ca.vertcat(xd, yd)) + da
    else:
        ae = da
    acx = ca.cos(psi) * ae[0] + ca.sin(psi) * ae[1]
    acy = -ca.sin(psi) * ae[0] + ca.cos(psi) * ae[1]
    depth = sc.depth(px, py, ca) if sc.depth is not None else None
    udot, vdot, rdot = v.acc(u, vv, r, d, (acx, acy), depth=depth, M=ca)
    f_t = ca.vertcat(ndot, r, udot, vdot, rdot, w, 1.0 / T_SCALE)
    return ca.Function("f_ext", [xi, w, dd, kc, dv, da], [f_t / sdot, sdot])


@dataclass
class LinModel:
    s: np.ndarray        # (N+1,) station arc lengths
    A: np.ndarray        # (N, 5, 5)  per sub-step of ds / n_sub
    B: np.ndarray        # (N, 5)
    E: np.ndarray        # (N, 5, 2)  current-velocity error
    G: np.ndarray        # (N, 5, 2)  encountered-acceleration error
    P: np.ndarray        # (N+1, 2) planned midship positions (earth)
    Vnom: np.ndarray     # (N+1, 2) nominal current there
    t: np.ndarray        # (N+1,) planned time (s)
    sdot: np.ndarray     # (N+1,)
    theta: np.ndarray    # (N+1,) path heading
    n_sub: int = 1       # sub-steps per station interval (A, B, E, G are per sub-step)


def linearize(planner, plan, n_sub=4):
    """Spatial linear model of the deviation along the plan: the model is frozen at each station and
    discretised exactly over n_sub sub-steps of ds/n_sub (zero-order hold on rudder and disturbance
    within a sub-step; the feedback acts at every sub-step, close to the 0.5 s control period)."""
    f = ext_dynamics(planner)
    xi = ca.MX.sym("xi", 7)
    dd = ca.MX.sym("d", planner.nd)
    dv = ca.MX.sym("dv", 2)
    da = ca.MX.sym("da", 2)
    kc = float(getattr(plan, "kc", 1.0))
    fs, sd = f(xi, 0.0, dd, kc, dv, da)
    J = ca.Function("J", [xi, dd, dv, da], [ca.jacobian(fs, xi), ca.jacobian(fs, dv), ca.jacobian(fs, da), sd])
    N = planner.N
    h = planner.ds / n_sub
    A = np.zeros((N, 5, 5))
    B = np.zeros((N, 5))
    E = np.zeros((N, 5, 2))
    G = np.zeros((N, 5, 2))
    sdot = np.zeros(N + 1)
    z2 = np.zeros(2)
    for k in range(N + 1):
        Jx, Jv, Ja, sk = J(plan.X[k], planner.stage_data(plan.s[k]), z2, z2)
        sdot[k] = float(sk)
        if k == N:
            break
        Jx = np.array(Jx)
        M = np.zeros((10, 10))
        M[:5, :5] = Jx[np.ix_(IDX, IDX)]
        M[:5, 5] = Jx[IDX, 5]
        M[:5, 6:8] = np.array(Jv)[IDX, :]
        M[:5, 8:10] = np.array(Ja)[IDX, :]
        Md = expm(M * h)
        A[k], B[k], E[k], G[k] = Md[:5, :5], Md[:5, 5], Md[:5, 6:8], Md[:5, 8:10]
    cur = planner.sc.current
    P = np.array([planner.pos(plan.X[k], plan.s[k]) for k in range(N + 1)])
    if cur is not None:
        Vn = np.array([np.ravel(cur.velocity(float(p[0]), float(p[1]))) for p in P]) * kc
    else:
        Vn = np.zeros((N + 1, 2))
    th = np.array([planner.theta_fun(s) for s in plan.s])
    return LinModel(s=np.asarray(plan.s), A=A, B=B, E=E, G=G, P=P, Vnom=Vn, t=plan.t, sdot=sdot, theta=th,
                    n_sub=n_sub)


def disturbance_maps(lm: LinModel):
    """D (N, 5, 2(N+1)): disturbance entering step k as a linear map of the stacked error W
    (earth-frame velocity error at every station), including the encountered-acceleration term
    a_k = (w_{k+1} - w_{k-1}) / (t_{k+1} - t_{k-1}) (one-sided at the ends)."""
    N = len(lm.A)
    nw = 2 * (N + 1)
    D = np.zeros((N, 5, nw))
    t = lm.t
    for k in range(N):
        D[k][:, 2 * k:2 * k + 2] += lm.E[k]
        km, kp = max(k - 1, 0), min(k + 1, N)
        dt = max(t[kp] - t[km], 1e-6)
        D[k][:, 2 * kp:2 * kp + 2] += lm.G[k] / dt
        D[k][:, 2 * km:2 * km + 2] -= lm.G[k] / dt
    return D


def propagate(lm: LinModel, K, D=None, L=None, noise=None, dt=0.5):
    """Deviation maps under d = -K_k x + L_k W at every sub-step of station interval k (L: (N, nw)
    causal current feedback or None). Returns T (N+1, 5, nw) with x_k = T_k W at the stations,
    U (N, nw) the rudder deviation map at the stations, and the white sensor-noise covariances
    Sn (N+1, 5, 5) and rudder noise variances Su (N,) if noise (std devs pos, psi, v, r) is given;
    the noise is averaged over the control periods dt within a sub-step."""
    N = len(lm.A)
    D = disturbance_maps(lm) if D is None else D
    nw = D.shape[2]
    T = np.zeros((N + 1, 5, nw))
    U = np.zeros((N, nw))
    Sn = np.zeros((N + 1, 5, 5))
    Su = np.zeros(N)
    h = (lm.s[1] - lm.s[0]) / lm.n_sub
    if noise is not None:
        Rn0 = np.diag([noise.get("pos", 0.0) ** 2, noise.get("psi", 0.0) ** 2, noise.get("v", 0.0) ** 2,
                       noise.get("v", 0.0) ** 2, noise.get("r", 0.0) ** 2])     # speed log: u and v
    for k in range(N):
        Kk = np.asarray(K[k]).reshape(1, 5)
        Tc = T[k]
        Sc = Sn[k]
        if noise is not None:
            m = max(1.0, h / max(lm.sdot[k], 0.3) / dt)
            Rn = Rn0 / m
        for i in range(lm.n_sub):
            u = -(Kk @ Tc).ravel()
            if L is not None:
                u = u + L[k]
            if i == 0:
                U[k] = u
            Tc = lm.A[k] @ Tc + np.outer(lm.B[k], u) + D[k]
            if noise is not None:
                Acl = lm.A[k] - np.outer(lm.B[k], Kk)
                BK = np.outer(lm.B[k], Kk)
                if i == 0:
                    Su[k] = (Kk @ (Sc + Rn * m) @ Kk.T).item()
                Sc = Acl @ Sc @ Acl.T + BK @ Rn @ BK.T
        T[k + 1] = Tc
        Sn[k + 1] = Sc
    return T, U, Sn, Su


def tracker_gains(planner, plan, lm: LinModel, q=(1 / 5.0 ** 2, 1 / math.radians(3) ** 2, 1 / 0.2 ** 2,
                                                   1 / math.radians(0.3) ** 2), r_w=1 / math.radians(8) ** 2):
    """TV-LQR gains on [n, psi, v, r] as closedloop.PlanTracker (Euler-discretised Riccati on the same
    linearisation), embedded in the 5-state deviation (zero gain on u)."""
    from .closedloop import PlanTracker
    pt = PlanTracker(planner, plan, q=q, r_w=r_w)
    K = np.zeros((len(lm.A), 5))
    K[:, [0, 1, 3, 4]] = pt.K[:len(lm.A)]
    return K, pt


# ----------------------------------------------------------------------------- clearance
def clearance_sensitivities(planner, plan, sub=4, window=None, h_n=0.25, h_psi=math.radians(0.1)):
    """Nominal hull-pier clearance and its gradient w.r.t. (n, psi) at sub-stations near the piers.
    Returns a list of dicts (k, a, pier, c0, g) with sub-station position k + a (a in [0, 1))."""
    sc = planner.sc
    L = sc.vessel.L
    polys = [Polygon(P) for P in sc.piers]
    out = []
    window = window or (0.5 * L + 60.0)
    for j, (sj, nj, rj) in enumerate(planner.pier_s):
        ks = [k for k in range(planner.N) if abs(plan.s[k] - sj) <= window + rj]
        for k in ks:
            for i in range(sub):
                a = i / sub
                x = (1 - a) * plan.X[k] + a * plan.X[k + 1]
                s = (1 - a) * plan.s[k] + a * plan.s[k + 1]

                def cl(dn, dp):
                    xx = x.copy()
                    xx[0] += dn
                    xx[1] += dp
                    return Polygon(planner.hull(xx, s).T).distance(polys[j])
                c0 = cl(0, 0)
                g = np.array([(cl(h_n, 0) - cl(-h_n, 0)) / (2 * h_n), (cl(0, h_psi) - cl(0, -h_psi)) / (2 * h_psi)])
                out.append(dict(k=k, a=a, pier=j, c0=c0, g=g))
    return out


def clearance_stats(T, Sn, cs, C):
    """Mean (nominal) and standard deviation of every clearance item under W ~ N(0, C)."""
    res = []
    for it in cs:
        k, a = it["k"], it["a"]
        Tk = (1 - a) * T[k][:2] + a * T[k + 1][:2]
        Sk = (1 - a) * Sn[k][:2, :2] + a * Sn[k + 1][:2, :2]
        row = it["g"] @ Tk
        var = float(row @ C @ row) + float(it["g"] @ Sk @ it["g"])
        res.append((it["c0"], math.sqrt(max(var, 0.0))))
    return np.array(res)


def linear_mc(T, cs, C, n=4000, rng=None, Sn=None):
    """Sample the linear model: per sample the minimum over all clearance items (and per pier).
    Returns (min clearance per sample, dict pier -> min clearance per sample)."""
    rng = rng or np.random.default_rng(0)
    Lc = np.linalg.cholesky(C + 1e-12 * np.eye(len(C)))
    Wz = Lc @ rng.standard_normal((len(C), n))
    mins = np.full(n, np.inf)
    per = {}
    for it in cs:
        k, a = it["k"], it["a"]
        Tk = (1 - a) * T[k][:2] + a * T[k + 1][:2]
        c = it["c0"] + (it["g"] @ Tk) @ Wz
        mins = np.minimum(mins, c)
        per[it["pier"]] = np.minimum(per.get(it["pier"], np.full(n, np.inf)), c)
    return mins, per
