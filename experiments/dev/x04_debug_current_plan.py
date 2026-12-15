"""X04: debug the current-aware plan: dynamic consistency and initialisation sensitivity."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).absolute().parents[2] / "src"))
from bridgenav.vessels import gms  # noqa: E402
from bridgenav.scenes import two_bridge_scene  # noqa: E402
from bridgenav.currents import PathAligned  # noqa: E402
from bridgenav.planner import Scenario, PassagePlanner  # noqa: E402
from bridgenav.closedloop import rk4  # noqa: E402

Vc, direction, oblique, D, off, width = 1.5, 1, 15.0, 400.0, 60.0, 70.0
ves = gms(depth=10.0)
s_b1 = 1200.0
total = s_b1 + D + 700.0
path, piers, openings = two_bridge_scene(D=D, offset=off, width1=width, width2=width, s_b1=s_b1, total=total)
zone = (s_b1 + D / 2, D / 2 + 250.0)
cur = PathAligned(Vc, theta0=0.0, oblique_deg=oblique, downstream=direction, oblique_zone=zone)
banks = dict(bank_left=lambda s: -250.0, bank_right=lambda s: 250.0 + off)
x0 = np.array([0.0, 0.0, ves.U0, 0.0, 0.0, 0.0, 0.0])

sc = Scenario(vessel=ves, path=path, piers=piers, current=cur, openings=openings, **banks)
pl = PassagePlanner(sc, ds=10.0)
scb = Scenario(vessel=ves, path=path, piers=piers, current=None, openings=openings, **banks)
plb = PassagePlanner(scb, ds=10.0)

# (a) consistency: integrate the planner's spatial model vs the time-domain simulator, same rudder
#     profile delta(t) taken from a simple sinusoidal command, with the current
sg = pl.s_grid
Xs = np.zeros((pl.N + 1, 7))
Xs[0] = x0
W = np.zeros(pl.N)
for k in range(pl.N):
    W[k] = math.radians(1.0) * math.sin(2 * math.pi * sg[k] / 800.0)
    Xs[k + 1] = np.array(pl.F(Xs[k], W[k], sg[k])).ravel()
# time domain: rudder angle as function of time from the spatial solution
t_s = Xs[:, 6]
d_s = Xs[:, 5]
st = np.array([0.0, 0.0, 0.0, ves.U0, 0.0, 0.0, 0.0])
dt = 0.25
pos_err = []
t = 0.0
k = 0
while t < t_s[-1] - 1:
    dcmd = float(np.interp(t + 1.0, t_s, d_s))  # small lead to follow the servo
    st = rk4(ves, st, dcmd, dt, cur)
    t += dt
    # compare with spatial solution at the same time
    xs = np.interp(t, t_s, [float(pl.pos(Xs[i], sg[i])[0]) for i in range(pl.N + 1)]) if k == 0 else None
    k += 1
xy_plan = np.array([np.array(pl.pos(Xs[i], sg[i])).ravel() for i in range(pl.N + 1)])
x_end_plan = xy_plan[-1]
print(f"spatial model end position {x_end_plan}, time {t_s[-1]:.1f} s, heading "
      f"{math.degrees(Xs[-1, 1]):.2f}; time-domain end position {st[:2]}, heading "
      f"{math.degrees(st[2]):.2f}")

# (b) initialisation sensitivity
r1, _ = pl.solve(x0, two_stage=False)
print(f"current-aware, default init: margin {r1.margin:.2f} [{r1.status}] iters {r1.n_iter}")
b1, _ = plb.solve(x0, two_stage=False)
print(f"blind: margin {b1.margin:.2f}")
r1b, _ = pl.solve(x0, X_guess=b1.X, two_stage=False)
print(f"current-aware, init from blind plan: margin {r1b.margin:.2f} [{r1b.status}] iters {r1b.n_iter}")
# init: zero-current guess but with crab-free headings
Xg = pl.initial_guess(x0)
Xg_nocrab = plb.initial_guess(x0)
r1c, _ = pl.solve(x0, X_guess=Xg_nocrab, two_stage=False)
print(f"current-aware, init from blind guess (no crab): margin {r1c.margin:.2f} [{r1c.status}]")
print("guess heading range (deg):", np.degrees(Xg[:, 1]).min(), np.degrees(Xg[:, 1]).max())
