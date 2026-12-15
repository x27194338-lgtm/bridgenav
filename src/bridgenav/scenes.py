"""Synthetic bridge scenes (parametric, standards-based) for systematic studies.

Each bridge has one designated navigation opening between two piers; the rest of the bridge is
closed to navigation up to the banks (closures modelled as convex rectangles along the bridge
axis), so a planner cannot bypass the opening through other spans or around the bridge ends.
"""
from __future__ import annotations

import math
import numpy as np

from .pathref import straight_path


def rect(cx, cy, len_x, len_y, ang=0.0):
    """Rectangle centred at (cx, cy) with side len_x along heading `ang` and len_y across."""
    c, s = math.cos(ang), math.sin(ang)
    loc = np.array([[len_x / 2, len_y / 2], [len_x / 2, -len_y / 2], [-len_x / 2, -len_y / 2],
                    [-len_x / 2, len_y / 2]])
    R = np.array([[c, -s], [s, c]])
    return loc @ R.T + np.array([cx, cy])


def bridge_obstacles(s_b, n_left, n_right, bank_left, bank_right, pier_lat=12.0, pier_long=25.0,
                     closure_long=10.0, skew_deg=0.0, closure_seg=150.0):
    """Piers bounding the opening [n_left, n_right] (clear width) plus closures to the banks.

    Path is straight along x (north); n = y. Closures are split into segments of length
    <= closure_seg (convex pieces) along the (possibly skewed) bridge axis.
    """
    sk = math.radians(skew_deg)
    obs, kinds = [], []
    for nc in (n_left - pier_lat / 2, n_right + pier_lat / 2):
        obs.append(rect(s_b + nc * math.tan(sk), nc, pier_long, pier_lat))
        kinds.append("pier")
    for a, b in ((bank_left, n_left - pier_lat), (n_right + pier_lat, bank_right)):
        if b - a <= 1.0:
            continue
        nseg = max(1, int(math.ceil((b - a) / closure_seg)))
        edges = np.linspace(a, b, nseg + 1)
        for e0, e1 in zip(edges[:-1], edges[1:]):
            nc = 0.5 * (e0 + e1)
            obs.append(rect(s_b + nc * math.tan(sk), nc, closure_long, e1 - e0))
            kinds.append("closure")
    return obs, kinds


def two_bridge_scene(D=400.0, offset=60.0, width1=120.0, width2=120.0, s_b1=1500.0, total=3600.0,
                     pier_lat=12.0, pier_long=25.0, skew_deg=0.0, n1c=0.0, bank_left=None,
                     bank_right=None, return_kinds=False):
    """Two bridges at s_b1 and s_b1 + D; opening centres at n1c and n1c + offset."""
    path = straight_path(total, heading=0.0)
    n2c = n1c + offset
    bl = bank_left if bank_left is not None else min(n1c - width1, n2c - width2) - 150.0
    br = bank_right if bank_right is not None else max(n1c + width1, n2c + width2) + 150.0
    o1, k1 = bridge_obstacles(s_b1, n1c - width1 / 2, n1c + width1 / 2, bl, br, pier_lat, pier_long,
                              skew_deg=skew_deg)
    o2, k2 = bridge_obstacles(s_b1 + D, n2c - width2 / 2, n2c + width2 / 2, bl, br, pier_lat,
                              pier_long, skew_deg=skew_deg)
    openings = [(s_b1, n1c - width1 / 2, n1c + width1 / 2), (s_b1 + D, n2c - width2 / 2, n2c + width2 / 2)]
    if return_kinds:
        return path, o1 + o2, openings, k1 + k2, (bl, br)
    return path, o1 + o2, openings
