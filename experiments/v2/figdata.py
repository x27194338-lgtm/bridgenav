"""Data for the manuscript figures that are not stored in the archived results (small local computations).

  passages  100 closed-loop passages of V1, LQG and RCP in the GMS scene D = 3L, U_c/U = +0.8, W = 4B, with the
            benchmark's plans (plan cache), error model, sensor noise and run seeds (seed_base 0, runs 0..99), so
            that the runs are the benchmark's runs. Stores the midship tracks, minimum clearances, contact points.
  policy    gain matrices (rudder per measured cross-channel current error) on RCP's plan, same scene: RCP's
            DEPLOYED feedback (the block policy of the plan cache, as simulated; L_rcp) and, for reference, the
            cone program re-solved with per-station gains (L_rcp_resolved) and the H2 design with the tracking
            weights (L_lqg); closed-form lateral standard deviation along the passage for the tracking
            controller alone (sd_v1, on RCP's plan), H2 (sd_lqg), deployed RCP (sd_rcp) and re-solved RCP
            (sd_rcp_resolved).
  stl       survey-to-survey errors of the St. Louis ADCP surveys on the common grid (prior rescaled to the true
            mean speed): along- and cross-channel residuals, for the three survey pairs.

Outputs go to results/v2_local/figdata/*.npz (not in Git; regenerate with this script, a few minutes).
  bathy     bed elevation of the May 2024 USGS multibeam survey at the Poplar Street bridge, 2-m cells.

Usage: python experiments/v2/figdata.py [passages] [policy] [stl] [bathy] [--runs 100]
"""
import argparse
import sys
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))
OUT = ROOT / "results/v2_local/figdata"
PLANS = str(ROOT / "results/v2_local/info")          # plan cache of the local studies (same keys as the server)
SCENE = dict(vessel="gms", D_L=3.0, Uc_U=0.8, width_B=4.0)


def _case(method):
    import method_theory as mt
    return mt.scene_case(SCENE["D_L"], SCENE["Uc_U"], method, vessel=SCENE["vessel"], width_B=SCENE["width_B"])


def passages(n_runs=100):
    import run_rcp_bench as rb
    from run_spacing import build_case
    from bridgenav.closedloop import simulate
    from bridgenav.uncertainty import PerturbedCurrent
    res = {}
    for m in ("V1", "LQG", "RCP"):
        c = dict(_case(m), method=m)
        sc, x0, meta = build_case(c)
        u_truth, u_plan = rb.merged_unc(c)
        ua_truth, ua_plan = rb.resolve_unc(u_truth, abs(meta["Uc"])), rb.resolve_unc(u_plan, abs(meta["Uc"]))
        rec, _ = rb.get_plan(c, sc, x0, PLANS, ua_plan)
        fac = rb.controller_factory(c, sc, x0, rec, ua_plan)
        sk = rb.scene_key(c)
        tracks, clr, contact, cpt, cprof, wn, hdg, rud = [], [], [], [], [], [], [], []
        for k in range(n_runs):                        # as run_rcp_bench.run_case / experiment.run_closed_loop
            sd = zlib.crc32(f"{sk}|{k}".encode()) & 0x7FFFFFFF
            rng = np.random.default_rng(sd)
            cur = PerturbedCurrent(sc.current, rng, **(ua_truth or {}))
            ctrl = fac()
            if hasattr(ctrl, "bind_current"):
                ctrl.bind_current(cur, np.random.default_rng(sd + 7919))
            v = sc.vessel
            xx = np.array([0.0, 0.0, 0.0, v.U0, 0.0, 0.0, 0.0])
            px, py = sc.path.to_xy(sc.s0, 0.0)
            xx[0], xx[1], xx[2] = px, py, float(sc.path.eval(sc.s0)[2])
            r = simulate(v, xx, ctrl, sc.piers, sc.path, (sc.s1 or sc.path.length) - 5.0, current=cur, T_max=6000.0,
                         dt=0.5, depth_fn=sc.depth, noise=rb.NOISE, rng=rng, land=sc.land,
                         bank_left=sc.bank_left, bank_right=sc.bank_right)
            S, N = np.array([sc.path.project(p[0], p[1]) for p in r.X[::4, :2]]).T
            tracks.append(np.c_[S, N])
            hdg.append(np.asarray(r.X[::4, 2], float))          # heading (simulator frame = path frame here)
            rud.append(np.asarray(r.X[::4, 6], float))          # actual rudder angle (rad)
            # hull-obstacle clearance along the passage (per simulation step, subsampled like the track) and the
            # cross-channel current error at the ship (true field minus prediction, path normal)
            Cl = np.asarray(r.clearance, float)
            sv = np.asarray(r.info.get("s", []), float)
            if len(Cl) and len(sv) == len(Cl):
                cprof.append(np.c_[sv[::4], Cl[::4]])
            else:
                cprof.append(np.zeros((0, 2)))
            th = np.array([float(sc.path.eval(s_)[2]) for s_ in S])
            wv = np.array([np.ravel(cur.velocity(x, y)) - np.ravel(sc.current.velocity(x, y)) for x, y in r.X[::4, :2]])
            wn.append(-wv[:, 0] * np.sin(th) + wv[:, 1] * np.cos(th))
            clr.append(float(r.min_clearance))
            contact.append(bool(r.contact))
            C = np.asarray(r.clearance, float)
            i = int(np.argmin(C)) if len(C) else 0
            cpt.append(hull_sn(sc, r.X[i, 0], r.X[i, 1], r.X[i, 2]))     # hull outline at the closest approach
        plan = np.asarray(rec["X"], float)
        s_plan = np.asarray(rec["s"], float)
        hulls = []
        for sb in (meta["s_b1"], meta["s_b2"]):                 # the planned hull at each bridge axis
            n_b = float(np.interp(sb, s_plan, plan[:, 0]))
            psi_r = float(np.interp(sb, s_plan, plan[:, 1]))
            xb, yb = sc.path.to_xy(sb, n_b)
            th = float(sc.path.eval(sb)[2])
            hulls.append(hull_sn(sc, float(np.ravel(xb)[0]), float(np.ravel(yb)[0]), psi_r))   # absolute heading
        res[m] = dict(tracks=tracks, clr=np.array(clr), contact=np.array(contact), cpt=np.array(cpt),
                      plan=np.c_[s_plan, plan[:, 0]], hulls=np.array(hulls), cprof=cprof, wn=wn,
                      psi=np.c_[s_plan, plan[:, 1]], hdg=hdg, rud=rud)
        print(m, "contacts", int(np.sum(contact)), "of", n_runs, "min clearance median", round(float(np.median(clr)), 2))
    sc, _, meta = build_case(dict(_case("V1"), method="V1"))
    piers = [np.array([sc.path.project(x, y) for x, y in np.asarray(p)]) for p in pier_polygons(sc)]
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "passages.npz", meta=np.array([meta["L"], meta["B"], meta["s_b1"], meta["s_b2"], meta["U"]]),
                        piers=np.array(piers, dtype=object), **{f"{m}_{k}": np.array(v, dtype=object) if k in ("tracks", "cprof", "wn", "hdg", "rud") else v
                                                                  for m, d in res.items() for k, v in d.items()})


def hull_sn(sc, x, y, psi):
    """Rectangular hull footprint (L x B) at midship (x, y) and heading psi (simulator frame), in path coordinates."""
    v = sc.vessel
    Lh, Bh = float(v.L), float(v.B)
    c, s = np.cos(psi), np.sin(psi)
    pts = []
    for a_, b_ in ((Lh / 2, -Bh / 2), (Lh / 2, Bh / 2), (-Lh / 2, Bh / 2), (-Lh / 2, -Bh / 2)):
        pts.append(sc.path.project(x + c * a_ - s * b_, y + s * a_ + c * b_))
    return np.array(pts, float)


def pier_polygons(sc):
    out = []
    for p in sc.piers:
        P = getattr(p, "poly", None) or getattr(p, "vertices", None) or p
        out.append(np.asarray(P, float))
    return out


def policy():
    import method_theory as mt
    import run_rcp_bench as rb
    from run_spacing import build_case
    from bridgenav.policyopt import optimize_policy_h2
    S = mt.setup(SCENE["vessel"], SCENE["D_L"], SCENE["Uc_U"], SCENE["width_B"], PLANS)
    # RCP's deployed feedback: the station-level gains of the cached RCP plan record (block policy H Lam P), i.e.
    # the policy that the simulated passages execute (the plan must already be in the cache: nothing is designed)
    c = dict(_case("RCP"), method="RCP")
    sc_, x0_, meta_ = build_case(c)
    _, u_plan = rb.merged_unc(c)
    rec, cached = rb.get_plan(c, sc_, x0_, PLANS, rb.resolve_unc(u_plan, abs(float(meta_["Uc"]))))
    assert cached, "RCP plan not in the cache"
    L_dep = np.asarray(rec["L"], float)
    d = mt.design(S, S["meas"]["current"], S["Ca"], S["z_d"])
    h2 = optimize_policy_h2(S["lm"], S["K"], S["C"], S["T0"][:, :, :S["nw"]], eta=S["eta"])
    H, Nv, st = S["meas"]["current"]
    T0, Sn, C, nw = S["T0"], S["Sn"], S["Ca"], S["nw"]
    N = S["N"]
    # lateral offset deviation at every station: a_k W + (response to the feedback); closed form as in
    # fig_rcp_anatomy.lateral_sd, with the policy acting through the impulse maps Psi
    Psi = d["Psi"]                                     # (N+1, N, nx): state change at station k per unit rudder at j
    a = T0[:, 0, :]                                    # (N+1, nw+2): open-loop (tracker) response of n to W'

    def sd_n(L):
        if L is None:
            Y, noise = a, 0.0
        else:
            B = Psi[:, :, 0] @ L                       # (N+1, rows of y)
            Y = a + B @ H
            noise = np.sum(B ** 2 * Nv[None, :], axis=1)
        var = np.einsum("ij,jk,ik->i", Y, C, Y) + noise + Sn[:, 0, 0]
        return np.sqrt(np.maximum(var, 0.0))

    L_lqg = np.zeros_like(d["L"])
    Lh = np.asarray(h2["L"], float)                    # (N, 2 (N+1)) on the current rows without bias columns
    L_lqg[:, :Lh.shape[1]] = Lh[:, :L_lqg.shape[1]]
    L_rcp = np.zeros_like(d["L"])
    L_rcp[:, :L_dep.shape[1]] = L_dep[:, :L_rcp.shape[1]]
    s = np.asarray(S["plan"].s, float)
    meta = S["meta"]
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "policy.npz", s=s, st=st, rows=np.arange(len(st)), L_rcp=L_rcp, L_lqg=L_lqg,
                        L_rcp_resolved=d["L"], sd_v1=sd_n(None), sd_lqg=sd_n(L_lqg), sd_rcp=sd_n(L_rcp),
                        sd_rcp_resolved=sd_n(d["L"]),
                        meta=np.array([meta["L"], meta["B"], meta["s_b1"], meta["s_b2"]]), margin=d["t"])
    print("policy: re-solved RCP margin", round(float(d["t"]), 2),
          "sd at bridges (tracking, H2, deployed RCP, re-solved RCP):",
          [round(float(np.interp(x, s, f)), 2) for f in (sd_n(None), sd_n(L_lqg), sd_n(L_rcp), sd_n(d["L"]))
           for x in (meta["s_b1"], meta["s_b2"])])



def bathy():
    """Bed elevation of the May 2024 USGS multibeam survey at the Poplar Street bridge (CUBE surface, UTM 15N,
    NAVD88), averaged in 2-m cells; context for Figure 2. Saves results/v2_local/figdata/stl_bathy.npz."""
    import pandas as pd
    csv = ROOT / ("data/usgs_stl_2024/site34/site-34_MississippiRiver_I-55_2024-05/"
                  "site-34_MississippiRiver_I-55_2024-05_CUBE-uncert.csv")
    df = pd.read_csv(csv)
    df.columns = [c.strip('"') for c in df.columns]
    h = 2.0
    e0, n0 = np.floor(df.X.min()), np.floor(df.Y.min())
    ie = ((df.X.to_numpy() - e0) // h).astype(int)
    iN = ((df.Y.to_numpy() - n0) // h).astype(int)
    ne, nn = ie.max() + 1, iN.max() + 1
    zs = np.zeros((nn, ne))
    cnt = np.zeros((nn, ne))
    np.add.at(zs, (iN, ie), df.Z.to_numpy())
    np.add.at(cnt, (iN, ie), 1.0)
    Z = np.where(cnt > 0, zs / np.maximum(cnt, 1), np.nan)
    E = e0 + h * (np.arange(ne) + 0.5)
    N = n0 + h * (np.arange(nn) + 0.5)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "stl_bathy.npz", E=E, N=N, Z=Z, n_points=len(df))
    print("bathymetry:", len(df), "points,", int(np.isfinite(Z).sum()), "cells, Z", np.nanmin(Z).round(2),
          "to", np.nanmax(Z).round(2), "m NAVD88")

def stl():
    import calib_current_uncertainty as cc
    from itertools import combinations
    from bridgenav.realscene import load_site
    from bridgenav.pathref import RefPath
    site = load_site(str(ROOT / cc.CELL), *cc.CENTER, half_m=1700.0, name="StLouis")
    sl = site.sailing_line[::-1] if site.sailing_line[0, 0] < site.sailing_line[-1, 0] else site.sailing_line
    path = RefPath(sl, ds=2.0, smooth_m=60.0)
    F, ranges, pts, smp = {}, {}, {}, {}
    for k, dd in cc.SURV.items():
        csv = sorted((ROOT / dd).rglob("*DA-velocity.csv"))[0]
        x, y, vx, vy = cc.load_usgs_da_velocity(csv, site.E0, site.N0)
        s, n, vt, vn = cc.to_path_frame(path, x, y, vx, vy)
        F[k] = cc.ADCPField(path, s, n, vt, vn)
        ranges[k] = (s.min(), s.max(), np.percentile(n, 2), np.percentile(n, 98))
        pts[k] = np.c_[s, n]
        smp[k] = np.c_[s, n, vt, vn]                   # the measured samples, in channel coordinates
    s_lo = max(r[0] for r in ranges.values()) + 20
    s_hi = min(r[1] for r in ranges.values()) - 20
    n_lo = max(r[2] for r in ranges.values()) + 20
    n_hi = min(r[3] for r in ranges.values()) - 20
    h = 5.0
    sg, ng = np.arange(s_lo, s_hi + 1e-6, h), np.arange(n_lo, n_hi + 1e-6, h)
    G = {}
    for k, f in F.items():
        VT, VN = np.zeros((len(sg), len(ng))), np.zeros((len(sg), len(ng)))
        for i, s in enumerate(sg):
            for j, n in enumerate(ng):
                VT[i, j], VN[i, j] = f.velocity_sn(s, n)
        G[k] = (VT, VN)
    Sm = {k: float(np.mean(G[k][0])) for k in G}
    keys = sorted(G)
    out = dict(sg=sg, ng=ng, keys=np.array(keys), mean=np.array([Sm[k] for k in keys]))
    for i, j in combinations(keys, 2):                 # prior i (earlier), truth j (later)
        a = Sm[j] / Sm[i]
        out[f"RT_{i}_{j}"] = G[j][0] - a * G[i][0]
        out[f"RN_{i}_{j}"] = G[j][1] - a * G[i][1]
    for k in keys:
        out[f"pts_{k}"] = pts[k]
        out[f"smp_{k}"] = smp[k]
        out[f"FT_{k}"], out[f"FN_{k}"] = G[k]           # each survey's interpolated field on the grid
    # bridge piers of the measured reach, in channel coordinates
    pier_sn = []
    for poly in getattr(site, "piers", []) or []:
        P = np.asarray(getattr(poly, "poly", poly), float)
        pier_sn.append(np.array([path.project(px, py) for px, py in P]))
    out["piers"] = np.array(pier_sn, dtype=object)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "stl.npz", **out)
    print("stl: grid", len(sg), "x", len(ng), "means", {k: round(v, 2) for k, v in Sm.items()})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="*", default=["passages", "policy", "stl"])
    ap.add_argument("--runs", type=int, default=100)
    a = ap.parse_args()
    for w in a.what:
        {"passages": lambda: passages(a.runs), "policy": policy, "stl": stl, "bathy": bathy}[w]()
