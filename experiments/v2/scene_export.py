"""Export the data of the 3D scenes and of the hull-occupancy maps (Figures 1 and 4) as plain numeric arrays.

Input: results/v2_local/figdata/passages.npz and policy.npz (made by figdata.py).
Output: results/v2_local/figdata/scene3d.npz, read by the Blender scripts in experiments/v2/blender/ and by
figures_v3.py. Coordinates: X along the reach from the first bridge axis (m), Y to the left (m), as in the
simulation (straight reference path).

Contents
  piers                 (16, 4, 2) pier and closed-span polygons
  meta                  L, B, X of bridge 2, ship speed U
  xg                    common X grid of the resampled passages (2 m)
  {m}_y, {m}_psi        (100, nx) midship lateral position and heading of every passage (m = V1, LQG, RCP)
  {m}_plan              (n, 2) nominal plan (X, Y)
  {m}_contact, {m}_clr  contact flags and minimum clearances
  {m}_occ               hull occupancy: share of passages whose L x B footprint covered each cell (grid ox, oy)
  hero_*                one passage (the first in which V1 touches bridge 2): V1 and RCP poses along it
  sd_*                  closed-form standard deviation of the lateral offset on RCP's plan (policy.npz)
Usage: python experiments/v2/scene_export.py
"""
import sys
from pathlib import Path

import numpy as np
from matplotlib.path import Path as MPath

ROOT = Path(__file__).absolute().parents[2]
FD = ROOT / "results/v2_local/figdata"


def hull_corners(x, y, psi, L, B):
    c, s = np.cos(psi), np.sin(psi)
    loc = np.array([[L / 2, -B / 2], [L / 2, B / 2], [-L / 2, B / 2], [-L / 2, -B / 2]])
    return np.c_[x + c * loc[:, 0] - s * loc[:, 1], y + s * loc[:, 0] + c * loc[:, 1]]


def occupancy(Y, P, xg, ox, oy, L, B, step=2):
    """Share of passages whose hull footprint covered each cell of the grid (ox, oy)."""
    GX, GY = np.meshgrid(ox, oy, indexing="xy")
    pts = np.c_[GX.ravel(), GY.ravel()]
    out = np.zeros(GX.size)
    for y_run, p_run in zip(Y, P):
        cov = np.zeros(GX.size, bool)
        for i in range(0, len(xg), step):
            if not np.isfinite(y_run[i]):
                continue
            C = hull_corners(xg[i], y_run[i], p_run[i], L, B)
            lo, hi = C.min(axis=0) - 1, C.max(axis=0) + 1
            sel = (pts[:, 0] >= lo[0]) & (pts[:, 0] <= hi[0]) & (pts[:, 1] >= lo[1]) & (pts[:, 1] <= hi[1])
            idx = np.where(sel & ~cov)[0]
            if len(idx):
                cov[idx] = MPath(C).contains_points(pts[idx])
        out += cov
    return (out / len(Y)).reshape(GX.shape)


def main():
    d = np.load(FD / "passages.npz", allow_pickle=True)
    pol = np.load(FD / "policy.npz", allow_pickle=True)
    L, B, s1, s2, U = [float(v) for v in d["meta"]]
    xg = np.arange(-6.0 * L, 4.0 * L + 3 * L + 1e-6, 2.0)          # passage from 6L before B1 to 4L after B2
    out = dict(meta=np.array([L, B, s2 - s1, U]), xg=xg)
    out["piers"] = np.array([np.c_[np.asarray(P, float)[:, 0] - s1, np.asarray(P, float)[:, 1]] for P in d["piers"]])
    ox = np.arange(-2.0 * L, 5.0 * L, 1.0)
    oy = np.arange(-60.0, 130.0, 1.0)
    out["ox"], out["oy"] = ox, oy
    for m in ("V1", "LQG", "RCP"):
        Ys, Ps = [], []
        for tr, hd in zip(d[f"{m}_tracks"], d[f"{m}_hdg"]):
            tr = np.asarray(tr, float)
            hd = np.unwrap(np.asarray(hd, float))
            x = tr[:, 0] - s1
            o = np.argsort(x)
            Ys.append(np.interp(xg, x[o], tr[o, 1], left=np.nan, right=np.nan))
            Ps.append(np.interp(xg, x[o], hd[o], left=np.nan, right=np.nan))
        Y, P = np.array(Ys), np.array(Ps)
        out[f"{m}_y"], out[f"{m}_psi"] = Y, P
        pl = np.asarray(d[f"{m}_plan"], float)
        out[f"{m}_plan"] = np.c_[pl[:, 0] - s1, pl[:, 1]]
        out[f"{m}_contact"] = np.asarray(d[f"{m}_contact"], bool)
        out[f"{m}_clr"] = np.asarray(d[f"{m}_clr"], float)
        out[f"{m}_cpt"] = np.array([np.c_[np.asarray(R, float)[:, 0] - s1, np.asarray(R, float)[:, 1]] for R in d[f"{m}_cpt"]])
        out[f"{m}_occ"] = occupancy(Y, P, xg, ox, oy, L, B)
        print(m, "occupancy max", round(float(out[f"{m}_occ"].max()), 2))
    # hero passage: the first run (in run order) in which V1 touches bridge 2
    cx = np.array([np.mean(np.asarray(R, float)[:, 0]) - s1 for R in d["V1_cpt"]])
    at_b2 = np.abs(cx - (s2 - s1)) < np.abs(cx)
    k = int(np.where(d["V1_contact"] & at_b2)[0][0])
    out["hero_k"] = np.array(k)
    for m in ("V1", "RCP"):
        out[f"hero_{m}_y"], out[f"hero_{m}_psi"] = out[f"{m}_y"][k], out[f"{m}_psi"][k]
        rd = np.asarray(d[f"{m}_rud"][k], float)
        tr = np.asarray(d[f"{m}_tracks"][k], float)
        x = tr[:, 0] - s1
        o = np.argsort(x)
        out[f"hero_{m}_rud"] = np.interp(xg, x[o], rd[o], left=np.nan, right=np.nan)
        wn = np.asarray(d[f"{m}_wn"][k], float)
        out[f"hero_{m}_wn"] = np.interp(xg, x[o], wn[o], left=np.nan, right=np.nan)   # true cross-current error
    out["sd_s"] = np.asarray(pol["s"], float) - s1
    for nm in ("sd_v1", "sd_lqg", "sd_rcp"):
        out[nm] = np.asarray(pol[nm], float)
    out["rcp_plan_policy"] = out["RCP_plan"]
    np.savez_compressed(FD / "scene3d.npz", **out)
    print("hero run", k, "; wrote", FD / "scene3d.npz")


if __name__ == "__main__":
    sys.exit(main())
