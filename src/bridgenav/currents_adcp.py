"""Current fields from measured ADCP transects (USGS depth-averaged velocities).

Method (channel-coordinate interpolation):
 1. Express every ADCP sample in path coordinates (s, n) of a reference path (sailing line) and its
    velocity in path components (along-path v_t, cross-path v_n, + to starboard).
 2. Group samples into transects (clusters in s), smooth each transect along n (Gaussian kernel)
    and evaluate on a common n grid.
 3. Interpolate linearly in s between transects; hold the first/last profile constant outside the
    surveyed reach (the flow follows the channel); taper to zero towards the banks beyond the
    surveyed n range.
 4. Rasterise the earth-frame components on a regular (x, y) grid and build a CasADi B-spline
    field (Gridded), usable in planning and simulation.
A leave-one-transect-out test quantifies the interpolation error.
"""
from __future__ import annotations

import math
import numpy as np
import pandas as pd
from pyproj import Transformer

from .currents import Gridded
from .pathref import RefPath


def load_usgs_da_velocity(csv_path, E0, N0):
    """Read a USGS depth-averaged velocity CSV (UTM 15N, cm/s) into local frame arrays."""
    D = pd.read_csv(csv_path)
    D.columns = ["E", "N", "dist", "ve", "vn", "mag", "dir"]
    x = D.N.values - N0
    y = D.E.values - E0
    vx = D.vn.values / 100.0
    vy = D.ve.values / 100.0
    return x, y, vx, vy


def to_path_frame(path: RefPath, x, y, vx, vy):
    s = np.zeros_like(x)
    n = np.zeros_like(x)
    vt = np.zeros_like(x)
    vn = np.zeros_like(x)
    for i in range(len(x)):
        s[i], n[i] = path.project(x[i], y[i])
        _, _, th, _ = path.eval(s[i])
        vt[i] = vx[i] * math.cos(th) + vy[i] * math.sin(th)
        vn[i] = -vx[i] * math.sin(th) + vy[i] * math.cos(th)
    return s, n, vt, vn


def cluster_transects(s, gap=25.0):
    order = np.argsort(s)
    labels = np.zeros(len(s), int)
    lab = 0
    for a, b in zip(order[:-1], order[1:]):
        labels[a] = lab
        if s[b] - s[a] > gap:
            lab += 1
    labels[order[-1]] = lab
    return labels


class ADCPField:
    def __init__(self, path: RefPath, s, n, vt, vn, n_grid=None, bw=15.0, taper=40.0, gap=25.0,
                 exclude=None):
        self.path = path
        lab = cluster_transects(s, gap)
        self.transects = []
        n_grid = np.arange(np.floor(n.min()) - 60, np.ceil(n.max()) + 60, 5.0) if n_grid is None else n_grid
        self.n_grid = n_grid
        for L in np.unique(lab):
            if exclude is not None and L in exclude:
                continue
            m = lab == L
            sc = float(np.median(s[m]))
            prof_t, prof_n = self._smooth(n[m], vt[m], vn[m], n_grid, bw, taper)
            self.transects.append((sc, prof_t, prof_n, n[m].min(), n[m].max()))
        self.transects.sort(key=lambda t: t[0])
        self.labels = lab

    @staticmethod
    def _smooth(n, vt, vn, n_grid, bw, taper):
        W = np.exp(-0.5 * ((n_grid[:, None] - n[None, :]) / bw) ** 2)
        ws = W.sum(axis=1)
        pt = (W @ vt) / np.maximum(ws, 1e-12)
        pn = (W @ vn) / np.maximum(ws, 1e-12)
        # taper beyond the surveyed range (towards the banks)
        lo, hi = n.min(), n.max()
        f = np.ones_like(n_grid)
        f = np.where(n_grid < lo, np.exp(-((lo - n_grid) / taper) ** 2), f)
        f = np.where(n_grid > hi, np.exp(-((n_grid - hi) / taper) ** 2), f)
        return pt * f, pn * f

    def profile_at(self, s):
        T = self.transects
        ss = np.array([t[0] for t in T])
        if s <= ss[0]:
            return T[0][1], T[0][2]
        if s >= ss[-1]:
            return T[-1][1], T[-1][2]
        i = int(np.searchsorted(ss, s)) - 1
        a = (s - ss[i]) / (ss[i + 1] - ss[i])
        return (1 - a) * T[i][1] + a * T[i + 1][1], (1 - a) * T[i][2] + a * T[i + 1][2]

    def velocity_sn(self, s, n):
        pt, pn = self.profile_at(s)
        return float(np.interp(n, self.n_grid, pt)), float(np.interp(n, self.n_grid, pn))

    def velocity_xy(self, x, y, scale=1.0):
        s, n = self.path.project(x, y)
        vt, vn = self.velocity_sn(s, n)
        _, _, th, _ = self.path.eval(s)
        return scale * (vt * math.cos(th) - vn * math.sin(th)), scale * (vt * math.sin(th) + vn * math.cos(th))

    def rasterise(self, xlim, ylim, h=10.0, scale=1.0):
        xg = np.arange(xlim[0], xlim[1] + h, h)
        yg = np.arange(ylim[0], ylim[1] + h, h)
        VX = np.zeros((len(xg), len(yg)))
        VY = np.zeros_like(VX)
        for i, x in enumerate(xg):
            for j, y in enumerate(yg):
                VX[i, j], VY[i, j] = self.velocity_xy(x, y, scale)
        return Gridded(xg, yg, VX, VY), (xg, yg, VX, VY)


def leave_one_out(path, s, n, vt, vn, **kw):
    """Predict each interior transect from the others; return RMS errors (m/s) per transect."""
    lab = cluster_transects(s, kw.get("gap", 25.0))
    out = []
    uniq = np.unique(lab)
    for L in uniq[1:-1]:
        f = ADCPField(path, s, n, vt, vn, exclude={L}, **kw)
        m = lab == L
        pred = np.array([f.velocity_sn(si, ni) for si, ni in zip(s[m], n[m])])
        err_t = pred[:, 0] - vt[m]
        err_n = pred[:, 1] - vn[m]
        out.append(dict(transect=int(L), s=float(np.median(s[m])),
                        rmse_t=float(np.sqrt(np.mean(err_t ** 2))),
                        rmse_n=float(np.sqrt(np.mean(err_n ** 2))), n_pts=int(m.sum())))
    return out
