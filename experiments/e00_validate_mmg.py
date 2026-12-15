"""E00: verification of the MMG implementation against Yasukawa & Yoshimura (2015).

Settings follow Sect. 5.1 of the paper: U0 = 15.5 kn full scale (1.179 m/s for the L7 model),
rudder rate 1.76 deg/s full scale (Froude-scaled for the model), radius of gyration 0.25 L,
propeller revolution fixed at the self-propulsion value for U0. Hull resistance in the paper comes
from a 3-D (form-factor) extrapolation; we use R0' estimated the same way (ITTC-57 line with the
form factor implied by R0' = 0.022 of the L3 captive model).
Targets (paper, 'Cal.' columns): Table 4/5 (L7 model) and Tables 6/7 (full scale).
"""
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bridgenav.mmg import KVLCC2_MODEL, rk4_step, propeller_rps_for_speed  # noqa: E402

NU_FRESH, NU_SEA = 1.139e-6, 1.188e-6
S_FULL = 27194.0  # wetted surface of KVLCC2 full scale [m^2] (SIMMAN data)


def cf_ittc(Re):
    return 0.075 / (math.log10(Re) - 2.0) ** 2


def r0_prime(L, d, U, nu, scale_to_full, dCF=0.0):
    """R0' from ITTC-57 + form factor calibrated on the L3 model (R0' = 0.022 at 0.76 m/s)."""
    L3, d3, U3, S3 = 2.902, 0.189, 0.76, S_FULL / 110.0 ** 2
    CT3 = 0.022 * L3 * d3 / S3
    k = CT3 / cf_ittc(U3 * L3 / NU_FRESH) - 1.0
    S = S_FULL / scale_to_full ** 2
    CT = (1 + k) * cf_ittc(U * L / nu) + dCF
    return CT * S / (L * d), k


def setup(case):
    U0_full = 15.5 * 0.5144
    if case == "L7":
        s = 45.7
        U0 = U0_full / math.sqrt(s)
        R0, k = r0_prime(7.0, 0.46, U0, NU_FRESH, s)
        p = replace(KVLCC2_MODEL, R0_=R0, wP0=0.40, rho=1000.0,
                    delta_rate_max=math.radians(1.76 * math.sqrt(s)), T_delta=0.01)
    else:
        s = 1.0
        U0 = U0_full
        R0, k = r0_prime(320.0, 20.8, U0, NU_SEA, 1.0)
        base = KVLCC2_MODEL.scaled(320.0, rho=1025.0, delta_rate_max_deg=1.76)
        p = replace(base, R0_=R0, wP0=0.35, T_delta=0.01 * math.sqrt(45.7))
    n0 = propeller_rps_for_speed(p, U0)
    return p, U0, n0, R0, k


def turning(p, U0, n0, delta_deg, T_nd=20.0):
    dt = 0.01 * p.L / U0  # 100 steps per ship length
    s = np.array([0, 0, 0, U0, 0, 0, 0, n0], float)
    cmd = np.array([math.radians(delta_deg), n0])
    traj = [s.copy()]
    for _ in range(int(T_nd / 0.01)):
        s = rk4_step(p, s, cmd, dt)
        traj.append(s.copy())
    traj = np.array(traj)
    x, y, psi = traj[:, 0], traj[:, 1], np.unwrap(traj[:, 2])
    sg = np.sign(delta_deg)
    i90 = int(np.argmax(sg * psi >= math.pi / 2))
    i180 = int(np.argmax(sg * psi >= math.pi))
    return x[i90] / p.L, abs(y[i180]) / p.L


def zigzag(p, U0, n0, a_deg, T_nd=25.0):
    dt = 0.01 * p.L / U0
    a = math.radians(abs(a_deg))
    sg = 1.0 if a_deg > 0 else -1.0
    s = np.array([0, 0, 0, U0, 0, 0, 0, n0], float)
    dcmd = sg * a
    psis = []
    for _ in range(int(T_nd / 0.01)):
        psi = s[2]
        if dcmd == sg * a and sg * psi >= a:
            dcmd = -sg * a
        elif dcmd == -sg * a and sg * psi <= -a:
            dcmd = sg * a
        s = rk4_step(p, s, np.array([dcmd, n0]), dt)
        psis.append(sg * math.degrees(s[2]))
    psis = np.array(psis)
    ext = [psis[i] for i in range(1, len(psis) - 1)
           if (psis[i] - psis[i - 1]) * (psis[i + 1] - psis[i]) < 0]
    return ext[0] - abs(a_deg), -ext[1] - abs(a_deg)


targets = {
    "L7": dict(AD35=3.31, DT35=3.36, ADm35=3.26, DTm35=3.26,
               osa=[5.2, 15.8, 10.9, 7.6, 10.2, 14.5]),
    "full": dict(AD35=3.62, DT35=3.71, ADm35=3.56, DTm35=3.59,
                 osa=[5.8, 20.5, 11.8, 8.8, 12.6, 16.1]),
}
for case in ("L7", "full"):
    p, U0, n0, R0, k = setup(case)
    print(f"\n== {case}: L={p.L:.1f} m, U0={U0:.3f} m/s, R0'={R0:.4f} (form factor k={k:.3f}), "
          f"self-propulsion n={n0:.3f} rps")
    AD, DT = turning(p, U0, n0, 35)
    ADm, DTm = turning(p, U0, n0, -35)
    t = targets[case]
    print(f"turning +35: A_D'={AD:.2f} (paper {t['AD35']}), D_T'={DT:.2f} (paper {t['DT35']})")
    print(f"turning -35: A_D'={ADm:.2f} (paper {t['ADm35']}), D_T'={DTm:.2f} (paper {t['DTm35']})")
    o10 = zigzag(p, U0, n0, 10)
    o20 = zigzag(p, U0, n0, 20)
    om10 = zigzag(p, U0, n0, -10)
    om20 = zigzag(p, U0, n0, -20)
    ours = [o10[0], o10[1], o20[0], om10[0], om10[1], om20[0]]
    names = ["1st 10/10", "2nd 10/10", "1st 20/20", "1st -10/-10", "2nd -10/-10", "1st -20/-20"]
    for nme, o, tt in zip(names, ours, t["osa"]):
        print(f"OSA {nme:12s}: {o:5.1f} deg (paper {tt})")
