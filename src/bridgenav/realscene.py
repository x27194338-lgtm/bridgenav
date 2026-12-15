"""Real bridge scenes from USACE Inland ENC (S-57) cells, in a local metric frame.

Local frame: x = UTM northing - N0, y = UTM easting - E0 (x north, y east, as in the dynamics).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import warnings
import numpy as np
import pyogrio
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box
from shapely.ops import unary_union
from shapely import affinity

from .pathref import RefPath

warnings.filterwarnings("ignore")


def _read(path, layer, bbox):
    names = [l[0] for l in pyogrio.list_layers(path)]
    if layer not in names:
        return None
    df = pyogrio.read_dataframe(path, layer=layer, bbox=bbox)
    if len(df) == 0:
        return None
    return df.to_crs("EPSG:32615")


def _swap(geom, E0, N0):
    """UTM (E, N) -> local (x = N - N0, y = E - E0)."""
    g = affinity.translate(geom, -E0, -N0)
    return affinity.affine_transform(g, [0, 1, 1, 0, 0, 0])  # (E', N') -> (N', E')


@dataclass
class RealSite:
    name: str
    E0: float
    N0: float
    piers: list                 # list of (n,2) arrays, local frame
    pier_meta: list
    spans: list                 # list of dicts {poly, horclr, inform}
    land: object                # shapely (Multi)Polygon, local frame
    sailing_line: np.ndarray    # (n,2) local frame
    window: object              # shapely box (local)
    info: dict = field(default_factory=dict)


def load_site(cell_path, lat, lon, half_m=1500.0, name="site", point_pier_size=8.0):
    pad = half_m / 90000.0 * 1.6
    bbox = (lon - pad * 1.3, lat - pad, lon + pad * 1.3, lat + pad)
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", "EPSG:32615", always_xy=True)
    E0, N0 = tr.transform(lon, lat)
    win_utm = box(E0 - half_m, N0 - half_m, E0 + half_m, N0 + half_m)
    win = _swap(win_utm, E0, N0)
    piers, meta = [], []
    df = _read(cell_path, "PYLONS", bbox)
    if df is not None:
        for _, r in df.iterrows():
            g = r.geometry.intersection(win_utm)
            if g.is_empty:
                continue
            if g.geom_type == "Point":
                g = g.buffer(point_pier_size / 2, cap_style=3)
            g = _swap(g, E0, N0)
            hull = g.convex_hull
            if hull.geom_type != "Polygon":
                continue
            piers.append(np.array(hull.exterior.coords)[:-1])
            meta.append(dict(catpyl=r.get("CATPYL"), area=float(hull.area)))
    spans = []
    df = _read(cell_path, "bridge", bbox)
    if df is not None:
        for _, r in df.iterrows():
            g = r.geometry.intersection(win_utm)
            if g.is_empty:
                continue
            spans.append(dict(poly=_swap(g, E0, N0), horclr=r.get("HORCLR"),
                              inform=str(r.get("INFORM") or "")))
    land_parts = []
    for lyr in ("LNDARE",):
        df = _read(cell_path, lyr, bbox)
        if df is not None:
            for g in df.geometry:
                gi = g.intersection(win_utm)
                if not gi.is_empty:
                    land_parts.append(_swap(gi, E0, N0))
    land = unary_union(land_parts) if land_parts else Polygon()
    sl = np.zeros((0, 2))
    df = _read(cell_path, "RECTRC", bbox)
    if df is not None:
        lines = []
        for g in df.geometry:
            gi = g.intersection(win_utm)
            if gi.is_empty:
                continue
            gi = _swap(gi, E0, N0)
            if gi.geom_type == "MultiLineString":
                lines += list(gi.geoms)
            else:
                lines.append(gi)
        if lines:
            longest = max(lines, key=lambda l: l.length)
            sl = np.array(longest.coords)
    return RealSite(name=name, E0=E0, N0=N0, piers=piers, pier_meta=meta, spans=spans, land=land,
                    sailing_line=sl, window=win)


def bank_offsets(path: RefPath, land, s_grid, n_max=800.0):
    """Lateral distance to land along the path normal (left: negative, right: positive)."""
    left, right = [], []
    for s in s_grid:
        x, y, th, _ = path.eval(s)
        N = np.array([-math.sin(th), math.cos(th)])
        p0 = np.array([x, y])
        out = []
        for sg in (-1.0, 1.0):
            ray = LineString([p0, p0 + sg * n_max * N])
            inter = ray.intersection(land)
            if inter.is_empty:
                out.append(sg * n_max)
            else:
                d = Point(p0).distance(inter)
                out.append(sg * d)
        left.append(out[0])
        right.append(out[1])
    return np.array(left), np.array(right)


def openings_along(path: RefPath, spans, which=("Primary",)):
    """(s, n_left, n_right) of navigation spans crossed by the path (projected span polygons)."""
    ops = []
    for sp in spans:
        if not any(w in sp["inform"] for w in which):
            continue
        P = np.array(sp["poly"].exterior.coords) if sp["poly"].geom_type == "Polygon" else None
        if P is None:
            continue
        sn = np.array([path.project(px, py) for px, py in P])
        s_c = float(np.mean(sn[:, 0]))
        if s_c < 0 or s_c > path.length:
            continue
        ops.append((s_c, float(sn[:, 1].min()), float(sn[:, 1].max()), sp))
    ops.sort(key=lambda o: o[0])
    return ops
