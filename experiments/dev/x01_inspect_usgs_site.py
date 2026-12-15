"""X01: inspect a USGS bridge survey (bathymetry + depth-averaged ADCP velocity)."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

site_dir = Path(sys.argv[1])
out = Path(sys.argv[2])
bathy = next(site_dir.glob("*CUBE-uncert.csv"))
vel = next(site_dir.glob("*DA-velocity.csv"))
B = pd.read_csv(bathy)
V = pd.read_csv(vel)
V.columns = ["E", "N", "dist", "ve", "vn", "mag", "dir"]
print(f"bathymetry points: {len(B):,}; Z range {B.Z.min():.1f}..{B.Z.max():.1f} m")
print(f"velocity points: {len(V):,}; |V| {V.mag.min():.0f}..{V.mag.max():.0f} cm/s; "
      f"mean dir {np.degrees(np.arctan2(V.ve.mean(), V.vn.mean())) % 360:.1f} deg")
e0, n0 = B.X.min(), B.Y.min()
sub = B.sample(min(len(B), 400000), random_state=0)
fig, ax = plt.subplots(figsize=(9, 9))
sc = ax.scatter(sub.X - e0, sub.Y - n0, c=sub.Z, s=0.3, cmap="viridis", rasterized=True)
plt.colorbar(sc, ax=ax, label="bed elevation Z (m)")
st = V.iloc[::3]
ax.quiver(st.E - e0, st.N - n0, st.ve / 100, st.vn / 100, st.mag / 100, cmap="autumn",
          scale=40, width=0.002)
ax.set_aspect("equal")
ax.set_xlabel(f"Easting - {e0:.0f} (m)")
ax.set_ylabel(f"Northing - {n0:.0f} (m)")
ax.set_title(site_dir.name)
fig.savefig(out, dpi=130, bbox_inches="tight")
print("saved", out)
