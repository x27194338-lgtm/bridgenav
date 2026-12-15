"""X08: debug the joint plan with bridge closures (smoke case)."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).absolute().parents[2] / "src"))
from bridgenav.experiment import build_synthetic  # noqa: E402
from bridgenav.planner import PassagePlanner  # noqa: E402

c = dict(vessel="gms", D_L=3.0, off_L=0.5, width_B=5.0, Vc=1.5, direction=1, oblique_deg=15.0,
         approach_L=6.0, exit_L=4.0)
sc, x0, meta = build_synthetic(c)
pl = PassagePlanner(sc, ds=15.0)
Xg = pl.initial_guess(x0, crab=False)
ph, cs, gaps = pl._init_separators(Xg)
gaps = np.array(gaps)
worst = np.argsort(gaps)[:8]
print("most negative initial gaps:")
for i in worst:
    k, j = pl.pairs[i]
    P = sc.piers[j]
    print(f"  pair k={k} (s={pl.s_grid[k]:.0f}) obstacle {j} centre {P.mean(0).round(1)} size "
          f"{(P.max(0) - P.min(0)).round(1)} gap {gaps[i]:.1f}")
rt = pl.track(x0, Xg); print(f"track: status {rt.status}"); r1, _ = pl.solve(x0, X_guess=rt.X, two_stage=False)
print(f"stage 1: {r1.margin:.2f} [{r1.status}]")
fig, ax = plt.subplots(figsize=(7, 9))
for P in sc.piers:
    ax.fill(P[:, 1], P[:, 0], color="crimson", alpha=0.7)
for X, col, lab in ((Xg, "g", "guess"), (r1.X, "b", "stage 1")):
    xy = np.array([np.array(pl.pos(X[k], pl.s_grid[k])).ravel() for k in range(pl.N + 1)])
    ax.plot(xy[:, 1], xy[:, 0], col, label=lab)
    for k in range(0, pl.N + 1, 3):
        H = np.array(pl.hull(X[k], pl.s_grid[k])).T
        H = np.vstack([H, H[:1]])
        ax.plot(H[:, 1], H[:, 0], col, lw=0.4)
ax.set_aspect("equal")
ax.set_xlim(-150, 200)
ax.set_ylim(meta["s_b1"] - 300, meta["s_b2"] + 300)
ax.legend()
fig.savefig("results/x08_debug.png", dpi=120, bbox_inches="tight")
