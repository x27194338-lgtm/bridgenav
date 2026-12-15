"""X10: diagnose the ILOS track-following baseline on the St. Louis sailing line."""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from bridgenav.site_stlouis import build_stlouis  # noqa: E402
from bridgenav.vessels import gms  # noqa: E402
from bridgenav.closedloop import simulate, ILOSFollower, HeadingAutopilot, identify_nomoto  # noqa: E402

v = gms(depth=10.0)
K, T = identify_nomoto(v)
ap = HeadingAutopilot(v)
print(f"Nomoto K={K:.4f} 1/s, T={T:.1f} s -> kp={ap.kp:.2f}, kd={ap.kd:.1f}, ki={ap.ki:.4f}")
for scale in (0.0, 1.0):
    sc, x0, meta, site = build_stlouis(ROOT, v, direction=1, survey="2024", scale=scale if scale > 0 else 1.0)
    cur = sc.current if scale > 0 else None
    for Delta_L, sigma in ((2.0, 0.4), (1.0, 0.4), (1.5, 1.0)):
        st0 = np.array([*sc.path.to_xy(sc.s0, 0.0), sc.path.eval(sc.s0)[2], v.U0, 0, 0, 0])
        fol = ILOSFollower(v, sc.path, Delta=Delta_L * v.L, sigma=sigma)
        r = simulate(v, st0, fol, sc.piers, sc.path, sc.path.length - 5, current=cur)
        e = np.array([sc.path.project(x, y)[1] for x, y in r.X[:, :2]])
        print(f"current x{scale}: Delta={Delta_L}L sigma={sigma}: max |cross-track| {np.abs(e).max():6.1f} m, "
              f"RMS {np.sqrt(np.mean(e**2)):5.1f} m, min clearance {r.min_clearance:6.1f} m, "
              f"max rudder {np.degrees(np.abs(r.X[:, 6]).max()):4.1f} deg")
