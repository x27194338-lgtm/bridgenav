"""How well does a previous ADCP survey predict the current a ship meets at the St. Louis bridges?

Uses the three USGS depth-averaged velocity surveys at site 34 (Poplar Street / MacArthur bridges:
May 2016, Aug 2020, May 2024). Each survey is interpolated in channel coordinates (currents_adcp.
ADCPField) on a common grid inside the reach and channel width covered by all three. For every
ordered pair (prior survey i, true survey j) the prior is scaled to the true mean along-channel
speed (i.e. the discharge is known) and the residual field r = v_j - (S_j/S_i) v_i is analysed:
point-wise standard deviation of the along- and cross-channel components and the empirical
correlation as a function of the separation along and across the channel. Also reports the
leave-one-transect-out interpolation error of each survey (small-scale part).

Output: results/v2/calib_current.json (+ printed summary). Runs in about a minute.
"""
import json
import sys
from itertools import permutations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from bridgenav.realscene import load_site  # noqa: E402
from bridgenav.pathref import RefPath  # noqa: E402
from bridgenav.currents_adcp import load_usgs_da_velocity, to_path_frame, ADCPField, leave_one_out  # noqa: E402
from bridgenav.site_stlouis import CELL, CENTER  # noqa: E402

SURV = {"2016": "data/usgs_stl_2016", "2020": "data/usgs_stl_2020", "2024": "data/usgs_stl_2024"}


def corr_lags(R, axis, max_lag):
    """Empirical correlation of a gridded residual field along one axis (lags in cells)."""
    R = R - np.nanmean(R)
    var = np.nanmean(R ** 2)
    out = []
    for k in range(max_lag + 1):
        if axis == 0:
            a, b = R[:R.shape[0] - k, :], R[k:, :]
        else:
            a, b = R[:, :R.shape[1] - k], R[:, k:]
        m = np.isfinite(a) & np.isfinite(b)
        out.append(float(np.mean(a[m] * b[m]) / var) if m.sum() > 10 else float("nan"))
    return out


def main():
    site = load_site(str(ROOT / CELL), *CENTER, half_m=1700.0, name="StLouis")
    sl = site.sailing_line[::-1] if site.sailing_line[0, 0] < site.sailing_line[-1, 0] else site.sailing_line
    path = RefPath(sl, ds=2.0, smooth_m=60.0)
    F, ranges, loo = {}, {}, {}
    for k, d in SURV.items():
        csv = sorted((ROOT / d).rglob("*DA-velocity.csv"))[0]
        x, y, vx, vy = load_usgs_da_velocity(csv, site.E0, site.N0)
        s, n, vt, vn = to_path_frame(path, x, y, vx, vy)
        F[k] = ADCPField(path, s, n, vt, vn)
        ranges[k] = (s.min(), s.max(), np.percentile(n, 2), np.percentile(n, 98))
        lo = leave_one_out(path, s, n, vt, vn)
        loo[k] = dict(rmse_t=float(np.sqrt(np.mean([r["rmse_t"] ** 2 for r in lo]))),
                      rmse_n=float(np.sqrt(np.mean([r["rmse_n"] ** 2 for r in lo]))),
                      n_transects=len(F[k].transects), mean_vt=float(np.mean(vt)))
        print(f"{k}: {len(x)} samples, s {s.min():.0f}..{s.max():.0f}, n {ranges[k][2]:.0f}..{ranges[k][3]:.0f}, "
              f"{len(F[k].transects)} transects, mean v_t {np.mean(vt):.2f} m/s, LOO rmse t/n "
              f"{loo[k]['rmse_t']:.3f}/{loo[k]['rmse_n']:.3f}")
    s_lo = max(r[0] for r in ranges.values()) + 20
    s_hi = min(r[1] for r in ranges.values()) - 20
    n_lo = max(r[2] for r in ranges.values()) + 20
    n_hi = min(r[3] for r in ranges.values()) - 20
    h = 10.0
    sg = np.arange(s_lo, s_hi + 1e-6, h)
    ng = np.arange(n_lo, n_hi + 1e-6, h)
    print(f"common region: s {s_lo:.0f}..{s_hi:.0f} ({len(sg)}), n {n_lo:.0f}..{n_hi:.0f} ({len(ng)})")
    G = {}
    for k, f in F.items():
        VT = np.zeros((len(sg), len(ng)))
        VN = np.zeros_like(VT)
        for i, s in enumerate(sg):
            for j, n in enumerate(ng):
                VT[i, j], VN[i, j] = f.velocity_sn(s, n)
        G[k] = (VT, VN)
    S = {k: float(np.mean(G[k][0])) for k in G}
    pairs = []
    for i, j in permutations(G, 2):
        a = S[j] / S[i]
        RT = G[j][0] - a * G[i][0]
        RN = G[j][1] - a * G[i][1]
        rec = dict(prior=i, truth=j, scale_ratio=a, sd_t=float(np.std(RT)), sd_n=float(np.std(RN)),
                   rms_t=float(np.sqrt(np.mean(RT ** 2))), rms_n=float(np.sqrt(np.mean(RN ** 2))),
                   mean_speed_truth=S[j],
                   corr_s_t=corr_lags(RT, 0, min(60, len(sg) - 2)), corr_s_n=corr_lags(RN, 0, min(60, len(sg) - 2)),
                   corr_n_t=corr_lags(RT, 1, min(25, len(ng) - 2)), corr_n_n=corr_lags(RN, 1, min(25, len(ng) - 2)))
        pairs.append(rec)

        def e_fold(c):
            c = np.asarray(c)
            idx = np.where(c < np.exp(-1))[0]
            return float(idx[0] * h) if len(idx) else float("nan")
        rec["efold_s_t"], rec["efold_s_n"] = e_fold(rec["corr_s_t"]), e_fold(rec["corr_s_n"])
        rec["efold_n_t"], rec["efold_n_n"] = e_fold(rec["corr_n_t"]), e_fold(rec["corr_n_n"])
        print(f"prior {i} -> truth {j}: scale {a:.2f}; residual rms along {rec['rms_t']:.3f}, cross {rec['rms_n']:.3f} m/s "
              f"(rel. {rec['rms_t'] / S[j]:.2f}, {rec['rms_n'] / S[j]:.2f}); e-fold along-channel {rec['efold_s_t']:.0f}/"
              f"{rec['efold_s_n']:.0f} m, across {rec['efold_n_t']:.0f}/{rec['efold_n_n']:.0f} m")
    out = ROOT / "results/v2/calib_current.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(dict(loo=loo, mean_speed=S, region=dict(s=[s_lo, s_hi], n=[n_lo, n_hi], h=h), pairs=pairs),
              open(out, "w"), indent=1)
    print("wrote", out)


if __name__ == "__main__":
    main()
