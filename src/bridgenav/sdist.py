"""Exact signed distance between convex polygons, vectorised over many poses (NumPy).

sd(H, O) = Euclidean distance if H and O are disjoint, and minus the penetration depth (minimum
translation distance) if they overlap.

* Overlap test and penetration depth: separating-axis theorem over the edge normals of both
  polygons (both orientations). For convex polygons the Minkowski difference O - H has exactly
  these edge normals, so max over the axes of the separation equals -depth when overlapping.
* Disjoint: minimum over vertex-to-edge distances in both directions (exact for convex polygons,
  because the closest pair of points always involves at least one vertex).

The function is used by the a-posteriori certificate (certify.py) and by the outer bound
(bounds.py); tests compare it against shapely.
"""
from __future__ import annotations

import numpy as np


def _normals(P):
    """Unit edge normals of polygon(s) P (..., k, 2) (orientation irrelevant)."""
    E = np.roll(P, -1, axis=-2) - P
    n = np.stack([E[..., 1], -E[..., 0]], axis=-1)
    ln = np.linalg.norm(n, axis=-1, keepdims=True)
    return n / np.maximum(ln, 1e-12)


def _point_segment(Pts, A, B):
    """Distances from points Pts (..., p, 1, 2) to segments A->B (..., 1, e, 2) -> (..., p, e)."""
    AB = B - A
    t = np.sum((Pts - A) * AB, axis=-1) / np.maximum(np.sum(AB * AB, axis=-1), 1e-12)
    t = np.clip(t, 0.0, 1.0)
    C = A + t[..., None] * AB
    return np.linalg.norm(Pts - C, axis=-1)


def signed_distance(H, O, far=None):
    """H: (N, h, 2) convex polygons (poses), O: (m, 2) one convex polygon -> (N,) signed distance.

    far: if given, poses whose separating-axis gap exceeds `far` (so that sd > far) return +inf
    instead of the exact distance (a valid UPPER bound, used by the outer bound to skip work)."""
    H = np.asarray(H, float)
    O = np.asarray(O, float)
    if H.ndim == 2:
        H = H[None]
    N = H.shape[0]
    nH = _normals(H)                                    # (N, h, 2)
    nO = np.broadcast_to(_normals(O)[None], (N,) + O.shape)
    A = np.concatenate([nH, nO], axis=1)                # (N, h+m, 2)
    pH = np.einsum("nak,nhk->nah", A, H)                # (N, a, h)
    pO = np.einsum("nak,mk->nam", A, O)                 # (N, a, m)
    s1 = pH.min(-1) - pO.max(-1)
    s2 = pO.min(-1) - pH.max(-1)
    sat = np.maximum(s1, s2).max(-1)                    # (N,)
    out = sat.copy()
    dis = sat > 0.0
    if far is not None:
        out[sat > far] = np.inf
        dis &= sat <= far
    if np.any(dis):
        Hd = H[dis]
        # hull vertices to obstacle edges
        Oa, Ob = O[None, None], np.roll(O, -1, axis=0)[None, None]
        d1 = _point_segment(Hd[:, :, None, :], Oa, Ob).min(axis=(1, 2))
        # obstacle vertices to hull edges
        Ha, Hb = Hd[:, None, :, :], np.roll(Hd, -1, axis=1)[:, None, :, :]
        d2 = _point_segment(O[None, :, None, :], Ha, Hb).min(axis=(1, 2))
        out[dis] = np.minimum(d1, d2)
    return out


def sd_rect_poly(Cx, Cy, psi, a, b, O, far=None):
    """Signed distance between rectangles (centres (Cx, Cy), heading psi, half-extents a along the
    heading and b across) and ONE convex polygon O (m, 2); vectorised, closed-form projections.
    Same semantics as signed_distance (exact; `far` -> +inf beyond the separating gap `far`)."""
    Cx, Cy, psi = (np.asarray(t, float).ravel() for t in (Cx, Cy, psi))
    O = np.asarray(O, float)
    c, s = np.cos(psi), np.sin(psi)
    nO = _normals(O)                                     # (m, 2)
    # hull axes e1 = (c, s), e2 = (-s, c)
    p1 = O[None, :, 0] * c[:, None] + O[None, :, 1] * s[:, None]        # (N, m)
    p2 = -O[None, :, 0] * s[:, None] + O[None, :, 1] * c[:, None]
    h1 = Cx * c + Cy * s
    h2 = -Cx * s + Cy * c
    sep = np.maximum(np.maximum(p1.min(1) - (h1 + a), (h1 - a) - p1.max(1)),
                     np.maximum(p2.min(1) - (h2 + b), (h2 - b) - p2.max(1)))
    # obstacle axes
    po = O @ nO.T                                        # (m vertices, m axes)
    omin, omax = po.min(0), po.max(0)
    for k in range(nO.shape[0]):
        u = nO[k]
        hc = Cx * u[0] + Cy * u[1]
        r = a * np.abs(u[0] * c + u[1] * s) + b * np.abs(-u[0] * s + u[1] * c)
        sep = np.maximum(sep, np.maximum(omin[k] - (hc + r), (hc - r) - omax[k]))
    out = sep.copy()
    dis = sep > 0.0
    if far is not None:
        out[sep > far] = np.inf
        dis &= sep <= far
    if np.any(dis):
        cd, sd_, xd, yd = c[dis], s[dis], Cx[dis], Cy[dis]
        # obstacle vertices to the rectangle (closed form in the hull frame)
        dx = (O[None, :, 0] - xd[:, None])
        dy = (O[None, :, 1] - yd[:, None])
        lx = np.abs(dx * cd[:, None] + dy * sd_[:, None]) - a
        ly = np.abs(-dx * sd_[:, None] + dy * cd[:, None]) - b
        d_o = np.hypot(np.maximum(lx, 0.0), np.maximum(ly, 0.0)).min(1)
        # rectangle corners to the obstacle edges
        corners = np.array([[a, b], [-a, b], [-a, -b], [a, -b]])
        Hx = xd[:, None] + cd[:, None] * corners[None, :, 0] - sd_[:, None] * corners[None, :, 1]
        Hy = yd[:, None] + sd_[:, None] * corners[None, :, 0] + cd[:, None] * corners[None, :, 1]
        Hp = np.stack([Hx, Hy], -1)[:, :, None, :]
        d_h = _point_segment(Hp, O[None, None], np.roll(O, -1, axis=0)[None, None]).min(axis=(1, 2))
        out[dis] = np.minimum(d_o, d_h)
    return out


def signed_distance_many(H, obstacles, chunk=200000):
    """Minimum signed distance of poses H (N, h, 2) to a list of convex obstacles -> (N,)."""
    H = np.asarray(H, float)
    N = H.shape[0]
    out = np.full(N, np.inf)
    for a in range(0, N, chunk):
        Hc = H[a:a + chunk]
        for O in obstacles:
            np.minimum(out[a:a + chunk], signed_distance(Hc, O), out=out[a:a + chunk])
    return out


def body_to_world(Vb, x, y, psi):
    """Body-frame vertices Vb (h, 2) at poses (x, y, psi) arrays (N,) -> (N, h, 2)."""
    c, s = np.cos(psi), np.sin(psi)
    X = x[:, None] + c[:, None] * Vb[None, :, 0] - s[:, None] * Vb[None, :, 1]
    Y = y[:, None] + s[:, None] * Vb[None, :, 0] + c[:, None] * Vb[None, :, 1]
    return np.stack([X, Y], axis=-1)
