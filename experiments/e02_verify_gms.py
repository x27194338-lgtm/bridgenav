"""E02: verify the inland-vessel (GMS, Yang & el Moctar 2024) implementation.

1. Accelerations vs. the reference implementation pymaneuvering (MIT) on random states/depths
   (rudder sign mapped: ours delta>0 = starboard turn = pymaneuvering delta<0 in the NED frame).
2. Standard manoeuvres (turning circle 35 deg, zig-zag 10/10 and 20/20) at h/T = 8, 3, 1.5,
   for reporting and for later comparison with the published values (pending access to the paper).
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "src"))
from bridgenav import abkowitz as ab  # noqa: E402
from pymaneuvering import Vessel, VTYPE  # noqa: E402

p = ab.GMS
ref = Vessel(new_from=VTYPE.GMS_LIKE)
rng = np.random.default_rng(0)
errs = []
for _ in range(2000):
    u = rng.uniform(1.0, 4.0)
    v = rng.uniform(-0.6, 0.6)
    r = rng.uniform(-0.03, 0.03)
    d = math.radians(rng.uniform(-35, 35))
    h = p.T * rng.uniform(1.2, 10.0)
    ours = np.array(ab.accelerations(p, u, v, r, d, h))
    theirs = np.array(ref.step(X=np.array([u, v, r]), delta=-d, psi=0.0, water_depth=h))
    errs.append(np.abs(ours - theirs) / (np.abs(theirs) + 1e-6))
errs = np.array(errs)
print(f"max relative difference vs pymaneuvering over 2000 random states: "
      f"{errs.max(axis=0)} (u_dot, v_dot, r_dot)")


def rhs(s, delta_cmd, h):
    x, y, psi, u, v, r, delta = s
    udot, vdot, rdot = ab.accelerations(p, u, v, r, delta, h)
    ddot = np.clip((delta_cmd - delta) / p.T_delta, -p.delta_rate_max, p.delta_rate_max)
    return np.array([u * math.cos(psi) - v * math.sin(psi), u * math.sin(psi) + v * math.cos(psi),
                     r, udot, vdot, rdot, ddot])


def rk4(s, dc, h, dt):
    k1 = rhs(s, dc, h)
    k2 = rhs(s + dt / 2 * k1, dc, h)
    k3 = rhs(s + dt / 2 * k2, dc, h)
    k4 = rhs(s + dt * k3, dc, h)
    return s + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)


def turning(delta_deg, h, T=600.0, dt=0.2):
    s = np.array([0, 0, 0, p.U0, 0, 0, 0.0])
    tr = [s]
    for _ in range(int(T / dt)):
        s = rk4(s, math.radians(delta_deg), h, dt)
        tr.append(s)
    tr = np.array(tr)
    psi = np.unwrap(tr[:, 2]) * np.sign(delta_deg)
    i90, i180 = np.argmax(psi >= math.pi / 2), np.argmax(psi >= math.pi)
    if psi.max() < math.pi:
        return float("nan"), float("nan"), float("nan")
    U_ss = math.hypot(tr[-1, 3], tr[-1, 4])
    return tr[i90, 0] / p.L, abs(tr[i180, 1]) / p.L, U_ss / p.U0


def zigzag(a_deg, h, T=600.0, dt=0.2):
    a = math.radians(abs(a_deg))
    sg = 1.0 if a_deg > 0 else -1.0
    s = np.array([0, 0, 0, p.U0, 0, 0, 0.0])
    dc = sg * a
    ps = []
    for _ in range(int(T / dt)):
        if dc == sg * a and sg * s[2] >= a:
            dc = -sg * a
        elif dc == -sg * a and sg * s[2] <= -a:
            dc = sg * a
        s = rk4(s, dc, h, dt)
        ps.append(sg * math.degrees(s[2]))
    ps = np.array(ps)
    ext = [ps[i] for i in range(1, len(ps) - 1) if (ps[i] - ps[i - 1]) * (ps[i + 1] - ps[i]) < 0]
    return ext[0] - abs(a_deg), -ext[1] - abs(a_deg)


print(f"\nGMS L={p.L} m, B={p.B} m, T={p.T} m, U0={p.U0} m/s, rudder rate "
      f"{math.degrees(p.delta_rate_max):.1f} deg/s")
for hT in (8.0, 3.0, 1.5, 1.2):
    h = hT * p.T
    AD, DT, Ur = turning(35, h)
    o10 = zigzag(10, h)
    o20 = zigzag(20, h)
    print(f"h/T={hT:4.1f}: turning 35: A_D/L={AD:.2f}, D_T/L={DT:.2f}, U_ss/U0={Ur:.2f}; "
          f"10/10 OSA1={o10[0]:.1f} OSA2={o10[1]:.1f}; 20/20 OSA1={o20[0]:.1f} deg")
