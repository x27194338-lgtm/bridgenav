"""Receding-horizon kinodynamic planners (current-aware NMPC-type baselines and full-horizon mode).

At every replanning instant the passage OCP is solved over the window [s_now, s_now + H] from the
measured state (stage 1 max-min margin + stage 2 smoothing) and the plan is tracked by the spatial
TV-LQR until the next replanning. The receding-horizon planner uses EXACTLY the machinery of the
full-passage planner (same ship model, same nominal current, exact hull and swept separation, same
rudder reserve, same tracker); only the look-ahead H differs:

  * RH-<k>L : H = k ship lengths (myopic NMPC with exact hull constraints, e.g., Moser et al. 2023;
              Helling & Meurer 2023). Openings within reach of the bow beyond the window end are
              included (the planner sees every pier its hull could touch inside the window).
  * OURS-RH : H = infinity (shrinking horizon to the end of the passage): our planner deployed with
              replanning. Comparing RH-<k>L with OURS-RH isolates the effect of the horizon, since
              everything else is identical.
  * BLIND-RH: OURS-RH with a current-blind model (replanning compensates for the current only
              through feedback).

Each window is warm-started from the previous plan shifted to the new window plus geometric
starts; the best stage-1 margin is kept. As in practical NMPC, the stage-2 (minimum-effort) solve
also tracks the charted guide line through the opening centres (small weight; stage 2 cannot give
up more than 0.5 m of the stage-1 clearance), so that windows without obstacles do not let the ship
drift away from the channel axis (observed at St. Louis without this term). Every window ends in the same terminal heading set as
the full-passage plan (within 15 deg of the path direction; a looser 30 deg set let windows end
heading towards a bank that narrows beyond the horizon, a myopic dead end at St. Louis). Every replan is logged (window, openings seen, solver
status, predicted margin, CPU time); if no start converges, the previous plan is kept (fallback).
A replanning is also triggered whenever the ship approaches the end of its current plan; if no
plan covers the ship (replanning keeps failing), it follows the reference path with ILOS until a
plan is found (logged as fallback steps).
"""
from __future__ import annotations

from dataclasses import replace
import math
import time
import numpy as np

from .planner import Scenario, PassagePlanner, T_SCALE
from .closedloop import PlanTracker


def _guide_offsets(sc, ds=2.0):
    """Chart guide: lateral offset of a smoothed polyline through the centres of all openings of
    the passage (what a navigator knows from the chart; no dynamics). Returns (s, n) arrays."""
    from scipy.ndimage import gaussian_filter1d
    L = sc.vessel.L
    s = np.arange(0.0, sc.path.length + ds, ds)
    ops = sorted(sc.openings, key=lambda o: o[0])
    if not ops:
        return s, np.zeros_like(s)
    ps = [0.0] + [o[0] for o in ops] + [sc.path.length]
    pn = [0.0] + [0.5 * (o[1] + o[2]) for o in ops] + [0.5 * (ops[-1][1] + ops[-1][2])]
    n = gaussian_filter1d(np.interp(s, ps, pn), max(0.5 * L / ds, 1.0), mode="nearest")
    return s, n


class RecedingHorizon:
    def __init__(self, sc: Scenario, horizon: float, replan_every: float = 150.0, ds: float = 15.0,
                 kinds=("geo", "geo_crab"), terminal_heading_tol_deg=15.0, final_heading_tol_deg=15.0,
                 s_final=None, max_iter=600, planner_kw=None, plan_scenario: Scenario | None = None,
                 w_track=0.05):
        self.base = sc                                  # geometry / path used for projection
        self.plan_sc = plan_scenario or sc              # scenario seen by the planner (e.g. blind)
        self.H = horizon
        self.every = replan_every
        self.ds = ds
        self.kinds = kinds
        self.term_tol = terminal_heading_tol_deg
        self.final_tol = final_heading_tol_deg
        self.s_final = sc.path.length if s_final is None else s_final
        if sc.s1 is not None:
            self.s_final = min(self.s_final, sc.s1)
        self.max_iter = max_iter
        self.planner_kw = planner_kw or {}
        self.tracker = None
        self.prev = None          # (s grid, X) of the previous plan
        self.s_last = None        # arc length of the last successful replanning
        self.s_try = None         # arc length of the last replanning attempt
        self.s_prev = None
        self.end_margin = max(2.0 * ds, 0.25 * sc.vessel.L)
        self.fallback_ctrl = None  # path follower used only when no valid plan covers the ship
        self.w_track = w_track
        self._guide = _guide_offsets(sc)
        self.log = []

    def _shifted_guess(self, pl, x0):
        """Previous plan interpolated on the new grid; beyond its end, the geometric guess."""
        if self.prev is None:
            return None
        s_old, X_old = self.prev
        Xg = pl.initial_guess(x0, crab=False)
        sg = pl.s_grid
        inside = sg <= s_old[-1]
        for col in range(6):
            Xg[inside, col] = np.interp(sg[inside], s_old, X_old[:, col])
        Xg[0, :6] = x0[:6]
        pl._fill_time(Xg)
        return Xg

    def _replan(self, st, s_now, n_now):
        s0 = s_now
        s1 = self.s_final if not math.isfinite(self.H) else min(s_now + self.H, self.s_final)
        if s1 - s0 < 2 * self.ds:
            return
        final = s1 >= self.s_final - 1e-6
        reach = 0.5 * self.base.vessel.L + 60.0        # openings within reach of the bow
        ops = [o for o in self.base.openings if s0 < o[0] < s1 + reach]
        sc = replace(self.plan_sc, s0=s0, s1=s1, openings=ops)
        pl = PassagePlanner(sc, ds=self.ds, terminal_heading_tol_deg=self.final_tol if final else self.term_tol,
                            **self.planner_kw)
        x, y, psi, u, v, r, d = st
        x0 = np.array([n_now, psi, u, v, r, float(np.clip(d, -pl.delta_plan, pl.delta_plan)), 0.0])
        t0 = time.time()
        extra = {}
        Xw = self._shifted_guess(pl, x0)
        if Xw is not None:
            extra["warm"] = Xw
        n_ref = np.interp(pl.s_grid, *self._guide)
        try:
            b1, b2, tab = pl.solve_multistart(x0, kinds=self.kinds, continuation=False,
                                              max_iter=self.max_iter, extra_guesses=extra,
                                              w_track=self.w_track, n_ref=n_ref)
        except Exception as e:  # noqa: BLE001
            b1, b2, tab = None, None, {"error": (float("nan"), repr(e)[:120], 0.0)}
        plan = b2 if (b2 is not None and b2.ok) else b1
        self.log.append(dict(s0=float(s0), s1=float(s1), final=bool(final), n_open=len(ops),
                             margin=None if b1 is None else float(b1.margin),
                             status=None if b1 is None else b1.status,
                             ok=plan is not None, fallback=plan is None and self.tracker is not None,
                             cpu=time.time() - t0,
                             starts={k: [float(v[0]), str(v[1])] for k, v in tab.items()}))
        if plan is not None:
            self.tracker = PlanTracker(pl, plan)
            self.tracker.s_prev = s_now
            self.prev = (plan.s.copy(), plan.X.copy())
        self.s_last = s_now

    def __call__(self, t, st):
        x, y = st[0], st[1]
        s, n = self.base.path.project(x, y, s_hint=self.s_prev,
                                      window=400.0 if self.s_prev is not None else None)
        self.s_prev = s
        due = self.tracker is None or self.s_last is None or s - self.s_last >= self.every
        if not due and self.prev is not None and s >= self.prev[0][-1] - self.end_margin:
            # the current plan is about to run out (horizon shorter than the replanning period, or
            # a failed replanning): replan now; after a failed attempt retry every half ship length
            # (the ILOS fallback below keeps the ship on the reference path meanwhile)
            last_failed = bool(self.log) and not self.log[-1]["ok"]
            gap = 0.5 * self.base.vessel.L if last_failed else self.ds
            due = self.s_try is None or s - self.s_try >= gap
        if due:
            self.s_try = s
            self._replan(st, s, n)
        if self.tracker is None or (self.prev is not None and s > self.prev[0][-1]):
            # no plan covers the ship (first replanning failed, or the last plan ran out and
            # replanning keeps failing): follow the reference path with ILOS until a plan is found
            if self.fallback_ctrl is None:
                from .closedloop import ILOSFollower
                self.fallback_ctrl = ILOSFollower(self.base.vessel, self.base.path)
            self.n_fallback_steps = getattr(self, "n_fallback_steps", 0) + 1
            return self.fallback_ctrl(t, st)
        return self.tracker(t, st)

    def summary(self):
        """Per-run summary of the replanning log (for aggregation)."""
        lg = self.log
        neg = [e for e in lg if e["margin"] is not None and e["margin"] < 0.0]
        return dict(n_replans=len(lg), n_fail=sum(not e["ok"] for e in lg),
                    n_fallback=sum(e["fallback"] for e in lg),
                    fallback_path_steps=int(getattr(self, "n_fallback_steps", 0)),
                    min_pred_margin=min([e["margin"] for e in lg if e["margin"] is not None], default=None),
                    first_neg_s=neg[0]["s0"] if neg else None, cpu=sum(e["cpu"] for e in lg))
