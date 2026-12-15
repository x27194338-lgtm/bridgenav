"""Geometry utilities: hull footprint, piers, banks, clearance evaluation (NumPy/Shapely).

Coordinates follow the earth-fixed NED convention used in mmg.py: x north, y east, heading psi
from north clockwise. A scene is described in metres in a local tangent plane.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import numpy as np
from shapely.geometry import Polygon, LineString, Point
from shapely import STRtree
import shapely


def hull_polygon(x, y, psi, L, B, bow_frac=0.15, n_bow=4):
    """Ship footprint: rectangle with a pointed bow (bow_frac*L long), midship at (x, y).

    Returns an (n, 2) array of vertices (counter-clockwise in the x-y plane as plotted with
    x up, y right).
    """
    hb = B / 2
    xs = L / 2 - bow_frac * L  # start of bow taper (body x)
    pts = [(-L / 2, -hb), (xs, -hb)]
    # bow: parabolic taper towards the stem
    for k in range(1, n_bow):
        t = k / n_bow
        xb = xs + t * (L / 2 - xs)
        yb = hb * math.sqrt(max(1 - t * t, 0.0))
        pts.append((xb, -yb))
    pts.append((L / 2, 0.0))
    for k in range(n_bow - 1, 0, -1):
        t = k / n_bow
        xb = xs + t * (L / 2 - xs)
        yb = hb * math.sqrt(max(1 - t * t, 0.0))
        pts.append((xb, yb))
    pts += [(xs, hb), (-L / 2, hb)]
    P = np.array(pts)
    c, s = math.cos(psi), math.sin(psi)
    R = np.array([[c, -s], [s, c]])
    return P @ R.T + np.array([x, y])


def rect_corners(x, y, psi, L, B):
    c, s = math.cos(psi), math.sin(psi)
    loc = np.array([[L / 2, B / 2], [L / 2, -B / 2], [-L / 2, -B / 2], [-L / 2, B / 2]])
    R = np.array([[c, -s], [s, c]])
    return loc @ R.T + np.array([x, y])


@dataclass
class Scene:
    """A bridge waterway: obstacle polygons (piers, banks/land) and optional gates.

    obstacles: list of shapely Polygons (piers, land); kinds: matching list of str labels
    gates: list of dicts {name, p_left, p_right} (opening endpoints, the vessel must pass between)
    """
    obstacles: list
    kinds: list
    gates: list = field(default_factory=list)
    name: str = "scene"

    def __post_init__(self):
        self._tree = STRtree(self.obstacles)

    def clearance(self, poly_xy: np.ndarray, kinds=None):
        """Minimum distance from a hull polygon to obstacles (negative-free; 0 if intersecting).

        Returns (dmin, index) where index identifies the closest obstacle.
        """
        P = Polygon(poly_xy)
        idx = self._tree.query(P.buffer(500.0))
        best, bi = float("inf"), -1
        for i in idx:
            if kinds is not None and self.kinds[i] not in kinds:
                continue
            d = P.distance(self.obstacles[i])
            if d < best:
                best, bi = d, int(i)
        return best, bi

    def intersects(self, poly_xy: np.ndarray) -> bool:
        P = Polygon(poly_xy)
        idx = self._tree.query(P)
        return any(P.intersects(self.obstacles[i]) for i in idx)


def swept_width(L, B, beta):
    """Lateral width occupied by a rectangle at angle beta to the track (straight motion)."""
    return L * abs(math.sin(beta)) + B * abs(math.cos(beta))
