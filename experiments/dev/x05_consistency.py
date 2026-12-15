"""X05: dynamic consistency of the spatial planner model and the time-domain simulator.

Integrate the planner's discrete spatial model with a smooth rudder-rate profile, then replay the
resulting rudder angle history delta(t) in the time-domain simulator (ideal steering gear) under
the same non-uniform current. Positions and headings should agree to integration accuracy.
"""
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).absolute().parents[2] / "src"))
from bridgenav.vessels import gms, kvlcc2  # noqa: E402
from bridgenav.pathref import straight_path  # noqa: E402
from bridgenav.currents import PathAligned  # noqa: E402
from bridgenav.planner import Scenario, PassagePlanner  # noqa: E402
from bridgenav.closedloop import rhs  # noqa: E402

for vname, ves in [("GMS", gms(depth=10.0)), ("KVLCC2-200", kvlcc2(200.0, U0=4.0))]:
    path = straight_path(2400.0)
    cur = PathAligned(1.5, theta0=0.0, oblique_deg=15.0, downstream=1, oblique_zone=(1200.0, 450.0))
    sc = Scenario(vessel=ves, path=path, piers=[], current=cur)
    pl = PassagePlanner(sc, ds=10.0, nsub=2)
    sg = pl.s_grid
    X = np.zeros((pl.N + 1, 7))
    X[0] = [0, 0, ves.U0, 0, 0, 0, 0]
    for k in range(pl.N):
        w = math.radians(0.3) * math.cos(2 * math.pi * sg[k] / 700.0)
        X[k + 1] = pl.step(X[k], w, sg[k], 1.0)
    t_s, d_s = X[:, 6] * 100.0, X[:, 5]
    xy = np.array([np.array(pl.pos(X[i], sg[i])).ravel() for i in range(pl.N + 1)])
    # time-domain replay with the rudder angle imposed exactly as delta(t)
    def f6(st6, t):
        full = np.concatenate([st6, [float(np.interp(t, t_s, d_s))]])
        return rhs(ves, full, full[6], cur)[:6]
    st = np.array([0.0, 0.0, 0.0, ves.U0, 0.0, 0.0])
    dt = 0.25
    t = 0.0
    errs = []
    while t < t_s[-1] - dt:
        k1 = f6(st, t)
        k2 = f6(st + dt / 2 * k1, t + dt / 2)
        k3 = f6(st + dt / 2 * k2, t + dt / 2)
        k4 = f6(st + dt * k3, t + dt)
        st = st + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t += dt
        px, py = np.interp(t, t_s, xy[:, 0]), np.interp(t, t_s, xy[:, 1])
        ps = np.interp(t, t_s, X[:, 1])
        errs.append((math.hypot(st[0] - px, st[1] - py), abs(math.degrees(st[2] - ps))))
    errs = np.array(errs)
    print(f"{vname}: replay over {t_s[-1]:.0f} s: max position error {errs[:, 0].max():.2f} m, "
          f"max heading error {errs[:, 1].max():.3f} deg; max |delta| {math.degrees(np.abs(d_s).max()):.1f} deg,"
          f" heading range {math.degrees(X[:, 1].min()):.1f}..{math.degrees(X[:, 1].max()):.1f} deg")
