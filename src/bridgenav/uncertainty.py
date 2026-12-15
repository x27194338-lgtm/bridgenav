"""Current-field uncertainty for Monte Carlo closed-loop evaluation.

V_true(p) = (1 + e_s) R(e_d) V_nom(p) + dV(p),
  e_s ~ N(0, sd_scale), e_d ~ N(0, sd_dir) (rad), and dV a smooth zero-mean random vector field
  built from K random Fourier modes with correlation length ell and point-wise std sd_field (m/s).
Defaults follow the measured interpolation error of the St. Louis ADCP field (~0.15 m/s, X07).
"""
from __future__ import annotations

import math
import numpy as np

from .currents import CaCurrent


class PerturbedCurrent(CaCurrent):
    def __init__(self, nominal: CaCurrent | None, rng: np.random.Generator, sd_scale=0.10,
                 sd_dir_deg=3.0, sd_field=0.15, ell=300.0, K=12):
        self.nom = nominal
        self.es = float(rng.normal(0.0, sd_scale))
        self.ed = float(rng.normal(0.0, math.radians(sd_dir_deg)))
        self.sd_field = sd_field
        kmag = 2 * math.pi / ell
        ang = rng.uniform(0, 2 * math.pi, K)
        mag = kmag * rng.uniform(0.5, 1.5, K)
        self.kx, self.ky = mag * np.cos(ang), mag * np.sin(ang)
        self.ph = rng.uniform(0, 2 * math.pi, (2, K))
        self.amp = rng.normal(0, 1, (2, K)) * sd_field * math.sqrt(2.0 / K)

    def _expr(self, x, y, M):
        if self.nom is not None:
            vx, vy = self.nom._expr(x, y, M)
            c, s = math.cos(self.ed), math.sin(self.ed)
            f = 1.0 + self.es
            vx, vy = f * (c * vx - s * vy), f * (s * vx + c * vy)
        else:
            vx, vy = 0.0 * x, 0.0 * x
        dvx, dvy = 0.0 * x, 0.0 * x
        for i in range(len(self.kx)):
            arg = self.kx[i] * x + self.ky[i] * y
            dvx = dvx + self.amp[0, i] * M.cos(arg + self.ph[0, i])
            dvy = dvy + self.amp[1, i] * M.cos(arg + self.ph[1, i])
        return vx + dvx, vy + dvy

    def jacobian(self, x, y, h=1.0):
        """Finite differences (works for any nominal field, including path-coordinate fields)."""
        vxp = np.array(self.velocity(x + h, y))
        vxm = np.array(self.velocity(x - h, y))
        vyp = np.array(self.velocity(x, y + h))
        vym = np.array(self.velocity(x, y - h))
        return np.column_stack(((vxp - vxm) / (2 * h), (vyp - vym) / (2 * h)))
