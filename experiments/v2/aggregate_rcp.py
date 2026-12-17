"""Aggregate the v2 risk-calibrated planning experiments into tables, figures and LaTeX macros.

Inputs (results.jsonl written by bridgenav.runner): rcp_diag, rcp_bench, rcp_bench_extra, rcp_robust
(synthetic, experiments/v2/run_rcp_bench.py), rcp_site, rcp_site_swap (St. Louis, run_rcp_site.py) and
rcp_semireal (measured errors in tight openings, run_rcp_semireal.py).

Protocol (no data-dependent exclusion):
  * a run fails on contact with a pier or closed span, grounding, or an unfinished passage (field
    `failure`); a navigator whose planner returned no plan fails every run of the case ("no plan");
  * every scene enters the pooled rates; scenes in which neither nominal planner finds a passage with
    positive clearance are only flagged;
  * paired comparisons use the same currents and sensor noise for all navigators (exact McNemar tests on
    the discordant runs, Holm-adjusted over the comparisons with RCP);
  * in the survey-swap and real-current experiments the configuration (current field) is the unit.
--check first runs experiments/v2/check_complete.py: any missing or failed case fails the check.

Usage:
  python experiments/v2/aggregate_rcp.py --root results/v2 --out results/v2/rcp_summary --check
  python experiments/v2/aggregate_rcp.py --root results/v2/smoke --out results/v2/smoke/rcp_summary --check --smoke
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta as beta_dist, binomtest, wilcoxon

sys.path.insert(0, str(Path(__file__).absolute().parent))
import figstyle as fs  # noqa: E402

METHOD_ORDER = ["ILOS", "V1", "V1-LQI", "V1-STIFF", "V1-RH", "RH-CE", "LQG", "HFB", "POL", "RCP0", "POL0", "CCP", "RCP"]
LABEL = {"ILOS": "ILOS", "V1": "V1", "V1-LQI": "V1-LQI", "V1-STIFF": "V1-STIFF", "V1-RH": "V1-RH", "RH-CE": "RH-CE",
         "LQG": "LQG", "HFB": "HFB", "POL": "POL", "RCP0": "RCP0", "POL0": "POL0", "CCP": "CCP", "RCP": "RCP"}
BENCH_MAIN = ["ILOS", "V1", "V1-LQI", "V1-STIFF", "LQG", "HFB", "POL", "RCP0", "POL0", "CCP", "RCP"]
# navigators whose execution the closed-form model describes (family 0: tracking law alone, 1: tracking +
# optimised linear feedback on a fixed plan, 2: RCP); V1-LQI reuses the V1 prediction (flag calib False)
CALIB_FAMILY = {"V1": 0, "V1-STIFF": 0, "RCP0": 0, "CCP": 0, "LQG": 1, "HFB": 1, "POL": 1, "POL0": 1, "RCP": 2}
SCENE = ["vessel", "D_L", "Uc_U"]
# St. Louis: measured bridges (Poplar Street, MacArthur) are the last two along the downbound path
MEASURED_BRIDGES = {1: (2, 3), -1: (0, 1)}


def tag(m):
    return m.replace("-", "").replace(".", "")


def cname(k):
    digits = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six",
              "7": "seven", "8": "eight", "9": "nine"}
    return "".join(digits.get(ch, ch) for ch in k if ch.isalnum())


def pct(v):
    return "--" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{100 * v:.0f}"


def pct1(v):
    return "--" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{100 * v:.1f}"


def cp_interval(k, n, a=0.05):
    if n == 0:
        return (float("nan"), float("nan"))
    lo = 0.0 if k == 0 else beta_dist.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta_dist.ppf(1 - a / 2, k + 1, n - k)
    return float(lo), float(hi)


# ----------------------------------------------------------------------------- loading
EXPECTED = {}          # experiment folder name -> set of expected case ids (None: keep every record)


def set_expected(smoke):
    """Restrict every experiment to the cases its current configuration defines (stale records of an earlier
    configuration in the same results file are ignored)."""
    import check_complete as cc
    from bridgenav.experiment import case_id
    for name, cfg in cc.EXPERIMENTS.items():
        p = cc.CONFIG_DIR / cfg
        if p.exists():
            EXPECTED[name] = {case_id(c) for c in cc.expected_cases(p, smoke, cc.SMOKE_SET if smoke else None)}


def load(d):
    """Last record per case id (an ok record is never replaced by a failed retry): (ok rows, n failed)."""
    keep = EXPECTED.get(Path(d).name)
    rec = {}
    for f in sorted(Path(d).glob("results*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if keep is not None and r.get("id") not in keep:
                continue
            prev = rec.get(r.get("id"))
            if prev is None or r.get("ok") or not prev.get("ok"):
                rec[r.get("id")] = r
    ok = [r for r in rec.values() if r.get("ok")]
    return ok, sum(1 for r in rec.values() if not r.get("ok"))


def _key(c, k):
    v = c.get(k)
    if isinstance(v, dict):
        return v.get("name", json.dumps(v, sort_keys=True))
    return v


def runs_frame(rows, keys):
    """One row per run. Cases without a plan contribute n_mc failed runs (noplan = 1)."""
    out = []
    for r in rows:
        c, res = r["case"], r["result"]
        plan = res.get("plan") or {}
        pred = plan.get("pred") or {}
        info = plan.get("info") or {}
        pm = info.get("exec_margin") if plan.get("kind") == "v1" else info.get("margin")
        base = {k: _key(c, k) for k in keys}
        if isinstance(c.get("truth"), dict):
            base["truth"] = c["truth"].get("name")
        base.update(method=c["method"], z=c.get("z", 2.0), cpu_plan=plan.get("cpu_plan"), pred_p=pred.get("p_contact"),
                    pred_q05=pred.get("q05"), pred_boole=pred.get("p_boole"), plan_margin=pm,
                    risk_margin=info.get("risk_margin"), prescient=info.get("prescient_margin"),
                    calib=bool(plan.get("calib", True)),
                    nominal_clr=(res.get("nominal") or {}).get("clr"), noplan=0)
        if res.get("status") == "no plan":
            n = int(res.get("n_expected") or c.get("n_mc", 0))
            b0 = int(c.get("seed_base", 0))
            for k in range(b0, b0 + n):
                d = dict(base, k=k, clr=np.nan, contact=0, grounding=0, finished=0, failure=1, noplan=1)
                out.append(d)
            continue
        f = res.get("run_fields")
        for run in res.get("runs") or []:
            d = dict(base)
            d.update(dict(zip(f, run)))
            if "failure" not in d:
                d["failure"] = int(bool(d.get("contact")) or bool(d.get("grounding")) or not bool(d.get("finished", 1)))
            cb = d.pop("clr_bridge", None)
            if cb:
                for i, v in enumerate(cb):
                    d[f"clr_b{i + 1}"] = np.nan if v is None else v
            out.append(d)
    return pd.DataFrame(out)


def summarise(df, by):
    g = []
    for key, sub in df.groupby(by, dropna=False):
        n = len(sub)
        kf = int(sub["failure"].sum())
        lo, hi = cp_interval(kf, n)
        clr = sub["clr"].astype(float)
        d = dict(zip(by, key if isinstance(key, tuple) else (key,)))
        d.update(n=n, failures=kf, p_fail=kf / n, p_lo=lo, p_hi=hi, noplan=int(sub["noplan"].sum()),
                 contacts=int(sub["contact"].sum()), groundings=int(sub["grounding"].sum()),
                 unfinished=int(((sub["finished"] == 0) & (sub["noplan"] == 0)).sum()),
                 clr_q05=float(np.nanpercentile(clr, 5)) if clr.notna().any() else float("nan"),
                 clr_q50=float(np.nanmedian(clr)) if clr.notna().any() else float("nan"),
                 max_rudder_mean=float(sub["max_rudder"].mean()) if "max_rudder" in sub else float("nan"),
                 cpu_plan=float(sub["cpu_plan"].dropna().mean()) if sub["cpu_plan"].notna().any() else float("nan"),
                 pred_p=float(sub["pred_p"].dropna().mean()) if sub["pred_p"].notna().any() else float("nan"),
                 pred_q05=float(sub["pred_q05"].dropna().mean()) if sub["pred_q05"].notna().any() else float("nan"),
                 plan_margin=float(sub["plan_margin"].dropna().mean()) if sub["plan_margin"].notna().any() else float("nan"),
                 calib=bool(sub["calib"].all()))
        g.append(d)
    return pd.DataFrame(g)


def paired(df, a, b, unit):
    """Exact McNemar test on runs paired by `unit` columns: (n_pairs, a fails & b passes, b fails & a passes, p)."""
    A = df[df.method == a].set_index(unit)["failure"]
    B = df[df.method == b].set_index(unit)["failure"]
    j = A.to_frame("a").join(B.to_frame("b"), how="inner")
    if j.empty:
        return 0, 0, 0, float("nan")
    na = int(((j.a == 1) & (j.b == 0)).sum())
    nb = int(((j.a == 0) & (j.b == 1)).sum())
    p = binomtest(na, na + nb, 0.5).pvalue if na + nb > 0 else 1.0
    return len(j), na, nb, float(p)


def holm(ps):
    """Holm-adjusted p-values (same order)."""
    ps = np.asarray(ps, float)
    order = np.argsort(ps)
    adj = np.empty_like(ps)
    run = 0.0
    m = len(ps)
    for r, i in enumerate(order):
        run = max(run, min(1.0, (m - r) * ps[i]))
        adj[i] = run
    return adj


def write_tex_table(df, path, cols, header, fmt, align=None):
    spec = align or ("l" * len(cols))
    lines = ["\\begin{tabular}{" + spec + "}", "\\toprule", " & ".join(header) + " \\\\", "\\midrule"]
    for _, r in df.iterrows():
        lines.append(" & ".join(fmt[c](r[c]) if c in fmt else str(r[c]) for c in cols) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def fmt_p(p):
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "--"
    return "$<$0.001" if p < 1e-3 else f"{p:.3f}"


# ----------------------------------------------------------------------------- figures
def fig_bench(S, out, show=("V1", "LQG", "RCP")):          # three validated palette slots
    import matplotlib.pyplot as plt
    fs.setup()
    vessels = [v for v in ("gms", "kvlcc2") if v in set(S["vessel"])]
    Ds = sorted(set(S["D_L"]))
    show = [m for m in show if m in set(S["method"])]
    if not vessels or not Ds or not show:
        return None
    fig, axes = plt.subplots(len(vessels), len(Ds), figsize=(fs.DOUBLE_IN, 1.75 * len(vessels) + 0.3),
                             sharex=True, sharey=True, squeeze=False)
    w = 0.12 / max(len(show) - 1, 1)
    for i, v in enumerate(vessels):
        for j, D in enumerate(Ds):
            ax = axes[i, j]
            for q, m in enumerate(show):
                sub = S[(S.vessel == v) & (S.D_L == D) & (S.method == m)].sort_values("Uc_U")
                if sub.empty:
                    continue
                x = sub["Uc_U"].values + (q - (len(show) - 1) / 2) * w
                ax.errorbar(x, 100 * sub["p_fail"], yerr=[100 * (sub["p_fail"] - sub["p_lo"]), 100 * (sub["p_hi"] - sub["p_fail"])],
                            fmt="o", color=fs.CAT[q], ms=3.2, elinewidth=0.8, label=LABEL[m], mec="white", mew=0.6)
            ax.set_title(f"{'GMS' if v == 'gms' else 'KVLCC2'}, $D={D:g}L$", fontsize=8)
            ax.grid(True, axis="y", color=fs.GRID, lw=0.5)
            if j == 0:
                ax.set_ylabel("Failure (%)")
            if i == len(vessels) - 1:
                ax.set_xlabel("$U_c/U$ (> 0 downbound)")
            ax.set_ylim(-3, 103)
    axes[0, -1].legend(loc="upper left", fontsize=6.5)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(Path(out) / f"fig_rcp_bench.{ext}")
    plt.close(fig)
    return "fig_rcp_bench"


def fig_calibration(S, out):
    import matplotlib.pyplot as plt
    fs.setup()
    T = S[S["pred_p"].notna() & S["method"].isin(list(CALIB_FAMILY)) & S["calib"]]
    if T.empty:
        return None
    names = {0: "tracking law alone", 1: "fixed plan + optimised feedback", 2: "RCP"}
    fig, axes = plt.subplots(1, 2, figsize=(fs.DOUBLE_IN, 2.6))
    for f in (0, 1, 2):
        sub = T[T["method"].map(CALIB_FAMILY) == f]
        if sub.empty:
            continue
        axes[0].scatter(100 * sub["pred_p"], 100 * sub["p_fail"], s=14, color=fs.CAT[f], label=names[f],
                        edgecolor="white", linewidth=0.6, zorder=3)
        q = sub[sub["pred_q05"].notna() & (sub["pred_q05"] > -1.0)]     # simulated clearance is 0 at contact
        axes[1].scatter(q["pred_q05"], q["clr_q05"], s=14, color=fs.CAT[f], edgecolor="white", linewidth=0.6, zorder=3)
    axes[0].plot([0, 100], [0, 100], color=fs.INK2, lw=0.9, ls=(0, (6, 4)))
    axes[0].set_xlabel("Predicted contact probability (%)")
    axes[0].set_ylabel("Simulated failure rate (%)")
    axes[0].legend(loc="upper left", fontsize=6.5)
    lim = [-1.0, max(T["pred_q05"].max(), T["clr_q05"].max()) + 1]
    axes[1].plot(lim, lim, color=fs.INK2, lw=0.9, ls=(0, (6, 4)))
    axes[1].set_xlabel("Predicted 5 % quantile of min. clearance (m)")
    axes[1].set_ylabel("Simulated 5 % quantile (m)")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(Path(out) / f"fig_rcp_calibration.{ext}")
    plt.close(fig)
    return "fig_rcp_calibration"


def fig_robust(S, out, show=("V1", "LQG", "RCP")):        # three validated palette slots
    import matplotlib.pyplot as plt
    fs.setup()
    if S.empty or "truth" not in S:
        return None
    truths = list(dict.fromkeys(S["truth"]))
    ucs = sorted(set(S["Uc_U"]))
    show = [m for m in show if m in set(S["method"])]
    fig, axes = plt.subplots(1, len(ucs), figsize=(fs.DOUBLE_IN, 2.4), sharey=True, squeeze=False)
    for j, uc in enumerate(ucs):
        ax = axes[0, j]
        for q, m in enumerate(show):
            sub = S[(S.Uc_U == uc) & (S.method == m)].set_index("truth").reindex(truths)
            x = np.arange(len(truths)) + (q - (len(show) - 1) / 2) * 0.16
            ax.errorbar(x, 100 * sub["p_fail"], yerr=[100 * (sub["p_fail"] - sub["p_lo"]), 100 * (sub["p_hi"] - sub["p_fail"])],
                        fmt="o", color=fs.CAT[q], ms=3.2, elinewidth=0.8, label=LABEL[m], mec="white", mew=0.6)
        ax.set_xticks(np.arange(len(truths)))
        ax.set_xticklabels([t.replace("_", " ") for t in truths], rotation=40, ha="right", fontsize=6.5)
        ax.set_title(f"$U_c/U$ = {uc:+.1f}", fontsize=8)
        ax.grid(True, axis="y", color=fs.GRID, lw=0.5)
        if j == 0:
            ax.set_ylabel("Failure (%)")
            ax.legend(loc="upper left", fontsize=6.5)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(Path(out) / f"fig_rcp_robust.{ext}")
    plt.close(fig)
    return "fig_rcp_robust"


# ----------------------------------------------------------------------------- sections
def bench(root, out, macros, report):
    rows, nfail = [], 0
    for name in ("rcp_bench", "rcp_bench_extra"):
        r, nf = load(root / name)
        rows += [x for x in r if not x["case"].get("truth")]      # robustness / diagnosis cases belong elsewhere
        nfail += nf
    R = runs_frame(rows, SCENE + ["off_L", "width_B"])
    report["bench_failed_cases"] = nfail
    if R.empty:
        return
    R["method_z"] = np.where(R["method"].eq("RCP") & R["z"].astype(float).ne(2.0), "RCP-z" + R["z"].astype(str), R["method"])
    # flags (no exclusion): no positive-clearance passage found by either nominal planner
    nom = R[R.method.isin(["V1", "RCP0"])].groupby(SCENE)["plan_margin"].max()
    noplan_v1 = set(map(tuple, R[(R.method == "V1") & (R.noplan == 1)][SCENE].drop_duplicates().itertuples(index=False, name=None)))
    infeasible = {k for k, v in nom.items() if v is not None and not math.isnan(v) and v < 0}
    scenes_all = set(map(tuple, R[SCENE].drop_duplicates().itertuples(index=False, name=None)))
    infeasible |= {s for s in scenes_all if s not in nom.index}
    macros["BenchInfeasible"] = str(len(infeasible))
    macros["BenchNoPlan"] = str(len(noplan_v1))
    report["bench_infeasible_scenes"] = sorted([list(map(str, k)) for k in infeasible])
    report["bench_v1_noplan_scenes"] = sorted([list(map(str, k)) for k in noplan_v1])
    main = R[R.method_z.isin(BENCH_MAIN)]
    S = summarise(R.assign(method=R["method_z"]), SCENE + ["method"])
    S["infeasible"] = [tuple(x) in infeasible for x in S[SCENE].itertuples(index=False, name=None)]
    S.to_csv(out / "rcp_bench_summary.csv", index=False)
    P = summarise(main, ["method"]).set_index("method")
    P.to_csv(out / "rcp_bench_pooled.csv")
    report["bench_pooled"] = P.reset_index().to_dict("records")
    for m in P.index:
        macros[f"Bench{tag(m)}Fail"] = pct1(P.loc[m, "p_fail"])
        macros[f"Bench{tag(m)}N"] = str(int(P.loc[m, "n"]))
    feas = main[[tuple(x) not in infeasible for x in main[SCENE].itertuples(index=False, name=None)]]
    if len(feas):
        PF = summarise(feas, ["method"]).set_index("method")
        for m in PF.index:
            macros[f"Bench{tag(m)}FailFeas"] = pct1(PF.loc[m, "p_fail"])
    inf = main[[tuple(x) in infeasible for x in main[SCENE].itertuples(index=False, name=None)]]
    if len(inf):
        macros["BenchInfeasibleFail"] = pct(inf["failure"].mean())
    if "V1" in P.index and "RCP" in P.index:
        if P.loc["RCP", "p_fail"] > 0:
            macros["BenchReduction"] = f"{P.loc['V1', 'p_fail'] / P.loc['RCP', 'p_fail']:.1f}"
        else:
            macros["BenchReduction"] = f"more than {P.loc['V1', 'p_fail'] / P.loc['RCP', 'p_hi']:.0f}"
    # paired comparisons with RCP, pooled over all scenes (runs paired by scene and seed)
    unit = SCENE + ["k"]
    comp = [m for m in BENCH_MAIN if m != "RCP" and m in set(main.method)]
    rowsP = []
    for m in comp:
        n, a_only, b_only, p = paired(main, m, "RCP", unit)
        rowsP.append(dict(method=m, n=n, other_only=a_only, rcp_only=b_only, p=p))
    if rowsP:
        TP = pd.DataFrame(rowsP)
        TP["p_holm"] = holm(TP["p"].fillna(1.0))
        TP.to_csv(out / "rcp_bench_paired.csv", index=False)
        report["bench_paired"] = TP.to_dict("records")
        for _, r in TP.iterrows():
            t = tag(r["method"])
            macros[f"Pair{t}Only"] = str(int(r["other_only"]))
            macros[f"Pair{t}RCPOnly"] = str(int(r["rcp_only"]))
            macros[f"Pair{t}P"] = fmt_p(r["p_holm"])
        write_tex_table(TP.assign(label=TP["method"].map(LABEL), fo=TP["method"].map(lambda m: pct1(P.loc[m, "p_fail"]))),
                        out / "tab_rcp_paired.tex", ["label", "fo", "other_only", "rcp_only", "p_holm"],
                        ["Navigator", "failure (\\%)", "fails, RCP passes", "RCP fails, passes", "$p$ (Holm)"],
                        {"other_only": lambda v: str(int(v)), "rcp_only": lambda v: str(int(v)), "p_holm": fmt_p},
                        align="lrrrr")
    # per scene: lowest failure rate, and significant differences vs V1 and LQG
    best = nsc = 0
    for key, sub in S[S.method.isin(BENCH_MAIN)].groupby(SCENE):
        if "RCP" in set(sub.method):
            nsc += 1
            best += int(sub.loc[sub.method == "RCP", "p_fail"].iloc[0] <= sub["p_fail"].min() + 1e-12)
    macros["BenchScenes"] = str(nsc)
    macros["BenchRCPBest"] = str(best)
    for m in ("V1", "LQG", "POL0"):
        better = worse = 0
        for key, sub in main.groupby(SCENE):
            _, a_only, b_only, p = paired(sub, m, "RCP", ["k"])
            if p < 0.05:
                better += a_only > b_only
                worse += b_only > a_only
        macros[f"BenchRCPSigBetter{tag(m)}"] = str(better)
        macros[f"BenchRCPSigWorse{tag(m)}"] = str(worse)
    # nominal planners
    g = R[R.method.isin(["V1", "RCP0"]) & (R.noplan == 0)].groupby(SCENE + ["method"])[["plan_margin", "cpu_plan"]].first().unstack("method")
    if ("plan_margin", "V1") in g.columns and ("plan_margin", "RCP0") in g.columns:
        dm = (g[("plan_margin", "RCP0")] - g[("plan_margin", "V1")]).dropna()
        if len(dm):
            macros["NomGainMean"] = f"{dm.mean():.2f}"
            macros["NomShortfallMax"] = f"{max(0.0, -dm.min()):.2f}"
            macros["NomBetterScenes"] = str(int((dm >= -0.1).sum()))
            macros["NomScenes"] = str(int(len(dm)))
        macros["CPUVoneMedian"] = f"{g[('cpu_plan', 'V1')].median():.0f}"
        macros["CPURCPzeroMedian"] = f"{g[('cpu_plan', 'RCP0')].median():.0f}"
        g.to_csv(out / "rcp_nominal_planners.csv")
    # what the joint optimisation changes: RCP vs the two-step POL0 (same starting plan): nominal clearance given up
    # and risk-calibrated clearance gained, per scene (linear model)
    jt = R[R.method_z.isin(["RCP", "POL0"]) & (R.noplan == 0)].groupby(SCENE + ["method_z"])[["plan_margin", "risk_margin"]].first().unstack("method_z")
    if ("plan_margin", "RCP") in jt.columns and ("plan_margin", "POL0") in jt.columns:
        dn = (jt[("plan_margin", "RCP")] - jt[("plan_margin", "POL0")]).dropna()
        dr = (jt[("risk_margin", "RCP")] - jt[("risk_margin", "POL0")]).dropna()
        if len(dn):
            macros["JointNomChangeMean"] = f"{dn.mean():+.1f}"
            macros["JointRiskGainMean"] = f"{dr.mean():+.1f}"
            macros["JointRiskGainMax"] = f"{dr.max():+.1f}"
            macros["JointScenes"] = str(int(len(dr)))
            flat = jt.copy()
            flat.columns = [f"{a}_{b}" for a, b in flat.columns]
            report["joint_vs_twostep"] = flat.reset_index().to_dict("records")
    # distance of RCP's risk-calibrated clearance from the prescient bound (same plan, same measurements)
    gp = R[(R.method_z == "RCP") & (R.noplan == 0)].groupby(SCENE)[["risk_margin", "prescient"]].first().dropna()
    if len(gp):
        gap = gp["prescient"] - gp["risk_margin"]
        macros["BenchPrescientGapMedian"] = f"{gap.median():.1f}"
        macros["BenchPrescientGapMax"] = f"{gap.max():.1f}"
    cpu = R[(R.method_z == "RCP")].groupby(SCENE)["cpu_plan"].first().dropna()
    if len(cpu):
        macros["RCPcpuMedian"] = f"{cpu.median():.0f}"
        macros["RCPcpuMax"] = f"{cpu.max():.0f}"
    # calibration of the risk model (navigators it describes)
    cal = S[S["pred_p"].notna() & S["method"].isin(list(CALIB_FAMILY)) & S["calib"]]
    if len(cal):
        err = cal["p_fail"] - cal["pred_p"]
        fam = cal["method"].map(CALIB_FAMILY)
        macros["CalibMAE"] = f"{100 * np.mean(np.abs(err)):.1f}"
        for t, sel in (("LQR", fam == 0), ("Policy", fam > 0)):
            if sel.any():
                macros[f"CalibMAE{t}"] = f"{100 * np.mean(np.abs(err[sel])):.1f}"
                macros[f"CalibBias{t}"] = f"{100 * np.mean(err[sel]):+.1f}"
        report["calibration"] = cal[SCENE + ["method", "pred_p", "p_fail", "pred_q05", "clr_q05"]].to_dict("records")
    # V1-based navigators share one plan: check
    pm = R[R.method.isin(["V1", "V1-STIFF", "LQG", "HFB", "POL"]) & (R.noplan == 0)].groupby(SCENE + ["method"])["plan_margin"].first().unstack("method")
    if pm.shape[1] > 1:
        report["v1_family_margin_spread_max"] = float((pm.max(axis=1) - pm.min(axis=1)).max())
    # tables and figures (all scenes; flagged ones marked)
    piv = S[S.method.isin(BENCH_MAIN)].pivot_table(index=SCENE, columns="method", values="p_fail")
    piv = piv[[m for m in BENCH_MAIN if m in piv.columns]].reset_index()
    piv["vessel"] = [("*" if (v, d, u) in infeasible else "") + v for v, d, u in zip(piv["vessel"], piv["D_L"], piv["Uc_U"])]
    cols = list(piv.columns)
    write_tex_table(piv, out / "tab_rcp_bench.tex", cols, ["Hull", "$D/L$", "$U_c/U$"] + [LABEL[m] for m in cols[3:]],
                    {**{m: pct for m in cols[3:]}, "D_L": lambda v: f"{v:g}",
                     "Uc_U": lambda v: "0" if abs(v) < 1e-9 else f"${v:+.1f}$",
                     "vessel": lambda v: ("$^*$" if v.startswith("*") else "") + ("GMS" if v.lstrip("*") == "gms" else "KVLCC2")},
                    align="l" + "r" * (len(cols) - 1))
    fig_bench(S, out)
    fig_calibration(S, out)
    # supplement: risk level and re-planning (subset of scenes; paired with the main runs of these scenes)
    ex = R[R.method_z.isin(["RCP-z1.0", "RCP-z3.0", "V1-RH", "RH-CE"])]
    if len(ex):
        sub_scenes = set(map(tuple, ex[SCENE].drop_duplicates().itertuples(index=False, name=None)))
        Rs = R[[tuple(x) in sub_scenes for x in R[SCENE].itertuples(index=False, name=None)]]
        Rs = Rs.assign(method=Rs["method_z"])
        PX = summarise(Rs, ["method"]).set_index("method")
        PX.to_csv(out / "rcp_extra_pooled.csv")
        for m in PX.index:
            macros[f"Extra{tag(m)}Fail"] = pct1(PX.loc[m, "p_fail"])
            macros[f"Extra{tag(m)}N"] = str(int(PX.loc[m, "n"]))
        rh_seeds = Rs[Rs.method.isin(["V1-RH", "RH-CE"])][SCENE + ["k"]].drop_duplicates()
        if len(rh_seeds):          # RCP and LQG on exactly the seeds of the re-planning navigators
            same = Rs.merge(rh_seeds, on=SCENE + ["k"])
            for m in ("RCP", "LQG", "V1"):
                sub = same[same.method == m]
                if len(sub):
                    macros[f"Extra{tag(m)}RHSeedsFail"] = pct1(sub["failure"].mean())
        for m in ("V1-RH", "RH-CE"):
            if m in PX.index and "RCP" in PX.index:
                # paired on the seeds the re-planning navigators ran
                n, a_only, b_only, p = paired(Rs, m, "RCP", SCENE + ["k"])
                macros[f"Extra{tag(m)}Only"] = str(a_only)
                macros[f"Extra{tag(m)}RCPOnly"] = str(b_only)
                macros[f"Extra{tag(m)}P"] = fmt_p(p)
        rh = []
        for r in rows:
            if r["case"]["method"] in ("V1-RH", "RH-CE"):
                for q in r["result"].get("rh") or []:
                    rh.append(dict(method=r["case"]["method"], cpu=q.get("cpu"), n=q.get("n_replans")))
        if rh:
            H = pd.DataFrame(rh)
            for m, sub in H.groupby("method"):
                macros[f"Extra{tag(m)}cpuRun"] = f"{sub['cpu'].median():.0f}"
                macros[f"Extra{tag(m)}Replans"] = f"{sub['n'].median():.0f}"
        report["extra_pooled"] = PX.reset_index().to_dict("records")


def diag(root, out, macros, report):
    rows, nf = load(root / "rcp_diag")
    Rd = runs_frame(rows, SCENE)
    if Rd.empty:
        return
    Sd = summarise(Rd, ["truth", "Uc_U"])
    Sd.to_csv(out / "rcp_diag_summary.csv", index=False)
    report["diag"] = Sd.to_dict("records")
    for _, r in Sd.iterrows():
        u = r["Uc_U"]
        t = f"Diag{str(r['truth']).capitalize()}{'Up' if u < 0 else ('Down' if u > 0.6 else 'Mid') if u > 0 else 'Still'}"
        macros[t + "Fail"] = pct(r["p_fail"])
        macros[t + "Pred"] = pct(r["pred_p"])
    piv = Sd.pivot_table(index="truth", columns="Uc_U", values=["p_fail", "pred_p"]).reindex(
        [t for t in ("scale", "direction", "field", "all") if t in set(Sd["truth"])])
    lines = ["\\begin{tabular}{l" + "rr" * len(piv["p_fail"].columns) + "}", "\\toprule",
             "Error component & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{$U_c/U={u:+.1f}$}}" for u in piv["p_fail"].columns) + " \\\\",
             " & " + " & ".join("sim. & pred." for _ in piv["p_fail"].columns) + " \\\\", "\\midrule"]
    for t, r in piv.iterrows():
        lines.append(t + " & " + " & ".join(f"{pct(r[('p_fail', u)])} & {pct(r[('pred_p', u)])}" for u in piv["p_fail"].columns) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    (out / "tab_rcp_diag.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def robust(root, out, macros, report):
    rows, nf = load(root / "rcp_robust")
    Rr = runs_frame(rows, SCENE)
    if Rr.empty:
        return
    Sr = summarise(Rr, ["truth", "Uc_U", "method"])
    Sr.to_csv(out / "rcp_robust_summary.csv", index=False)
    fig_robust(Sr, out)
    report["robust"] = Sr.to_dict("records")
    Pr = summarise(Rr, ["truth", "method"])
    for _, r in Pr.iterrows():
        t = "".join(w.capitalize() for w in str(r["truth"]).replace("_", " ").split())
        macros[f"Robust{t}{tag(r['method'])}Fail"] = pct(r["p_fail"])
    for m in ("RCP", "LQG", "HFB", "POL"):
        rc = Pr[Pr.method == m]
        if len(rc):
            macros[f"Robust{tag(m)}WorstFail"] = pct(rc["p_fail"].max())
            macros[f"Robust{tag(m)}WorstTruth"] = str(rc.loc[rc["p_fail"].idxmax(), "truth"]).replace("_", " ")
    v1 = Pr[Pr.method == "V1"]
    if len(v1):
        macros["RobustVoneBestFail"] = pct(v1["p_fail"].min())
    # truths in which RCP is significantly worse than V1 or LQG (paired)
    worse = []
    for t, sub in Rr.groupby("truth"):
        for m in ("V1", "LQG"):
            _, a_only, b_only, p = paired(sub, m, "RCP", ["Uc_U", "k"])
            if p < 0.05 and b_only > a_only:
                worse.append(f"{t} vs {m}")
    macros["RobustRCPSigWorse"] = str(len(worse))
    report["robust_rcp_sig_worse"] = worse


def site(root, out, macros, report):
    site_tabs = {}
    for name in ("rcp_site", "rcp_site_swap"):
        rows, nf = load(root / name)
        Rs = runs_frame(rows, ["survey", "prior", "scale", "direction"])
        if Rs.empty:
            continue
        tg = "Site" if name == "rcp_site" else "Swap"
        # clearance at the measured bridges (Poplar Street, MacArthur) and at the extrapolated ones
        bcols = [c for c in Rs.columns if c.startswith("clr_b")]
        if len(bcols) >= 4:
            meas, extr = [], []
            for _, r in Rs.iterrows():
                mi = MEASURED_BRIDGES.get(int(r["direction"]), (2, 3))
                vals = [r.get(f"clr_b{i + 1}") for i in range(4)]
                meas.append(np.nanmin([vals[i] for i in mi]) if any(pd.notna(vals[i]) for i in mi) else np.nan)
                ex = [vals[i] for i in range(4) if i not in mi]
                extr.append(np.nanmin(ex) if any(pd.notna(v) for v in ex) else np.nan)
            Rs["clr_meas"], Rs["clr_extr"] = meas, extr
        Ss = summarise(Rs, ["survey", "prior", "scale", "direction", "method"])
        Ss.to_csv(out / f"{name}_summary.csv", index=False)
        Ps = summarise(Rs, ["method"]).set_index("method")
        for m in Ps.index:
            t = tag(m)
            macros[f"{tg}{t}Fail"] = pct1(Ps.loc[m, "p_fail"])
            macros[f"{tg}{t}ClrQfive"] = f"{Ps.loc[m, 'clr_q05']:.1f}"
            macros[f"{tg}{t}ClrMed"] = f"{Ps.loc[m, 'clr_q50']:.1f}"
            sub = Rs[Rs.method == m]
            if "clr_meas" in Rs and sub["clr_meas"].notna().any():
                macros[f"{tg}{t}MeasQfive"] = f"{np.nanpercentile(sub['clr_meas'], 5):.1f}"
                macros[f"{tg}{t}ExtrQfive"] = f"{np.nanpercentile(sub['clr_extr'], 5):.1f}"
        cpu = Rs.groupby(["survey", "prior", "scale", "direction", "method"], dropna=False)["cpu_plan"].first().dropna()
        for m, v in cpu.groupby(level="method"):
            macros[f"{tg}{tag(m)}cpuMedian"] = f"{v.median():.0f}"
        if name == "rcp_site_swap" and "clr_meas" in Rs:
            # configuration = (true survey, prior, direction): median over the sensor-noise runs
            cfgs = Rs.groupby(["survey", "prior", "direction", "method"])["clr_meas"].median().unstack("method")
            cfgs.to_csv(out / "rcp_site_swap_configs.csv")
            for m in cfgs.columns:
                if m != "RCP" and "RCP" in cfgs.columns:
                    d = (cfgs["RCP"] - cfgs[m]).dropna()
                    if len(d) >= 3 and np.any(d != 0):
                        macros[f"Swap{tag(m)}WilcoxonP"] = fmt_p(float(wilcoxon(d).pvalue))
                        macros[f"Swap{tag(m)}RCPHigher"] = str(int((d > 0).sum()))
                        macros["SwapConfigs"] = str(len(d))
        report[name] = Ps.reset_index().to_dict("records")
        site_tabs[name] = Ps
    if site_tabs:
        meths = [m for m in METHOD_ORDER if any(m in t.index for t in site_tabs.values())]
        lines = ["\\begin{tabular}{lrrrrrr}", "\\toprule",
                 " & \\multicolumn{3}{c}{statistical error (survey of the day)} & \\multicolumn{3}{c}{survey swap (real mismatch)} \\\\",
                 "Navigator & failure (\\%) & $q_{0.05}$ (m) & median (m) & failure (\\%) & $q_{0.05}$ (m) & median (m) \\\\", "\\midrule"]
        for m in meths:
            cells = []
            for name in ("rcp_site", "rcp_site_swap"):
                t = site_tabs.get(name)
                if t is not None and m in t.index:
                    cells += [pct1(t.loc[m, "p_fail"]), f"{t.loc[m, 'clr_q05']:.1f}", f"{t.loc[m, 'clr_q50']:.1f}"]
                else:
                    cells += ["--", "--", "--"]
            lines.append(LABEL[m] + " & " + " & ".join(cells) + " \\\\")
        lines += ["\\bottomrule", "\\end{tabular}"]
        (out / "tab_rcp_site.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def semireal(root, out, macros, report):
    rows, nf = load(root / "rcp_semireal")
    R = runs_frame(rows, ["geom", "prior", "truth", "direction", "n0", "discharge"])
    if R.empty:
        return
    # variant = geometry x discharge case (e.g. "real_known", "tight_uncertain")
    R["geom"] = R["geom"].astype(str) + "_" + R["discharge"].fillna("known").astype(str)
    cfg = ["geom", "prior", "truth", "direction", "n0"]
    S = summarise(R, ["geom", "method"])
    S.to_csv(out / "rcp_semireal_summary.csv", index=False)
    C = R.groupby(cfg + ["method"]).agg(fail=("failure", "mean"), clr=("clr", "median")).reset_index()
    C.to_csv(out / "rcp_semireal_configs.csv", index=False)
    rng = np.random.default_rng(0)
    rowsT = []
    for (g, m), sub in C.groupby(["geom", "method"]):
        f = sub["fail"].values
        boot = [np.mean(rng.choice(f, len(f))) for _ in range(2000)]        # cluster bootstrap over configurations
        rowsT.append(dict(geom=g, method=m, n_cfg=len(f), fail=float(np.mean(f)), lo=float(np.percentile(boot, 2.5)),
                          hi=float(np.percentile(boot, 97.5)), cfg_any=int((f > 0).sum()), clr_med=float(np.median(sub["clr"]))))
        gt = "".join(w.capitalize() for w in str(g).split("_"))
        macros[f"Semi{gt}{tag(m)}Fail"] = pct1(float(np.mean(f)))
        macros[f"Semi{gt}{tag(m)}Cfg"] = str(int((f > 0).sum()))
        macros[f"Semi{gt}Configs"] = str(int(C[C.geom == g][cfg[1:]].drop_duplicates().shape[0]))
    T = pd.DataFrame(rowsT)
    T.to_csv(out / "rcp_semireal_pooled.csv", index=False)
    report["semireal"] = T.to_dict("records")
    # paired across configurations: RCP vs each navigator (sign test on the per-configuration failure fractions)
    for g, sub in C.groupby("geom"):
        W = sub.pivot_table(index=cfg[1:], columns="method", values="fail")
        gt = "".join(w.capitalize() for w in str(g).split("_"))
        if "RCP" not in W.columns:
            continue
        for m in W.columns:
            if m == "RCP":
                continue
            d = (W[m] - W["RCP"]).dropna()
            npos, nneg = int((d > 0).sum()), int((d < 0).sum())
            p = binomtest(npos, npos + nneg, 0.5).pvalue if npos + nneg else 1.0
            macros[f"Semi{gt}{tag(m)}Worse"] = str(npos)        # configurations where m fails more often than RCP
            macros[f"Semi{gt}{tag(m)}Better"] = str(nneg)
            macros[f"Semi{gt}{tag(m)}SignP"] = fmt_p(float(p))
    meths = [m for m in METHOD_ORDER if m in set(T.method)]
    geoms = list(dict.fromkeys(T.geom))
    lines = ["\\begin{tabular}{l" + "rr" * len(geoms) + "}", "\\toprule",
             "Navigator & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{{g.replace('_', ', ')} discharge}}" for g in geoms) + " \\\\",
             " & " + " & ".join("failure (\\%) & configurations" for _ in geoms) + " \\\\", "\\midrule"]
    for m in meths:
        cells = []
        for g in geoms:
            r = T[(T.geom == g) & (T.method == m)]
            cells += ([f"{100 * r['fail'].iloc[0]:.1f} [{100 * r['lo'].iloc[0]:.1f}, {100 * r['hi'].iloc[0]:.1f}]",
                       f"{int(r['cfg_any'].iloc[0])}/{int(r['n_cfg'].iloc[0])}"] if len(r) else ["--", "--"])
        lines.append(LABEL[m] + " & " + " & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    (out / "tab_rcp_semireal.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="results/v2")
    ap.add_argument("--out", default="results/v2/rcp_summary")
    ap.add_argument("--check", action="store_true", help="require complete results (check_complete.py) and macros")
    ap.add_argument("--smoke", action="store_true", help="the results are a smoke run (--cover, n_mc=1, iters=3)")
    ap.add_argument("--all-records", action="store_true",
                    help="use every record of the results files (ad-hoc runs with other configurations)")
    a = ap.parse_args()
    root, out = Path(a.root), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if not a.all_records:
        sys.path.insert(0, str(Path(__file__).absolute().parents[2] / "src"))
        set_expected(a.smoke)
    complete = True
    if a.check:
        import check_complete
        rep = check_complete.check_all(root, smoke=a.smoke)
        complete = bool(rep) and all(r["ok"] for r in rep)
    macros, report = {}, {}
    bench(root, out, macros, report)
    diag(root, out, macros, report)
    robust(root, out, macros, report)
    site(root, out, macros, report)
    semireal(root, out, macros, report)
    an = out / "fig_rcp_anatomy.json"       # written by experiments/v2/fig_rcp_anatomy.py (step rcp_figs)
    if an.exists():
        A = json.loads(an.read_text())
        for t, key in (("Vone", "v1"), ("RCP", "rcp"), ("LQG", "lqg")):
            if key not in A:
                continue
            macros[f"Anat{t}SdOne"] = f"{A[key]['sd_n_bridge1']:.1f}"
            macros[f"Anat{t}SdTwo"] = f"{A[key]['sd_n_bridge2']:.1f}"
            macros[f"Anat{t}Nominal"] = f"{A[key]['nominal_clearance']:.1f}"
            macros[f"Anat{t}RiskMargin"] = f"{A[key]['risk_margin']:.1f}"
            macros[f"Anat{t}Run"] = f"{A[key]['run_clearance']:.1f}"
        if "rcp" in A:
            macros["AnatRCPcpu"] = f"{A['rcp']['cpu']:.0f}"
            if "prescient_margin" in A["rcp"]:
                macros["AnatRCPPrescient"] = f"{A['rcp']['prescient_margin']:.1f}"
    lines = [f"% generated by experiments/v2/aggregate_rcp.py from {root} -- do not edit"]
    for k, v in sorted(macros.items()):
        lines.append(f"\\newcommand{{\\{cname(k)}}}{{{v}}}")
    (out / "rcp_macros.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "rcp_report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print(f"wrote {len(macros)} macros, report and figures to {out}")
    if a.check:
        ok = complete and len(macros) > 0
        print("CHECK PASSED" if ok else "CHECK FAILED" + ("" if complete else " (incomplete results, see above)"))
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
