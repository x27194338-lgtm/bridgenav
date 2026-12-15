"""Kinodynamic passage planner for consecutive bridge openings (spatial-domain direct multiple shooting).

Stage 1 (navigability margin / certificate):
    maximise  m  (+ small regularisation)
    s.t.      ship dynamics (MMG or Abkowitz) in a non-uniform current, with the arc length s of a
              reference path as independent variable;
              swept separation: for every pier j and every shooting interval [s_k, s_{k+1}] near it,
              a line with unit normal a_kj = (cos phi, sin phi) separates the hull polygons at BOTH
              interval ends from the pier with gap m, so the convex hull of the two footprints (the
              swept area for translation, up to a negligible rotation bulge) keeps distance >= m.
              Each line is parametrised about the pier centroid q_j (offset c_kj relative to q_j),
              which decouples rotation and offset and keeps the Jacobian well scaled;
              bank corridor for hull vertices; rudder angle (planning reserve) and rate limits;
              progress (s_dot > 0); bounded heading deviation from the reference path.
Stage 2 (executable plan): minimise rudder and yaw effort subject to m >= m* - tol.
Robust solving: multi-start (geometric guesses, simulated autopilot guess) and homotopy
continuation in the current strength k_c (0 -> 1) through a parameter of the dynamics.

States xi = [n, psi, u, v, r, delta, tau] (n: offset to starboard of the path; u, v, r relative to
water; tau = t / T_SCALE); control w = rudder rate.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import time
import numpy as np
import casadi as ca
from shapely.geometry import Polygon
from shapely.ops import nearest_points
from scipy.ndimage import gaussian_filter1d

from .pathref import RefPath
from .vessels import Vessel

T_SCALE = 100.0  # time state scaling (s)


@dataclass
class Scenario:
    vessel: Vessel
    path: RefPath
    piers: list                  # list of (n_v, 2) arrays (convex polygons, x north / y east)
    current: object = None       # CaCurrent or None
    s0: float = 0.0
    s1: float | None = None
    bank_left: object = None     # callable(s) -> n of the left bank (negative)
    bank_right: object = None    # callable(s) -> n of the right bank (positive)
    m_bank: float = 5.0          # hard minimum bank clearance [m]
    depth: object = None         # callable(x, y, M) -> depth, or None (vessel default)
    openings: list = field(default_factory=list)  # (s_bridge, n_left, n_right) for the initial guess
    name: str = "scenario"
    land: object = None          # optional shapely geometry of land (exact bank check in certify)


@dataclass
class PlanResult:
    ok: bool
    status: str
    margin: float
    s: np.ndarray
    X: np.ndarray          # (N+1, 7): n, psi, u, v, r, delta, tau
    U: np.ndarray          # (N,): rudder rate
    xy: np.ndarray         # (N+1, 2) midship positions
    solve_time: float
    n_iter: int
    stage: int = 1
    kc: float = 1.0
    info: dict = field(default_factory=dict)

    @property
    def t(self):
        return self.X[:, 6] * T_SCALE


class PassagePlanner:
    def __init__(self, sc: Scenario, ds: float = 10.0, nsub: int = 1, window_extra: float = 40.0,
                 w_reg: float = 0.05, m_cap: float = 200.0, psi_dev_max_deg: float = 60.0,
                 terminal_heading_tol_deg: float | None = 15.0, expand: str | bool = "nlp",
                 jit: bool = False, delta_plan_max_deg: float | None = 20.0):
        self.sc = sc
        self.delta_plan = (sc.vessel.delta_max if delta_plan_max_deg is None
                           else math.radians(delta_plan_max_deg))
        self.ds = ds
        self.nsub = nsub
        self.window_extra = window_extra
        self.w_reg = w_reg
        self.m_cap = m_cap
        self.psi_dev = math.radians(psi_dev_max_deg)
        self.term_tol = terminal_heading_tol_deg
        # expand: "nlp" (whole NLP to SX: fastest without a compiler, more memory),
        #         "functions" (per-interval SX functions in an MX NLP: low memory), "none".
        # jit: compile the NLP with the system C compiler (recommended on Linux servers).
        self.expand = "nlp" if expand is True else ("none" if expand is False else expand)
        self.jit = jit
        v = sc.vessel
        self.hv = v.hull_vertices_body()
        s1 = sc.path.length if sc.s1 is None else sc.s1
        self.N = int(round((s1 - sc.s0) / ds))
        self.s_grid = sc.s0 + ds * np.arange(self.N + 1)
        self._build_dynamics()
        self._active_pairs()
        self._opti = None

    # ------------------------------------------------------------------ dynamics
    # Path quantities (position, heading, curvature) and, for path-coordinate current fields, the
    # current coefficients are evaluated NUMERICALLY at the fixed arc lengths of the nodes and RK4
    # stages and passed to the CasADi functions as constant data. The NLP therefore contains no
    # interpolants: only the ship model, the hull geometry and smooth functions of n.
    def _pc(self):
        c = self.sc.current
        return c is not None and hasattr(c, "coeffs_at") and getattr(c, "path", None) is self.sc.path

    def stage_data(self, s):
        x, y, th, kap = self.sc.path.eval(s)
        d = [float(x), float(y), float(th), float(kap)]
        if self._pcflag:
            cT, cN, dT, dN = self.sc.current.coeffs_at(float(s))
            d += list(cT) + list(cN) + list(dT) + list(dN)
        return np.array(d, float)

    def interval_data(self, s):
        h = self.ds / self.nsub
        pts = [s + 0.5 * h * i for i in range(2 * self.nsub + 1)]
        return np.concatenate([self.stage_data(q) for q in pts])

    def _build_dynamics(self):
        sc, v = self.sc, self.sc.vessel
        self._pcflag = self._pc()
        nd = 4 + (4 * len(sc.current.centers) if self._pcflag else 0)
        self.nd = nd
        xi = ca.MX.sym("xi", 7)
        w = ca.MX.sym("w", 1)
        dd = ca.MX.sym("d", nd)
        kc = ca.MX.sym("kc", 1)       # current strength factor (homotopy / blind planning)
        n, psi, u, vv, r, d = xi[0], xi[1], xi[2], xi[3], xi[4], xi[5]
        px0, py0, th, kap = dd[0], dd[1], dd[2], dd[3]
        cth, sth = ca.cos(th), ca.sin(th)
        px = px0 - n * sth
        py = py0 + n * cth
        if self._pcflag:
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
        xd = u * ca.cos(psi) - vv * ca.sin(psi) + vcx
        yd = u * ca.sin(psi) + vv * ca.cos(psi) + vcy
        sdot = (xd * cth + yd * sth) / (1 - kap * n)
        ndot = -xd * sth + yd * cth
        if Jxy is not None:
            ae = kc * ca.mtimes(Jxy, ca.vertcat(xd, yd))
            acx = ca.cos(psi) * ae[0] + ca.sin(psi) * ae[1]
            acy = -ca.sin(psi) * ae[0] + ca.cos(psi) * ae[1]
        else:
            acx, acy = 0.0, 0.0
        depth = sc.depth(px, py, ca) if sc.depth is not None else None
        udot, vdot, rdot = v.acc(u, vv, r, d, (acx, acy), depth=depth, M=ca)
        f_t = ca.vertcat(ndot, r, udot, vdot, rdot, w, 1.0 / T_SCALE)
        self.f_s = ca.Function("f_s", [xi, w, dd, kc], [f_t / sdot, sdot])
        h = self.ds / self.nsub
        D = ca.MX.sym("D", nd * (2 * self.nsub + 1))
        X = xi
        for i in range(self.nsub):
            d0 = D[(2 * i) * nd:(2 * i + 1) * nd]
            d1 = D[(2 * i + 1) * nd:(2 * i + 2) * nd]
            d2 = D[(2 * i + 2) * nd:(2 * i + 3) * nd]
            k1 = self.f_s(X, w, d0, kc)[0]
            k2 = self.f_s(X + h / 2 * k1, w, d1, kc)[0]
            k3 = self.f_s(X + h / 2 * k2, w, d1, kc)[0]
            k4 = self.f_s(X + h * k3, w, d2, kc)[0]
            X = X + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        self.F = ca.Function("F", [xi, w, D, kc], [X])
        dn = ca.MX.sym("dn", 3)         # node data: px0, py0, theta
        pxn = dn[0] - n * ca.sin(dn[2])
        pyn = dn[1] + n * ca.cos(dn[2])
        Vh = [ca.vertcat(pxn + bx * ca.cos(psi) - by * ca.sin(psi), pyn + bx * ca.sin(psi) + by * ca.cos(psi))
              for (bx, by) in self.hv]
        self._hullF = ca.Function("hull", [xi, dn], [ca.horzcat(*Vh)])
        nvv = [-(Vi[0] - dn[0]) * ca.sin(dn[2]) + (Vi[1] - dn[1]) * ca.cos(dn[2]) for Vi in Vh]
        self._hullnF = ca.Function("hull_n", [xi, dn], [ca.vertcat(*nvv)])
        self._sdotF = ca.Function("sdot", [xi, dd, kc], [sdot])
        if self.expand == "functions":
            try:
                self.F = self.F.expand()
                self._hullF = self._hullF.expand()
                self._hullnF = self._hullnF.expand()
                self._sdotF = self._sdotF.expand()
            except Exception as e:  # noqa: BLE001
                print("function expansion not possible, using MX:", str(e)[:120])

    # numeric conveniences (same call signatures as before: (xi, s))
    def pos(self, xi, s):
        x, y, th, _ = self.sc.path.eval(s)
        return np.array([x - xi[0] * math.sin(th), y + xi[0] * math.cos(th)])

    def hull(self, xi, s):
        x, y, th, _ = self.sc.path.eval(s)
        px, py = x - xi[0] * math.sin(th), y + xi[0] * math.cos(th)
        c, sn = math.cos(xi[1]), math.sin(xi[1])
        H = self.hv @ np.array([[c, sn], [-sn, c]]) + np.array([px, py])
        return H.T

    def sdot_fun(self, xi, s, kc=1.0):
        return float(self._sdotF(xi, self.stage_data(s), kc))

    def step(self, xi, w, s, kc=1.0):
        """One shooting interval of the planner model from arc length s (numeric)."""
        return np.array(self.F(xi, w, self.interval_data(s), kc)).ravel()

    def theta_fun(self, s):
        return float(self.sc.path.eval(s)[2])

    def _active_pairs(self):
        sc, L = self.sc, self.sc.vessel.L
        self.pier_s, self.pier_c = [], []
        pairs = []
        for j, P in enumerate(sc.piers):
            c = P.mean(axis=0)
            sj, nj = sc.path.project(c[0], c[1])
            rj = np.max(np.hypot(*(P - c).T))
            self.pier_s.append((sj, nj, rj))
            self.pier_c.append(c)
            for k in range(self.N):
                if abs(0.5 * (self.s_grid[k] + self.s_grid[k + 1]) - sj) <= 0.5 * L + rj + self.window_extra:
                    pairs.append((k, j))
        self.pairs = pairs

    # ------------------------------------------------------------------ initial guesses
    def _fill_time(self, X, kc=1.0):
        sg = self.s_grid
        sd = np.maximum([float(self.sdot_fun(X[k], sg[k], kc)) for k in range(self.N + 1)], 0.2)
        X[:, 6] = np.concatenate([[0.0], np.cumsum(self.ds / (0.5 * (sd[1:] + sd[:-1])))]) / T_SCALE
        return X

    def initial_guess(self, x0, n_guess=None, crab=True):
        sc, v = self.sc, self.sc.vessel
        sg = self.s_grid
        if n_guess is None:
            if sc.openings:
                # openings may lie beyond the grid end (within reach of the bow): the guess then
                # heads towards them, which also fixes the homotopy (pier sides) correctly
                ops = sorted([o for o in sc.openings if o[0] > sg[0]], key=lambda o: o[0])
                pts_s = [sg[0]] + [o[0] for o in ops]
                pts_n = [x0[0]] + [0.5 * (o[1] + o[2]) for o in ops]
                if pts_s[-1] < sg[-1]:
                    pts_s.append(sg[-1])
                    pts_n.append(pts_n[-1])
                n_guess = np.interp(sg, pts_s, pts_n)
                n_guess = gaussian_filter1d(n_guess, max(v.L / self.ds / 2, 1.0), mode="nearest")
            else:
                n_guess = np.full_like(sg, x0[0])
        _, _, th, _ = sc.path.eval(sg)
        psi = th + np.arctan(np.gradient(n_guess, sg))
        if crab and sc.current is not None:
            px, py = sc.path.to_xy(sg, n_guess)
            for i in range(len(sg)):
                vcx, vcy = sc.current.velocity(px[i], py[i])
                vperp = -vcx * math.sin(psi[i]) + vcy * math.cos(psi[i])
                psi[i] -= math.asin(np.clip(vperp / v.U0, -0.9, 0.9))
        X = np.zeros((self.N + 1, 7))
        X[:, 0], X[:, 1], X[:, 2] = n_guess, psi, v.U0
        X[0, :6] = x0[:6]
        self._fill_time(X)
        t = X[:, 6] * T_SCALE
        X[1:, 4] = np.gradient(psi, t)[1:]
        return X

    def guess_path_xy(self, x0, n_guess=None):
        """Midship polyline of the geometric guess (through the opening centres)."""
        Xg = self.initial_guess(x0, n_guess, crab=False)
        return np.array([np.array(self.pos(Xg[k], self.s_grid[k])).ravel() for k in range(self.N + 1)])

    def simulated_guess(self, x0, n_guess=None, follower=None):
        """Dynamically consistent guess: an ILOS autopilot following the geometric guess path in the
        scenario current (time domain), resampled on the s grid (rudder limited to the plan limit)."""
        from .closedloop import simulate, ILOSFollower
        from dataclasses import replace as _replace
        sc, v = self.sc, self.sc.vessel
        gpath = RefPath(self.guess_path_xy(x0, n_guess), ds=2.0)
        vp = _replace(v, p=_replace(v.p, delta_max=self.delta_plan))
        fol = follower or ILOSFollower(vp, gpath)
        px0, py0 = np.array(self.pos(x0, self.s_grid[0])).ravel()
        st0 = np.array([px0, py0, x0[1], x0[2], x0[3], x0[4], x0[5]])
        r = simulate(vp, st0, fol, [], sc.path, self.s_grid[-1] + 5.0, current=sc.current,
                     T_max=20000.0, dt=0.5, depth_fn=sc.depth)
        SN = np.array([sc.path.project(x, y) for x, y in r.X[:, :2]])
        order = np.argsort(SN[:, 0])
        S, Nn, XX, tt = SN[order, 0], SN[order, 1], r.X[order], r.t[order]
        X = np.zeros((self.N + 1, 7))
        for col, src in ((0, Nn), (1, np.unwrap(XX[:, 2])), (2, XX[:, 3]), (3, XX[:, 4]),
                         (4, XX[:, 5]), (5, XX[:, 6]), (6, tt / T_SCALE)):
            X[:, col] = np.interp(self.s_grid, S, src)
        X[0, :6] = x0[:6]
        return X

    # ------------------------------------------------------------------ NLP
    def _build_nlp(self):
        sc, v = self.sc, self.sc.vessel
        N, sg = self.N, self.s_grid
        opti = ca.Opti()
        X = opti.variable(7, N + 1)
        W = opti.variable(1, N)
        m = opti.variable()
        npair = len(self.pairs)
        phi = opti.variable(npair) if npair else None
        cc = opti.variable(npair) if npair else None
        p_x0 = opti.parameter(7)
        p_wm = opti.parameter()      # weight on margin
        p_we = opti.parameter()      # weight on effort
        p_mlb = opti.parameter()     # lower bound on margin
        p_kc = opti.parameter()      # current strength factor
        p_wt = opti.parameter()      # weight on tracking a reference lateral offset (init phase)
        p_nref = opti.parameter(1, N + 1)
        p_philo = opti.parameter(npair) if npair else None   # homotopy-preserving angle bounds
        p_phihi = opti.parameter(npair) if npair else None
        opti.subject_to(X[:, 0] == p_x0)
        Dint = np.column_stack([self.interval_data(sg[k]) for k in range(N)])
        Dnode = np.column_stack([self.stage_data(sg[k]) for k in range(N + 1)])
        Fm = self.F.map(N)
        KC = ca.repmat(p_kc, 1, N)
        opti.subject_to(X[:, 1:] == Fm(X[:, :-1], W, ca.DM(Dint), KC))
        opti.subject_to(opti.bounded(-self.delta_plan, X[5, :], self.delta_plan))
        opti.subject_to(opti.bounded(-v.delta_rate_max, W, v.delta_rate_max))
        opti.subject_to(X[2, :] >= 0.3 * v.U0)
        sdm = self._sdotF.map(N)
        opti.subject_to(sdm(X[:, 1:], ca.DM(Dnode[:, 1:]), KC) >= 0.2)
        th_all = Dnode[2, :]
        opti.subject_to(opti.bounded(-self.psi_dev, X[1, :] - ca.DM(th_all).T, self.psi_dev))
        if npair:
            ks = [k for (k, j) in self.pairs]
            hm = self._hullF.map(npair)
            Hk = hm(X[:, ks], ca.DM(Dnode[0:3, ks]))
            Hk1 = hm(X[:, [k + 1 for k in ks]], ca.DM(Dnode[0:3, [k + 1 for k in ks]]))
            nv = self.hv.shape[0]
            opti.subject_to(opti.bounded(p_philo, phi, p_phihi))
            for idx, (k, j) in enumerate(self.pairs):
                a = ca.vertcat(ca.cos(phi[idx]), ca.sin(phi[idx]))
                qc = ca.DM(self.pier_c[j])
                A = Hk[:, idx * nv:(idx + 1) * nv] - ca.repmat(qc, 1, nv)
                B = Hk1[:, idx * nv:(idx + 1) * nv] - ca.repmat(qc, 1, nv)
                opti.subject_to(ca.mtimes(a.T, ca.horzcat(A, B)).T - cc[idx] >= m / 2)
                Q = ca.DM((sc.piers[j] - self.pier_c[j]).T)
                opti.subject_to(cc[idx] - ca.mtimes(a.T, Q).T >= m / 2)
        if sc.bank_left is not None or sc.bank_right is not None:
            hnm = self._hullnF.map(N + 1)
            HN = hnm(X, ca.DM(Dnode[0:3, :]))
            if sc.bank_left is not None:
                bl = np.array([sc.bank_left(s) for s in sg])
                opti.subject_to(ca.vec(HN - ca.repmat(ca.DM(bl).T, HN.shape[0], 1)) >= sc.m_bank)
            if sc.bank_right is not None:
                br = np.array([sc.bank_right(s) for s in sg])
                opti.subject_to(ca.vec(ca.repmat(ca.DM(br).T, HN.shape[0], 1) - HN) >= sc.m_bank)
        if self.term_tol is not None:
            tt = math.radians(self.term_tol)
            opti.subject_to(opti.bounded(-tt, X[1, N] - th_all[-1], tt))
        opti.subject_to(m <= self.m_cap)
        opti.subject_to(m >= p_mlb)
        effort = (ca.sumsqr(W / v.delta_rate_max) + ca.sumsqr(X[5, :] / self.delta_plan)
                  + ca.sumsqr(X[4, :] * v.L / v.U0)) / N
        track = ca.sumsqr((X[0, :] - p_nref) / 10.0) / N
        opti.minimize(-p_wm * m + p_we * effort + p_wt * track)
        self._opti = opti
        self._solver_key = None
        self._vars = dict(X=X, W=W, m=m, phi=phi, cc=cc, p_x0=p_x0, p_wm=p_wm, p_we=p_we,
                          p_mlb=p_mlb, p_kc=p_kc, p_wt=p_wt, p_nref=p_nref, p_philo=p_philo,
                          p_phihi=p_phihi)

    def _ensure_solver(self, max_iter, tol, print_level):
        if self._opti is None:
            self._build_nlp()
        key = (max_iter, tol, print_level)
        if self._solver_key != key:
            opts = {"print_time": False, "expand": self.expand == "nlp"}
            if self.jit:
                opts.update({"jit": True, "compiler": "shell",
                             "jit_options": {"flags": ["-O1"], "verbose": False}})
            iopts = {"print_level": print_level, "max_iter": max_iter, "tol": tol,
                     "acceptable_tol": 1e-4, "acceptable_iter": 10, "mu_strategy": "adaptive",
                     "linear_solver": "mumps", "sb": "yes"}
            self._opti.solver("ipopt", opts, iopts)
            self._solver_key = key

    def _set_separators(self, Xg, phi_tol_deg=75.0):
        V = self._vars
        if not self.pairs:
            return 0.0
        ph0, c0, gaps = self._init_separators(Xg)
        tol = math.radians(phi_tol_deg)
        self._opti.set_initial(V["phi"], ph0)
        self._opti.set_initial(V["cc"], c0)
        self._opti.set_value(V["p_philo"], ph0 - tol)
        self._opti.set_value(V["p_phihi"], ph0 + tol)
        return float(min(gaps))

    def track(self, x0, Xg, kc=1.0):
        """Initialisation phase: dynamically feasible trajectory close to the guess' lateral offset
        (no margin requirement; separators slack)."""
        self._ensure_solver(*(getattr(self, "_solver_key", None) or (1500, 1e-6, 0)))
        opti, V = self._opti, self._vars
        opti.set_value(V["p_x0"], x0)
        opti.set_value(V["p_kc"], kc)
        opti.set_initial(V["X"], Xg.T)
        opti.set_initial(V["W"], np.zeros(self.N))
        self._set_separators(Xg, phi_tol_deg=179.0)
        opti.set_initial(V["m"], -100.0)
        opti.set_value(V["p_nref"], Xg[:, 0][None, :])
        opti.set_value(V["p_wm"], 0.0)
        opti.set_value(V["p_we"], self.w_reg)
        opti.set_value(V["p_wt"], 1.0)
        opti.set_value(V["p_mlb"], -1e3)
        return self._run(opti, V, stage=0, kc=kc)

    def solve(self, x0, X_guess=None, two_stage=True, margin_tol=0.5, max_iter=1500, tol=1e-6,
              print_level=0, kc=1.0, warm=None, phi_tol_deg=75.0):
        """Stage 1: max margin (from X_guess, or from a previous result `warm`).
        Stage 2 (optional): min effort with margin >= m* - margin_tol."""
        self._ensure_solver(max_iter, tol, print_level)
        opti, V = self._opti, self._vars
        opti.set_value(V["p_x0"], x0)
        opti.set_value(V["p_kc"], kc)
        opti.set_value(V["p_wt"], 0.0)
        opti.set_value(V["p_nref"], np.zeros((1, self.N + 1)))
        if warm is not None:
            opti.set_initial(opti.x, warm.info["xopt"])
            opti.set_initial(opti.lam_g, warm.info["lam_g"])
            if self.pairs and "phi" in warm.info:
                tol_r = math.radians(phi_tol_deg)
                opti.set_value(V["p_philo"], warm.info["phi"] - tol_r)
                opti.set_value(V["p_phihi"], warm.info["phi"] + tol_r)
        else:
            Xg = self.initial_guess(x0) if X_guess is None else X_guess
            opti.set_initial(V["X"], Xg.T)
            opti.set_initial(V["W"], np.zeros(self.N))
            if self.pairs:
                gmin = self._set_separators(Xg, phi_tol_deg)
                opti.set_initial(V["m"], gmin)
        opti.set_value(V["p_wm"], 1.0)
        opti.set_value(V["p_we"], self.w_reg)
        opti.set_value(V["p_mlb"], -1e3)
        r1 = self._run(opti, V, stage=1, kc=kc)
        if not two_stage or not r1.ok:
            return r1, None
        return r1, self.solve_stage2(x0, r1, margin_tol=margin_tol)

    def solve_stage2(self, x0, r1, margin_tol=0.5, w_track=0.0, n_ref=None):
        """Minimum effort (+ optional tracking of a guide offset n_ref) with margin >= m* - tol."""
        opti, V = self._opti, self._vars
        opti.set_value(V["p_x0"], x0)
        opti.set_value(V["p_kc"], r1.kc)
        opti.set_initial(opti.x, r1.info["xopt"])
        opti.set_initial(opti.lam_g, r1.info["lam_g"])
        opti.set_value(V["p_wm"], 0.0)
        opti.set_value(V["p_we"], 1.0)
        opti.set_value(V["p_mlb"], r1.margin - margin_tol)
        if w_track > 0.0 and n_ref is not None:
            opti.set_value(V["p_wt"], w_track)
            opti.set_value(V["p_nref"], np.asarray(n_ref, float).reshape(1, self.N + 1))
        else:
            opti.set_value(V["p_wt"], 0.0)
        if self.pairs and "phi" in r1.info:
            tol_r = math.radians(75.0)
            opti.set_value(V["p_philo"], r1.info["phi"] - tol_r)
            opti.set_value(V["p_phihi"], r1.info["phi"] + tol_r)
        return self._run(opti, V, stage=2, kc=r1.kc)

    def solve_continuation(self, x0, X_guess=None, steps=(0.0, 0.5, 1.0), **kw):
        """Homotopy in the current strength: solve with k_c = 0 (calm water), then warm-start."""
        r = None
        for kc in steps:
            kw2 = dict(kw)
            if kc < steps[-1]:
                kw2["max_iter"] = min(kw.get("max_iter", 1500), 300)   # cheap intermediate steps
            r, _ = self.solve(x0, X_guess=X_guess if r is None else None, two_stage=False, kc=kc,
                              warm=r, **kw2)
            if not r.ok and kc < steps[-1]:
                continue
        return r

    def guesses(self, x0, kinds=("geo", "geo_crab", "sim")):
        out = {}
        for kd in kinds:
            try:
                if kd == "sim":
                    out[kd] = self.simulated_guess(x0)
                elif kd == "geo":
                    out[kd] = self.initial_guess(x0, crab=False)
                elif kd == "geo_crab":
                    out[kd] = self.initial_guess(x0, crab=True)
            except Exception as e:  # noqa: BLE001
                print(f"guess {kd} failed: {e}")
        return out

    def solve_multistart(self, x0, kinds=("geo", "geo_crab", "sim"), continuation=True,
                         margin_tol=0.5, verbose=False, extra_guesses=None, track_first=True,
                         w_track=0.0, n_ref=None, **kw):
        """Stage 1 from several initialisations (+ homotopy in current from the crab-free guess);
        keep the best margin; then stage 2 from the best. Returns (best_stage1, stage2, table)."""
        G = self.guesses(x0, kinds)
        if extra_guesses:
            G.update(extra_guesses)
        best, results = None, {}
        cands = [(name, Xg) for name, Xg in G.items()]
        if continuation and self.sc.current is not None:
            cands.append(("cont", None))
        for name, Xg in cands:
            t0 = time.time()
            if name == "cont":
                r1 = self.solve_continuation(x0, X_guess=self.initial_guess(x0, crab=False), **kw)
            else:
                if name.startswith("geo") and track_first:
                    rt = self.track(x0, Xg)
                    Xg = rt.X if np.all(np.isfinite(rt.X)) else Xg
                r1, _ = self.solve(x0, X_guess=Xg, two_stage=False, **kw)
            results[name] = (float(r1.margin), r1.status, time.time() - t0)
            if verbose:
                print(f"  start {name:9s}: margin {r1.margin:7.2f} m [{r1.status}] {time.time() - t0:.1f}s")
            if r1.ok and (best is None or r1.margin > best.margin):
                best = r1
        if best is None:
            return None, None, results
        best.info["starts"] = results
        r2 = self.solve_stage2(x0, best, margin_tol=margin_tol, w_track=w_track, n_ref=n_ref)
        return best, r2, results

    def _run(self, opti, V, stage, kc=1.0):
        t0 = time.time()
        try:
            sol = opti.solve()
            ok, getv = True, sol.value
            st = sol.stats()
        except RuntimeError as e:
            ok, getv = False, opti.debug.value
            try:
                st = opti.stats()
            except RuntimeError:
                st = {"return_status": "Error: " + str(e).splitlines()[-1][:120], "iter_count": 0}
        dt = time.time() - t0
        Xs = np.array(getv(V["X"])).T
        Ws = np.array(getv(V["W"])).ravel()
        ms = float(getv(V["m"]))
        sg = self.s_grid
        xy = np.array([np.array(self.pos(Xs[k], sg[k])).ravel() for k in range(self.N + 1)])
        info = dict(xopt=np.array(getv(opti.x)).ravel(), lam_g=np.array(getv(opti.lam_g)).ravel())
        if self.pairs:
            info["phi"] = np.array(getv(V["phi"])).ravel()
        return PlanResult(ok=ok, status=st["return_status"], margin=ms, s=sg.copy(), X=Xs, U=Ws,
                          xy=xy, solve_time=dt, n_iter=st["iter_count"], stage=stage, kc=kc, info=info)

    # ------------------------------------------------------------------ separators
    def pier_sides(self, Xg):
        """Homotopy class: +1 if pier j lies to starboard of the intended passage, -1 if to port."""
        sides = []
        for (sj, nj, rj) in self.pier_s:
            n_ship = float(np.interp(sj, self.s_grid, Xg[:, 0]))
            sides.append(1.0 if nj > n_ship else -1.0)
        return np.array(sides)

    def _init_separators(self, Xg):
        """Separator lines: geometric (nearest points) where the guess is separated from the pier,
        homotopy side (path normal pointing from the pier to the hull) where it overlaps.
        Offsets are relative to the pier centroid."""
        sides = self.pier_sides(Xg)
        ph, cs, gaps = [], [], []
        for (k, j) in self.pairs:
            Hk = np.array(self.hull(Xg[k], self.s_grid[k]))
            Hk1 = np.array(self.hull(Xg[k + 1], self.s_grid[k + 1]))
            HH = np.hstack([Hk, Hk1])
            Hpoly = Polygon(HH.T).convex_hull
            Ppoly = Polygon(self.sc.piers[j])
            if Hpoly.distance(Ppoly) > 1e-6:
                a_pt, b_pt = nearest_points(Hpoly, Ppoly)
                dv = np.array([a_pt.x - b_pt.x, a_pt.y - b_pt.y])
                a = dv / np.linalg.norm(dv)
            else:
                s_mid = 0.5 * (self.s_grid[k] + self.s_grid[k + 1])
                _, _, th, _ = self.sc.path.eval(s_mid)
                a = -sides[j] * np.array([-math.sin(th), math.cos(th)])
            qc = self.pier_c[j]
            hmin = float(np.min(a @ (HH - qc[:, None])))
            qmax = float(np.max((self.sc.piers[j] - qc) @ a))
            ph.append(math.atan2(a[1], a[0]))
            cs.append(0.5 * (hmin + qmax))
            gaps.append(hmin - qmax)
        self._sides = sides
        return np.array(ph), np.array(cs), gaps

    # ------------------------------------------------------------------ verification
    def verify(self, res: PlanResult, n_interp: int = 5):
        """Exact polygon distances along the plan (nodes and interpolated poses), using shapely."""
        piers = [Polygon(P) for P in self.sc.piers]
        dmin, where = np.inf, None
        for k in range(self.N):
            for a in np.linspace(0, 1, n_interp, endpoint=False):
                xi = (1 - a) * res.X[k] + a * res.X[k + 1]
                s = (1 - a) * res.s[k] + a * res.s[k + 1]
                H = Polygon(np.array(self.hull(xi, s)).T)
                for j, P in enumerate(piers):
                    d = H.distance(P)
                    if d < dmin:
                        dmin, where = d, (k, j)
        return dmin, where
