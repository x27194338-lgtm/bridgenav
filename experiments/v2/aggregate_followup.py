"""Report of the follow-ups after the analysis of the V2 additions (notes/v2_info_results_analysis.md, section 6).

M1  rcp_semireal_mid: the real-error benchmark with the planner's error model extended by the mid-scale
    direction term; each run is compared with its V2 twin (same configuration and seed, V2 model:
    rcp_semireal + rcp_info_semireal). Per navigator: failures, runs failing only under one model,
    configuration-level sign test, observed / predicted failures; the ranking under the new model; and every
    comparison broken down by survey pair. Configurations are NOT independent (192 configurations come from three
    surveys; a reversed pair negates the error field), so the configuration-level p values are descriptive and the
    survey-pair breakdown shows whether an effect is consistent across the independent data.
M2  rcp_mid_synth: GMS D3 with a mid-scale truth and/or planner, paired run by run (independent seeds) with the
    V2 runs of the same scenes (nominal truth and V2 planner: rcp_bench + rcp_info_bench).
H   rcp_hydro: navigation in shallow-water flows (hydro_fields): per scenario and navigator, failures and 5 %
    clearance; member-level sign tests per scenario (12 members) and pooled (36 members; every scenario draws
    its own members, so they are independent); observed / predicted failures; the mid-scale term vs the
    V2-style model; the fitted error structure of each ensemble.

Observed / predicted failures use only the runs whose navigator has a model prediction; navigators that could
not plan ("no plan": every run counts as a failure) are reported separately; a ratio with no predicted failures
is shown as "-".

Usage:  python experiments/v2/aggregate_followup.py [--root results/v2] [--v2 results/v2]
            [--out results/v2/followup_summary] [--check] [--smoke]
--check (full runs) and --smoke (smoke runs) first verify completeness case by case (check_complete.py,
--set followup; flow fields and their calibration) and exit with status 1 if anything is missing.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.stats import binomtest

sys.path.insert(0, str(Path(__file__).parent))
from aggregate_info import load, md, q05, cp  # noqa: E402

CFG = ["geom", "discharge", "prior", "truth", "direction", "n0"]
NAVS = ["RCP", "FUS-RCP", "HIST-RCP", "LQG", "HFB", "POL", "CC-LQG"]
ROOT = Path(__file__).absolute().parents[2]


def sign_p(a, b):
    return 1.0 if a + b == 0 else float(binomtest(a, a + b, 0.5).pvalue)


def obs_exp(fail, pred):
    """(observed failures among runs with a model prediction, expected failures, ratio or NaN, runs without)."""
    fail = np.asarray(fail, float)
    pred = np.asarray(pred, float)
    has = np.isfinite(pred)
    exp = float(pred[has].sum())
    obs = float(fail[has].sum())
    return obs, exp, (obs / exp if exp > 0 else float("nan")), int((~has).sum())


def pair_of(prior, truth):
    return "/".join(sorted([str(prior), str(truth)]))


def plan_cache_share(root, exp, by):
    """Share of cases whose base plan came from the cache (plans shared with V2), by the case keys `by`."""
    p = Path(root) / exp / "results.jsonl"
    if not p.exists():
        return pd.DataFrame()
    last = {}
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        if r.get("ok"):
            last[r["id"]] = r
    rows = []
    for r in last.values():
        c = dict(r["case"])
        c.update(c.get("nav") or {})
        if isinstance(c.get("truth"), dict):
            c["truth"] = c["truth"].get("name")
        rows.append(dict({k: c.get(k) for k in by}, cached=bool((r.get("result") or {}).get("plan_cached"))))
    df = pd.DataFrame(rows)
    return df.groupby(by).agg(cases=("cached", "size"), share_cached=("cached", "mean")).reset_index()


# ----------------------------------------------------------------------------- M1
def m1(root, v2root):
    mid = load(root, "rcp_semireal_mid")
    if mid.empty:
        return ["## M1. Real survey errors with the mid-scale model\n", "(no results)\n"]
    v2 = pd.concat([load(v2root, "rcp_semireal"), load(v2root, "rcp_info_semireal")], ignore_index=True)
    keys = CFG + ["method", "k"]
    for d in (v2, mid):
        d["direction"] = d["direction"].astype(int)
    m = mid.merge(v2[keys + ["failure", "clr", "pred_p", "noplan"]], on=keys, suffixes=("_mid", "_v2"), how="left",
                  indicator=True)
    unpaired = int((m["_merge"] != "both").sum())
    m = m[m["_merge"] == "both"].drop(columns="_merge")
    m["pair"] = [pair_of(a, b) for a, b in zip(m.prior, m.truth)]
    out = ["## M1. Real survey errors with the mid-scale model (paired with V2)\n",
           f"{len(mid)} runs; {len(m)} paired with their V2 twin, {unpaired} without one.\n",
           "Configuration-level p values are descriptive: the 192 configurations come from three surveys. The "
           "survey-pair tables below show whether an effect holds in each of the three independent pairs.\n"]
    rows = []
    for nav in NAVS:
        d = m[m.method == nav]
        if d.empty:
            continue
        c = d.groupby(CFG)[["failure_v2", "failure_mid"]].sum()
        better, worse = int((c.failure_mid < c.failure_v2).sum()), int((c.failure_mid > c.failure_v2).sum())
        o2, e2, r2, n2 = obs_exp(d.failure_v2, d.pred_p_v2)
        om, em, rm, nm = obs_exp(d.failure_mid, d.pred_p_mid)
        pp = d.groupby("pair")[["failure_v2", "failure_mid"]].sum()
        rows.append(dict(method=nav, runs=len(d), fail_v2=int(d.failure_v2.sum()), fail_mid=int(d.failure_mid.sum()),
                         only_v2=int(((d.failure_v2 == 1) & (d.failure_mid == 0)).sum()),
                         only_mid=int(((d.failure_v2 == 0) & (d.failure_mid == 1)).sum()),
                         cfg_better=better, cfg_worse=worse, p_sign_descr=sign_p(better, worse),
                         pairs_better=int((pp.failure_mid < pp.failure_v2).sum()),
                         pairs_worse=int((pp.failure_mid > pp.failure_v2).sum()),
                         obs_exp_v2=r2, obs_exp_mid=rm, noplan_v2=int(d.noplan_v2.sum()), noplan_mid=int(d.noplan_mid.sum()),
                         q05_v2=q05(d.clr_v2), q05_mid=q05(d.clr_mid)))
    out += ["Per navigator, V2 model vs mid-scale model (same runs):\n", md(pd.DataFrame(rows)), ""]
    bp = m.groupby(["pair", "method"]).agg(fail_v2=("failure_v2", "sum"), fail_mid=("failure_mid", "sum")).reset_index()
    out += ["Failures by survey pair (the independent units of the real data):\n", md(bp), ""]
    by = m.groupby(["geom", "method"]).agg(fail_v2=("failure_v2", "sum"), fail_mid=("failure_mid", "sum")).reset_index()
    out += ["Failures by geometry variant:\n", md(by), ""]
    mid = mid.assign(pair=[pair_of(a, b) for a, b in zip(mid.prior, mid.truth)])
    piv = mid.pivot_table(index=CFG + ["pair", "k"], columns="method", values="failure", aggfunc="first")
    pairs = [("RCP", "LQG"), ("RCP", "HFB"), ("RCP", "CC-LQG"), ("RCP", "POL"), ("FUS-RCP", "RCP"),
             ("HIST-RCP", "RCP"), ("FUS-RCP", "LQG"), ("HIST-RCP", "HFB")]
    out += ["Ranking under the mid-scale model (configuration-level sign tests, descriptive; survey pairs in which a "
            "has fewer / more failures than b):\n", md(rank(piv, CFG, pairs, cluster="pair")), ""]
    out += ["Plans reused from V2's cache (expected 1 for LQG, HFB and POL, whose V1 plan is shared; 0 for the "
            "designs that depend on the error model):\n", md(plan_cache_share(root, "rcp_semireal_mid", ["method"])), ""]
    return out


def rank(piv, unit, pairs, cluster=None):
    """Sign tests of failures between navigators a and b over the units (index levels `unit`); with `cluster`
    also the number of clusters in which a has fewer / more failures."""
    rows = []
    for a, b in pairs:
        if a not in piv or b not in piv:
            continue
        both = piv[[a, b]].dropna()
        c = both.groupby(level=unit)[[a, b]].sum()
        better, worse = int((c[a] < c[b]).sum()), int((c[a] > c[b]).sum())
        r = dict(comparison=f"{a} vs {b}", runs=len(both), fail_a=int(both[a].sum()), fail_b=int(both[b].sum()),
                 units=len(c), units_a_better=better, units_a_worse=worse, p_sign=sign_p(better, worse))
        if cluster:
            cc = both.groupby(level=cluster)[[a, b]].sum()
            r.update(clusters_a_better=int((cc[a] < cc[b]).sum()), clusters_a_worse=int((cc[a] > cc[b]).sum()))
        rows.append(r)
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
    df = pd.concat([syn, ref], ignore_index=True).drop_duplicates(subset=["truth", "method", "Uc_U", "k"], keep="last")
    out = ["## M2. Synthetic benchmark with a mid-scale direction error (GMS, D = 3L)\n",
           "Truth / planner: nominal = V2 / V2; nominal@mid = V2 / mid-scale; dir_mid = mid-scale / V2; "
           "dir_mid@mid = mid-scale / mid-scale. Runs are independent (one seed each) and paired by current and seed. "
           "Pairs with the same truth share every random number; between truths (dir_mid vs nominal) the global and "
           "field parts are shared, but the extra mid-scale draws shift the sensor-noise sequence.\n"]
    g = df.groupby(["truth", "method"]).agg(n=("failure", "size"), fail=("failure", "sum"), q05=("clr", q05)).reset_index()
    g["ci"] = [f"[{100 * cp(f, n)[0]:.1f}, {100 * cp(f, n)[1]:.1f}]" for f, n in zip(g.fail, g.n)]
    oe = df.groupby(["truth", "method"]).apply(lambda d: obs_exp(d.failure, d.pred_p)[2]).rename("obs_exp").reset_index()
    g = g.merge(oe, on=["truth", "method"])
    out += ["Failures (three currents pooled), 5 % clearance, observed / predicted failures:\n", md(g), ""]
    out += ["By current:\n", md(df.groupby(["truth", "Uc_U", "method"]).failure.sum().unstack("method").reset_index()), ""]
    piv = df.pivot_table(index=["Uc_U", "k", "method"], columns="truth", values="failure", aggfunc="first")
    rows = []
    for a, b, what in [("dir_mid@mid", "dir_mid", "right model under the mid-scale truth"),
                       ("nominal@mid", "nominal", "cost of the mid-scale model if V2 was right"),
                       ("dir_mid", "nominal", "V2 designs facing the mid-scale truth")]:
        if a not in piv or b not in piv:
            continue
        for nav in sorted(df.method.unique()):
            d = piv.xs(nav, level="method")[[a, b]].dropna()
            x, y = d[a], d[b]
            ao, bo = int(((x == 1) & (y == 0)).sum()), int(((x == 0) & (y == 1)).sum())
            rows.append(dict(comparison=f"{a} vs {b}", method=nav, what=what, runs=len(d), fail_a=int(x.sum()),
                             fail_b=int(y.sum()), a_only=ao, b_only=bo, p_mcnemar=sign_p(ao, bo)))
    out += ["Paired comparisons (exact McNemar; runs paired by current and seed):\n", md(pd.DataFrame(rows)), ""]
    out += ["Plans reused from V2's cache (expected 1 for dir_mid, whose planner is V2's):\n",
            md(plan_cache_share(root, "rcp_mid_synth", ["truth", "method"])), ""]
    return out


# ----------------------------------------------------------------------------- H
def load_hydro(root):
    p = Path(root) / "rcp_hydro" / "results.jsonl"
    if not p.exists():
        return pd.DataFrame()
    last = {}
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        if r.get("ok", True):
            last[r.get("id", len(last))] = r
    rows = []
    for r in last.values():
        c, res = r["case"], r.get("result") or {}
        nav = c.get("nav") or {}
        base = dict(scenario=c["scenario"], member=c["member"], method=nav.get("method", c.get("method")),
                    err_model=nav.get("err_model", c.get("err_model", "mid")))
        base["navigator"] = base["method"] + ("" if base["err_model"] == "mid" else "@v2")
        pred = ((res.get("plan") or {}).get("pred") or {})
        base["pred_p"] = pred.get("p_contact")
        if res.get("status") == "no plan":
            k0 = int(c.get("seed_base", 0))
            for k in range(k0, k0 + int(res.get("n_expected", c.get("n_mc", 10)))):
                rows.append(dict(base, k=k, clr=np.nan, failure=1, noplan=1))
            continue
        fields = res.get("run_fields")
        for run in res.get("runs", []):
            d = dict(zip(fields, run))
            rows.append(dict(base, k=d["k"], clr=d["clr"], failure=d["failure"], noplan=0))
    return pd.DataFrame(rows)


def h(root):
    df = load_hydro(root)
    out = ["## H. Navigation in shallow-water flows (ANUGA ensembles)\n",
           "Each scenario has one forecast (one V1 plan); members are independent draws, so the tests are "
           "conditional on the three forecasts. Leave-one-out models make the members' designs differ.\n"]
    cal = sorted(Path(root).glob("hydro_fields/calib_*.json"))
    if cal:
        rows, warn = [], []
        for p in cal:
            c = json.loads(p.read_text())
            fm, mid, dg = c["fit_mid"], c["pooled"]["mid"], c["pooled"].get("diag", {})
            rows.append(dict(scenario=c["scenario"]["name"], mean_speed=c["mean_speed"], scale_sd=mid["sd_scale"],
                             dir_global_deg=np.degrees(fm["sd_g"]), dir_mid_deg=np.degrees(fm["sd_m"]), ell_dir=fm["ell"],
                             ell_dir_over_local=dg.get("ell_dir_over_local"), dir_local_deg=np.degrees(fm["sd_e"]),
                             lr_mid_vs_global=c["pooled"]["lr"], floor_deg=dg.get("floor_deg"),
                             field_t=mid["sd_field"], field_n=mid["sd_field_n"], ell_s=mid["ell"], ell_n=mid["ell_n"],
                             ell_cross=mid.get("ell_cross"), ell_cross_n=mid.get("ell_cross_n")))
            if dg.get("floor_deg") is not None and dg.get("dir_total_deg", 0.0) < dg["floor_deg"]:
                warn.append(f"- {c['scenario']['name']}: fitted direction error {dg['dir_total_deg']:.2f} deg is below the "
                            f"planner floor {dg['floor_deg']:.2f} deg: the @v2 arms are expected to coincide with mid.")
            if dg.get("ell_dir_over_local") is not None and dg["ell_dir_over_local"] < 3.0:
                warn.append(f"- {c['scenario']['name']}: the mid-scale length is less than 3 x the local cross length: "
                            "the fit cannot separate a mid-scale term from the short-range field (no H0 claim).")
        out += ["Error structure of each ensemble (pooled fit, members vs forecast):\n", md(pd.DataFrame(rows)), ""]
        out += (["Gates (plan section E):\n"] + warn + [""]) if warn else ["Gates (plan section E): passed.\n"]
    if df.empty:
        return out + ["(no navigation results)\n"]
    rows = []
    for (sc, nav), d in df.groupby(["scenario", "navigator"]):
        o, e, r, n = obs_exp(d.failure, d.pred_p)
        lo, hi = cp(int(d.failure.sum()), len(d))
        rows.append(dict(scenario=sc, navigator=nav, n=len(d), fail=int(d.failure.sum()), pct=100 * d.failure.mean(),
                         ci=f"[{100 * lo:.1f}, {100 * hi:.1f}]", q05=q05(d.clr), noplan=int(d.noplan.sum()),
                         expected=e, obs_exp=r, runs_without_prediction=n))
    out += ["Failures, 5 % clearance and observed / predicted failures:\n", md(pd.DataFrame(rows)), ""]
    pooled = df.groupby("navigator").agg(n=("failure", "size"), fail=("failure", "sum"), q05=("clr", q05)).reset_index()
    out += ["All scenarios pooled:\n", md(pooled), ""]
    pairs = [("RCP", x) for x in ("V1", "LQG", "HFB", "POL", "CC-LQG", "RH-CE")] + \
            [("FUS-RCP", "RCP"), ("HIST-RCP", "RCP"), ("RCP", "RCP@v2"), ("FUS-RCP", "FUS-RCP@v2"), ("HIST-RCP", "HIST-RCP@v2")]
    for label, sub in [("runs k < 4, so that RH-CE (4 runs per member) is included", df[df.k < 4]),
                       ("all runs (RH-CE has only k < 4 and is left out)", df)]:
        piv = sub.pivot_table(index=["scenario", "member", "k"], columns="navigator", values="failure", aggfunc="first")
        prs = pairs if "k < 4" in label else [p for p in pairs if "RH-CE" not in p]
        out += [f"Member-level sign tests, {label}; pooled over the scenarios (36 independent members):\n",
                md(rank(piv, ["scenario", "member"], prs)), ""]
        for sc in sorted(sub.scenario.unique()):
            ps = piv.xs(sc, level="scenario", drop_level=False)
            out += [f"... scenario {sc} (12 members):\n", md(rank(ps, ["scenario", "member"], prs)), ""]
    return out


# ----------------------------------------------------------------------------- completeness
def check(root, smoke):
    """Case-by-case completeness of the follow-ups (check_complete.py) and of the flow fields and calibration."""
    import check_complete as cc
    import hydro_fields as hf
    rep = cc.check_all(root, smoke=smoke, experiments=cc.FOLLOWUP_EXPERIMENTS)
    ok = bool(rep) and all(r["ok"] for r in rep)
    cfg = yaml.safe_load(open(ROOT / "experiments/configs/v2/hydro_fields.yaml", encoding="utf-8"))
    if smoke:
        cfg = hf.smoke_config(cfg)
    bad_fields, bad_cal = hf.completeness(cfg, Path(root) / "hydro_fields")
    print(f"hydro_fields     missing or unreadable fields {len(bad_fields)}, scenarios without complete calibration "
          f"{len(bad_cal)}  {'OK' if not (bad_fields or bad_cal) else 'INCOMPLETE'}")
    return ok and not bad_fields and not bad_cal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="results/v2")
    ap.add_argument("--v2", default="results/v2", help="folder with the V2 results the follow-ups pair with")
    ap.add_argument("--out", default="results/v2/followup_summary")
    ap.add_argument("--check", action="store_true", help="verify completeness first (full runs)")
    ap.add_argument("--smoke", action="store_true", help="smoke results: verify the smoke subset instead")
    a = ap.parse_args()
    complete = check(a.root, smoke=a.smoke) if (a.check or a.smoke) else True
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
