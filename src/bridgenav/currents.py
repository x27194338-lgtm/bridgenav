"""Depth-averaged current fields usable both numerically (simulation) and symbolically (CasADi).

All fields return the earth-frame velocity (V_north, V_east) [m/s] at (x north, y east).
"""
from __future__ import annotations

import math
import numpy as np
import casadi as ca

from .mmg import CurrentField


class CaCurrent(CurrentField):
    """Base: subclasses implement `_expr(x, y, M)` working for numpy (M=np) and CasADi (M=ca)."""

    def velocity(self, x, y):
        vx, vy = self._expr(x, y, np)
        return float(vx), float(vy)

    def casadi(self, x, y):
        return self._expr(x, y, ca)

    def jacobian(self, x, y, h=0.5):
        if not hasattr(self, "_jfun"):
            X = ca.SX.sym("X", 2)  # SX keeps gridded (B-spline) fields differentiable
            vx, vy = self._expr(X[0], X[1], ca)
            V = ca.vertcat(vx, vy)
            self._jfun = ca.Function("J", [X], [ca.jacobian(V, X)])
        return np.array(self._jfun([x, y]))


class Uniform(CaCurrent):
    def __init__(self, speed=0.0, direction=0.0):
        """direction: the heading the current flows TOWARDS (rad, from north, clockwise)."""
        self.vx = speed * math.cos(direction)
        self.vy = speed * math.sin(direction)

    def _expr(self, x, y, M):
        z = 0.0 * x
        return self.vx + z, self.vy + z


class PathAligned(CaCurrent):
    """Flow following a reference path direction with a lateral profile and an oblique component.

    V = U(s-hat) * [cos(theta + a), sin(theta + a)], with theta the local path heading taken from a
    piecewise-constant/linear description (here: a straight path of heading theta0 for simplicity),
    `a` an oblique angle field (e.g., near bridges) and a lateral profile shape.
    Used for synthetic scenes.
    """

    def __init__(self, speed, theta0=0.0, oblique_deg=0.0, downstream=+1, lat_profile=None,
                 oblique_zone=None, y0=0.0):
        self.U = speed
        self.th0 = theta0
        self.ob = math.radians(oblique_deg)
        self.sgn = downstream
        self.lat = lat_profile        # callable(n, M) -> factor
        self.zone = oblique_zone      # (s_center, half_length): oblique angle only inside zone
        self.y0 = y0

    def _expr(self, x, y, M):
        c, s_ = math.cos(self.th0), math.sin(self.th0)
        s = x * c + y * s_           # along-path coordinate (straight path through origin)
        n = -x * s_ + y * c - self.y0
        fac = 1.0 if self.lat is None else self.lat(n, M)
        if self.zone is None:
            a = self.ob
        else:
            sc, hl = self.zone
            w = 0.5 * (M.tanh((s - (sc - hl)) / 50.0) - M.tanh((s - (sc + hl)) / 50.0))
            a = self.ob * w
        ang = self.th0 + (0.0 if self.sgn > 0 else math.pi) + a
        return self.U * fac * M.cos(ang), self.U * fac * M.sin(ang)


class Gridded(CaCurrent):
    """Regular-grid field (x along rows) with B-spline interpolation (CasADi) for both uses."""

    def __init__(self, xg, yg, VX, VY):
        self.xg, self.yg = np.asarray(xg, float), np.asarray(yg, float)
        # CasADi expects data in Fortran (column-major) order of the grid
        self.fx = ca.interpolant("cvx", "bspline", [self.xg, self.yg], np.asarray(VX).ravel(order="F"))
        self.fy = ca.interpolant("cvy", "bspline", [self.xg, self.yg], np.asarray(VY).ravel(order="F"))

    def _expr(self, x, y, M):
        if M is np:
            xx = float(np.clip(x, self.xg[0], self.xg[-1]))
            yy = float(np.clip(y, self.yg[0], self.yg[-1]))
            return float(self.fx([xx, yy])), float(self.fy([xx, yy]))
        P = ca.vertcat(x, y)
        return self.fx(P), self.fy(P)
