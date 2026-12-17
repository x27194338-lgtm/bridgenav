"""Along-channel scale of the flow-direction error at the St. Louis bridges (between-bridge term).

The error model of the planner (stochlin.CurrentErrorModel) treats the direction error as ONE rotation of the
whole predicted flow, constant along the passage. The V2 real-error runs showed designs that infer the error
from the ship's drift failing at the second bridge (notes/v2_info_results_analysis.md). This script tests,
on the three USGS surveys, whether the cross-channel error a ship meets is constant along the reach.

Data. For a survey pair (prior i, truth j) and every transect of the truth survey inside the common region,
the cross-channel residual r_n = v_n,j - (S_j / S_i) v_n,i (known discharge) is averaged over three lanes
(centres -80, 0, 80 m, +-20 m: 40 m apart, more than the residual's cross-channel correlation length of about
30 m, so the local parts of different lanes are nearly independent) and divided by S_j: the lane-mean
flow-direction error a(s) in radians. Model, for pair p, lane l, transect at s (bridgenav.errfit):

    a_pl(s) = g_p + m_p(s) + e_pl(s),   g_p global rotation, m_p mid-scale (squared-exponential, length ell,
                                        shared by the lanes), e_pl local.

Dependence. The three pairs are not independent: the angle error 2016->2024 is (up to interpolation) the sum
of 2016->2020 and 2020->2024. Pooled fits therefore use TWO pairs; all three choices are reported.

Test. The likelihood ratio against the V2 model (sd_m = 0) is referred to a parametric bootstrap, not to a
chi-square: under the null every non-global part of the residual is a short-range field (point standard
deviation and lengths of the calibration in results/v2/calib_current.json; along-channel length 50 m, more
than the transect data support, which favours the null), sampled at the data's transects and lanes.

Leave one survey out (planner models of the real-error benchmark): the one pair without the true survey.

Output: results/v2/calib_rotation.json (+ printed summary). About two minutes.
Usage:  python experiments/v2/calib_rotation_scale.py [--boot 200]
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from bridgenav.realscene import load_site  # noqa: E402
from bridgenav.pathref import RefPath  # noqa: E402
from bridgenav.currents_adcp import load_usgs_da_velocity, to_path_frame, ADCPField  # noqa: E402
from bridgenav.site_stlouis import CELL, CENTER  # noqa: E402
from bridgenav.errfit import fit  # noqa: E402

SURV = {"2016": "data/usgs_stl_2016", "2020": "data/usgs_stl_2020", "2024": "data/usgs_stl_2024"}
PAIRS = [("2016", "2020"), ("2016", "2024"), ("2020", "2024")]
LANES = (-80.0, 0.0, 80.0)
HALF = 20.0
STEP = 5.0
S_RANGE = (1940.0, 2440.0)
NULL_ELL_S = 50.0           # along-channel length of the null's short-range field (m), generous to the null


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


def lane_offsets():
    return np.arange(-HALF, HALF + 1e-6, STEP)


def lane_profiles(F, i, j, S):
    """(s (K,), A_n (K, lanes), A_t (K, lanes)): lane-mean cross / along residual of truth j vs prior i, / S_j."""
    a = S[j] / S[i]
    ss, An, At = [], [], []
    for (sc, pt, pn, nmin, nmax) in F[j].transects:
        if not (S_RANGE[0] <= sc <= S_RANGE[1]):
            continue
        rn, rt = [], []
        for n0 in LANES:
            ng = n0 + lane_offsets()
            vt_j = np.interp(ng, F[j].n_grid, pt)
            vn_j = np.interp(ng, F[j].n_grid, pn)
            vi = np.array([F[i].velocity_sn(sc, n) for n in ng])
            rn.append(np.mean(vn_j - a * vi[:, 1]) / S[j])
            rt.append(np.mean(vt_j - a * vi[:, 0]) / S[j])
        ss.append(sc)
        An.append(rn)
        At.append(rt)
    return np.array(ss), np.array(An), np.array(At)


def lr_fit(data):
    m1, m0 = fit(data, mid=True), fit(data, mid=False)
    return m1, m0, 2.0 * (m0["nll"] - m1["nll"])


def null_sampler(s, sd_field, ell_s, ell_n, rng):
    """Draws of lane-mean profiles (K, lanes) of a short-range field (point sd `sd_field`, rad-equivalent)."""
    off = lane_offsets()
    pts = np.array([(sk, n0 + o) for sk in s for n0 in LANES for o in off])
    d_s = pts[:, None, 0] - pts[None, :, 0]
    d_n = pts[:, None, 1] - pts[None, :, 1]
    C = sd_field ** 2 * np.exp(-0.5 * (d_s / ell_s) ** 2 - 0.5 * (d_n / ell_n) ** 2)
    L = np.linalg.cholesky(C + 1e-12 * np.eye(len(pts)))
    K, nl, no = len(s), len(LANES), len(off)

    def draw():
        return (L @ rng.standard_normal(len(pts))).reshape(K, nl, no).mean(axis=2)
    return draw


def bootstrap(data, null, field, n_boot, rng):
    """Null distribution of the likelihood ratio: the fitted global rotation + a short-range field."""
    samplers = [null_sampler(s, field["sd"], NULL_ELL_S, field["ell_n"], rng) for s, _ in data]
    lrs, ells = [], []
    for _ in range(n_boot):
        sim = [(s, null["sd_g"] * rng.standard_normal() + smp()) for (s, _), smp in zip(data, samplers)]
        m1, m0, lr = lr_fit(sim)
        lrs.append(lr)
        ells.append(m1["ell"])
    return np.array(lrs), np.array(ells)


def describe(name, m1, m0, lr, p=None):
    ok = [q["ell"] for q in m1["profile"] if q["nll"] - m1["nll"] <= 1.92]
    pt = "" if p is None else f", bootstrap p {p:.3f}"
    print(f"{name:>22s}: global {math.degrees(m1['sd_g']):.2f} deg, mid-scale {math.degrees(m1['sd_m']):.2f} deg at "
          f"ell {m1['ell']:.0f} m (profile {min(ok):.0f}-{max(ok):.0f} m), local {math.degrees(m1['sd_e']):.2f} deg | "
          f"V2 model: global {math.degrees(m0['sd_g']):.2f} deg | LR {lr:.1f}{pt}")
    return dict(mid=m1, null=m0, lr=float(lr), ell_profile=[min(ok), max(ok)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=200)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    F = fields()
    cal = json.loads((ROOT / "results/v2/calib_current.json").read_text())
    S = cal["mean_speed"]
    field = dict(sd=float(cal["pooled"]["rel_n"]), ell_n=float(cal["pooled"]["ell_n"]))
    prof = {}
    for i, j in PAIRS:
        s, An, At = lane_profiles(F, i, j, S)
        prof[f"{i}->{j}"] = dict(s=s.tolist(), angle_deg=np.degrees(An).tolist(), along_rel=At.tolist())
        print(f"{i}->{j}: lane-mean direction error (deg), lanes {LANES}:")
        for k in range(len(s)):
            print(f"   s = {s[k]:6.0f}: " + " ".join(f"{v:+5.1f}" for v in np.degrees(An[k])))
    ang = {p: (np.asarray(v["s"]), np.radians(np.asarray(v["angle_deg"]))) for p, v in prof.items()}
    out = dict(lanes=list(LANES), half=HALF, null_field=dict(field, ell_s=NULL_ELL_S), n_boot=a.boot, profiles=prof,
               two_pair={}, loo={}, along={})
    print(f"\ndirection error; null field: point sd {math.degrees(field['sd']):.2f} deg-equivalent, lengths "
          f"{NULL_ELL_S:.0f} m along / {field['ell_n']:.0f} m across; {a.boot} bootstrap replicates per test")
    for combo in itertools.combinations(sorted(ang), 2):
        data = [ang[p] for p in combo]
        m1, m0, lr = lr_fit(data)
        lrs, ells = bootstrap(data, m0, field, a.boot, rng)
        p = float((1 + np.sum(lrs >= lr)) / (1 + len(lrs)))
        rec = describe(" + ".join(combo), m1, m0, lr, p)
        rec.update(p_boot=p, null_lr_q95=float(np.quantile(lrs, 0.95)), null_lr_median=float(np.median(lrs)),
                   null_ell_ge_150=float(np.mean(ells >= 150.0)))
        out["two_pair"][" + ".join(combo)] = rec
    m1, m0, lr = lr_fit(list(ang.values()))
    out["all_three_dependent"] = describe("all three (dependent)", m1, m0, lr)
    for left in SURV:
        keep = [d for p, d in ang.items() if left not in p.split("->")]
        m1, m0, lr = lr_fit(keep)
        out["loo"][left] = dict(angle_deg=describe(f"without {left}", m1, m0, lr))
    along = {p: (np.asarray(v["s"]), np.asarray(v["along_rel"])) for p, v in prof.items()}
    for combo in itertools.combinations(sorted(along), 2):
        m1, m0, lr = lr_fit([along[p] for p in combo])
        out["along"][" + ".join(combo)] = dict(mid=m1, null=m0, lr=float(lr))
        print(f"   speed error {' + '.join(combo)}: mid-scale {100 * m1['sd_m']:.2f} % at {m1['ell']:.0f} m, local "
              f"{100 * m1['sd_e']:.2f} % | LR {lr:.1f}")
    dst = ROOT / "results/v2/calib_rotation.json"
    dst.write_text(json.dumps(out, indent=1))
    print("wrote", dst)


if __name__ == "__main__":
    main()
