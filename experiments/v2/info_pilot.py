"""Local simulation pilot: does the fused, bias-aware feedback keep its analytic promise in the nonlinear
closed loop? (Small scale; the full test belongs on the server.)

Scene of the V2 benchmark (default GMS, D = 3L, Uc/U = +0.8), paired seeds exactly as run_rcp_bench.run_case
(so V1, LQG, POL, HFB and RCP reproduce the server's runs), two truths: the nominal log and the V2 robustness
truth `log_bias` (scale +2 %, misalignment +1 deg). New navigators (bridgenav.infoset designs, prior sd 2 % /
1 deg; trackers.FusedPolicyTracker):
  FUS-V1   V1 plan + fused feedback (measured current + purified drift history)
  FUS-RCP  RCP plan + fused feedback (plan frozen)
  HIST-RCP RCP plan + bias-aware drift-history feedback only
  CC-LQG   plan optimised for its clearance quantile under the FIXED H2 (LQG) current feedback
           (stochastic-MPC-style tightening with a fixed pre-stabilising gain; not run on the server)

Report (--report): merges these runs with the server's paired runs of the V2 navigators at the same seeds
(rcp_bench for the nominal log; rcp_robust log_bias truth where it exists) and gives failures, the 5 %
clearance quantile and exact paired (McNemar) tests.

  python experiments/v2/info_pilot.py --out results/v2_local/info --n 30 --workers 4
"""
import argparse
import json
import math
import pickle
import sys
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

from info_value import scene_case, PRIOR  # noqa: E402

LOG_BIAS = dict(log_scale=0.02, log_misalign_deg=1.0)
OLD = ("V1", "LQG", "POL", "HFB", "RCP", "CC-LQG")      # benchmark navigators (CC-LQG: not run on the server)
NEW = ("FUS-V1", "FUS-RCP", "HIST-RCP")
SERVER_NAVS = ("V1", "LQG", "POL", "HFB", "RCP", "POL0", "RCP0", "CCP", "V1-STIFF", "V1-LQI")


def _setup(D_L, Uc_U, out):
    import run_rcp_bench as rb
    from run_spacing import build_case
    c = scene_case(D_L, Uc_U, "V1")
    sc, x0, meta = build_case(c)
    u_truth, u_plan = rb.merged_unc(c)
    Vc = abs(float(meta["Uc"]))
    return rb, c, sc, x0, meta, rb.resolve_unc(u_truth, Vc), rb.resolve_unc(u_plan, Vc)


def designs(D_L, Uc_U, out):
    """Fused / history policies on the cached V1 and RCP plans (cached in out/pilot_designs_*.pkl)."""
    path = Path(out) / f"pilot_designs_D{D_L:g}_U{Uc_U:+.2f}.pkl"
    if path.exists():
        return pickle.load(open(path, "rb"))
    rb, c, sc, x0, meta, ua_t, ua = _setup(D_L, Uc_U, out)
    from bridgenav import stochlin as sl
    from bridgenav import infoset as ins
    em = rb.error_model(ua)
    eta = rb.eta_of(c)
    res = {}
    for plan_name in ("V1", "RCP"):
        rec, _ = rb.get_plan(dict(c, method=plan_name), sc, x0, out, ua)
        pl, plan = rb.plan_objects(rec, sc, float(c["ds"]))
        lm = sl.linearize(pl, plan)
        cs = sl.clearance_sensitivities(pl, plan)
        K, _ = sl.tracker_gains(pl, plan, lm)
        T0, U0, Sn, Su = ins.augmented_maps(lm, plan, K, rb.NOISE)
        C = em.cov(lm.P, lm.Vnom, S=lm.s, Nn=plan.X[:, 0], theta=lm.theta)
        Cab = ins.augmented_cov(C, **PRIOR)
        cur = ins.current_rows(plan, C.shape[0], eta)
        hist = ins.history_rows(plan, T0, Sn, rb.NOISE, floor=rb.HFB_FLOOR * np.array(rb.HFB_FLOOR_SD))
        fus = ins.stack(cur, hist)
        delta0 = plan.X[:-1, 5]
        r = ins.design(lm, K, cs, Cab, T0, Sn, Su, delta0, fus)
        res[f"FUS-{plan_name}"] = dict(L=r["L"], Psi=r["Psi"][:, :, list(ins.HIST_IDX)], plan=plan_name, status=r["status"])
        if plan_name == "RCP":
            h = ins.design(lm, K, cs, Cab, T0, Sn, Su, delta0, hist)
            res["HIST-RCP"] = dict(L=h["L"], Psi=h["Psi"][:, :, list(ins.HIST_IDX)], plan=plan_name, status=h["status"])
    pickle.dump(res, open(path, "wb"))
    return res


def run_one(args):
    D_L, Uc_U, out, nav, truth, k = args
    rb, c, sc, x0, meta, ua_t, ua = _setup(D_L, Uc_U, out)
    from bridgenav.experiment import run_closed_loop
    from bridgenav.trackers import FusedPolicyTracker, HistoryPolicyTracker
    log_bias = LOG_BIAS if truth == "log_bias" else None
    noise = dict(rb.NOISE, **(log_bias or {}))
    if nav in OLD:
        cc = dict(c, method=nav)
        rec, _ = rb.get_plan(cc, sc, x0, out, ua)
        fac = rb.controller_factory(cc, sc, x0, rec, ua, log_bias=log_bias)
    else:
        dz = designs(D_L, Uc_U, out)[nav]
        rec, _ = rb.get_plan(dict(c, method=dz["plan"]), sc, x0, out, ua)
        pl, plan = rb.plan_objects(rec, sc, float(c["ds"]))
        hold = dz["plan"] == "RCP"
        if nav.startswith("FUS"):
            fac = lambda: FusedPolicyTracker(pl, plan, dz["L"], dz["Psi"], sensor_sd=0.07, hold_rudder=hold,  # noqa: E731
                                             log_bias=log_bias)
        else:
            fac = lambda: HistoryPolicyTracker(pl, plan, dz["L"], dz["Psi"], hold_rudder=hold)  # noqa: E731
    sk = rb.scene_key(c)
    sd = zlib.crc32(f"{sk}|{k}".encode()) & 0x7FFFFFFF
    r = run_closed_loop(sc, fac(), mc_seed=sd, unc=ua_t, noise=noise)
    return dict(nav=nav, truth=truth, k=k, clr=float(r["min_clearance"]), failure=int(r["failure"]),
                contact=int(r["contact"]), max_rudder=float(r["max_rudder_deg"]), frac_gt20=float(r["frac_rudder_gt20"]))


def report(D_L, Uc_U, out, server):
    """Merge the local pilot runs with the server's runs of the V2 navigators (same scene, same seeds)."""
    import pandas as pd
    from scipy.stats import binomtest
    rows = json.load(open(Path(out) / f"pilot_D{D_L:g}_U{Uc_U:+.2f}.json"))
    df = pd.DataFrame(rows)
    srv = []
    for exp, truth in (("rcp_bench", "nominal"), ("rcp_robust", "log_bias")):
        p = Path(server) / exp / "results.jsonl"
        for line in open(p, encoding="utf-8"):
            r = json.loads(line)
            c = r["case"]
            if c.get("vessel") != "gms" or c.get("D_L") != D_L or c.get("Uc_U") != Uc_U:
                continue
            tn = (c.get("truth") or {}).get("name", "nominal")
            if tn != truth or c["method"] not in SERVER_NAVS:
                continue
            for run in r["result"].get("runs", []):
                srv.append(dict(nav=c["method"], truth=truth, k=run[0], clr=run[1], failure=run[9],
                                max_rudder=run[5], frac_gt20=run[6]))
    if srv:      # server runs replace local runs of the same navigator AND truth (identical by construction)
        sv = pd.DataFrame(srv)
        have = set(zip(sv.nav, sv.truth))
        df = pd.concat([df[[(n, t) not in have for n, t in zip(df.nav, df.truth)]], sv], ignore_index=True)
    pd.set_option("display.width", 200)
    for truth, g in df.groupby("truth"):
        t = g.groupby("nav").agg(n=("failure", "size"), fail=("failure", "sum"),
                                 q05=("clr", lambda x: float(np.percentile(x, 5))),
                                 q50=("clr", "median"), gt20=("frac_gt20", "mean"))
        print(f"\n== {truth}: GMS D{D_L:g} {Uc_U:+.1f}")
        print(t.sort_values("fail").round(3).to_string())
        P = g.pivot_table(index="k", columns="nav", values="failure", aggfunc="first")
        for ref in ("RCP", "LQG"):
            if ref not in P:
                continue
            for nav in [x for x in P.columns if x != ref]:
                q = P[[ref, nav]].dropna()
                b = int(((q[ref] == 1) & (q[nav] == 0)).sum())
                c_ = int(((q[ref] == 0) & (q[nav] == 1)).sum())
                pv = 1.0 if b + c_ == 0 else binomtest(b, b + c_).pvalue
                if b + c_:
                    print(f"   {ref} only {b:3d} : {nav} only {c_:3d}   p={pv:.2g}  (n={len(q)})")
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2_local/info")
    ap.add_argument("--scene", default="3:0.8")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--navs", default=",".join(OLD + NEW))
    ap.add_argument("--report", action="store_true", help="only merge with the server runs and report")
    ap.add_argument("--server", default="results/server_9ce131d/results/v2")
    a = ap.parse_args()
    D_L, Uc_U = (float(x) for x in a.scene.split(":"))
    if a.report:
        report(D_L, Uc_U, a.out, a.server)
        return
    t0 = time.time()
    designs(D_L, Uc_U, a.out)
    print(f"designs ready in {time.time() - t0:.0f} s", flush=True)
    jobs = [(D_L, Uc_U, a.out, nav, truth, k) for nav in a.navs.split(",") for truth in ("nominal", "log_bias")
            for k in range(a.n)]
    from multiprocessing import Pool
    rows = []
    with Pool(a.workers) as p:
        for i, r in enumerate(p.imap_unordered(run_one, jobs, chunksize=2)):
            rows.append(r)
            if (i + 1) % 50 == 0:
                print(f"{i + 1}/{len(jobs)} runs, {time.time() - t0:.0f} s", flush=True)
    path = Path(a.out) / f"pilot_D{D_L:g}_U{Uc_U:+.2f}.json"
    if path.exists():           # keep runs of other navigators from earlier calls
        old = [r for r in json.load(open(path)) if r["nav"] not in {x["nav"] for x in rows}]
        rows = old + rows
    json.dump(rows, open(path, "w"), indent=0)
    import pandas as pd
    df = pd.DataFrame(rows)
    g = df.groupby(["nav", "truth"]).agg(fail=("failure", "sum"), n=("failure", "size"),
                                         q05=("clr", lambda x: float(np.percentile(x, 5))),
                                         rudder=("max_rudder", "mean"), gt20=("frac_gt20", "mean"))
    print(g.round(3).to_string())
    print(f"total {time.time() - t0:.0f} s -> {path}")


if __name__ == "__main__":
    main()
