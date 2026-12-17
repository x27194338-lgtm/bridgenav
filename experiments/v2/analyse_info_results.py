"""Extra tables for notes/v2_info_results_analysis.md (server results 56f8fcc), beyond aggregate_info.py.

  1. Sensor tiers by current (GMS D3): failures per truth, current and navigator.
  2. Real survey errors (semireal, V2 + additions): failures, observed / model-expected failures,
     configuration-level sign tests and run-level McNemar, and at which bridge each contact happens.
  3. Along-channel correlation of the real survey-to-survey residual (results/v2/calib_current.json)
     against the planner's error model (squared-exponential field, ell from the semireal design model).
  4. Benchmark discrimination: scenes without failures, 5 % clearance differences per pair.

Usage:  python experiments/v2/analyse_info_results.py [--root results/v2]     (reads only; about 1 min)
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

sys.path.insert(0, str(Path(__file__).parent))
from aggregate_info import load  # noqa: E402

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 400)

SEMI_CFG = ["geom", "discharge", "prior", "truth", "direction", "n0"]
SEMI_NAVS = ["V1", "LQG", "HFB", "POL", "POL0", "RCP", "CC-LQG", "HIST-RCP", "FUS-RCP"]


def sensor_by_current(root):
    parts = [load(root, e) for e in ["rcp_robust", "rcp_info_robust", "rcp_sensor", "rcp_bench", "rcp_info_bench"]]
    df = pd.concat([p for p in parts if len(p)], ignore_index=True)
    df = df[(df.vessel == "gms") & (df.D_L == 3.0) & (df.width_B == 4.0)]
    tr = ["nominal", "log_cal", "log_imo", "log_day", "log_neg", "log_gyro"]
    navs = ["V1", "LQG", "HFB", "POL", "RCP", "CC-LQG", "HIST-RCP", "FUS-RCP", "RH-CE"]
    x = df[df.truth.isin(tr) & df.method.isin(navs)].drop_duplicates(subset=["method", "truth", "Uc_U", "k"])
    g = x.groupby(["truth", "Uc_U", "method"]).failure.agg(["sum", "size"])
    print("\n# 1. Sensor tiers by current (failures / runs)")
    print(g["sum"].astype(int).astype(str).add("/").add(g["size"].astype(str)).unstack("method").reindex(columns=navs))


def semireal(root):
    df = pd.concat([load(root, "rcp_semireal"), load(root, "rcp_info_semireal")], ignore_index=True)
    x = df[df.method.isin(SEMI_NAVS)]
    pp = x.groupby(SEMI_CFG + ["method"]).agg(obs=("failure", "sum"), n=("failure", "size"),
                                              pred=("pred_p", "first")).reset_index()
    pp["exp"] = pp.pred.fillna(0.0) * pp.n
    s = pp.groupby("method")[["obs", "exp"]].sum().reindex(SEMI_NAVS)
    s["ratio"] = s.obs / s.exp
    print("\n# 2a. Real survey errors: failures and observed / expected (1,920 paired runs per navigator)")
    print(s.round(2))

    piv = x.pivot_table(index=SEMI_CFG + ["k"], columns="method", values="failure", aggfunc="first")

    def compare(a, b, geom=None):
        p = piv if geom is None else piv.xs(geom, level="geom", drop_level=False)
        ao = int(((p[a] == 1) & (p[b] == 0)).sum())
        bo = int(((p[a] == 0) & (p[b] == 1)).sum())
        c = p.groupby(level=SEMI_CFG)[[a, b]].sum()
        better, worse = int((c[a] < c[b]).sum()), int((c[a] > c[b]).sum())
        return dict(comparison=f"{a} vs {b}", geom=geom or "all", runs_a_only=ao, runs_b_only=bo,
                    p_mcnemar=1.0 if ao + bo == 0 else binomtest(ao, ao + bo, 0.5).pvalue,
                    cfg_a_better=better, cfg_a_worse=worse,
                    p_sign=1.0 if better + worse == 0 else binomtest(better, better + worse, 0.5).pvalue)

    pairs = [("RCP", "LQG"), ("RCP", "HFB"), ("RCP", "CC-LQG"), ("RCP", "HIST-RCP"), ("RCP", "POL0"),
             ("RCP", "POL"), ("RCP", "FUS-RCP"), ("FUS-RCP", "LQG")]
    rows = [compare(a, b) for a, b in pairs] + [compare(a, b, g) for g in ("real", "tight")
                                                 for a, b in [("RCP", "LQG"), ("RCP", "FUS-RCP")]]
    print("\n# 2b. Paired comparisons (configurations share one real error field: the sign test is the unit)")
    print(pd.DataFrame(rows).round(4).to_string(index=False))

    cnt = collections.Counter()
    for exp in ("rcp_semireal", "rcp_info_semireal"):
        for line in open(Path(root) / exp / "results.jsonl", encoding="utf-8"):
            r = json.loads(line)
            if not r.get("ok", True) or r["case"]["method"] not in SEMI_NAVS:
                continue
            c = r["case"]
            geom = c["geom"]["name"] if isinstance(c.get("geom"), dict) else c.get("geom")
            for run in (r.get("result") or {}).get("runs", []):
                fail, contact, cb = run[9], run[2], run[10]
                if not fail:
                    continue
                if not contact:
                    where = "no contact"
                else:
                    a0 = cb[0] if cb and cb[0] is not None else math.inf
                    a1 = cb[1] if cb and cb[1] is not None else math.inf
                    where = "bridge 1" if a0 < a1 else "bridge 2"
                cnt[(geom, c["method"], where)] += 1
    w = pd.Series(cnt).rename_axis(["geom", "method", "where"]).unstack("where").fillna(0).astype(int)
    print("\n# 2c. Where the failures happen")
    print(w)


def residual_correlation(root):
    p = Path(root) / "calib_current.json"
    if not p.exists():
        return
    d = json.load(open(p))
    ell = 31.8                        # semireal design model (unc_plan.ell)
    print("\n# 3. Along-channel correlation of the real residual (discharge scale removed) vs model field")
    print("pair            lag:   50 m   100 m  150 m  200 m   (component)")
    for q in d["pairs"]:
        for comp in ("t", "n"):
            c = q.get(f"corr_s_{comp}") or []
            vals = " ".join(f"{c[k]:+.2f}" if len(c) > k else "  na " for k in (5, 10, 15, 20))
            print(f"{q['prior']}->{q['truth']}            {vals}   ({comp})")
    print("model SE field   " + " ".join(f"{math.exp(-0.5 * (L / ell) ** 2):+.3f}" for L in (50, 100, 150, 200)))


def discrimination(root):
    f = pd.read_csv(Path(root) / "info_summary" / "A_bench_per_scene_failures.csv")
    q = pd.read_csv(Path(root) / "info_summary" / "A_bench_per_scene_q05.csv")
    fb = ["LQG", "HFB", "POL", "POL0", "RCP", "CC-LQG", "HIST-RCP", "FUS-V1", "FUS-RCP"]
    print("\n# 4. Benchmark discrimination")
    print("scenes:", len(f), "| no failure for any current-feedback navigator:", int((f[fb].sum(axis=1) == 0).sum()),
          "| any failure for RCP / FUS-RCP / HIST-RCP:", int((f[["RCP", "FUS-RCP", "HIST-RCP"]].sum(axis=1) > 0).sum()))
    for a, b in [("RCP", "LQG"), ("FUS-RCP", "LQG"), ("RCP", "CC-LQG"), ("RCP", "HFB")]:
        dq = q[a] - q[b]
        print(f"5 % clearance {a} - {b}: higher in {int((dq > 0).sum())}, lower in {int((dq < 0).sum())}, "
              f"median {dq.median():+.2f} m (GMS {dq[q.vessel == 'gms'].median():+.2f} m)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="results/v2")
    a = ap.parse_args()
    sensor_by_current(a.root)
    semireal(a.root)
    residual_correlation(a.root)
    discrimination(a.root)


if __name__ == "__main__":
    main()
