"""Outer bound on the navigability margin: proofs of infeasibility from a kinematic relaxation.

The NLP (planner.py) returns a LOCAL optimum, and certify.py turns it into a rigorous LOWER bound
m_lo on the max-min clearance m* of the planning problem. A negative or missing NLP solution is
NOT a proof that no safe passage exists. This module computes an UPPER bound m_hi >= m*; if
m_hi < 0 every admissible trajectory collides (proven infeasible, under Assumption A below).

Planning problem (admissible set T). Trajectories of the ship model with |delta| <= delta_plan and
the rudder-rate limit, from the given initial state, whose reference point P (a fixed body point
x_p ahead of midship) progresses monotonically along the reference path, and whose heading stays
within psi_dev of the path direction; clearance = min over time of the signed distance between the
hull footprint and the obstacles (piers and closed spans).

Assumption A (kinematic envelope of the ship model, valid for every admissible rudder input):
    U_P = |water-relative velocity of P| in [U_lo, U_hi],
    |beta_P| = |drift angle of P| <= beta_bar,     |r| <= r_bar.
The constants are obtained from a battery of extreme manoeuvres of the model (turning circles,
zig-zags, random bang-bang and random rudder sequences within the planning limits, in still water
and inside the scenario's current field, plus complete path-following transits of the scenario)
and inflated by safety factors (r x1.05, beta x1.25, U_lo x0.95, U_hi x1.05); experiments
additionally check every certified trajectory against them (check_envelope) and report any
violation. The point P is chosen to minimise beta_bar (close to the pivot point).

Relaxation R. Under A, P moves with ground velocity U_P e(psi + beta_P) + c(CG) and heading rate
r, with (U_P, beta_P, r) free in the envelope box at every instant (yaw inertia and the coupling
between drift and yaw rate are dropped). In path coordinates (s, n) of P, with f = 1 - kappa n:
    dn/ds = f (U sin(a) + c_n) / (U cos(a) + c_t),   dpsi/ds = r f / (U cos(a) + c_t),
    a = psi - theta(s) + beta_P,     progress:  U cos(a) + c_t >= sdot_min f.

Conservative dynamic programming over stages s_k (cells in n and absolute heading psi):
    V_K = cbar_K,   V_k(cell) = min( cbar_k(cell), max_{cell' in Succ(cell)} V_k+1(cell') ),
where cbar_k(cell) >= max over the cell of the exact signed distance (centre value + Lipschitz
inflation |dn|/2 + rho_P |dpsi|/2), and Succ(cell) contains every cell that any relaxed trajectory
starting in the cell can reach at s_k+1 (interval enclosure of the derivatives over the cell and
the stage, monotonicity of the course angle in (U, a, c_t, c_n), an a-priori heading enclosure that
is checked a posteriori, and outward rounding to the grid). By induction, for every admissible
trajectory gamma, V_0(cell(x0)) >= min_k sd(gamma(s_k)) >= clearance(gamma); hence
m* <= m_hi := V_0(cell(x0)). Grid rounding makes the bound looser, never invalid.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
import hashlib
import json
import math
import os
import tempfile
import time
from pathlib import Path
import numpy as np

from .sdist import signed_distance, sd_rect_poly

NEG = -1e30


# ============================================================================ envelope (Assumption A)
@dataclass
class Envelope:
    delta_max: float
    x_p: float
    U_lo: float
    U_hi: float
    beta: float
    r: float
    sdot_min: float = 0.2
    raw: dict = field(default_factory=dict)

    def as_dict(self):
        return asdict(self)


def _battery(vessel, delta_max, n_random=60, seed=0, dt=0.5):
    """Water-relative states (u, v, r) of a manoeuvre battery within the rudder limits."""
    rng = np.random.default_rng(seed)
    rate = vessel.delta_rate_max

    def run(target, T):
        st = np.array([vessel.U0, 0.0, 0.0])
        d, psi = 0.0, 0.0
        out = np.empty((int(T / dt), 3))
        for k in range(out.shape[0]):
            d = d + float(np.clip(target(k * dt, psi) - d, -rate * dt, rate * dt))

            def f(s, d=d):
                return np.array(vessel.acc(s[0], s[1], s[2], d, (0.0, 0.0), M=np))
            k1 = f(st)
            k2 = f(st + dt / 2 * k1)
            k3 = f(st + dt / 2 * k2)
            k4 = f(st + dt * k3)
            st = st + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
            psi += st[2] * dt
            out[k] = st
        return out

    S = [run(lambda t, p, sg=sg: sg * delta_max, 1500.0) for sg in (1.0, -1.0)]
    for amp in (delta_max, min(delta_max, math.radians(10.0))):
        state = {"s": 1.0}

        def zz(t, p, amp=amp, state=state):
            if state["s"] > 0 and p > amp:
                state["s"] = -1.0
            if state["s"] < 0 and p < -amp:
                state["s"] = 1.0
            return state["s"] * amp
        S.append(run(zz, 1500.0))
    for i in range(n_random):
        holds = rng.uniform(5.0, 80.0, 60)
        tg = rng.uniform(-delta_max, delta_max, 60)
        if i % 2 == 0:
            tg = np.sign(tg) * delta_max          # bang-bang
        edges = np.cumsum(holds)
        S.append(run(lambda t, p, e=edges, g=tg: g[min(int(np.searchsorted(e, t)), 59)], 900.0))
    return np.vstack(S)


def _battery_in_current(vessel, delta_max, sc, n_runs=40, seed=1, dt=0.5, T=600.0):
    """Water-relative states (u, v, r) of random manoeuvres INSIDE the scenario's current field
    (the current-change term of the relative-velocity formulation perturbs u, v when the ship
    crosses current gradients, so a still-water envelope is not sufficient)."""
    from .closedloop import rhs
    rng = np.random.default_rng(seed)
    rate = vessel.delta_rate_max
    path = sc.path
    s_end = path.length if sc.s1 is None else sc.s1
    out = []
    for i in range(n_runs):
        s_st = rng.uniform(sc.s0, max(sc.s0 + 1.0, s_end - 2.0 * vessel.L))
        n_st = rng.uniform(-0.5, 0.5) * vessel.L
        x, y = path.to_xy(s_st, n_st)
        psi = float(path.eval(s_st)[2]) + rng.normal(0.0, math.radians(10.0))
        st = np.array([float(x), float(y), psi, vessel.U0, 0.0, 0.0])
        holds = np.cumsum(rng.uniform(5.0, 60.0, 40))
        tg = rng.uniform(-delta_max, delta_max, 40)
        if i % 2 == 0:
            tg = np.sign(tg) * delta_max
        d = 0.0
        for k in range(int(T / dt)):
            target = tg[min(int(np.searchsorted(holds, k * dt)), 39)]
            d = d + float(np.clip(target - d, -rate * dt, rate * dt))

            def f(z, d=d):
                return rhs(vessel, np.concatenate([z, [d]]), d, sc.current, sc.depth)[:6]
            k1 = f(st)
            k2 = f(st + dt / 2 * k1)
            k3 = f(st + dt / 2 * k2)
            k4 = f(st + dt * k3)
            st = st + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
            sp, npos = path.project(st[0], st[1])
            # stop when the ship leaves the navigable water of the scenario (the current field is
            # only meaningful there, and admissible trajectories never leave it)
            off = (sp > s_end or sp < 0.0 or abs(npos) > 3.0 * vessel.L
                   or (sc.bank_left is not None and npos < sc.bank_left(sp))
                   or (sc.bank_right is not None and npos > sc.bank_right(sp)))
            if off:
                break
            out.append(st[3:6].copy())
    return np.array(out)


def _battery_transits(vessel, delta_max, sc, n_runs=10, seed=2):
    """Water-relative states of complete transits along the reference path (ILOS path following
    with the planning rudder limit, random initial offset and heading) in the scenario current:
    the kind of trajectory planners produce, which random manoeuvres sample poorly."""
    from dataclasses import replace as _replace
    from .closedloop import simulate, ILOSFollower
    rng = np.random.default_rng(seed)
    vp = _replace(vessel, p=_replace(vessel.p, delta_max=delta_max))
    path = sc.path
    s_end = path.length if sc.s1 is None else sc.s1
    out = []
    for i in range(n_runs):
        n0 = rng.uniform(-0.3, 0.3) * vessel.L
        x, y = path.to_xy(sc.s0, n0)
        psi = float(path.eval(sc.s0)[2]) + rng.normal(0.0, math.radians(8.0))
        st0 = np.array([float(x), float(y), psi, vessel.U0, 0.0, 0.0, 0.0])
        r = simulate(vp, st0, ILOSFollower(vp, path, Delta=vessel.L * rng.uniform(1.0, 3.0)), [], path,
                     s_end - 5.0, current=sc.current, T_max=20000.0, dt=0.5, depth_fn=sc.depth)
        out.append(r.X[:, 3:6])
    return np.vstack(out) if out else np.zeros((0, 3))


def current_fingerprint(sc, ns=60, nn=9):
    """Numeric fingerprint of a scenario's current field along its path (for caching)."""
    if sc.current is None:
        return "none"
    s_end = sc.path.length if sc.s1 is None else sc.s1
    S, N = np.meshgrid(np.linspace(sc.s0, s_end, ns), np.linspace(-300.0, 300.0, nn), indexing="ij")
    x, y = sc.path.to_xy(S.ravel(), N.ravel())
    V = np.array([sc.current.velocity(a, b) for a, b in zip(x, y)])
    payload = np.round(np.concatenate([V.ravel(), [sc.s0, s_end, sc.path.length]]), 4).tobytes()
    return hashlib.sha1(payload).hexdigest()[:12]


def estimate_envelope(vessel, delta_max, n_random=60, seed=0, safety=(1.05, 1.25, 0.95, 1.05),
                      sdot_min=0.2, cache_dir=None, sc=None, n_current=40, n_transit=10):
    """Assumption A for `vessel` with rudder limit delta_max (rad): still-water battery plus, if a
    scenario `sc` with a current is given, random manoeuvres inside its current field. Safety
    factors (r, beta, U_lo, U_hi) are applied to the sampled extremes. Cached as JSON if cache_dir."""
    fp = current_fingerprint(sc) if sc is not None else "none"
    key = json.dumps(dict(kind=vessel.kind, L=vessel.L, B=vessel.B, U0=vessel.U0, depth=vessel.depth,
                          rate=vessel.delta_rate_max, dmax=delta_max, n=n_random, seed=seed,
                          safety=list(safety), cur=fp, nc=n_current, nt=n_transit, v=6), sort_keys=True)
    h = hashlib.sha1(key.encode()).hexdigest()[:12]
    if cache_dir is not None:
        f = Path(cache_dir) / f"envelope_{h}.json"
        if f.exists():
            d = json.loads(f.read_text())
            return Envelope(**d)
    A = _battery(vessel, delta_max, n_random=n_random, seed=seed)
    n_cur = 0
    if fp != "none" and n_current > 0:
        Ac = _battery_in_current(vessel, delta_max, sc, n_runs=n_current, seed=seed + 1)
        At = _battery_transits(vessel, delta_max, sc, n_runs=n_transit, seed=seed + 2) if n_transit else Ac[:0]
        n_cur = len(Ac) + len(At)
        A = np.vstack([A, Ac, At])
    u, v, r = A.T
    L = vessel.L
    xs = np.linspace(-0.3, 0.7, 201) * L
    mb = np.array([np.max(np.abs(np.arctan2(v + x * r, u))) for x in xs])
    i = int(np.argmin(mb))
    x_p = float(xs[i])
    Up = np.hypot(u, v + x_p * r)
    raw = dict(r_max=float(np.abs(r).max()), beta_p_max=float(mb[i]), U_min=float(Up.min()),
               U_max=float(Up.max()), beta_cg_max=float(np.max(np.abs(np.arctan2(v, u)))),
               n_samples=int(len(u)), n_samples_current=int(n_cur), current=fp)
    env = Envelope(delta_max=float(delta_max), x_p=x_p, U_lo=float(Up.min() * safety[2]),
                   U_hi=float(max(Up.max(), vessel.U0) * safety[3]), beta=float(mb[i] * safety[1]),
                   r=float(np.abs(r).max() * safety[0]), sdot_min=sdot_min, raw=raw)
    if cache_dir is not None:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(suffix=".json", dir=str(cache_dir))
        with os.fdopen(fd, "w") as fh:
            fh.write(json.dumps(env.as_dict()))
        os.replace(tmp, Path(cache_dir) / f"envelope_{h}.json")
    return env


def check_envelope(env: Envelope, u, v, r):
    """Largest ratio of a trajectory's kinematic quantities to the envelope (<= 1: consistent)."""
    u, v, r = (np.asarray(a, float) for a in (u, v, r))
    beta = np.abs(np.arctan2(v + env.x_p * r, u))
    U = np.hypot(u, v + env.x_p * r)
    return dict(r_ratio=float(np.abs(r).max() / env.r), beta_ratio=float(beta.max() / env.beta),
                U_low_ratio=float(env.U_lo / max(U.min(), 1e-9)), U_high_ratio=float(U.max() / env.U_hi),
                ok=bool(np.abs(r).max() <= env.r and beta.max() <= env.beta
                        and U.min() >= env.U_lo and U.max() <= env.U_hi))


def check_trajectory(env: Envelope, sc, Y, stride=5):
    """Consistency of a (re-simulated) trajectory Y = [x, y, psi, u, v, r] samples with the
    relaxation: envelope ratios, monotone progress of P along the path, max heading deviation."""
    Y = np.asarray(Y)
    out = check_envelope(env, Y[:, 3], Y[:, 4], Y[:, 5])
    S, dev = [], []
    s_prev = None
    for x, y, psi in Y[::stride, :3]:
        s, _ = sc.path.project(x + env.x_p * math.cos(psi), y + env.x_p * math.sin(psi), s_hint=s_prev,
                               window=300.0 if s_prev is not None else None)
        s_prev = s
        S.append(s)
        th = float(sc.path.eval(s)[2])
        dev.append(abs((psi - th + math.pi) % (2 * math.pi) - math.pi))
    dS = np.diff(S)
    out.update(p_progress_ok=bool(np.all(dS > 0)), min_dsP=float(dS.min()) if len(dS) else None,
               max_heading_dev_deg=float(np.degrees(max(dev))) if dev else None)
    return out


# ============================================================================ current in path frame
def _current_sn(current, path, s, n):
    """Current components (c_t, c_n) in the path frame at path coordinates (s, n), vectorised."""
    s = np.asarray(s, float)
    n = np.asarray(n, float)
    if current is None:
        z = np.zeros(np.broadcast(s, n).shape)
        return z, z.copy()
    if hasattr(current, "coeffs_at") and getattr(current, "path", None) is path:
        sk = current.s_knots
        sc = np.clip(s, sk[0], sk[-1])
        flat = sc.ravel()
        i = np.clip(np.searchsorted(sk, flat) - 1, 0, len(sk) - 2)
        a = ((flat - sk[i]) / (sk[i + 1] - sk[i]))[:, None]
        cT = (1 - a) * current.CT[i] + a * current.CT[i + 1]
        cN = (1 - a) * current.CN[i] + a * current.CN[i + 1]
        phi = np.exp(-0.5 * ((np.broadcast_to(n, s.shape).ravel()[:, None] - current.centers[None, :])
                             / current.sigma) ** 2)
        return (np.sum(cT * phi, 1).reshape(s.shape), np.sum(cN * phi, 1).reshape(s.shape))
    x, y = path.to_xy(s, n)
    vx, vy = current._expr(x, y, np)
    vx = np.broadcast_to(np.asarray(vx, float), np.shape(x))
    vy = np.broadcast_to(np.asarray(vy, float), np.shape(x))
    th = path.eval(s)[2]
    return vx * np.cos(th) + vy * np.sin(th), -vx * np.sin(th) + vy * np.cos(th)


def _current_lipschitz(current, path, s_rng, n_rng, h=2.0, ns=200, nn=60):
    if current is None:
        return 0.0
    S, Nn = np.meshgrid(np.linspace(*s_rng, ns), np.linspace(*n_rng, nn), indexing="ij")
    ct, cn = _current_sn(current, path, S, Nn)
    g1 = np.hypot(np.gradient(ct, S[:, 0], axis=0), np.gradient(ct, Nn[0], axis=1))
    g2 = np.hypot(np.gradient(cn, S[:, 0], axis=0), np.gradient(cn, Nn[0], axis=1))
    # path-frame rotation adds |c| kappa; 1.5 safety on the sampled maximum
    kap = float(np.max(np.abs(path.eval(np.linspace(*s_rng, ns))[3])))
    return 1.5 * float(max(g1.max(), g2.max()) + np.hypot(ct, cn).max() * kap)


class _FieldBox:
    """Bounds of the current (path-frame components c_t, c_n) over rectangular regions of the
    (s, n) plane: the field is sampled on a grid (ds_g x dn_g); the box over a region is the
    min/max of the samples inside it, widened by the local gradient bound times the half grid
    diagonal (so every point of the region, not only the samples, is covered). Lateral radii come
    from a ladder of window sizes (sliding min/max filters)."""

    def __init__(self, current, path, s_rng, n_rng, ds_g=5.0, dn_g=2.0, safety=1.5):
        self.S = np.arange(s_rng[0], s_rng[1] + ds_g, ds_g)
        self.N = np.arange(n_rng[0], n_rng[1] + dn_g, dn_g)
        self.dn_g = dn_g
        self.r_g = 0.5 * math.hypot(ds_g, dn_g)
        SS, NN_ = np.meshgrid(self.S, self.N, indexing="ij")
        self.ct, self.cn = _current_sn(current, path, SS, NN_)
        g1 = np.hypot(np.gradient(self.ct, self.S, axis=0), np.gradient(self.ct, self.N, axis=1))
        g2 = np.hypot(np.gradient(self.cn, self.S, axis=0), np.gradient(self.cn, self.N, axis=1))
        kap = np.abs(path.eval(self.S)[3])[:, None]
        self.G = safety * (np.maximum(g1, g2) + np.hypot(self.ct, self.cn) * kap)
        self.W = np.array([4.0, 8.0, 16.0, 32.0, 64.0, 128.0, 256.0, 1e9])

    def stage(self, s_a, s_b):
        """Ladders (window sizes x lateral grid) of min/max c_t, c_n and max gradient over the
        s-window [s_a, s_b] and lateral windows of radius W."""
        from scipy.ndimage import maximum_filter1d, minimum_filter1d
        rows = (self.S >= s_a - self.r_g) & (self.S <= s_b + self.r_g)
        if not np.any(rows):
            rows = np.ones(len(self.S), bool)
        prof = dict(ctl=self.ct[rows].min(0), cth=self.ct[rows].max(0), cnl=self.cn[rows].min(0),
                    cnh=self.cn[rows].max(0), g=self.G[rows].max(0))
        lad = {k: [] for k in prof}
        for W in self.W:
            k_ = 2 * int(math.ceil(W / self.dn_g)) + 1
            for key, pr in prof.items():
                if W >= 1e8:
                    lad[key].append(np.full_like(pr, pr.min() if key in ("ctl", "cnl") else pr.max()))
                elif key in ("ctl", "cnl"):
                    lad[key].append(minimum_filter1d(pr, size=k_, mode="nearest"))
                else:
                    lad[key].append(maximum_filter1d(pr, size=k_, mode="nearest"))
        return {k: np.array(v) for k, v in lad.items()}

    def box(self, lad, n, reach):
        """(c_t lo, c_t hi, c_n lo, c_n hi) over the lateral neighbourhood n +- reach (arrays)."""
        idx = np.clip(np.searchsorted(self.W, reach + self.dn_g), 0, len(self.W) - 1)
        j = np.clip(np.round((n - self.N[0]) / self.dn_g).astype(int), 0, len(self.N) - 1)
        e = lad["g"][idx, j] * self.r_g
        return (lad["ctl"][idx, j] - e, lad["cth"][idx, j] + e, lad["cnl"][idx, j] - e, lad["cnh"][idx, j] + e)


# ============================================================================ range-max helpers
class _SparseMax:
    """O(1) range-maximum queries along an axis (sparse table)."""

    def __init__(self, A, axis):
        self.axis = axis
        A = np.moveaxis(A, axis, 0)
        self.n = A.shape[0]
        T = [A]
        k = 1
        while 2 * k <= self.n:
            prev = T[-1]
            T.append(np.maximum(prev[:-k], prev[k:]))
            k *= 2
        self.T = T

    def query(self, lo, hi, other):
        """max over [lo, hi] (inclusive, per element) at positions `other` of the other axis."""
        lo = np.asarray(lo)
        hi = np.asarray(hi)
        length = hi - lo + 1
        bad = length <= 0
        length = np.maximum(length, 1)
        lev = np.floor(np.log2(length)).astype(int)
        out = np.full(lo.shape, NEG, dtype=self.T[0].dtype)
        for l in np.unique(lev):
            m = (lev == l) & ~bad
            if not np.any(m):
                continue
            T = self.T[l]
            a = lo[m]
            b = hi[m] - (1 << l) + 1
            o = other[m]
            out[m] = np.maximum(T[a, o], T[b, o])
        return out


# ============================================================================ outer bound
def outer_bound(sc, x0, env: Envelope, ds=15.0, ds_free=45.0, dn=1.0, dpsi_deg=0.5, clear_mult=(1, 1),
                psi_dev_deg=60.0, cutoff=30.0, w0_deg=2.0, max_classes=6, verbose=False, keep=False):
    """Upper bound m_hi on the max-min clearance of scenario `sc` from initial state x0
    (planner state [n, psi, u, v, r, delta, tau] at sc.s0). Returns a dict with m_hi and diagnostics."""
    t_start = time.time()
    v, path = sc.vessel, sc.path
    xp = env.x_p
    Vb = v.hull_vertices_body() - np.array([xp, 0.0])            # footprint about P
    rho = float(np.max(np.hypot(Vb[:, 0], Vb[:, 1])))
    s1 = path.length if sc.s1 is None else sc.s1
    # ---- initial pose of P
    x_c, y_c, th0, _ = path.eval(sc.s0)
    cgx, cgy = x_c - x0[0] * math.sin(th0), y_c + x0[0] * math.cos(th0)
    psi0 = float(x0[1])
    s_p0, n_p0 = path.project(cgx + xp * math.cos(psi0), cgy + xp * math.sin(psi0))
    # ---- obstacle zones along the path
    kap_all = np.abs(path.eval(np.linspace(0, path.length, 2000))[3])
    curv = float(kap_all.max())
    obs = [np.asarray(O, float) for O in sc.piers]
    # along-path reach of the footprint ahead of / behind P over the admissible headings (straight
    # path: exact; curved path: symmetric reach rho with a 1.5 safety factor)
    ang = np.linspace(-math.radians(psi_dev_deg + 2.0), math.radians(psi_dev_deg + 2.0), 241)
    along = Vb[:, 0][None, :] * np.cos(ang)[:, None] - Vb[:, 1][None, :] * np.sin(ang)[:, None]
    ahead, behind = float(along.max()), float(-along.min())
    if curv > 1e-6:
        ahead = behind = 1.5 * rho
    zones = []
    for O in obs:
        sn = np.array([path.project(px, py) for px, py in O])
        zones.append((sn[:, 0].min() - ahead - 2.0, sn[:, 0].max() + behind + 2.0))
    s_last = min(max(z[1] for z in zones) if zones else s_p0, path.length)
    if s_last <= s_p0:
        return dict(m_hi=float("inf"), note="no obstacle ahead", cpu=time.time() - t_start)

    def in_zone(a, b):
        return any(not (b < z0 or a > z1) for (z0, z1) in zones)
    stages = [s_p0]
    while stages[-1] < s_last - 1e-9:
        a = stages[-1]
        step = ds if in_zone(a, a + ds_free) else ds_free
        stages.append(min(a + step, s_last))
    stages = np.array(stages)
    K = len(stages) - 1
    # ---- grids (n for P; absolute heading lattice)
    bl = np.array([sc.bank_left(s) if sc.bank_left is not None else -2000.0 for s in stages])
    br = np.array([sc.bank_right(s) if sc.bank_right is not None else 2000.0 for s in stages])
    # P may lie beyond the hull (x_p > L/2) and the bank constraint is on the hull: relax by 1 m + that
    ext = max(0.0, xp - v.L / 2) + 1.0
    n_lo = float(bl.min() - ext)
    n_hi = float(br.max() + ext)
    cm_n, cm_p = clear_mult
    dnc = dn * cm_n
    Nn = int(math.ceil((n_hi - n_lo) / dnc)) * cm_n
    ncent = n_lo + (np.arange(Nn) + 0.5) * dn
    dps = math.radians(dpsi_deg)
    th_st = path.eval(stages)[2]
    psi_dev = math.radians(psi_dev_deg) + curv * (abs(xp) + 5.0) + math.radians(1.0)
    p_lo = float(th_st.min() - psi_dev - 2 * dps)
    Np = int(math.ceil((th_st.max() + psi_dev + 2 * dps - p_lo) / (dps * cm_p))) * cm_p
    pcent = p_lo + (np.arange(Np) + 0.5) * dps
    i0 = int(np.clip(math.floor((n_p0 - n_lo) / dn), 0, Nn - 1))
    j0 = int(np.clip(math.floor((psi0 - p_lo) / dps), 0, Np - 1))
    Lc = _current_lipschitz(sc.current, path, (max(0.0, s_p0 - 2 * rho), min(path.length, s_last + rho)),
                            (n_lo, n_hi)) if sc.current is not None else 0.0
    fbox = (_FieldBox(sc.current, path, (max(0.0, s_p0 - abs(xp) - 100.0), min(path.length, s_last + 100.0)),
                      (n_lo - 300.0, n_hi + 300.0)) if sc.current is not None else None)
    NN, PP = np.meshgrid(ncent, pcent, indexing="ij")            # (Nn, Np)
    # ---- clearance field on the coarse grid, mapped to fine cells (upper bound over each cell)
    infl = 0.5 * dnc + rho * 0.5 * dps * cm_p
    ncc = n_lo + (np.arange(Nn // cm_n) + 0.5) * dnc
    pcc = p_lo + (np.arange(Np // cm_p) + 0.5) * dps * cm_p
    NC, PC = np.meshgrid(ncc, pcc, indexing="ij")
    obs_c = [(O.mean(0), float(np.max(np.hypot(*(O - O.mean(0)).T)))) for O in obs]
    Vmid = v.hull_vertices_body()
    rect = (Vmid.shape[0] == 4 and np.allclose(np.sort(np.abs(Vmid[:, 0])), 0.5 * v.L)
            and np.allclose(np.sort(np.abs(Vmid[:, 1])), 0.5 * v.B))

    def clearance(k):
        s = stages[k]
        rel = [j for j, z in enumerate(zones) if z[0] <= s <= z[1]]
        if not rel:
            return None
        x, y = path.to_xy(np.full(NC.shape, s), NC)
        px, py = x.ravel(), y.ravel()
        ps = PC.ravel()
        cpsi, spsi = np.cos(ps), np.sin(ps)
        out = np.full(px.shape, np.inf)
        if rect:
            cx, cy = px - xp * cpsi, py - xp * spsi            # rectangle centre (midship)
        else:
            H = np.stack([px[:, None] + cpsi[:, None] * Vb[None, :, 0] - spsi[:, None] * Vb[None, :, 1],
                          py[:, None] + spsi[:, None] * Vb[None, :, 0] + cpsi[:, None] * Vb[None, :, 1]], -1)
        for j in rel:
            c, ro = obs_c[j]
            near = np.hypot(px - c[0], py - c[1]) <= rho + ro + cutoff
            if np.any(near):
                idx = np.where(near)[0]
                if rect:
                    dj = sd_rect_poly(cx[idx], cy[idx], ps[idx], 0.5 * v.L, 0.5 * v.B, obs[j], far=cutoff)
                else:
                    dj = signed_distance(H[idx], obs[j], far=cutoff)
                out[idx] = np.minimum(out[idx], dj)
        cb = (out.reshape(NC.shape) + infl).astype(np.float64)
        return np.repeat(np.repeat(cb, cm_n, axis=0), cm_p, axis=1)

    def feasible_mask(k):
        s = stages[k]
        okp = np.abs(PP - th_st[k]) <= psi_dev + 0.5 * dps
        okn = (NN + 0.5 * dn >= bl[k] - ext) & (NN - 0.5 * dn <= br[k] + ext)
        return okp & okn

    # ---- one stage transition: successor index boxes of every cell
    U = (env.U_lo, env.U_hi)
    bet = env.beta

    def transition(k):
        sa, sb = stages[k], stages[k + 1]
        h = sb - sa
        ssub = np.linspace(sa, sb, 5)
        _, _, ths, kps = path.eval(ssub)
        th_min, th_max = float(ths.min()), float(ths.max())
        k_min, k_max = float(kps.min()), float(kps.max())
        amax = psi_dev + bet                       # |a| <= psi_dev + beta at all times (constraint)
        # CG positions during the stage: s_cg = s_P - x_p cos(psi - theta) in [s_a - |x_p| - 10, s_b + 10]
        lad = fbox.stage(sa - abs(xp) - 10.0, sb + 10.0) if fbox is not None else None
        n_cg0 = NN - xp * np.sin(PP - float(path.eval(sa)[2]))
        w = np.full(NN.shape, math.radians(w0_deg))      # a-priori heading change inside the stage
        gm = np.full(NN.shape, 2.5)                       # a-priori |dn/ds| inside the stage
        for it in range(10):
            nlo_c = NN - 0.5 * dn - h * gm
            nhi_c = NN + 0.5 * dn + h * gm
            prods = np.stack([k_min * nlo_c, k_min * nhi_c, k_max * nlo_c, k_max * nhi_c])
            f_lo = 1.0 - prods.max(0)
            f_hi = 1.0 - prods.min(0)
            a_lo = np.maximum(PP - 0.5 * dps - w - th_max - bet, -amax)
            a_hi = np.minimum(PP + 0.5 * dps + w - th_min + bet, amax)
            # lateral reach of the CG during the stage around n_cg0 (P's motion + rotation about P)
            dlt = (0.5 * dn + h * gm + abs(xp) * np.minimum(0.5 * dps + w + (th_max - th_min), math.pi)
                   + curv * xp * xp + 1.0)
            if lad is not None:
                Ctl, Cth, Cnl, Cnh = fbox.box(lad, n_cg0, dlt)
            else:
                Ctl = Cth = Cnl = Cnh = np.zeros(NN.shape)
            dmin = env.sdot_min * f_lo
            ca_lo, ca_hi, sa_lo, sa_hi = np.cos(a_lo), np.cos(a_hi), np.sin(a_lo), np.sin(a_hi)
            cos_lo = np.minimum(ca_lo, ca_hi)
            cos_hi = np.where((a_lo <= 0) & (a_hi >= 0), 1.0, np.maximum(ca_lo, ca_hi))
            den_lo = np.minimum(U[0] * cos_lo, U[1] * cos_lo) + Ctl
            den_hi = np.maximum(U[0] * cos_hi, U[1] * cos_hi) + Cth
            infeas = den_hi < dmin
            # course angle of U e(a) + c increases with a iff U + c_t cos a + c_n sin a > 0: check
            # its minimum over the box (corner products), then extremes of tan(course) are at corners
            mct = np.minimum(np.minimum(Ctl * cos_lo, Ctl * cos_hi), np.minimum(Cth * cos_lo, Cth * cos_hi))
            mcn = np.minimum(np.minimum(Cnl * sa_lo, Cnl * sa_hi), np.minimum(Cnh * sa_lo, Cnh * sa_hi))
            mono = (U[0] + mct + mcn > 0.0) & (den_lo >= dmin)
            q_lo = np.full(NN.shape, np.inf)
            q_hi = np.full(NN.shape, -np.inf)
            for Uc in U:
                for (cc, ss_) in ((ca_lo, sa_lo), (ca_hi, sa_hi)):
                    for ctc in (Ctl, Cth):
                        dd = np.where(mono, Uc * cc + ctc, 1.0)
                        for cnc in (Cnl, Cnh):
                            q = (Uc * ss_ + cnc) / dd
                            np.minimum(q_lo, q, out=q_lo)
                            np.maximum(q_hi, q, out=q_hi)
            # interval division (with the progress bound) where monotonicity is not assured
            num_lo = np.minimum(U[0] * sa_lo, U[1] * sa_lo) + Cnl
            num_hi = np.maximum(U[0] * sa_hi, U[1] * sa_hi) + Cnh
            dl = np.maximum(den_lo, dmin)
            dh = np.maximum(den_hi, dl)
            q_lo = np.where(mono, q_lo, np.minimum(num_lo / dl, num_lo / dh))
            q_hi = np.where(mono, q_hi, np.maximum(num_hi / dl, num_hi / dh))
            g_lo = np.minimum(f_lo * q_lo, f_hi * q_lo)
            g_hi = np.maximum(f_lo * q_hi, f_hi * q_hi)
            kap_bar = env.r * f_hi / dl
            gabs = np.maximum(np.abs(g_lo), np.abs(g_hi))
            # cells outside the validity of the path coordinates (1 - kappa n <= 0.05) or with
            # non-finite bounds are given up (whole-domain successor: valid, loose)
            invalid = ((f_lo <= 0.05) | ~np.isfinite(g_lo) | ~np.isfinite(g_hi) | ~np.isfinite(kap_bar)
                       | (dlt > max(150.0, 2.5 * h + 100.0)))
            bad_g = (gabs > gm) & ~infeas & ~invalid
            bad_w = (kap_bar * h > w + 1e-12) & ~infeas & ~invalid
            if not (np.any(bad_g) or np.any(bad_w)):
                break
            gm = np.where(bad_g, np.minimum(1.25 * gabs, 1e3), gm)
            w = np.where(bad_w, np.minimum(1.25 * kap_bar * h, 2.0 * math.pi), w)
        # cells whose enclosure did not close, or invalid cells: successor = whole domain
        infeas = infeas & ~invalid
        giveup = ((bad_g | bad_w) | invalid) & ~infeas
        g_lo = np.where(giveup, 0.0, g_lo)
        g_hi = np.where(giveup, 0.0, g_hi)
        kap_bar = np.where(giveup, 0.0, kap_bar)
        a_int = (NN - 0.5 * dn) + h * g_lo
        b_int = (NN + 0.5 * dn) + h * g_hi
        ilo = np.floor((a_int - n_lo) / dn).astype(int)
        ihi = np.floor((b_int - n_lo) / dn - 1e-12).astype(int)
        out_dom = ((ihi < 0) | (ilo > Nn - 1)) & ~giveup
        ilo = np.where(giveup, 0, np.clip(ilo, 0, Nn - 1))
        ihi = np.where(giveup, Nn - 1, np.clip(ihi, 0, Nn - 1))
        hpsi = np.where(giveup, Np, np.ceil(kap_bar * h / dps - 1e-12)).astype(int)
        stats = dict(fallback=float(np.mean(~mono & ~infeas)), giveup=float(np.mean(giveup)), iters=it + 1,
                     infeas=float(np.mean(infeas)), out_dom=float(np.mean(out_dom)))
        return ilo, ihi, hpsi, infeas | out_dom, stats

    # ---- backward recursion
    cbar = {}
    Vn = None
    fb_frac, gu_frac = [], []
    maxV, kept, st_list = [], {}, []
    t_cl = t_tr = 0.0
    for k in range(K, -1, -1):
        t0 = time.time()
        cb = clearance(k)
        t_cl += time.time() - t0
        feas = feasible_mask(k)
        if k == K:
            V = np.where(feas, cb if cb is not None else 1e6, NEG)
        else:
            t1 = time.time()
            ilo, ihi, hpsi, infeas, st_ = transition(k)
            t_tr += time.time() - t1
            fb_frac.append(st_["fallback"])
            gu_frac.append(st_["giveup"])
            st_list.append(dict(k=int(k), s=float(stages[k]), **st_))
            # step 1: max over the heading range (per class of half-widths), step 2: over n
            sp_psi = _SparseMax(Vn, axis=1)
            hcl = np.unique(hpsi[~infeas]) if np.any(~infeas) else np.array([0])
            if len(hcl) > max_classes:
                qs = np.unique(np.quantile(hcl, np.linspace(0, 1, max_classes + 1)[1:], method="higher"))
                hcl = qs.astype(int)
            V = np.full(NN.shape, NEG)
            jj = np.arange(Np)
            ii_all = np.arange(Nn)
            for hc in hcl:
                cls = (hpsi <= hc) & (hpsi > (hcl[hcl < hc].max() if np.any(hcl < hc) else -1)) & ~infeas
                if not np.any(cls):
                    continue
                lo = np.clip(jj - hc, 0, Np - 1)
                hi = np.clip(jj + hc, 0, Np - 1)
                # query along psi for every (i, j), then along n per cell of the class
                LO = np.broadcast_to(lo[None, :], Vn.shape)
                HI = np.broadcast_to(hi[None, :], Vn.shape)
                II = np.broadcast_to(ii_all[:, None], Vn.shape)
                M1 = sp_psi.query(LO, HI, II)
                sp_n = _SparseMax(M1, axis=0)
                ci, cj = np.nonzero(cls)
                V[ci, cj] = sp_n.query(ilo[ci, cj], ihi[ci, cj], cj)
            if cb is not None:
                V = np.minimum(V, cb)
            V = np.where(feas, V, NEG)
        Vn = V
        maxV.append(float(np.max(V)))
        if keep:
            kept[k] = V.copy()
        if verbose and (k % 20 == 0 or k == K):
            print(f"  stage {k}/{K} s={stages[k]:.0f} max V={np.max(V):.2f}")
    m_hi = float(Vn[i0, j0])
    extra = {}
    if keep:
        extra = dict(stage_stats=st_list[::-1], V=kept, stages=stages, n_lo=n_lo, dn=dn, p_lo=p_lo, dps=dps, Nn=Nn, Np=Np, i0=i0, j0=j0,
                     bl=bl, br=br, ext=ext, psi_dev=psi_dev)
    return dict(extra, m_hi=m_hi, max_V_stage0=float(maxV[-1]) if maxV else None,
                n_dead_stages=int(sum(v <= NEG / 2 for v in maxV)), proven_infeasible=bool(m_hi < 0.0), n_stages=int(K + 1), Nn=int(Nn), Np=int(Np),
                rho=rho, infl=float(infl), Lc=float(Lc), fallback_frac=float(np.mean(fb_frac)) if fb_frac else 0.0,
                giveup_frac=float(np.max(gu_frac)) if gu_frac else 0.0,
                giveup_mean=float(np.mean(gu_frac)) if gu_frac else 0.0,
                cpu=time.time() - t_start, cpu_clearance=t_cl, cpu_transition=t_tr, s_p0=float(s_p0), n_p0=float(n_p0),
                envelope=env.as_dict())
