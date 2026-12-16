"""Study-area figure: St. Louis harbour bridges (USACE IENC U37UM155) and the measured
depth-averaged currents of the three USGS ADCP surveys at the Poplar Street (I-55) bridge.

Usage: python experiments/v2/fig_site.py --out results/v2/summary
"""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))
import figstyle as fs  # noqa: E402
import bridgenav.site_stlouis as S  # noqa: E402
from bridgenav.vessels import gms  # noqa: E402

S.SURVEYS.setdefault("2016", "data/usgs_stl_2016")
LABELS = {"2016": "May 2016", "2020": "Aug 2020", "2024": "May 2024"}
NAMES_DOWN = ["MLK", "Eads", "Poplar Street", "MacArthur"]


def read_adcp(survey, E0, N0):
    f = sorted((ROOT / S.SURVEYS[survey]).rglob("*DA-velocity.csv"))[0]
    pts = []
    with open(f, newline="") as fh:
        r = csv.reader(fh)
        next(r)
        for row in r:
            if len(row) >= 5 and row[0]:
                E, N, ve, vn = float(row[0]), float(row[1]), float(row[3]) / 100.0, float(row[4]) / 100.0
                pts.append((N - N0, E - E0, vn, ve))     # local x north, y east; velocity north, east
    return np.array(pts)


def draw_base(ax, site, sc, meta, labels=True, west=False):
    from shapely.geometry import MultiPolygon, Polygon
    land = site.land
    geoms = list(land.geoms) if isinstance(land, MultiPolygon) else [land]
    for g in geoms:
        if isinstance(g, Polygon) and not g.is_empty:
            x, y = g.exterior.xy
            ax.fill(np.array(y), np.array(x), color="#efefef", ec=fs.AXIS, lw=0.4, zorder=1)
    for P in site.piers:
        P = np.asarray(P)
        ax.fill(P[:, 1], P[:, 0], color=fs.INK, lw=0, zorder=3)
    sl = site.sailing_line
    ax.plot(sl[:, 1], sl[:, 0], color=fs.INK2, lw=0.9, ls=(0, (6, 4)), zorder=2)
    if labels:
        for name, o in zip(NAMES_DOWN, meta["openings"]):
            x, y = sc.path.to_xy(o[0], 0.5 * (o[1] + o[2]))
            xb, yb = float(np.ravel(x)[0]), float(np.ravel(y)[0])
            if west:
                if name in ("Poplar Street", "MacArthur"):
                    ax.text(yb - 205.0, xb, {"Poplar Street": "P", "MacArthur": "M"}[name], ha="right",
                            va="center", fontsize=7, color=fs.INK, zorder=5, clip_on=True,
                            fontweight="bold")
            else:
                ax.annotate(name, (yb, xb), xytext=(14, 4), textcoords="offset points", fontsize=6.5,
                            color=fs.INK, zorder=5)
    ax.set_aspect("equal")
    ax.grid(False)


def main():
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2/summary")
    a = ap.parse_args()
    fs.setup()
    sc, x0, meta, site = S.build_stlouis(ROOT, gms(), direction=1, survey="2024", scale=1.0)
    fig = plt.figure(figsize=(fs.DOUBLE_IN, 3.6))
    gsp = fig.add_gridspec(1, 4, width_ratios=[1.25, 1, 1, 1], wspace=0.08)
    ax0 = fig.add_subplot(gsp[0])
    draw_base(ax0, site, sc, meta)
    ax0.set_xlabel("east [m]")
    ax0.set_ylabel("north [m]")
    ax0.set_title("(a) St. Louis harbour", color=fs.INK)
    data = {sv: read_adcp(sv, site.E0, site.N0) for sv in ("2016", "2020", "2024")}
    allp = np.vstack(list(data.values()))
    pad = 120.0
    xlo, xhi = allp[:, 0].min() - pad, allp[:, 0].max() + pad
    ylo, yhi = allp[:, 1].min() - pad, allp[:, 1].max() + pad
    ax0.plot([ylo, yhi, yhi, ylo, ylo], [xlo, xlo, xhi, xhi, xlo], color=fs.INK, lw=0.6, zorder=4)
    levels = [0.0, 0.5, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.6]
    cmap, norm = fs.sequential_cmap(levels)
    for k, sv in enumerate(("2016", "2020", "2024")):
        ax = fig.add_subplot(gsp[k + 1])
        draw_base(ax, site, sc, meta, labels=(k == 0), west=True)
        P = data[sv][::9]
        spd = np.hypot(P[:, 2], P[:, 3])
        q = ax.quiver(P[:, 1], P[:, 0], P[:, 3], P[:, 2], spd, cmap=cmap, norm=norm, scale=22, width=0.008,
                      headwidth=3.2, headlength=3.8, zorder=4)
        ax.set_xlim(ylo, yhi)
        ax.set_ylim(xlo, xhi)
        ax.set_yticklabels([])
        ax.set_xlabel("east [m]")
        mean_spd = float(np.median(np.hypot(data[sv][:, 2], data[sv][:, 3])))
        ax.set_title(f"({'bcd'[k]}) {LABELS[sv]}", color=fs.INK)
        ax.text(0.97, 0.03, f"median {mean_spd:.2f} m/s", transform=ax.transAxes, ha="right", va="bottom",
                fontsize=6.5, color=fs.INK, bbox=dict(fc=fs.SURFACE, ec="none", pad=1.0))
    cb = fig.colorbar(q, ax=fig.axes, fraction=0.02, pad=0.01, ticks=levels)
    cb.set_label("depth-averaged speed [m/s]", color=fs.INK2)
    cb.ax.tick_params(labelsize=6.5)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig_site.{ext}")
    print("wrote", out / "fig_site.pdf")


if __name__ == "__main__":
    main()
