"""Uniform vessel interface used by the planner and simulator (MMG KVLCC2-type or Abkowitz GMS)."""
from __future__ import annotations

from dataclasses import dataclass, replace
import math
import numpy as np

from . import mmg
from . import abkowitz as ab


@dataclass
class Vessel:
    kind: str            # "mmg" or "abk"
    p: object            # MMGParams or AbkParams
    L: float
    B: float
    U0: float            # nominal speed through water [m/s]
    nP: float = 0.0      # fixed propeller rps (MMG only)
    depth: float | None = None   # default water depth [m] (Abkowitz needs it)
    # footprint: bow_frac = 0 -> L x B rectangle (circumscribes any hull of length L and beam B,
    # hence conservative for clearance certificates); bow_frac > 0 -> pentagon with a pointed bow
    # (NOT conservative for full-bodied bows; kept for comparison only)
    bow_frac: float = 0.0

    @property
    def delta_max(self):
        return self.p.delta_max

    @property
    def delta_rate_max(self):
        return self.p.delta_rate_max

    def acc(self, u, v, r, delta, ac_body=(0.0, 0.0), depth=None, M=np, nP=None):
        if self.kind == "mmg":
            return mmg.accelerations(self.p, u, v, r, delta, self.nP if nP is None else nP,
                                     ac_body, M=M)
        h = self.depth if depth is None else depth
        return ab.accelerations(self.p, u, v, r, delta, h, ac_body, M=M)

    def hull_vertices_body(self):
        """Footprint vertices in the body frame (origin at midship, x forward, y starboard)."""
        L, B = self.L, self.B
        if self.bow_frac <= 0.0:
            return np.array([[L / 2, B / 2], [-L / 2, B / 2], [-L / 2, -B / 2], [L / 2, -B / 2]])
        xs = L / 2 - self.bow_frac * L
        return np.array([[L / 2, 0.0], [xs, B / 2], [-L / 2, B / 2], [-L / 2, -B / 2], [xs, -B / 2]])

    def steady_straight(self):
        """Water-relative state for straight steady motion at the nominal speed."""
        return np.array([self.U0, 0.0, 0.0])


def kvlcc2(L=200.0, U0=4.0, rho=1000.0, rudder_rate_deg=2.32):
    """KVLCC2-form full-scale ship (MMG standard coefficients), deep water."""
    p = mmg.KVLCC2_MODEL.scaled(L, rho=rho, delta_rate_max_deg=rudder_rate_deg)
    # full-scale resistance (ITTC-57 with the L3-derived form factor, see E00) and wake
    Re = U0 * L / 1.14e-6
    cf = 0.075 / (math.log10(Re) - 2.0) ** 2
    S = 27194.0 * (L / 320.0) ** 2
    R0 = 1.316 * cf * S / (L * p.d)
    p = replace(p, R0_=R0, wP0=0.35, T_delta=2.5)
    nP = mmg.propeller_rps_for_speed(p, U0)
    return Vessel("mmg", p, L=p.L, B=p.B, U0=U0, nP=nP)


def gms(depth=10.0, rudder_rate_deg=5.0, U0=None):
    p = replace(ab.GMS, delta_rate_max=math.radians(rudder_rate_deg))
    if U0 is not None:
        p = replace(p, U0=U0)
    return Vessel("abk", p, L=p.L, B=p.B, U0=p.U0, depth=depth)


@dataclass
class MismatchedVessel(Vessel):
    """The 'true' ship of a model-mismatch test: the same model with the rudder forces scaled by
    `rudder_gain` (e.g. 0.8 = 20 % less effective rudder than the planner assumes) and the
    hydrodynamic yaw/sway response to the hull velocities unchanged. Used only by the simulator."""
    rudder_gain: float = 1.0

    def acc(self, u, v, r, delta, ac_body=(0.0, 0.0), depth=None, M=np, nP=None):
        return Vessel.acc(self, u, v, r, self.rudder_gain * delta, ac_body, depth=depth, M=M, nP=nP)


def mismatched(v: Vessel, rudder_gain: float) -> MismatchedVessel:
    return MismatchedVessel(kind=v.kind, p=v.p, L=v.L, B=v.B, U0=v.U0, nP=v.nP, depth=v.depth,
                            bow_frac=v.bow_frac, rudder_gain=float(rudder_gain))
