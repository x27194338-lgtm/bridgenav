"""Report of the follow-ups after the analysis of the V2 additions (notes/v2_info_results_analysis.md, section 6).

M1  rcp_semireal_mid: the real-error benchmark with the planner's error model extended by the mid-scale
    direction term; each run is compared with its V2 twin (same configuration and seed, V2 model:
    rcp_semireal + rcp_info_semireal). Per navigator: failures, runs failing only under one model,
    configuration-level sign test (configurations share one real error field), observed / predicted failures;
    and the ranking of the navigators under the new model.
M2  rcp_mid_synth: GMS D3 with a mid-scale truth and/or planner, paired with the V2 runs of the same scenes and
    seeds (nominal truth and V2 planner: rcp_bench + rcp_info_bench).
H   rcp_hydro: navigation in shallow-water flows (hydro_fields): per scenario and navigator, failures and 5 %
    clearance; member-level sign tests (members share one flow); observed / predicted failures; the mid-scale
    term vs the V2-style model for the information designs; the fitted error structure of each ensemble.

Usage:  python experiments/v2/aggregate_followup.py [--root results/v2] [--v2 results/v2]
            [--out results/v2/followup_summary] [--check] [--smoke]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

sys.path.insert(0, str(Path(__file__).parent))
from aggregate_info import load, md, q05, cp  # noqa: E402

CFG = ["geom", "discharge", "prior", "truth", "direction", "n0"]
NAVS = ["RCP", "FUS-RCP", "HIST-RCP", "LQG", "HFB", "POL", "CC-LQG"]
EXPECTED = {"rcp_semireal_mid": 1344, "rcp_mid_synth": 180, "rcp_hydro": 432}


def sign_p(a, b):
    return 1.0 if a + b == 0 else float(binomtest(a, a + b, 0.5).pvalue)


# ----------------------------------------------------------------------------- M1
def m1(root, v2root):
    mid = load(root, "rcp_semireal_mid")
    if mid.empty:
        return ["## M1. Real survey errors with the mid-scale model\n", "(no results)\n"]
    v2 = pd.concat([load(v2root, "rcp_semireal"), load(v2root, "rcp_info_semireal")], ignore_index=True)
    keys = CFG + ["method", "k"]
    for d in (v2, mid):
        d["direction"] = d["direction"].astype(int)
    m = mid.merge(v2[keys + ["failure", "clr", "pred_p"]], on=keys, suffixes=("_mid", "_v2"))
    out = ["## M1. Real survey errors with the mid-scale model (paired with V2)\n",
           f"{len(mid)} runs, {len(m)} paired with their V2 twin.\n"]
    rows = []
    for nav in NAVS:
        d = m[m.method == nav]
        if d.empty:
            continue
        c = d.groupby(CFG)[["failure_v2", "failure_mid"]].sum()
        better, worse = int((c.failure_mid < c.failure_v2).sum()), int((c.failure_mid > c.failure_v2).sum())
        rows.append(dict(method=nav, runs=len(d), fail_v2=int(d.failure_v2.sum()), fail_mid=int(d.failure_mid.sum()),
                         only_v2=int(((d.failure_v2 == 1) & (d.failure_mid == 0)).sum()),
                         only_mid=int(((d.failure_v2 == 0) & (d.failure_mid == 1)).sum()),
                         cfg_better=better, cfg_worse=worse, p_sign=sign_p(better, worse),
                         obs_exp_v2=d.failure_v2.sum() / max(np.nansum(d.pred_p_v2), 1e-9),
                         obs_exp_mid=d.failure_mid.sum() / max(np.nansum(d.pred_p_mid), 1e-9),
                         q05_v2=q05(d.clr_v2), q05_mid=q05(d.clr_mid)))
    out += ["Per navigator, V2 model vs mid-scale model (same runs):\n", md(pd.DataFrame(rows)), ""]
    by = m.groupby(["geom", "method"]).agg(fail_v2=("failure_v2", "sum"), fail_mid=("failure_mid", "sum")).reset_index()
    out += ["Failures by geometry variant:\n", md(by), ""]
    out += ["Ranking under the mid-scale model (configuration-level sign tests):\n",
            md(rank(mid.pivot_table(index=CFG + ["k"], columns="method", values="failure", aggfunc="first"), CFG,
                    [("RCP", "LQG"), ("RCP", "HFB"), ("RCP", "CC-LQG"), ("RCP", "POL"), ("FUS-RCP", "RCP"),
                     ("HIST-RCP", "RCP"), ("FUS-RCP", "LQG"), ("HIST-RCP", "HFB")])), ""]
    return out


def rank(piv, unit, pairs):
    rows = []
    for a, b in pairs:
        if a not in piv or b not in piv:
            continue
        both = piv[[a, b]].dropna()
        c = both.groupby(level=unit)[[a, b]].sum()
        better, worse = int((c[a] < c[b]).sum()), int((c[a] > c[b]).sum())
        rows.append(dict(comparison=f"{a} vs {b}", runs=len(both), fail_a=int(both[a].sum()), fail_b=int(both[b].sum()),
                         units_a_better=better, units_a_worse=worse, p_sign=sign_p(better, worse)))
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- M2
def m2(root, v2root):
    syn = load(root, "rcp_mid_synth")
    if syn.empty:
        return ["## M2. Synthetic mid-scale truth\n", "(no results)\n"]
    ref = pd.concat([load(v2root, "rcp_bench"), load(v2root, "rcp_info_bench")], ignore_index=True)
    ref = ref[(ref.vessel == "gms") & (ref.D_L == 3.0) & (ref.width_B == 4.0) & ref.Uc_U.isin(syn.Uc_U.unique())
              & ref.method.isin(syn.method.unique())].copy()
    ref["truth"] = "nominal"
    df = pd.concat([syn, ref], ignore_index=True).drop_duplicates(subset=["truth", "method", "Uc_U", "k"])
    out = ["## M2. Synthetic benchmark with a mid-scale direction error (GMS, D = 3L)\n",
           "Truth / planner: nominal = V2 / V2; nominal@mid = V2 / mid-scale; dir_mid = mid-scale / V2; "
           "dir_mid@mid = mid-scale / mid-scale.\n"]
    g = df.groupby(["truth", "method"]).agg(n=("failure", "size"), fail=("failure", "sum"), q05=("clr", q05)).reset_index()
    g["ci"] = [f"[{100 * cp(f, n)[0]:.1f}, {100 * cp(f, n)[1]:.1f}]" for f, n in zip(g.fail, g.n)]
    out += ["Failures (three currents pooled) and 5 % clearance:\n", md(g), ""]
    out += ["By current:\n", md(df.groupby(["truth", "Uc_U", "method"]).failure.sum().unstack("method").reset_index()), ""]
    piv = df.pivot_table(index=["Uc_U", "k", "method"], columns="truth", values="failure", aggfunc="first")
    rows = []
    for a, b, what in [("dir_mid@mid", "dir_mid", "right model under the mid-scale truth"),
                       ("nominal@mid", "nominal", "cost of the mid-scale model if V2 was right")]:
        if a not in piv or b not in piv:
            continue
        for nav in sorted(df.method.unique()):
            d = piv.xs(nav, level="method")[[a, b]].dropna()
            x, y = d[a], d[b]
            ao, bo = int(((x == 1) & (y == 0)).sum()), int(((x == 0) & (y == 1)).sum())
            rows.append(dict(comparison=f"{a} vs {b}", method=nav, what=what, fail_a=int(x.sum()), fail_b=int(y.sum()),
                             a_only=ao, b_only=bo, p=sign_p(ao, bo)))
    out += ["Paired comparisons (runs paired by current and seed):\n", md(pd.DataFrame(rows)), ""]
    return out


# ----------------------------------------------------------------------------- H
def load_hydro(root):
    p = Path(root) / "rcp_hydro" / "results.jsonl"
    if not p.exists():
        return pd.DataFrame()
    rows = []
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        if not r.get("ok", True):
            continue
        c, res = r["case"], r.get("result") or {}
        nav = c.get("nav") or {}
        base = dict(scenario=c["scenario"], member=c["member"], method=nav.get("method", c.get("method")),
                    err_model=nav.get("err_model", c.get("err_model", "mid")))
        base["navigator"] = base["method"] + ("" if base["err_model"] == "mid" else "@v2")
        pred = ((res.get("plan") or {}).get("pred") or {})
        base["pred_p"] = pred.get("p_contact")
        if res.get("status") == "no plan":
            for k in range(int(res.get("n_expected", c.get("n_mc", 10)))):
                rows.append(dict(base, k=k, clr=np.nan, failure=1, noplan=1))
            continue
        fields = res.get("run_fields")
        for run in res.get("runs", []):
            d = dict(zip(fields, run)) if fields else dict(k=run[0], clr=run[1], failure=run[9])
            rows.append(dict(base, k=d["k"], clr=d.get("min_clearance", d.get("clr")), failure=d["failure"], noplan=0))
    return pd.DataFrame(rows)


def h(root):
    df = load_hydro(root)
    out = ["## H. Navigation in shallow-water flows (ANUGA ensembles)\n"]
    cal = sorted(Path(root).glob("hydro_fields/calib_*.json"))
    if cal:
        rows = []
        for p in cal:
            c = json.loads(p.read_text())
            fm, mid = c["fit_mid"], c["pooled"]["mid"]
            rows.append(dict(scenario=c["scenario"]["name"], mean_speed=c["mean_speed"], scale_sd=mid["sd_scale"],
                             dir_global_deg=np.degrees(fm["sd_g"]), dir_mid_deg=np.degrees(fm["sd_m"]), ell_dir=fm["ell"],
                             dir_local_deg=np.degrees(fm["sd_e"]), lr_mid_vs_global=c["pooled"]["lr"],
                             field_t=mid["sd_field"], field_n=mid["sd_field_n"], ell_s=mid["ell"], ell_n=mid["ell_n"]))
        out += ["Error structure of each ensemble (pooled fit, members vs forecast):\n", md(pd.DataFrame(rows)), ""]
    if df.empty:
        return out + ["(no navigation results)\n"]
    g = df.groupby(["scenario", "navigator"]).agg(n=("failure", "size"), fail=("failure", "sum"), q05=("clr", q05),
                                                  exp=("pred_p", lambda x: float(np.nansum(x)))).reset_index()
    g["pct"] = 100 * g.fail / g.n
    g["ci"] = [f"[{100 * cp(f, n)[0]:.1f}, {100 * cp(f, n)[1]:.1f}]" for f, n in zip(g.fail, g.n)]
    g["obs_exp"] = g.fail / g.exp.clip(lower=1e-9)
    out += ["Failures, 5 % clearance and observed / predicted failures:\n", md(g), ""]
    pooled = df.groupby("navigator").agg(n=("failure", "size"), fail=("failure", "sum"), q05=("clr", q05)).reset_index()
    out += ["All scenarios pooled:\n", md(pooled), ""]
    piv = df[df.k < 4].pivot_table(index=["scenario", "member", "k"], columns="navigator", values="failure", aggfunc="first")
    pairs = [("RCP", x) for x in ("V1", "LQG", "HFB", "POL", "CC-LQG", "RH-CE")] + \
            [("FUS-RCP", "RCP"), ("HIST-RCP", "RCP"), ("RCP", "RCP@v2"), ("FUS-RCP", "FUS-RCP@v2"), ("HIST-RCP", "HIST-RCP@v2")]
    out += ["Member-level sign tests (runs k < 4, so that RH-CE is included):\n",
            md(rank(piv, ["scenario", "member"], pairs)), ""]
    piv10 = df.pivot_table(index=["scenario", "member", "k"], columns="navigator", values="failure", aggfunc="first")
    out += ["Member-level sign tests, all runs (without RH-CE):\n",
            md(rank(piv10, ["scenario", "member"], [p for p in pairs if "RH-CE" not in p])), ""]
    return out


def check(root):
    ok = True
    for exp, n in EXPECTED.items():
        p = Path(root) / exp / "results.jsonl"
        k = sum(1 for _ in open(p, encoding="utf-8")) if p.exists() else 0
        print(f"{exp:20s} expected {n:5d}  found {k:5d}  {'OK' if k >= n else 'INCOMPLETE'}")
        ok &= k >= n
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="results/v2")
    ap.add_argument("--v2", default="results/v2", help="folder with the V2 results the follow-ups pair with")
    ap.add_argument("--out", default="results/v2/followup_summary")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--smoke", action="store_true", help="smoke results: no completeness requirement")
    a = ap.parse_args()
    complete = check(a.root) if (a.check and not a.smoke) else True
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    lines = ["# Follow-ups after the V2 additions: report\n"] + m1(a.root, a.v2) + m2(a.root, a.v2) + h(a.root)
    (out / "followup_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    if not complete:
        print("AGGREGATE INCOMPLETE")
        sys.exit(1)
    print("AGGREGATE OK")


if __name__ == "__main__":
    main()
