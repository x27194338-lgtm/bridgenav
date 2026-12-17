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
    """spectrum "band" (default, v1): K modes with wavelengths ell/1.5 .. ell/0.5 (oscillating
    correlation, first zero at ~0.38 ell). spectrum "se" (v2): random Fourier features of the
    squared-exponential covariance exp(-d^2 / 2 ell^2) (wave vectors ~ N(0, I / ell^2), monotone
    correlation); use K >= 64."""

    def __init__(self, nominal: CaCurrent | None, rng: np.random.Generator, sd_scale=0.10,
                 sd_dir_deg=3.0, sd_field=0.15, ell=300.0, K=12, spectrum="band", sd_field_n=None, ell_n=None,
                 sd_dir_mid_deg=0.0, ell_dir=200.0, K_dir=32):
        """sd_field_n, ell_n (spectrum "se" only): amplitude of the y (east) component and correlation
        length along y; None = isotropic. On the straight synthetic paths (along x) these are the
        cross-channel values and sd_field, ell the along-channel ones (calibrated anisotropy).
        sd_dir_mid_deg, ell_dir: mid-scale direction error, a rotation angle that varies along x as a
        squared-exponential process (K_dir random Fourier features), added to the global e_d. Its random
        numbers are drawn after all others, so the global and field parts of a seed are unchanged."""
        self.nom = nominal
        self.es = float(rng.normal(0.0, sd_scale))
        self.ed = float(rng.normal(0.0, math.radians(sd_dir_deg)))
        self.sd_field = sd_field
        if spectrum == "se":
            self.kx, self.ky = rng.normal(0.0, 1.0 / ell, K), rng.normal(0.0, 1.0 / (ell_n or ell), K)
        else:
            kmag = 2 * math.pi / ell
            ang = rng.uniform(0, 2 * math.pi, K)
            mag = kmag * rng.uniform(0.5, 1.5, K)
            self.kx, self.ky = mag * np.cos(ang), mag * np.sin(ang)
        self.ph = rng.uniform(0, 2 * math.pi, (2, K))
        self.amp = rng.normal(0, 1, (2, K)) * math.sqrt(2.0 / K)
        self.amp[0] *= sd_field
        self.amp[1] *= sd_field if (sd_field_n is None or spectrum != "se") else sd_field_n
        self.kd = None
        if sd_dir_mid_deg and sd_dir_mid_deg > 0.0:
            self.kd = rng.normal(0.0, 1.0 / ell_dir, K_dir)
            self.phd = rng.uniform(0, 2 * math.pi, K_dir)
            self.ampd = rng.normal(0, 1, K_dir) * math.sqrt(2.0 / K_dir) * math.radians(sd_dir_mid_deg)

    def angle(self, x, M=np):
        """Rotation angle of the flow at along-channel coordinate x (global + mid-scale part)."""
        if self.kd is None:
            return self.ed
        if M is np and np.ndim(x) == 0:
            return self.ed + float(self.ampd @ np.cos(self.kd * float(x) + self.phd))
        a = self.ed + 0.0 * x
        for i in range(len(self.kd)):
            a = a + self.ampd[i] * M.cos(self.kd[i] * x + self.phd[i])
        return a

    def _expr(self, x, y, M):
        if self.nom is not None:
            vx, vy = self.nom._expr(x, y, M)
            if self.kd is None:
                c, s = math.cos(self.ed), math.sin(self.ed)
            else:
                a = self.angle(x, M)
                c, s = M.cos(a), M.sin(a)
            f = 1.0 + self.es
            vx, vy = f * (c * vx - s * vy), f * (s * vx + c * vy)
        else:
            vx, vy = 0.0 * x, 0.0 * x
        if M is np and np.ndim(x) == 0 and np.ndim(y) == 0:      # numeric scalar: vectorised over modes
            arg = self.kx * float(x) + self.ky * float(y)
            dvx = float(self.amp[0] @ np.cos(arg + self.ph[0]))
            dvy = float(self.amp[1] @ np.cos(arg + self.ph[1]))
            return vx + dvx, vy + dvy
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
