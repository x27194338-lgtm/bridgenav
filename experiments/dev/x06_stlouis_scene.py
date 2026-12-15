"""X06: build the St. Louis downtown bridge scene from IENC and plot it in the local frame."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).absolute().parents[2] / "src"))
from bridgenav.realscene import load_site, bank_offsets, openings_along  # noqa: E402
from bridgenav.pathref import RefPath  # noqa: E402

cell = "data/ienc/U37UM155/x/ENC_ROOT/U37UM155/U37UM155.000"
site = load_site(cell, 38.6220, -90.1800, half_m=1700.0, name="StLouis")
print(f"piers {len(site.piers)}, spans {len(site.spans)}, sailing line pts {len(site.sailing_line)}")
sl = site.sailing_line
if sl[0, 0] < sl[-1, 0]:   # make it run north -> south (downbound)
    sl = sl[::-1]
path = RefPath(sl, ds=2.0, smooth_m=60.0)
ops = openings_along(path, site.spans)
for (s, nl, nr, sp) in ops:
    print(f"opening at s={s:7.1f} m: n=[{nl:7.1f}, {nr:7.1f}] width {nr - nl:6.1f} m "
          f"(HORCLR {sp['horclr']}) {sp['inform'][:40]}")
sg = np.arange(0, path.length, 10.0)
bl, br = bank_offsets(path, site.land, sg)
print(f"path length {path.length:.0f} m; bank offsets left {bl.min():.0f}..{bl.max():.0f}, "
      f"right {br.min():.0f}..{br.max():.0f}")

fig, ax = plt.subplots(figsize=(8, 11))
L = site.land
geoms = [L] if L.geom_type == "Polygon" else list(L.geoms)
for g in geoms:
    xy = np.array(g.exterior.coords)
    ax.fill(xy[:, 1], xy[:, 0], color="#e8dcc0", ec="#a08a5a", lw=0.5)
for sp in site.spans:
    if sp["poly"].geom_type == "Polygon":
        xy = np.array(sp["poly"].exterior.coords)
        ax.plot(xy[:, 1], xy[:, 0], "k-", lw=0.6)
for P in site.piers:
    ax.fill(P[:, 1], P[:, 0], color="crimson")
ax.plot(path.y, path.x, "b--", lw=1)
xl, xr = path.to_xy(sg, bl)
ax.plot(xr, xl, "g:", lw=0.8)
xl, xr = path.to_xy(sg, br)
ax.plot(xr, xl, "g:", lw=0.8)
for (s, nl, nr, sp) in ops:
    for nn in (nl, nr):
        px, py = path.to_xy(s, nn)
        ax.plot(py, px, "bo", ms=3)
ax.set_aspect("equal")
ax.set_xlabel("east (m)")
ax.set_ylabel("north (m)")
ax.set_title("St. Louis downtown bridges (IENC U37UM155), local frame")
fig.savefig("results/x06_stlouis_scene.png", dpi=130, bbox_inches="tight")
np.savez("results/x06_stlouis_scene.npz", E0=site.E0, N0=site.N0, sl=sl)
print("saved")
