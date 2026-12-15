"""Abkowitz-type inland-vessel manoeuvring model with depth corrections.

Model and coefficients: Yang & el Moctar (2024), Ocean Eng. 295:116927 (CC BY), "GMS-like" single-
screw twin-rudder Rhine bulk carrier (L = 105 m, B = 9.5 m, T = 2.8 m), as transcribed in the
open-source pymaneuvering library (Paulig, MIT licence; Table 2 and Table 3 of the paper).

The model has no explicit propeller: surge forces are expanded about the reference speed U_0
(constant propeller setting). An optional external surge-force increment `dX` [N] can be passed to
emulate propulsion changes (an approximation, flagged where used).

Convention (same as mmg.py): NED, x north, y east, psi clockwise; body v to starboard, r clockwise,
and delta > 0 turns the bow to STARBOARD. The published coefficients give r < 0 for positive native
rudder angle in this frame, so the native rudder angle is -delta (the hull is port/starboard
symmetric: Y_0 = N_0 = 0 and odd polynomials only).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
import math
import numpy as np

# shallow-water correction coefficients (alpha, a, b, c), Eq. (8)/Table 3
SW = {
    "Xu_dot": (1.717, 0.0, 0.0, 3.552),
    "Xu": (3.760, 0.186, 1.013, 1.423),
    "Xv": (3.661, -664.667, 0.0, 21.096),
    "Xvr": (2.615, -52.017, -18.278, 10.088),
    "Xd": (1.760, -0.369, -0.865, -0.264),
    "Yv_dot": (2.809, 0.0, 0.0, 4.933),
    "Yr_dot": (2.847, 0.0, 0.0, 4.297),
    "Yv": (4.315, 96.490, 24.697, 8.843),
    "Yr": (6.785, 17.440, 30.944, 7.680),
    "Yvr": (6.003, -239.093, 218.306, 148.738),
    "Yd": (4.288, -1.107, -2.781, 1.178),
    "Nv_dot": (2.846, 0.0, 0.0, 4.292),
    "Nr_dot": (2.724, 0.0, 0.0, 2.936),
    "Nv": (2.966, 47.870, 0.0, 6.268),
    "Nr": (4.353, 1.267, 2.962, 3.615),
    "Nvr": (4.721, 0.0, 0.0, 68.509),
    "Nd": (4.720, -1.218, -3.050, 0.167),
}

_COEF = dict(
    X_udot=-12.3, X_u=-220.1, X_uu=72.4, X_vv=-73.3, X_vvvv=0.0, X_rr=-4.7, X_vr=279.2,
    X_vvrr=44.5, X_dd=-88.7, X_udd=290.0,
    Y_vdot=-311.7, Y_rdot=-4.2, Y_v=-782.3, Y_vvv=-2814.1, Y_r=60.6, Y_rrr=23.4, Y_vrr=-410.8,
    Y_vvr=1058.2, Y_d=135.7, Y_ddd=-56.6, Y_ud=-289.5, Y_uddd=98.5,
    N_vdot=-4.2, N_rdot=-19.3, N_v=-230.8, N_vvv=0.0, N_r=-90.9, N_rrr=-40.4, N_vrr=-101.1,
    N_vvr=-833.2, N_d=-64.4, N_ddd=27.1, N_ud=139.8, N_uddd=-47.5,
)


@dataclass(frozen=True)
class AbkParams:
    name: str = "GMS-inland"
    U0: float = 2.777
    L: float = 105.0
    B: float = 9.5
    T: float = 2.8
    xG: float = 0.887
    m: float = 2_478_451.0
    rzz: float = 24.526
    rho: float = 1000.0
    c: dict = field(default_factory=lambda: {k: v * 1e-5 for k, v in _COEF.items()})
    delta_max: float = math.radians(35.0)
    delta_rate_max: float = math.radians(5.0)   # inland twin rudders: typically faster than IMO min
    T_delta: float = 1.0
    hT_cap: float = 8.0

    @property
    def d(self):  # draft alias for geometry code
        return self.T


GMS = AbkParams()


def _sw(name, hT, x, M=np):
    al, a, b, c = SW[name]
    return (a * x * x + b * x + c) * hT ** (-al) + 1.0


def _abs(M, x):
    return np.abs(x) if M is np else M.fabs(x)


def forces(p: AbkParams, u, v, r, delta, h, M=np):
    """Hydrodynamic forces (X, Y, N) [N, N, Nm] for water-relative (u, v, r); delta>0 = stbd turn."""
    c = p.c
    dn = -delta  # native rudder angle
    hT = h / p.T
    if M is np:
        hT = min(hT, p.hT_cap)
    else:
        hT = M.fmin(hT, p.hT_cap)
    U = M.sqrt(u * u + v * v) + 1e-6
    vp = v / U
    rp = r * p.L / U
    dup = (u - p.U0) / U
    av, ar = _abs(M, vp), _abs(M, rp)
    FX = ((c["X_u"] * dup + c["X_uu"] * dup ** 2) * _sw("Xu", hT, dup, M)
          + (c["X_vv"] * vp ** 2 + c["X_vvvv"] * vp ** 4) * _sw("Xv", hT, av, M)
          + (c["X_rr"] * rp ** 2 + c["X_vr"] * vp * rp + c["X_vvrr"] * vp ** 2 * rp ** 2)
          * _sw("Xvr", hT, av, M)
          + (c["X_dd"] * dn ** 2 + c["X_udd"] * dup * dn ** 2) * _sw("Xd", hT, dup, M))
    FY = ((c["Y_v"] * vp + c["Y_vvv"] * vp ** 3) * _sw("Yv", hT, av, M)
          + (c["Y_r"] * rp + c["Y_rrr"] * rp ** 3) * _sw("Yr", hT, ar, M)
          + (c["Y_vrr"] * vp * rp ** 2 + c["Y_vvr"] * vp ** 2 * rp) * _sw("Yvr", hT, av, M)
          + (c["Y_d"] * dn + c["Y_ddd"] * dn ** 3 + c["Y_ud"] * dup * dn + c["Y_uddd"] * dup * dn ** 3)
          * _sw("Yd", hT, dup, M))
    FN = ((c["N_v"] * vp + c["N_vvv"] * vp ** 3 + c["N_vrr"] * vp * rp ** 2) * _sw("Nv", hT, av, M)
          + (c["N_r"] * rp + c["N_rrr"] * rp ** 3) * _sw("Nr", hT, ar, M)
          + (c["N_vvr"] * vp ** 2 * rp) * _sw("Nvr", hT, av, M)
          + (c["N_d"] * dn + c["N_ddd"] * dn ** 3 + c["N_ud"] * dup * dn + c["N_uddd"] * dup * dn ** 3)
          * _sw("Nd", hT, dup, M))
    qF = 0.5 * p.rho * U * U * p.L ** 2
    return FX * qF, FY * qF, FN * qF * p.L


def mass_terms(p: AbkParams, h, M=np):
    c = p.c
    hT = h / p.T
    hT = min(hT, p.hT_cap) if M is np else M.fmin(hT, p.hT_cap)
    k = 0.5 * p.rho
    am_u = c["X_udot"] * k * p.L ** 3 * _sw("Xu_dot", hT, 0.0, M)
    am_vv = c["Y_vdot"] * k * p.L ** 3 * _sw("Yv_dot", hT, 0.0, M)
    am_vr = c["Y_rdot"] * k * p.L ** 4 * _sw("Yr_dot", hT, 0.0, M)
    am_rv = c["N_vdot"] * k * p.L ** 4 * _sw("Nv_dot", hT, 0.0, M)
    am_rr = c["N_rdot"] * k * p.L ** 5 * _sw("Nr_dot", hT, 0.0, M)
    Izz = p.m * p.rzz ** 2
    a11 = p.m - am_u
    a22 = p.m - am_vv
    a23 = p.m * p.xG - am_vr
    a32 = p.m * p.xG - am_rv
    a33 = Izz - am_rr
    return a11, a22, a23, a32, a33


def accelerations(p: AbkParams, u, v, r, delta, h, ac_body=(0.0, 0.0), dX=0.0, M=np):
    """(u_dot, v_dot, r_dot) of the water-relative velocities.

    ac_body: rate of change of the encountered current in body axes (non-uniform current).
    dX: optional surge force increment [N] (propulsion change approximation).
    """
    FX, FY, FN = forces(p, u, v, r, delta, h, M)
    a11, a22, a23, a32, a33 = mass_terms(p, h, M)
    acx, acy = ac_body
    m, xG = p.m, p.xG
    fx = FX + dX + m * v * r + m * xG * r * r - m * acx
    fy = FY - m * u * r - m * acy
    fn = FN - m * xG * u * r - m * xG * acy
    det = a22 * a33 - a23 * a32
    udot = fx / a11
    vdot = (a33 * fy - a23 * fn) / det
    rdot = (-a32 * fy + a22 * fn) / det
    return udot, vdot, rdot
