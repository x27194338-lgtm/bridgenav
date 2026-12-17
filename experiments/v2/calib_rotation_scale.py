"""Along-channel scale of the flow-direction error at the St. Louis bridges (between-bridge term).

The error model of the planner (stochlin.CurrentErrorModel) treats the direction error as ONE rotation of the
whole predicted flow, constant along the passage. The V2 real-error runs showed designs that infer the error
from the ship's drift failing at the second bridge (notes/v2_info_results_analysis.md). This script tests,
on the three USGS surveys, whether the cross-channel error a ship meets is constant along the reach.

For every independent survey pair (prior i, truth j; the reverse pair gives the negated angle) and every
transect of the truth survey inside the common region, the cross-channel residual
r_n = v_n,j - (S_j / S_i) v_n,i (known discharge) is averaged over four ship lanes (centres n0 = -90, -30, 30,
90 m, the placements of the real-error benchmark, +-50 m) and divided by the truth's mean speed S_j: the
lane-mean flow-direction error a(s) in radians. Model, for pair p, lane l, transect at s:

    a_pl(s) = g_p + m_p(s) + e_pl(s),   g_p ~ N(0, sd_g^2)                    global rotation,
                                        m_p ~ GP(0, sd_m^2 exp(-ds^2 / 2 ell^2)) mid-scale, shared by the lanes,
                                        e_pl(s) ~ N(0, sd_e^2) iid              local (lane, transect) part.

Maximum likelihood (profile over ell), pooled over the three pairs and leaving each survey out (the planner
of a real-error configuration may not use its true survey). Likelihood-ratio test against the V2 model
(sd_m = 0). Along-channel residuals are analysed the same way for a mid-scale speed-scale term.

Output: results/v2/calib_rotation.json (+ printed summary). Runs in under a minute.
Usage:  python experiments/v2/calib_rotation_scale.py
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.stats import chi2

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from bridgenav.realscene import load_site  # noqa: E402
from bridgenav.pathref import RefPath  # noqa: E402
from bridgenav.currents_adcp import load_usgs_da_velocity, to_path_frame, ADCPField  # noqa: E402
from bridgenav.site_stlouis import CELL, CENTER  # noqa: E402
from bridgenav.errfit import fit  # noqa: E402

SURV = {"2016": "data/usgs_stl_2016", "2020": "data/usgs_stl_2020", "2024": "data/usgs_stl_2024"}
PAIRS = [("2016", "2020"), ("2016", "2024"), ("2020", "2024")]
LANES = (-90.0, -30.0, 30.0, 90.0)
HALF = 50.0
S_RANGE = (1940.0, 2440.0)


def fields():
    site = load_site(str(ROOT / CELL), *CENTER, half_m=1700.0, name="StLouis")
    sl = site.sailing_line[::-1] if site.sailing_line[0, 0] < site.sailing_line[-1, 0] else site.sailing_line
    path = RefPath(sl, ds=2.0, smooth_m=60.0)
    F = {}
    for k, d in SURV.items():
        csv = sorted((ROOT / d).rglob("*DA-velocity.csv"))[0]
        x, y, vx, vy = load_usgs_da_velocity(csv, site.E0, site.N0)
        s, n, vt, vn = to_path_frame(path, x, y, vx, vy)
        F[k] = ADCPField(path, s, n, vt, vn)
    return F


def lane_profiles(F, i, j, S):
    """(s (K,), A_n (K, 4), A_t (K, 4)): lane-mean cross / along residual of truth j vs prior i, divided by S_j."""
    a = S[j] / S[i]
    ss, An, At = [], [], []
    for (sc, pt, pn, nmin, nmax) in F[j].transects:
        if not (S_RANGE[0] <= sc <= S_RANGE[1]):
            continue
        rn, rt = [], []
        for n0 in LANES:
            ng = np.arange(n0 - HALF, n0 + HALF + 1e-6, 5.0)
            vt_j = np.interp(ng, F[j].n_grid, pt)
            vn_j = np.interp(ng, F[j].n_grid, pn)
            vi = np.array([F[i].velocity_sn(sc, n) for n in ng])
            rn.append(np.mean(vn_j - a * vi[:, 1]) / S[j])
            rt.append(np.mean(vt_j - a * vi[:, 0]) / S[j])
        ss.append(sc)
        An.append(rn)
        At.append(rt)
    return np.array(ss), np.array(An), np.array(At)


def summary(name, data, comp, unit):
    """unit: ("deg", math.degrees) for the direction error, ("%", 100x) for the relative speed error."""
    m1 = fit(data, mid=True)
    m0 = fit(data, mid=False)
    u, f = unit
    lr = 2 * (m0["nll"] - m1["nll"])
    # sd_m and ell are added; ell is not identified under the null (the p value is approximate, Davies)
    p = float(chi2.sf(max(lr, 0.0), 2))
    ok = [q["ell"] for q in m1["profile"] if q["nll"] - m1["nll"] <= 1.92]
    print(f"{name:>14s} {comp}: global {f(m1['sd_g']):.2f} {u}, mid-scale {f(m1['sd_m']):.2f} {u} at ell {m1['ell']:.0f} m "
          f"(95 % profile {min(ok):.0f}-{max(ok):.0f} m), local {f(m1['sd_e']):.2f} {u} | V2 model: global "
          f"{f(m0['sd_g']):.2f}, local {f(m0['sd_e']):.2f} {u} | LR {lr:.1f}, p ~ {p:.3g}")
    return dict(mid=m1, null=m0, lr=lr, p_approx=p, ell_ci95=[min(ok), max(ok)])


def main():
    F = fields()
    S = json.loads((ROOT / "results/v2/calib_current.json").read_text())["mean_speed"]
    prof = {}
    for i, j in PAIRS:
        s, An, At = lane_profiles(F, i, j, S)
        prof[f"{i}->{j}"] = dict(s=s.tolist(), angle_deg=np.degrees(An).tolist(), along_rel=At.tolist())
        print(f"{i}->{j}: lane-mean direction error (deg) along the reach, lanes {LANES}:")
        for k in range(len(s)):
            print(f"   s = {s[k]:6.0f}: " + " ".join(f"{v:+5.1f}" for v in np.degrees(An[k])))
    out = dict(lanes=list(LANES), half=HALF, profiles=prof, pooled={}, loo={})
    for comp, key in (("direction (cross)", "angle_deg"), ("speed (along)", "along_rel")):
        conv = (lambda v: np.radians(np.asarray(v))) if key == "angle_deg" else (lambda v: np.asarray(v))
        unit = ("deg", math.degrees) if key == "angle_deg" else ("%", lambda v: 100.0 * v)
        data_all = {p: (np.asarray(prof[p]["s"]), conv(prof[p][key])) for p in prof}
        out["pooled"][key] = summary("pooled", list(data_all.values()), comp, unit)
        for left in SURV:
            keep = [d for p, d in data_all.items() if left not in p.split("->")]
            out["loo"].setdefault(left, {})[key] = summary(f"without {left}", keep, comp, unit)
    dst = ROOT / "results/v2/calib_rotation.json"
    dst.write_text(json.dumps(out, indent=1))
    print("wrote", dst)


if __name__ == "__main__":
    main()
