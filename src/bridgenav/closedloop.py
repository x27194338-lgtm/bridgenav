"""Closed-loop simulation and tracking controllers (vessel-generic, NumPy).

Simulator state: [x, y, psi, u, v, r, delta]  (u, v water-relative; delta actual rudder angle).
Controllers map (t, state) -> commanded rudder angle; the steering gear follows with a first-order
servo and the rate limit of the vessel.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import numpy as np
import casadi as ca
from shapely.geometry import Polygon
from shapely import STRtree

from .vessels import Vessel
from .pathref import RefPath


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


# --------------------------------------------------------------------------- simulator
def rhs(vessel: Vessel, st, dcmd, current=None, depth_fn=None):
    x, y, psi, u, v, r, d = st
    c, s = math.cos(psi), math.sin(psi)
    if current is not None:
        vcx, vcy = current.velocity(x, y)
    else:
        vcx = vcy = 0.0
    xd = u * c - v * s + vcx
    yd = u * s + v * c + vcy
    if current is not None:
        J = current.jacobian(x, y)
        ae = J @ np.array([xd, yd])
        ac = (c * ae[0] + s * ae[1], -s * ae[0] + c * ae[1])
    else:
        ac = (0.0, 0.0)
    depth = depth_fn(x, y, np) if depth_fn is not None else None
    udot, vdot, rdot = vessel.acc(u, v, r, d, ac, depth=depth, M=np)
    p = vessel.p
    dc = float(np.clip(dcmd, -p.delta_max, p.delta_max))
    ddot = float(np.clip((dc - d) / p.T_delta, -p.delta_rate_max, p.delta_rate_max))
    return np.array([xd, yd, r, udot, vdot, rdot, ddot])


def rk4(vessel, st, dcmd, dt, current=None, depth_fn=None):
    k1 = rhs(vessel, st, dcmd, current, depth_fn)
    k2 = rhs(vessel, st + dt / 2 * k1, dcmd, current, depth_fn)
    k3 = rhs(vessel, st + dt / 2 * k2, dcmd, current, depth_fn)
    k4 = rhs(vessel, st + dt * k3, dcmd, current, depth_fn)
    return st + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)


def hull_xy(vessel, x, y, psi):
    V = vessel.hull_vertices_body()
    c, s = math.cos(psi), math.sin(psi)
    return V @ np.array([[c, s], [-s, c]]) + np.array([x, y])


@dataclass
class CLResult:
    t: np.ndarray
    X: np.ndarray
    dcmd: np.ndarray
    clearance: np.ndarray
    min_clearance: float
    contact: bool
    finished: bool
    info: dict = field(default_factory=dict)


def _bank_checker(path: RefPath, land=None, bank_left=None, bank_right=None):
    """Callable hull-vertices (h, 2) -> distance to land / banks (<= 0: grounding), or None.
    Uses the land polygon if given, else the bank lines of a straight path (n = offset)."""
    if land is not None and not land.is_empty:
        from shapely.prepared import prep
        pl_ = prep(land)

        def f(Hv):
            poly = Polygon(Hv)
            return -1.0 if pl_.intersects(poly) else float(poly.distance(land))
        return f
    if (bank_left is None and bank_right is None) or float(np.max(np.abs(path.kappa))) > 1e-9:
        return None
    x0_, y0_, th0, _ = path.eval(0.0)
    sn, cs = math.sin(th0), math.cos(th0)

    def g(Hv):
        nn = -(Hv[:, 0] - x0_) * sn + (Hv[:, 1] - y0_) * cs
        ss = (Hv[:, 0] - x0_) * cs + (Hv[:, 1] - y0_) * sn
        d = np.inf
        if bank_left is not None:
            d = min(d, float(np.min(nn - np.array([bank_left(q) for q in ss]))))
        if bank_right is not None:
            d = min(d, float(np.min(np.array([bank_right(q) for q in ss]) - nn)))
        return d
    return g


def simulate(vessel: Vessel, x0, controller, piers, path: RefPath, s_end: float, current=None,
             T_max: float = 3000.0, dt: float = 0.5, depth_fn=None, noise=None, rng=None,
             land=None, bank_left=None, bank_right=None):
    """Simulate until the midship passes s_end on `path` (or T_max). noise: dict of std devs for
    measured (x, y, psi, r) passed to the controller. Clearance to the obstacles (piers, closed
    spans) and, if land / straight bank lines are given, to the banks (grounding) at every step."""
    polys = [Polygon(P) for P in piers]
    tree = STRtree(polys) if polys else None
    bank_f = _bank_checker(path, land, bank_left, bank_right)
    n = int(T_max / dt)
    X = np.zeros((n + 1, 7))
    D = np.zeros(n + 1)
    C = np.full(n + 1, np.inf)
    CB = np.full(n + 1, np.inf)
    S = np.full(n + 1, np.nan)          # arc length of the midship on the path (projection), per step
    X[0] = x0
    contact, finished, k_end = False, False, n
    s_prev = None
    for k in range(n + 1):
        st = X[k]
        Hv = hull_xy(vessel, st[0], st[1], st[2])
        if tree is not None:
            H = Polygon(Hv)
            idx = tree.query(H.buffer(300.0))
            if len(idx):
                C[k] = min(H.distance(polys[i]) for i in idx)
            if C[k] <= 0.0:
                contact = True
        if bank_f is not None:
            CB[k] = bank_f(Hv)
        s_now, _ = path.project(st[0], st[1], s_hint=s_prev, window=500.0 if s_prev is not None else None)
        s_prev = s_now
        S[k] = s_now
        if s_now >= s_end:
            finished, k_end = True, k
            break
        if k == n:
            break
        meas = st.copy()
        if noise is not None:
            rng = rng or np.random.default_rng()
            meas[0] += rng.normal(0, noise.get("pos", 0.0))
            meas[1] += rng.normal(0, noise.get("pos", 0.0))
            meas[2] += rng.normal(0, noise.get("psi", 0.0))
            meas[5] += rng.normal(0, noise.get("r", 0.0))
            if noise.get("log_scale") or noise.get("log_misalign_deg"):   # systematic speed-log error
                b = float(noise.get("log_scale", 0.0))
                e = math.radians(float(noise.get("log_misalign_deg", 0.0)))
                u_, v_ = meas[3], meas[4]
                meas[3] = (1 + b) * (math.cos(e) * u_ - math.sin(e) * v_)
                meas[4] = (1 + b) * (math.sin(e) * u_ + math.cos(e) * v_)
            if noise.get("v"):                     # speed log (water-relative surge and sway)
                meas[3] += rng.normal(0, noise["v"])
                meas[4] += rng.normal(0, noise["v"])
        D[k] = controller(k * dt, meas)
        X[k + 1] = rk4(vessel, st, D[k], dt, current, depth_fn)
    sl = slice(0, k_end + 1)
    Cs = C[sl]
    CBs = CB[sl]
    min_bank = float(np.min(CBs)) if len(CBs) else np.inf
    return CLResult(t=np.arange(k_end + 1) * dt, X=X[sl], dcmd=D[sl], clearance=Cs,
                    min_clearance=float(np.min(Cs)) if len(Cs) else np.inf, contact=contact,
                    finished=finished, info=dict(min_bank_clearance=min_bank, grounding=bool(min_bank <= 0.0),
                                                 s=S[sl], bank_clearance=CBs))


# --------------------------------------------------------------------------- controllers
class HeadingAutopilot:
    """PID heading autopilot tuned from a first-order Nomoto model (identified by simulation)."""

    def __init__(self, vessel: Vessel, wn_factor: float = 5.0, zeta: float = 0.8, dt: float = 0.5,
                 K=None, T=None):
        self.v = vessel
        if K is None or T is None:
            K, T = identify_nomoto(vessel)
        self.K, self.T = K, T
        wn = wn_factor * 1.0 / T
        self.kp = wn * wn * T / K
        self.kd = max((2 * zeta * wn * T - 1) / K, 0.0)
        self.ki = 0.1 * wn * self.kp
        self.i = 0.0
        self.dt = dt

    def __call__(self, psi_d, psi, r, r_d=0.0):
        e = wrap(psi_d - psi)
        self.i = float(np.clip(self.i + e * self.dt, -0.2 / max(self.ki, 1e-9), 0.2 / max(self.ki, 1e-9)))
        return self.kp * e + self.kd * (r_d - r) + self.ki * self.i


def identify_nomoto(vessel: Vessel, delta_deg=10.0, T_sim=None, dt=0.5):
    """Fit T r_dot + r = K delta to a small rudder-step response (first-order Nomoto)."""
    T_sim = T_sim or 6 * vessel.L / vessel.U0
    st = np.array([0, 0, 0, vessel.U0, 0, 0, 0.0])
    d = math.radians(delta_deg)
    rs, ds_ = [], []
    for _ in range(int(T_sim / dt)):
        st = rk4(vessel, st, d, dt)
        rs.append(st[5])
        ds_.append(st[6])
    rs, ds_ = np.array(rs), np.array(ds_)
    r_ss = rs[-1]
    K = r_ss / d
    i63 = int(np.argmax(rs >= 0.632 * r_ss))
    T = max(i63 * dt - 0.5 * d / vessel.p.delta_rate_max, 1.0)
    return K, T


class ILOSFollower:
    """Integral line-of-sight path following (Borhaug, Pavlov, Pettersen 2008) + Nomoto PID."""

    def __init__(self, vessel: Vessel, path: RefPath, Delta=None, sigma=None, dt=0.5, ap=None):
        self.v = vessel
        self.path = path
        self.Delta = Delta if Delta is not None else 2.0 * vessel.L
        self.sigma = sigma if sigma is not None else 0.4
        self.yint = 0.0
        self.dt = dt
        self.ap = ap or HeadingAutopilot(vessel, dt=dt)
        self.s_prev = None

    def __call__(self, t, st):
        x, y, psi, u, v, r, d = st
        s, e = self.path.project(x, y, s_hint=self.s_prev,
                                 window=400.0 if self.s_prev is not None else None)
        self.s_prev = s
        _, _, th, _ = self.path.eval(s)
        Dl, sg = self.Delta, self.sigma
        psi_d = th - math.atan((e + sg * self.yint) / Dl)
        self.yint += self.dt * Dl * e / ((e + sg * self.yint) ** 2 + Dl * Dl)
        return float(np.clip(self.ap(psi_d, psi, r), -self.v.delta_max, self.v.delta_max))


class PlanTracker:
    """Spatially indexed TV-LQR tracker of a kinodynamic plan: delta = delta_ref(s) + K(s) e.

    e = [n, psi, v, r] - plan(s). Gains from a backward Riccati recursion on the plan's spatial
    dynamics linearised with the rudder angle as input (the steering gear provides the rate limit).
    """

    def __init__(self, planner, plan, q=(1 / 5.0 ** 2, 1 / math.radians(3) ** 2, 1 / 0.2 ** 2,
                                          1 / math.radians(0.3) ** 2), r_w=1 / math.radians(8) ** 2,
                 window=400.0):
        self.pl, self.plan = planner, plan
        self.path = planner.sc.path
        self.window = window
        N = planner.N
        xi = ca.MX.sym("xi", 7)
        dsym = ca.MX.sym("d", planner.nd)
        fs, _ = planner.f_s(xi, 0.0, dsym, float(getattr(plan, 'kc', 1.0)))
        idx = [0, 1, 3, 4]
        A = ca.jacobian(fs[idx], xi)[:, idx]
        B = ca.jacobian(fs[idx], xi)[:, 5]
        lin = ca.Function("lin", [xi, dsym], [A, B])
        self.lin = lambda x, s_: lin(x, planner.stage_data(s_))
        Q = np.diag(q)
        R = np.array([[r_w]])
        P = Q.copy()
        K = np.zeros((N + 1, 4))
        for k in range(N, -1, -1):
            Ac, Bc = self.lin(plan.X[k], plan.s[k])
            Ad = np.eye(4) + np.array(Ac) * planner.ds
            Bd = np.array(Bc) * planner.ds
            G = R + Bd.T @ P @ Bd
            Kk = np.linalg.solve(G, Bd.T @ P @ Ad)
            K[k] = Kk.ravel()
            P = Q + Ad.T @ P @ (Ad - Bd @ Kk)
            P = 0.5 * (P + P.T)
        self.K = K
        self.s_prev = None

    def __call__(self, t, st):
        x, y, psi, u, v, r, d = st
        s, n = self.path.project(x, y, s_hint=self.s_prev,
                                 window=self.window if self.s_prev is not None else None)
        self.s_prev = s
        pl = self.plan
        sg = pl.s
        if s <= sg[0]:
            ref, Kk = pl.X[0], self.K[0]
        elif s >= sg[-1]:
            ref, Kk = pl.X[-1], self.K[-1]
        else:
            i = int((s - sg[0]) // (sg[1] - sg[0]))
            a = (s - sg[i]) / (sg[i + 1] - sg[i])
            ref = (1 - a) * pl.X[i] + a * pl.X[i + 1]
            Kk = (1 - a) * self.K[i] + a * self.K[i + 1]
        e = np.array([n - ref[0], wrap(psi - ref[1]), v - ref[3], r - ref[4]])
        self.last_e = e
        dcmd = ref[5] - Kk @ e
        self._unclipped = float(dcmd)
        return float(np.clip(dcmd, -self.pl.sc.vessel.delta_max, self.pl.sc.vessel.delta_max))
