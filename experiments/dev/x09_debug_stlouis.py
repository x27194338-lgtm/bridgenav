"""X09: debug the St. Louis scene (obstacles, sailing-line run, planner start)."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import Polygon

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from bridgenav.site_stlouis import build_stlouis  # noqa: E402
from bridgenav.vessels import gms  # noqa: E402
from bridgenav.closedloop import simulate, ILOSFollower, hull_xy  # noqa: E402
from bridgenav.planner import PassagePlanner  # noqa: E402

v = gms(depth=10.0)
sc, x0, meta, site = build_stlouis(ROOT, v, direction=1, survey="2024", scale=1.0)
print(meta)
# check obstacles intersecting the sailing line
from shapely.geometry import LineString  # noqa: E402
sl = LineString(np.column_stack(sc.path.to_xy(np.linspace(0, sc.path.length, 2000), 0.0)))
for i, P in enumerate(sc.piers):
    d = Polygon(P).distance(sl)
    if d < 15:
        c = P.mean(0)
        print(f"obstacle {i} near sailing line: dist {d:.1f} m, centre {c.round(0)}, s/n {np.round(sc.path.project(*c), 1)}")
st0 = np.array([*sc.path.to_xy(sc.s0, 0.0), sc.path.eval(sc.s0)[2], v.U0, 0, 0, 0])
r = simulate(v, st0, ILOSFollower(v, sc.path), sc.piers, sc.path, sc.path.length - 5, current=sc.current)
k = int(np.argmin(r.clearance))
print(f"SAIL-ILOS min clearance {r.min_clearance:.2f} at t={r.t[k]:.0f}s pos {r.X[k, :2].round(0)}")
H = Polygon(hull_xy(v, *r.X[k, :3]))
dists = [(H.distance(Polygon(P)), i) for i, P in enumerate(sc.piers)]
print("closest obstacles at that moment:", sorted(dists)[:3])
fig, ax = plt.subplots(figsize=(7, 10))
for i, P in enumerate(sc.piers):
    ax.fill(P[:, 1], P[:, 0], color="crimson" if i < meta["n_piers"] else "orange", alpha=0.8)
ax.plot(sc.path.y, sc.path.x, "k--", lw=0.6)
ax.plot(r.X[:, 1], r.X[:, 0], "b-", lw=0.8)
Hk = hull_xy(v, *r.X[k, :3])
ax.fill(Hk[:, 1], Hk[:, 0], color="blue")
ax.set_aspect("equal")
fig.savefig(ROOT / "results/x09_stl_debug.png", dpi=130, bbox_inches="tight")
# planner start
raise SystemExit  # stop after the sailing-line check
pl = PassagePlanner(sc, ds=15.0)
Xg = pl.initial_guess(x0, crab=False)
print("guess finite:", np.all(np.isfinite(Xg)), "pairs", len(pl.pairs))
ph, cs, gaps = pl._init_separators(Xg)
print("separator init finite:", np.all(np.isfinite(ph)), np.all(np.isfinite(cs)), "min gap", min(gaps))
import casadi as ca  # noqa: E402
f = pl.F(Xg[0], 0.0, pl.s_grid[0], 1.0)
print("F at start finite:", np.all(np.isfinite(np.array(f))))
rt = pl.track(x0, Xg)
print("track:", rt.status)
