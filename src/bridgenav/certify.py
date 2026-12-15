"""A-posteriori certificate of a planned passage (constructive proof of feasibility).

The NLP solution itself is NOT a proof: its dynamics are an RK4 discretisation in arc length, its
separation constraints are enforced at interval ends only, and IPOPT may stop at an infeasible or
inaccurate point. A plan is CERTIFIED when an admissible trajectory of the exact model built from
it keeps a positive clearance. Two constructions of that trajectory are available:

  mode="closed" (default, the certificate): the plan's feed-forward plus the spatial TV-LQR
     feedback, sampled at 10 Hz, its command clipped to the planning rudder limit delta_plan,
     acting through a near-ideal rate-limited rudder (first-order actuator with 0.2 s time constant
     and the rudder-rate limit, i.e. the input class of the planning model; the Monte Carlo runs use
     the real steering gear); the ship model is integrated with RK4 (2 steps per control period). The
     rudder signal produced is an admissible input (|delta| <= delta_plan, |d delta/dt| <=
     rate_max), so the trajectory proves feasibility exactly as an open-loop input would; unlike
     an open-loop replay it is numerically well conditioned over long passages. An identical run
     with 4 integration steps per control period gives the integration-error estimate e_int.
  mode="open": replay of the planned rudder schedule delta(t) (piecewise linear in time) without
     feedback, integrated with DOP853 (rtol = atol = 1e-9; second run at 1e-7 for e_int). Exact
     test of the plan's own prediction; on long passages in strong shear the open-loop ship
     dynamics are unstable and the replay diverges (e.g. St. Louis upbound), so it is reported as
     a diagnostic only.

Then, for either trajectory:
  Clearance. The signed distance between the hull footprint (L x B rectangle, which contains the
     real hull) and every obstacle is evaluated exactly (sdist.py) at the samples. Between samples,
     sd(t) is Lipschitz with constant Lam <= |V_g| + rho_max |r| (speed of the fastest hull point),
     so  min_[t_i, t_i+1] sd >= (sd_i + sd_i+1 - Lam dt) / 2, with Lam = max of the two end values
     + a_bar dt (a_bar = 1 m/s^2, an order of magnitude above any hull-point acceleration of these
     ships); intervals that may hold the minimum are refined 10x.
  Banks/land: the same continuous-time bound for the hull's distance to land (exact polygons when
     the scenario provides them, otherwise the bank lines in path coordinates).
  Progress: the midship point reaches the end of the passage.

certified  <=>  end reached, input limits respected, clearance_lb - e_int > 0, bank_lb - e_int > 0.
The certified value m_lo = clearance_lb - e_int is a rigorous lower bound (up to e_int) of the
max-min clearance of the nominal problem; an UPPER bound (and hence proofs of infeasibility) is
computed separately from a kinematic relaxation (bounds.py).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
import math
import numpy as np
from scipy.integrate import solve_ivp

from .closedloop import rhs, rk4, PlanTracker
from .sdist import signed_distance, body_to_world

_SENTINEL = object()


@dataclass
class Certificate:
    certified: bool
    reason: str
    clearance_lb: float          # continuous-time lower bound of min signed distance to obstacles
    clearance_sampled: float     # min over samples
    lip_corr: float              # max Lipschitz correction applied (m)
    bank_lb: float               # continuous-time lower bound of the distance to banks/land
    integ_err: float             # position difference between the two integration accuracies (m)
    max_rudder_deg: float
    max_rate_deg_s: float
    reached: bool
    t_end: float
    plan_dev: float              # max midship distance between plan nodes and the trajectory (m)
    where: list = field(default_factory=list)   # [t, obstacle index] of the minimum
    admissible: bool = False     # input limits respected, end reached, no bank contact
    m_lo: float = -np.inf        # rigorous lower bound of the max-min clearance (if admissible)
    traj: object = None          # (T, Y) samples of the trajectory (not serialised)
    plan_dev_spatial: float = np.nan   # max distance from planned nodes to the trajectory's track
    mode: str = "closed"

    def as_dict(self):
        d = asdict(self)
        d.pop("traj", None)
        return d


def _fail(reason, mode):
    return Certificate(False, reason, -np.inf, -np.inf, 0.0, -np.inf, np.nan, np.nan, np.nan, False,
                       np.nan, np.nan, mode=mode)


# ----------------------------------------------------------------------------- open-loop replay
def _integrate_open(vessel, st0, t_k, d_k, current, depth_fn, path, s_end, rtol, atol, t_ext=120.0):
    """Piecewise integration between rudder break points; returns list of dense solutions."""
    def f(t, y, a, b, ta):
        dl = a + b * (t - ta)
        return rhs(vessel, np.concatenate([y, [dl]]), dl, current, depth_fn)[:6]

    def ev_end(t, y, *args):
        s, _ = path.project(y[0], y[1])
        return s - s_end
    ev_end.terminal = True
    ev_end.direction = 1

    sols, y = [], np.asarray(st0, float)
    for k in range(len(t_k) - 1):
        ta, tb = t_k[k], t_k[k + 1]
        if tb <= ta:
            continue
        b = (d_k[k + 1] - d_k[k]) / (tb - ta)
        sol = solve_ivp(f, (ta, tb), y, method="DOP853", rtol=rtol, atol=atol, dense_output=True,
                        args=(d_k[k], b, ta), events=ev_end)
        sols.append((ta, sol.t[-1], sol.sol, d_k[k], b))
        y = sol.y[:, -1]
        if sol.status == 1:
            return sols, True
    if path.project(y[0], y[1])[0] >= s_end:
        return sols, True
    sol = solve_ivp(f, (t_k[-1], t_k[-1] + t_ext), y, method="DOP853", rtol=rtol, atol=atol,
                    dense_output=True, args=(d_k[-1], 0.0, t_k[-1]), events=ev_end)
    sols.append((t_k[-1], sol.t[-1], sol.sol, d_k[-1], 0.0))
    return sols, sol.status == 1


def _eval_open(sols, ts):
    """States [x, y, psi, u, v, r, delta] at arbitrary times from the dense solutions."""
    starts = np.array([s[0] for s in sols])
    idx = np.clip(np.searchsorted(starts, ts, side="right") - 1, 0, len(sols) - 1)
    out = np.empty((len(ts), 7))
    for i in np.unique(idx):
        m = idx == i
        ta, tb, so, a, b = sols[i]
        out[m, :6] = so(ts[m]).T
        out[m, 6] = a + b * (ts[m] - ta)
    return out


def _sample_open(sols, dt):
    T = []
    for (ta, tb, so, a, b) in sols:
        n = max(int(math.ceil((tb - ta) / dt)), 1)
        ts = np.linspace(ta, tb, n + 1)
        T.append(ts if not T else ts[1:])
    T = np.concatenate(T)
    return T, _eval_open(sols, T)


# ----------------------------------------------------------------------------- closed loop
def _run_closed(planner, plan, current, dt_ctrl, sub, s_end, t_max, t_act=0.2):
    """Planned feed-forward + TV-LQR at 1/dt_ctrl Hz, command clipped to delta_plan, through a
    near-ideal rate-limited rudder actuator (time constant t_act, the vessel's rudder-rate limit),
    i.e. the input class of the planning model; RK4 with `sub` steps per control period."""
    from dataclasses import replace as _replace
    sc = planner.sc
    v = _replace(sc.vessel, p=_replace(sc.vessel.p, T_delta=t_act))
    tracker = PlanTracker(planner, plan)
    px0, py0 = np.array(planner.pos(plan.X[0], plan.s[0])).ravel()
    st = np.array([px0, py0, plan.X[0, 1], plan.X[0, 2], plan.X[0, 3], plan.X[0, 4],
                   float(np.clip(plan.X[0, 5], -planner.delta_plan, planner.delta_plan))])
    h = dt_ctrl / sub
    T, Y, D = [0.0], [st.copy()], []
    t, s_hint, reached = 0.0, None, False
    while t < t_max:
        dcmd = float(np.clip(tracker(t, st), -planner.delta_plan, planner.delta_plan))
        for _ in range(sub):
            st = rk4(v, st, dcmd, h, current, sc.depth)
        t += dt_ctrl
        T.append(t)
        Y.append(st.copy())
        D.append(dcmd)
        s, _ = sc.path.project(st[0], st[1], s_hint=s_hint, window=300.0 if s_hint is not None else None)
        s_hint = s
        if s >= s_end:
            reached = True
            break
        if not np.all(np.isfinite(st)):
            break
    return np.array(T), np.array(Y), np.array(D), reached


# ----------------------------------------------------------------------------- clearance helpers
def _obstacle_sd(sc, Vb, Y, rho, margin):
    H = body_to_world(Vb, Y[:, 0], Y[:, 1], Y[:, 2])
    sd = np.full(len(Y), np.inf)
    arg = np.full(len(Y), -1)
    for j, O in enumerate(sc.piers):
        c = O.mean(axis=0)
        r_o = float(np.max(np.hypot(*(O - c).T)))
        near = np.hypot(Y[:, 0] - c[0], Y[:, 1] - c[1]) <= rho + r_o + margin
        if not np.any(near):
            continue
        dj = signed_distance(H[near], O)
        idx = np.where(near)[0]
        better = dj < sd[idx]
        sd[idx[better]] = dj[better]
        arg[idx[better]] = j
    return sd, arg, H


def _speed_bound(Y, current, rho):
    vg = np.zeros(len(Y))
    for i in range(len(Y)):
        x, y, psi, u, vv, r = Y[i, :6]
        vx, vy = (0.0, 0.0) if current is None else current.velocity(x, y)
        vg[i] = math.hypot(u * math.cos(psi) - vv * math.sin(psi) + vx,
                           u * math.sin(psi) + vv * math.cos(psi) + vy) + rho * abs(r)
    return vg


def _bank_distance(sc, H):
    """Distance of hull polygons (N, h, 2) to land/banks (> 0 in water, <= 0 on land)."""
    if sc.land is not None and not sc.land.is_empty:
        import shapely
        polys = shapely.polygons(np.concatenate([H, H[:, :1]], axis=1))
        d = shapely.distance(polys, sc.land)
        inter = shapely.intersects(polys, sc.land)
        return np.where(inter, -1.0, d)
    if sc.bank_left is None and sc.bank_right is None:
        return np.full(H.shape[0], np.inf)
    path = sc.path
    N, h, _ = H.shape
    pts = H.reshape(-1, 2)
    out = np.full(N * h, np.inf)
    for i, (px, py) in enumerate(pts):
        s, n = path.project(px, py)
        if sc.bank_left is not None:
            out[i] = min(out[i], n - sc.bank_left(s))
        if sc.bank_right is not None:
            out[i] = min(out[i], sc.bank_right(s) - n)
    return out.reshape(N, h).min(axis=1)


# ----------------------------------------------------------------------------- certificate
def certify(planner, plan, current=_SENTINEL, mode="closed", dt=0.2, rtol=1e-9, atol=1e-9,
            check_rtol=1e-7, dt_ctrl=0.1, sub=2, obstacle_margin=150.0, bank=True):
    """Certificate of `plan` (PlanResult) of `planner` (PassagePlanner); see the module docstring.

    current: true current used for the check (default: the planner's scenario current scaled by
    the plan's k_c). Pass the nominal field explicitly to check a current-blind plan in reality.
    """
    sc, v = planner.sc, planner.sc.vessel
    if current is _SENTINEL:
        current = sc.current
        kc = float(getattr(plan, "kc", 1.0))
        if current is not None and abs(kc - 1.0) > 1e-9:
            return _fail(f"plan computed with k_c={kc}", mode)
    if not np.all(np.isfinite(plan.X)):
        return _fail("non-finite plan", mode)
    t_k = np.asarray(plan.t, float)
    d_k = np.asarray(plan.X[:, 5], float)
    if np.any(np.diff(t_k) <= 0):
        return _fail("non-monotone plan time", mode)
    if np.abs(d_k).max() > planner.delta_plan + 1e-3:
        return _fail("rudder limits violated in plan", mode)
    s_end = float(plan.s[-1])
    Vb = v.hull_vertices_body()
    rho = float(np.max(np.hypot(Vb[:, 0], Vb[:, 1])))
    if mode == "open":
        px0, py0 = np.array(planner.pos(plan.X[0], plan.s[0])).ravel()
        st0 = np.array([px0, py0, plan.X[0, 1], plan.X[0, 2], plan.X[0, 3], plan.X[0, 4]])
        sols, reached = _integrate_open(v, st0, t_k, d_k, current, sc.depth, sc.path, s_end, rtol, atol)
        T, Y = _sample_open(sols, dt)
        sols2, _ = _integrate_open(v, st0, t_k, d_k, current, sc.depth, sc.path, s_end, check_rtol, check_rtol)
        Tc = T[T <= sols2[-1][1]][::25]
        Y2 = _eval_open(sols2, Tc)
        Y1 = _eval_open(sols, Tc)
        integ_err = float(np.max(np.hypot(Y2[:, 0] - Y1[:, 0], Y2[:, 1] - Y1[:, 1]))) if len(Tc) else np.nan

        def refine(i, nsub):
            return _eval_open(sols, np.linspace(T[i], T[i + 1], nsub + 1))
    elif mode == "closed":
        t_max = 1.5 * float(t_k[-1]) + 300.0
        T, Y, D, reached = _run_closed(planner, plan, current, dt_ctrl, sub, s_end, t_max)
        T2, Y2, _, _ = _run_closed(planner, plan, current, dt_ctrl, 2 * sub, s_end, t_max)
        m = min(len(T), len(T2))
        integ_err = float(np.max(np.hypot(Y[:m, 0] - Y2[:m, 0], Y[:m, 1] - Y2[:m, 1])))

        from dataclasses import replace as _replace
        v_act = _replace(v, p=_replace(v.p, T_delta=0.2))

        def refine(i, nsub):
            st = Y[i].copy()
            out = [st.copy()]
            for _ in range(nsub):
                st = rk4(v_act, st, D[i], dt_ctrl / nsub, current, sc.depth)
                out.append(st.copy())
            return np.array(out)
    else:
        raise ValueError(mode)
    if not np.all(np.isfinite(Y)):
        return _fail("non-finite trajectory", mode)
    dl = Y[:, 6]
    rates = np.diff(dl) / np.diff(T)
    max_rudder = float(np.degrees(np.abs(dl).max()))
    max_rate = float(np.degrees(np.abs(rates).max())) if len(rates) else 0.0
    rudder_ok = (np.abs(dl).max() <= planner.delta_plan + 1e-6
                 and (len(rates) == 0 or np.abs(rates).max() <= v.delta_rate_max * (1 + 1e-6) + 1e-9))
    # deviation from the plan: at equal time (includes along-track timing) and spatial
    node_xy = plan.xy
    dev, dev_sp = [], []
    for k in range(0, len(t_k), max(1, len(t_k) // 60)):
        if t_k[k] <= T[-1]:
            i = int(np.searchsorted(T, t_k[k]).clip(0, len(T) - 1))
            dev.append(math.hypot(Y[i, 0] - node_xy[k, 0], Y[i, 1] - node_xy[k, 1]))
            w = np.abs(T - t_k[k]) <= 120.0
            dev_sp.append(float(np.min(np.hypot(Y[w, 0] - node_xy[k, 0], Y[w, 1] - node_xy[k, 1]))))
    plan_dev = float(max(dev)) if dev else np.nan
    plan_dev_spatial = float(max(dev_sp)) if dev_sp else np.nan
    # clearance at the samples, continuous-time bound, local refinement near the minimum
    sd, arg, H = _obstacle_sd(sc, Vb, Y, rho, obstacle_margin)
    vg = _speed_bound(Y, current, rho)
    dts = np.diff(T)
    lam = np.maximum(vg[:-1], vg[1:]) + 1.0 * dts
    sdf = np.where(np.isfinite(sd), sd, 1e6)
    lb = 0.5 * (sdf[:-1] + sdf[1:] - lam * dts)
    lip_corr = float(np.max(0.5 * lam * dts)) if len(dts) else 0.0
    if len(lb) and np.any(np.isfinite(sd)):
        cand = np.where(lb < lb.min() + 2.0 * lip_corr + 1e-9)[0][:400]
        nsub = 10
        Ys = np.vstack([refine(i, nsub) for i in cand])
        sds, _, _ = _obstacle_sd(sc, Vb, Ys, rho, obstacle_margin)
        sds = np.where(np.isfinite(sds), sds, 1e6).reshape(len(cand), nsub + 1)
        vgs = _speed_bound(Ys, current, rho).reshape(len(cand), nsub + 1)
        dsub = (dts[cand] / nsub)[:, None]
        lams = np.maximum(vgs[:, :-1], vgs[:, 1:]) + 1.0 * dsub
        lbs = 0.5 * (sds[:, :-1] + sds[:, 1:] - lams * dsub)
        lb[cand] = np.maximum(lb[cand], lbs.min(axis=1))
        i_min = int(np.argmin(lb))
        clearance_lb = float(min(lb[i_min], 1e6))
        where = [float(T[i_min]), int(arg[i_min])]
        lip_corr = float(np.max(0.5 * lams * dsub))
    else:
        clearance_lb, where = np.inf, []
    clearance_sampled = float(np.min(sd)) if len(sd) else np.inf
    bank_lb = np.inf
    if bank:
        bd = _bank_distance(sc, H)
        bank_lb = (float(np.min(0.5 * (bd[:-1] + bd[1:] - lam * dts))) if len(bd) > 1
                   else float(bd.min()))
    reasons = []
    if not reached:
        reasons.append("end not reached")
    if not rudder_ok:
        reasons.append("rudder limits violated")
    if not clearance_lb - integ_err > 0:
        reasons.append("obstacle clearance <= 0")
    if not bank_lb - integ_err > 0:
        reasons.append("bank clearance <= 0")
    ok = not reasons
    admissible = bool(reached and rudder_ok and bank_lb - integ_err > 0)
    m_lo = float(clearance_lb - integ_err) if admissible else -np.inf
    return Certificate(ok, "certified" if ok else "; ".join(reasons), clearance_lb, clearance_sampled,
                       lip_corr, bank_lb, integ_err, max_rudder, max_rate, bool(reached), float(T[-1]),
                       plan_dev, where, admissible, m_lo, (T, Y), plan_dev_spatial, mode)
