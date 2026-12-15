"""Reference path (e.g., a chart sailing line) parametrised by arc length, NumPy + CasADi."""
from __future__ import annotations

import math
import numpy as np
import casadi as ca
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d


class RefPath:
    """Smooth planar curve gamma(s) with heading theta(s) (from north, clockwise) and curvature.

    Coordinates: x north, y east. Normal N(s) = (-sin theta, cos theta) points to starboard of the
    path direction. Lateral offset n > 0 is to starboard.
    """

    def __init__(self, xy: np.ndarray, ds: float = 2.0, smooth_m: float = 0.0):
        xy = np.asarray(xy, float)
        seg = np.hypot(*np.diff(xy, axis=0).T)
        keep = np.concatenate([[True], seg > 1e-6])
        xy = xy[keep]
        s_raw = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
        n = max(int(s_raw[-1] / ds) + 1, 4)
        s = np.linspace(0, s_raw[-1], n)
        x = np.interp(s, s_raw, xy[:, 0])
        y = np.interp(s, s_raw, xy[:, 1])
        if smooth_m > 0:
            sig = smooth_m / (s[1] - s[0])
            x = gaussian_filter1d(x, sig, mode="nearest")
            y = gaussian_filter1d(y, sig, mode="nearest")
            # re-parametrise by arc length after smoothing
            s2 = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
            s = np.linspace(0, s2[-1], n)
            x = np.interp(s, s2, x)
            y = np.interp(s, s2, y)
        self.s = s
        self.length = float(s[-1])
        csx, csy = CubicSpline(s, x), CubicSpline(s, y)
        dx, dy = csx(s, 1), csy(s, 1)
        ddx, ddy = csx(s, 2), csy(s, 2)
        self.x, self.y = x, y
        self.theta = np.unwrap(np.arctan2(dy, dx))
        self.kappa = (dx * ddy - dy * ddx) / np.maximum((dx * dx + dy * dy) ** 1.5, 1e-9)
        self._ca = None

    # ---- NumPy ----
    def eval(self, s):
        s = np.clip(s, 0, self.length)
        return (np.interp(s, self.s, self.x), np.interp(s, self.s, self.y),
                np.interp(s, self.s, self.theta), np.interp(s, self.s, self.kappa))

    def to_xy(self, s, n):
        x, y, th, _ = self.eval(s)
        return x - n * np.sin(th), y + n * np.cos(th)

    def project(self, px, py, s_hint=None, window=None):
        """Arc length and signed offset of a point (nearest point search on the dense samples)."""
        d2 = (self.x - px) ** 2 + (self.y - py) ** 2
        if s_hint is not None and window is not None:
            mask = np.abs(self.s - s_hint) <= window
            d2 = np.where(mask, d2, np.inf)
        i = int(np.argmin(d2))
        th = self.theta[i]
        T = np.array([math.cos(th), math.sin(th)])
        Nn = np.array([-math.sin(th), math.cos(th)])
        dv = np.array([px - self.x[i], py - self.y[i]])
        return self.s[i] + dv @ T, dv @ Nn

    # ---- CasADi ----
    def casadi(self):
        if self._ca is None:
            g = [self.s]
            self._ca = dict(
                x=ca.interpolant("px", "bspline", g, self.x),
                y=ca.interpolant("py", "bspline", g, self.y),
                th=ca.interpolant("pth", "bspline", g, self.theta),
                k=ca.interpolant("pk", "bspline", g, self.kappa),
            )
        return self._ca


def straight_path(length, heading=0.0, origin=(0.0, 0.0), ds=2.0):
    s = np.linspace(0, length, int(length / ds) + 1)
    xy = np.column_stack([origin[0] + s * math.cos(heading), origin[1] + s * math.sin(heading)])
    return RefPath(xy, ds=ds)
