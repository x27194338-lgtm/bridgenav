"""X07: St. Louis measured current field (USGS ADCP 2024, site 34: Poplar Street / MacArthur).

Builds the channel-coordinate field on the IENC sailing line, reports leave-one-transect-out errors
and plots the field with the bridges.
Usage: python x07_stlouis_current.py <repo_root> [<site_dir>]
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from bridgenav.realscene import load_site  # noqa: E402
from bridgenav.pathref import RefPath  # noqa: E402
from bridgenav.currents_adcp import (load_usgs_da_velocity, to_path_frame, ADCPField,  # noqa: E402
                                     leave_one_out)

site_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else \
    ROOT / "data/usgs_stl_2024/site34/site-34_MississippiRiver_I-55_2024-05"
cell = ROOT / "data/ienc/U37UM155/x/ENC_ROOT/U37UM155/U37UM155.000"
site = load_site(str(cell), 38.6220, -90.1800, half_m=1700.0, name="StLouis")
sl = site.sailing_line[::-1] if site.sailing_line[0, 0] < site.sailing_line[-1, 0] else site.sailing_line
path = RefPath(sl, ds=2.0, smooth_m=60.0)
csv = next(site_dir.glob("*DA-velocity.csv"))
x, y, vx, vy = load_usgs_da_velocity(csv, site.E0, site.N0)
s, n, vt, vn = to_path_frame(path, x, y, vx, vy)
print(f"ADCP samples {len(x)}; s range {s.min():.0f}..{s.max():.0f} m; n range {n.min():.0f}..{n.max():.0f} m")
print(f"along-path speed: mean {vt.mean():.2f}, max {vt.max():.2f} m/s; cross-path: mean {vn.mean():.3f}, "
      f"|max| {np.abs(vn).max():.2f} m/s")
loo = leave_one_out(path, s, n, vt, vn)
for r in loo:
    print(f"  LOO transect at s={r['s']:7.1f}: RMSE along {r['rmse_t']:.3f} m/s, cross {r['rmse_n']:.3f} m/s "
          f"({r['n_pts']} pts)")
f = ADCPField(path, s, n, vt, vn)
print("transect centres (s):", [round(t[0]) for t in f.transects])
G, (xg, yg, VX, VY) = f.rasterise((sl[:, 0].min() - 50, sl[:, 0].max() + 50),
                                 (sl[:, 1].min() - 400, sl[:, 1].max() + 400), h=10.0)
out = ROOT / "results/x07"
out.mkdir(parents=True, exist_ok=True)
np.savez(out / "stl_field_2024.npz", xg=xg, yg=yg, VX=VX, VY=VY, E0=site.E0, N0=site.N0)
json.dump(dict(loo=loo, n_samples=int(len(x))), open(out / "stl_field_2024_loo.json", "w"), indent=1)

fig, ax = plt.subplots(figsize=(7, 9))
L = site.land
for g in ([L] if L.geom_type == "Polygon" else list(L.geoms)):
    xy = np.array(g.exterior.coords)
    ax.fill(xy[:, 1], xy[:, 0], color="#e8dcc0", ec="#a08a5a", lw=0.5)
for P in site.piers:
    ax.fill(P[:, 1], P[:, 0], color="crimson")
sp = np.hypot(VX, VY)
YY, XX = np.meshgrid(yg, xg)
cs = ax.contourf(YY, XX, sp, levels=np.linspace(0, 2.4, 13), cmap="Blues", alpha=0.8)
plt.colorbar(cs, ax=ax, label="|V| (m/s)")
st = 8
ax.quiver(YY[::st, ::st], XX[::st, ::st], VY[::st, ::st], VX[::st, ::st], scale=40, width=0.002)
ax.plot(y, x, "r.", ms=1)
ax.plot(path.y, path.x, "k--", lw=0.8)
ax.set_xlim(yg[0], yg[-1])
ax.set_ylim(xg[0], xg[-1])
ax.set_aspect("equal")
ax.set_title("St. Louis: ADCP-based field (USGS May 2024), IENC piers")
fig.savefig(out / "stl_field_2024.png", dpi=130, bbox_inches="tight")
print("saved", out)
