"""E03: first end-to-end test of the passage planner on a synthetic misaligned two-bridge scene."""
import math
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).absolute().parents[2] / "src"))
from bridgenav.vessels import gms  # noqa: E402
from bridgenav.scenes import two_bridge_scene  # noqa: E402
from bridgenav.currents import PathAligned  # noqa: E402
from bridgenav.planner import Scenario, PassagePlanner  # noqa: E402

D, off, Vc, direction, oblique = [float(a) for a in sys.argv[1:6]] if len(sys.argv) > 5 else \
    (400.0, 60.0, 1.5, 1.0, 0.0)
out = sys.argv[6] if len(sys.argv) > 6 else "results/e03_demo.png"
ves = gms(depth=10.0)
path, piers, openings = two_bridge_scene(D=D, offset=off, width1=120, width2=120, s_b1=1500,
                                         total=1500 + D + 900)
cur = PathAligned(Vc, theta0=0.0, oblique_deg=oblique, downstream=int(direction)) if Vc > 0 else None
sc = Scenario(vessel=ves, path=path, piers=piers, current=cur, openings=openings,
              bank_left=lambda s: -300.0, bank_right=lambda s: 300.0, s0=0.0)
pl = PassagePlanner(sc, ds=10.0, nsub=2)
x0 = np.array([0.0, 0.0, ves.U0, 0.0, 0.0, 0.0, 0.0])
print(f"N={pl.N}, active (interval, pier) pairs={len(pl.pairs)}")
t0 = time.time()
r1, r2 = pl.solve(x0, print_level=0)
print(f"build+solve wall {time.time() - t0:.1f}s")
for r in (r1, r2):
    if r is not None:
        print(f"stage {r.stage}: status={r.status} ok={r.ok} margin={r.margin:.2f} m, iters={r.n_iter}, "
              f"solve {r.solve_time:.1f}s")
res = r2 if (r2 is not None and r2.ok) else r1
dmin, where = pl.verify(res)
print(f"verified exact min hull-pier distance along plan: {dmin:.2f} m at {where}")
print(f"max |delta| = {math.degrees(np.max(np.abs(res.X[:, 5]))):.1f} deg; "
      f"passage time {res.X[-1, 6]:.0f} s")

fig, ax = plt.subplots(1, 2, figsize=(12, 7), gridspec_kw=dict(width_ratios=[1, 1.3]))
for P in piers:
    ax[0].fill(P[:, 1], P[:, 0], color="crimson")
ax[0].plot(res.xy[:, 1], res.xy[:, 0], "b-", lw=1)
for k in range(0, pl.N + 1, 4):
    H = np.array(pl.hull(res.X[k], res.s[k])).T
    H = np.vstack([H, H[:1]])
    ax[0].plot(H[:, 1], H[:, 0], "k-", lw=0.4, alpha=0.6)
ax[0].set_aspect("equal")
ax[0].set_xlim(-200, 200 + off)
ax[0].set_ylim(1100, 1500 + D + 500)
ax[0].set_xlabel("east (m)")
ax[0].set_ylabel("north (m)")
ax[0].set_title(f"D={D:.0f} m, offset={off:.0f} m, Vc={Vc} m/s ({'down' if direction > 0 else 'up'}bound)"
                f"\nmargin {res.margin:.1f} m (verified {dmin:.1f} m)")
ax[1].plot(res.s, np.degrees(res.X[:, 5]), label="rudder (deg)")
ax[1].plot(res.s, np.degrees(res.X[:, 1]), label="heading (deg)")
ax[1].plot(res.s, res.X[:, 0] / 10, label="offset n/10 (m)")
for o in openings:
    ax[1].axvline(o[0], color="crimson", lw=0.8)
ax[1].legend()
ax[1].set_xlabel("s (m)")
fig.savefig(out, dpi=120, bbox_inches="tight")
print("saved", out)
