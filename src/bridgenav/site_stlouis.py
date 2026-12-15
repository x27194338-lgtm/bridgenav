"""St. Louis harbour real case: four consecutive bridges (MLK, Eads, Poplar Street, MacArthur).

Geometry: USACE IENC cell U37UM155 (piers = PYLONS; non-navigable spans = closures; land = banks;
reference path = Primary Sailing Line). Current: USGS depth-averaged ADCP velocities at the
Poplar Street (I-55) / MacArthur pair (2024-05 or 2020-08 survey), extended along the channel in
path coordinates (see currents_adcp.py) and optionally scaled.
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from shapely.geometry import Polygon

from .realscene import load_site, bank_offsets, openings_along
from .pathref import RefPath
from .currents_path import GaussBasisPathCurrent
from .currents_adcp import load_usgs_da_velocity, to_path_frame, ADCPField
from .planner import Scenario

SURVEYS = {        # folder of each USGS data release; the depth-averaged velocity CSV is searched recursively
    "2024": "data/usgs_stl_2024",
    "2020": "data/usgs_stl_2020",
}
CELL = "data/ienc/U37UM155/x/ENC_ROOT/U37UM155/U37UM155.000"
CENTER = (38.6220, -90.1800)


def _convex_parts(poly, max_len=200.0):
    """Split a (near-rectangular) span polygon into convex pieces no longer than max_len."""
    hull = poly.convex_hull
    P = np.array(hull.exterior.coords)[:-1]
    # principal axis
    c = P.mean(0)
    U, S, Vt = np.linalg.svd(P - c)
    ax = Vt[0]
    proj = (P - c) @ ax
    lo, hi = proj.min(), proj.max()
    n = max(1, int(np.ceil((hi - lo) / max_len)))
    parts = []
    for k in range(n):
        a, b = lo + (hi - lo) * k / n, lo + (hi - lo) * (k + 1) / n
        perp = np.array([-ax[1], ax[0]])
        w = (P - c) @ perp
        box = np.array([c + a * ax + w.min() * perp, c + b * ax + w.min() * perp,
                        c + b * ax + w.max() * perp, c + a * ax + w.max() * perp])
        piece = Polygon(box).intersection(hull)
        if not piece.is_empty and piece.area > 1.0:
            parts.append(np.array(piece.convex_hull.exterior.coords)[:-1])
    return parts


def land_without_piers(site, max_pier_area=5000.0):
    """Land (banks, islands) without the bridge piers: the IENC land layer (LNDARE) also encodes
    the piers as small land areas (26-200 m2 at St. Louis); those parts are obstacles (PYLONS), not
    banks, and are removed here so that bank offsets and grounding checks refer to the banks."""
    from shapely.ops import unary_union
    parts = list(getattr(site.land, "geoms", [site.land]))
    piers = [Polygon(P) for P in site.piers]
    keep = [g for g in parts if g.area >= max_pier_area or not any(g.intersects(q) for q in piers)]
    return unary_union(keep) if keep else Polygon()


def build_stlouis(root, vessel, direction=1, survey="2024", scale=1.0, depth=10.0, cache_dir=None,
                  half_m=1700.0, s_margin_start=300.0):
    root = Path(root)
    site = load_site(str(root / CELL), *CENTER, half_m=half_m, name="StLouis")
    sl = site.sailing_line
    if sl[0, 0] < sl[-1, 0]:
        sl = sl[::-1]                       # north -> south = downbound
    path_down = RefPath(sl, ds=2.0, smooth_m=60.0)
    # current field on the downbound path frame (cached)
    cache_dir = Path(cache_dir or root / "results" / "cache")
    cache_dir.mkdir(parents=True, exist_ok=True)
    cf = cache_dir / f"stl_gaussfield_{survey}.npz"
    if cf.exists():
        z = np.load(cf)
        base = GaussBasisPathCurrent(path_down, z["s_k"], z["centers"], float(z["sigma"]), z["CT"], z["CN"])
    else:
        found = sorted((root / SURVEYS[survey]).rglob("*DA-velocity.csv"))
        if not found:
            raise FileNotFoundError(f"no *DA-velocity.csv under {root / SURVEYS[survey]} (see data/README.md)")
        csv = found[0]
        x, y, vx, vy = load_usgs_da_velocity(csv, site.E0, site.N0)
        s, n, vt, vn = to_path_frame(path_down, x, y, vx, vy)
        f = ADCPField(path_down, s, n, vt, vn)
        base = GaussBasisPathCurrent.fit(f, path_down)
        import os
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".npz", dir=str(cache_dir))
        os.close(fd)
        np.savez(tmp, s_k=base.s_knots, centers=base.centers, sigma=base.sigma, CT=base.CT, CN=base.CN)
        os.replace(tmp, cf)          # atomic: safe with parallel workers
    cur_down = GaussBasisPathCurrent(path_down, base.s_knots, base.centers, base.sigma, base.CT, base.CN,
                                     scale=scale) if scale > 0 else None
    if direction > 0:
        path, cur = path_down, cur_down
    else:
        path = RefPath(sl[::-1], ds=2.0, smooth_m=60.0)
        cur = cur_down.reversed(path) if cur_down is not None else None
    # obstacles: piers + non-navigable spans (closures)
    obs, kinds = [], []
    for P in site.piers:
        obs.append(P)
        kinds.append("pier")
    for sp in site.spans:
        if "Not to be used" in sp["inform"] and sp["poly"].geom_type == "Polygon":
            for part in _convex_parts(sp["poly"]):
                obs.append(part)
                kinds.append("closure")
    ops = [(o[0], o[1], o[2]) for o in openings_along(path, site.spans)]
    banks = land_without_piers(site)
    sg = np.arange(0, path.length + 10, 10.0)
    bl, br = bank_offsets(path, banks, sg)
    bank_left = lambda s, sg=sg, bl=bl: float(np.interp(s, sg, bl))     # noqa: E731
    bank_right = lambda s, sg=sg, br=br: float(np.interp(s, sg, br))    # noqa: E731
    vessel.depth = depth
    s0 = max(0.0, ops[0][0] - s_margin_start - 6 * vessel.L) if ops else 0.0
    sc = Scenario(vessel=vessel, path=path, piers=obs, current=cur, openings=ops,
                  bank_left=bank_left, bank_right=bank_right, m_bank=5.0, s0=s0, name="StLouis",
                  land=banks)
    meta = dict(openings=[(float(o[0]), float(o[1]), float(o[2])) for o in ops],
                n_piers=sum(k == "pier" for k in kinds), n_closures=sum(k == "closure" for k in kinds),
                path_length=float(path.length), s0=float(s0), survey=survey, scale=scale,
                direction=direction)
    x0 = np.array([0.0, float(path.eval(s0)[2]), vessel.U0, 0.0, 0.0, 0.0, 0.0])
    return sc, x0, meta, site
