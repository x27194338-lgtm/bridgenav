"""Closed-loop simulation harness with footprint-exact contact checking."""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import numpy as np

from .mmg import MMGParams, rk4_step, CurrentField
from .geometry import Scene, hull_polygon


@dataclass
class SimResult:
    t: np.ndarray
    X: np.ndarray            # states (N, 8)
    U: np.ndarray            # commands (N, 2)
    clearance: np.ndarray    # min hull-obstacle distance per step [m]
    closest_kind: list
    contact: bool
    t_contact: float | None
    reached: bool
    info: dict = field(default_factory=dict)

    @property
    def min_clearance(self):
        return float(np.min(self.clearance))


def simulate(p: MMGParams, x0, controller, scene: Scene | None, current: CurrentField | None,
             T: float, dt: float = 0.5, goal_fn=None, check_every: int = 1, stop_on_contact=True):
    """Simulate the MMG ship under `controller(t, state) -> (delta_cmd, n_cmd)`.

    goal_fn(state) -> bool ends the run when True (arrival).
    """
    n = int(round(T / dt))
    X = np.zeros((n + 1, 8))
    Ucmd = np.zeros((n + 1, 2))
    clr = np.full(n + 1, np.inf)
    kinds = [""] * (n + 1)
    X[0] = np.asarray(x0, float)
    contact, t_contact, reached = False, None, False
    k_end = n
    for k in range(n + 1):
        s = X[k]
        if scene is not None and k % check_every == 0:
            poly = hull_polygon(s[0], s[1], s[2], p.L, p.B)
            d, i = scene.clearance(poly)
            clr[k] = d
            kinds[k] = scene.kinds[i] if i >= 0 else ""
            if d <= 1e-9 and not contact:
                contact, t_contact = True, k * dt
                if stop_on_contact:
                    k_end = k
                    break
        if goal_fn is not None and goal_fn(s):
            reached = True
            k_end = k
            break
        if k == n:
            break
        u = np.asarray(controller(k * dt, s), float)
        Ucmd[k] = u
        X[k + 1] = rk4_step(p, s, u, dt, current)
    sl = slice(0, k_end + 1)
    return SimResult(t=np.arange(k_end + 1) * dt, X=X[sl], U=Ucmd[sl], clearance=clr[sl],
                     closest_kind=kinds[: k_end + 1], contact=contact, t_contact=t_contact,
                     reached=reached)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


class HeadingPID:
    """Rudder autopilot on heading (or course) error with anti-windup."""

    def __init__(self, kp=2.0, ki=0.0, kd=20.0, delta_max=math.radians(35), dt=0.5):
        self.kp, self.ki, self.kd, self.dmax, self.dt = kp, ki, kd, delta_max, dt
        self.i = 0.0

    def __call__(self, psi_ref, psi, r, r_ref=0.0):
        e = wrap(psi_ref - psi)
        self.i = float(np.clip(self.i + e * self.dt, -0.3, 0.3))
        d = self.kp * e + self.ki * self.i + self.kd * (r_ref - r)
        return float(np.clip(d, -self.dmax, self.dmax))
