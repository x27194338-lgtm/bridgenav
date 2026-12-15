"""3-DOF MMG manoeuvring model (Yasukawa & Yoshimura, 2015, J. Mar. Sci. Technol. 20:37-52).

The hydrodynamic coefficients are those published for the KVLCC2 model (L_pp = 7 m, scale 1/45.7),
which is the standard SIMMAN benchmark hull. Non-dimensional coefficients are applied at any
length by Froude similarity (viscous scale effects ignored, as is common practice).

Conventions (MMG / Fossen NED):
  earth frame: x north, y east, psi heading from north, clockwise positive;
  body frame (midship origin): u forward, v_m starboard, r clockwise (bow to starboard) positive;
  rudder angle delta > 0 turns the bow to starboard (Yasukawa & Yoshimura sign convention).

Currents: the state carries WATER-RELATIVE velocities (u, v_m). Ground velocity = relative velocity
+ current.  For a spatially varying current V_c(p) we add the rigid-body inertial term
m * R^T (J_c p_dot), i.e. the change of the current encountered along the path (Fossen 2011,
Ch. 10, with the rotational part cancelling exactly). For a uniform current this term vanishes and
the model reduces to the standard relative-velocity MMG equations.

The same code runs with NumPy (simulation) or CasADi (optimal control): pass `M=np` or `M=ca`.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
import math
import numpy as np

RHO = 1025.0  # kg/m^3 (sea water; use 1000 for fresh water rivers)


@dataclass(frozen=True)
class MMGParams:
    name: str = "KVLCC2"
    # principal particulars (model scale published values; rescaled via `scaled`)
    L: float = 7.00          # L_pp [m]
    B: float = 1.27          # breadth [m]
    d: float = 0.46          # draft [m]
    nabla: float = 3.27      # displacement volume [m^3]
    xG: float = 0.25         # longitudinal CoG from midship [m]
    Dp: float = 0.216        # propeller diameter [m]
    HR: float = 0.345        # rudder span [m]
    AR: float = 0.0539       # rudder area [m^2]
    rho: float = 1025.0
    # non-dimensional hull coefficients (Yasukawa & Yoshimura 2015, Table 2, KVLCC2)
    mx_: float = 0.022
    my_: float = 0.223
    Jz_: float = 0.011
    R0_: float = 0.022
    Xvv: float = -0.040
    Xvr: float = 0.002
    Xrr: float = 0.011
    Xvvvv: float = 0.771
    Yv: float = -0.315
    Yr: float = 0.083
    Yvvv: float = -1.607
    Yvvr: float = 0.379
    Yvrr: float = -0.391
    Yrrr: float = 0.008
    Nv: float = -0.137
    Nr: float = -0.049
    Nvvv: float = -0.030
    Nvvr: float = -0.294
    Nvrr: float = 0.055
    Nrrr: float = -0.013
    # propeller
    tP: float = 0.220
    wP0: float = 0.40
    k0: float = 0.2931
    k1: float = -0.2753
    k2: float = -0.1385
    C1: float = 2.0
    C2_pos: float = 1.6
    C2_neg: float = 1.1
    xP_: float = -0.48
    # rudder
    tR: float = 0.387
    aH: float = 0.312
    xH_: float = -0.464
    xR_: float = -0.5
    eps: float = 1.09
    kappa: float = 0.50
    lR_: float = -0.710
    gR_neg: float = 0.395
    gR_pos: float = 0.640
    f_alpha: float = 2.747
    # actuators (full-scale steering gear: IMO 35->-30 deg in 28 s ~ 2.32 deg/s)
    delta_max: float = math.radians(35.0)
    delta_rate_max: float = math.radians(2.32)
    T_delta: float = 2.5       # rudder servo time constant [s] (full scale)
    n_rate_max: float = 0.05   # propeller acceleration limit [rps/s] (full scale, set in scaled())

    # ---- derived quantities ----
    @property
    def m(self) -> float:
        return self.rho * self.nabla

    @property
    def IzG(self) -> float:
        return self.m * (0.25 * self.L) ** 2

    @property
    def nd(self) -> float:  # 0.5 rho L d
        return 0.5 * self.rho * self.L * self.d

    @property
    def mx(self) -> float:
        return self.mx_ * self.nd * self.L

    @property
    def my(self) -> float:
        return self.my_ * self.nd * self.L

    @property
    def Jz(self) -> float:
        return self.Jz_ * self.nd * self.L ** 3

    @property
    def eta(self) -> float:
        return self.Dp / self.HR

    @property
    def xP(self) -> float:
        return self.xP_ * self.L

    @property
    def xR(self) -> float:
        return self.xR_ * self.L

    @property
    def xH(self) -> float:
        return self.xH_ * self.L

    def scaled(self, L_new: float, rho: float | None = None, name: str | None = None,
               delta_rate_max_deg: float = 2.32) -> "MMGParams":
        """Geometrically similar ship of length L_new (Froude similarity)."""
        s = L_new / self.L
        return replace(
            self,
            name=name or f"{self.name}-L{L_new:.0f}",
            L=self.L * s, B=self.B * s, d=self.d * s, nabla=self.nabla * s ** 3,
            xG=self.xG * s, Dp=self.Dp * s, HR=self.HR * s, AR=self.AR * s ** 2,
            rho=self.rho if rho is None else rho,
            delta_rate_max=math.radians(delta_rate_max_deg),
            n_rate_max=0.05,
        )


KVLCC2_MODEL = MMGParams()
# Full-scale KVLCC2 (L_pp = 320 m) and a Panamax-size geometrically similar tanker (L_pp = 200 m)
KVLCC2_FULL = KVLCC2_MODEL.scaled(320.0, name="KVLCC2-full")


def _where(M, cond, a, b):
    if M is np:
        return np.where(cond, a, b)
    return M.if_else(cond, a, b)


def _abs(M, x):
    return np.abs(x) if M is np else M.fabs(x)


def _smooth_sign_select(M, x, a_pos, a_neg, k=None):
    """Select a_pos for x>0, a_neg for x<0. Exact (np) or smooth tanh blend (CasADi)."""
    if M is np:
        return np.where(x > 0, a_pos, a_neg)
    s = 0.5 * (1 + M.tanh(x / 1e-3)) if k is None else 0.5 * (1 + M.tanh(k * x))
    return a_neg + (a_pos - a_neg) * s


def mmg_forces(p: MMGParams, u, vm, r, delta, nP, M=np):
    """Hull, propeller and rudder forces (X, Y, N about midship) for relative velocities."""
    L, d = p.L, p.d
    U2 = u * u + vm * vm + 1e-9
    U = M.sqrt(U2)
    v_ = vm / U
    r_ = r * L / U
    # hull
    XH_ = -p.R0_ + p.Xvv * v_ ** 2 + p.Xvr * v_ * r_ + p.Xrr * r_ ** 2 + p.Xvvvv * v_ ** 4
    YH_ = (p.Yv * v_ + p.Yr * r_ + p.Yvvv * v_ ** 3 + p.Yvvr * v_ ** 2 * r_
           + p.Yvrr * v_ * r_ ** 2 + p.Yrrr * r_ ** 3)
    NH_ = (p.Nv * v_ + p.Nr * r_ + p.Nvvv * v_ ** 3 + p.Nvvr * v_ ** 2 * r_
           + p.Nvrr * v_ * r_ ** 2 + p.Nrrr * r_ ** 3)
    q = 0.5 * p.rho * L * d * U2
    XH = q * XH_
    YH = q * YH_
    NH = q * L * NH_
    # propeller
    beta = M.arctan2(-vm, u) if M is np else M.atan2(-vm, u)
    betaP = beta - p.xP_ * r_
    C2 = _smooth_sign_select(M, betaP, p.C2_pos, p.C2_neg)
    wP = 1 - (1 - p.wP0) * (1 + (1 - M.exp(-p.C1 * _abs(M, betaP))) * (C2 - 1))
    nP_safe = _where(M, _abs(M, nP) < 1e-6, 1e-6, nP) if M is np else nP + 1e-9
    JP = u * (1 - wP) / (nP_safe * p.Dp)
    KT = p.k0 + p.k1 * JP + p.k2 * JP ** 2
    XP = (1 - p.tP) * p.rho * nP ** 2 * p.Dp ** 4 * KT
    # rudder
    betaR = beta - p.lR_ * r_
    gR = _smooth_sign_select(M, betaR, p.gR_pos, p.gR_neg)
    vR = U * gR * betaR
    # flow accelerated by propeller (guard sqrt argument)
    arg = 1 + 8 * KT / (math.pi * JP ** 2 + 1e-9)
    if M is np:
        arg = np.maximum(arg, 0.0)
    else:
        arg = M.fmax(arg, 0.0)
    uR = p.eps * u * (1 - wP) * M.sqrt(p.eta * (1 + p.kappa * (M.sqrt(arg) - 1)) ** 2 + (1 - p.eta))
    UR2 = uR ** 2 + vR ** 2
    alphaR = delta - (M.arctan2(vR, uR) if M is np else M.atan2(vR, uR))
    FN = 0.5 * p.rho * p.AR * UR2 * p.f_alpha * M.sin(alphaR)
    XR = -(1 - p.tR) * FN * M.sin(delta)
    YR = -(1 + p.aH) * FN * M.cos(delta)
    NR = -(p.xR + p.aH * p.xH) * FN * M.cos(delta)
    return XH + XR + XP, YH + YR, NH + NR


def mass_matrix(p: MMGParams):
    m, xG = p.m, p.xG
    return np.array([
        [m + p.mx, 0.0, 0.0],
        [0.0, m + p.my, xG * m],
        [0.0, xG * m, p.IzG + xG ** 2 * m + p.Jz],
    ])


def accelerations(p: MMGParams, u, vm, r, delta, nP, ac_body=(0.0, 0.0), M=np):
    """Solve the MMG equations for (u_dot, vm_dot, r_dot).

    ac_body: rate of change of the current encountered along the path, expressed in body axes
    (R^T J_c p_dot); zero for uniform currents.
    """
    X, Y, N = mmg_forces(p, u, vm, r, delta, nP, M=M)
    m, xG = p.m, p.xG
    acx, acy = ac_body
    # move velocity-dependent inertial terms to the right-hand side
    fx = X + (m + p.my) * vm * r + xG * m * r ** 2 - m * acx
    fy = Y - (m + p.mx) * u * r - m * acy
    fn = N - xG * m * u * r - xG * m * acy
    a11 = m + p.mx
    a22 = m + p.my
    a23 = xG * m
    a33 = p.IzG + xG ** 2 * m + p.Jz
    det = a22 * a33 - a23 * a23
    udot = fx / a11
    vdot = (a33 * fy - a23 * fn) / det
    rdot = (-a23 * fy + a22 * fn) / det
    return udot, vdot, rdot


class CurrentField:
    """Base class: depth-averaged current V_c(x, y) in earth frame (north, east) [m/s]."""

    def velocity(self, x, y):
        raise NotImplementedError

    def jacobian(self, x, y, h=0.5):
        """Finite-difference Jacobian dV/d(x,y) (2x2)."""
        vxp = np.array(self.velocity(x + h, y))
        vxm = np.array(self.velocity(x - h, y))
        vyp = np.array(self.velocity(x, y + h))
        vym = np.array(self.velocity(x, y - h))
        return np.column_stack(((vxp - vxm) / (2 * h), (vyp - vym) / (2 * h)))


class UniformCurrent(CurrentField):
    def __init__(self, vx=0.0, vy=0.0):
        self.v = (float(vx), float(vy))

    def velocity(self, x, y):
        return self.v

    def jacobian(self, x, y, h=0.5):
        return np.zeros((2, 2))


def state_derivative(p: MMGParams, state, cmd, current: CurrentField | None = None):
    """Full simulation RHS (NumPy).

    state = [x, y, psi, u, vm, r, delta, nP]   (u, vm relative to water)
    cmd   = [delta_cmd, nP_cmd]
    """
    x, y, psi, u, vm, r, delta, nP = state
    delta_cmd, nP_cmd = cmd
    c, s = math.cos(psi), math.sin(psi)
    if current is None:
        vcx = vcy = 0.0
        J = None
    else:
        vcx, vcy = current.velocity(x, y)
        J = current.jacobian(x, y)
    xdot = u * c - vm * s + vcx
    ydot = u * s + vm * c + vcy
    if J is not None:
        a_earth = J @ np.array([xdot, ydot])
        acx = c * a_earth[0] + s * a_earth[1]
        acy = -s * a_earth[0] + c * a_earth[1]
    else:
        acx = acy = 0.0
    udot, vdot, rdot = accelerations(p, u, vm, r, delta, nP, (acx, acy), M=np)
    # steering gear: first-order servo with rate limit
    dcmd = np.clip(delta_cmd, -p.delta_max, p.delta_max)
    ddot = np.clip((dcmd - delta) / p.T_delta, -p.delta_rate_max, p.delta_rate_max)
    ndot = np.clip((nP_cmd - nP) / 5.0, -p.n_rate_max, p.n_rate_max)
    return np.array([xdot, ydot, r, udot, vdot, rdot, ddot, ndot])


def rk4_step(p, state, cmd, dt, current=None):
    k1 = state_derivative(p, state, cmd, current)
    k2 = state_derivative(p, state + 0.5 * dt * k1, cmd, current)
    k3 = state_derivative(p, state + 0.5 * dt * k2, cmd, current)
    k4 = state_derivative(p, state + dt * k3, cmd, current)
    return state + dt / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)


def propeller_rps_for_speed(p: MMGParams, U: float, tol=1e-8) -> float:
    """Self-propulsion point: rps giving straight-line steady speed U (X = 0)."""
    from scipy.optimize import brentq

    def f(n):
        X, _, _ = mmg_forces(p, U, 0.0, 0.0, 0.0, n, M=np)
        return X

    n_hi = 1.0
    while f(n_hi) < 0:
        n_hi *= 2
    return brentq(f, 1e-4, n_hi, xtol=tol)
