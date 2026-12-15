"""X03: plot IENC geometry of a bridge site in a local metric frame (UTM)."""
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pyogrio

warnings.filterwarnings("ignore")
path, lat0, lon0, rad, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
bbox = (lon0 - rad, lat0 - rad, lon0 + rad, lat0 + rad)
names = [l[0] for l in pyogrio.list_layers(path)]


def rd(layer):
    if layer not in names:
        return None
    df = pyogrio.read_dataframe(path, layer=layer, bbox=bbox)
    if len(df) == 0:
        return None
    return df.to_crs(df.estimate_utm_crs())


fig, ax = plt.subplots(figsize=(10, 10))
crs = None
for lyr, kw in [("DEPARE", dict(color="#cfe6f7", edgecolor="none")),
                ("LNDARE", dict(color="#e8dcc0", edgecolor="#a08a5a", lw=0.5)),
                ("bridge", dict(facecolor="none", edgecolor="k", lw=0.8)),
                ("PYLONS", dict(color="crimson", edgecolor="crimson")),
                ("SLCONS", dict(facecolor="none", edgecolor="gray", lw=0.6)),
                ("COALNE", dict(color="saddlebrown", lw=0.6)),
                ("RECTRC", dict(color="tab:blue", lw=1.5, ls="--"))]:
    df = rd(lyr)
    if df is None:
        continue
    if crs is None:
        crs = df.crs
    df = df.to_crs(crs)
    df.plot(ax=ax, **kw)
    if lyr == "bridge":
        for _, r in df.iterrows():
            c = r.geometry.centroid
            lab = (r.get("INFORM") or "")[:9]
            if r.get("HORCLR") == r.get("HORCLR") and r.get("HORCLR") is not None:
                lab += f"\n{r['HORCLR']:.0f} m"
            ax.annotate(lab, (c.x, c.y), fontsize=6, ha="center")
br = rd("bridge").to_crs(crs)
c = br.unary_union.centroid
hw = float(sys.argv[6]) if len(sys.argv) > 6 else 1500.0
ax.set_xlim(c.x - hw, c.x + hw)
ax.set_ylim(c.y - hw, c.y + hw)
ax.set_aspect("equal")
ax.set_title(f"{path.split('/')[-1]}  ({crs})")
fig.savefig(out, dpi=140, bbox_inches="tight")
print("saved", out, crs)
