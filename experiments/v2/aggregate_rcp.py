"""Aggregate the v2 risk-calibrated planning experiments into tables, figures and LaTeX macros.

Inputs (results.jsonl written by bridgenav.runner): rcp_bench, rcp_bench_extra, rcp_robust (synthetic,
experiments/v2/run_rcp_bench.py) and rcp_site, rcp_site_swap (St. Louis, run_rcp_site.py).
Outputs in --out: rcp_bench_summary.csv, rcp_site_summary.csv, tab_*.tex, fig_*.pdf/png,
rcp_macros.tex (\\newcommand per reported number, with provenance comment).

Usage:
  python experiments/v2/aggregate_rcp.py --root results/v2 --out results/v2/rcp_summary
  python experiments/v2/aggregate_rcp.py --root results/v2/smoke --out results/v2/smoke/rcp_summary --check
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta as beta_dist

sys.path.insert(0, str(Path(__file__).absolute().parent))
import figstyle as fs  # noqa: E402

METHOD_ORDER = ["ILOS", "V1", "V1-LQI", "V1-STIFF", "V1-RH", "POL", "RCP0", "CCP", "RCP"]
LABEL = {"ILOS": "ILOS", "V1": "Nominal plan (v1)", "V1-LQI": "v1 + integral", "V1-STIFF": "v1 + stiff gains",
         "V1-RH": "v1 re-planning", "POL": "v1 + policy", "RCP0": "Nominal SCP", "CCP": "Chance-constr. plan",
         "RCP": "RCP (ours)"}


def load(d):
    f = Path(d) / "results.jsonl"
    if not f.exists():
        return []
    rows = {}
    for line in open(f, encoding="utf-8"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("ok"):
            rows[r["id"]] = r
    return list(rows.values())


def cp_interval(k, n, a=0.05):
    if n == 0:
        return (float("nan"), float("nan"))
    lo = 0.0 if k == 0 else beta_dist.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta_dist.ppf(1 - a / 2, k + 1, n - k)
    return float(lo), float(hi)


def runs_frame(rows, keys):
    out = []
    for r in rows:
        c, res = r["case"], r["result"]
        if not res.get("runs"):
            continue
        f = res.get("run_fields")
        plan = res.get("plan") or {}
        pred = plan.get("pred") or {}
        base = {k: (json.dumps(c.get(k), sort_keys=True) if isinstance(c.get(k), (dict, list)) else c.get(k)) for k in keys}
        if isinstance(c.get("truth"), dict):
            base["truth"] = c["truth"].get("name")
        info = plan.get("info") or {}
        pm = info.get("exec_margin") if plan.get("kind") == "v1" else info.get("margin")
        base.update(method=c["method"], cpu_plan=plan.get("cpu_plan"), pred_p=pred.get("p_contact"),
                    pred_q05=pred.get("q05"), pred_q50=pred.get("q50"), plan_margin=pm,
                    nominal_clr=(res.get("nominal") or {}).get("clr"))
        for run in res["runs"]:
            d = dict(base)
            d.update(dict(zip(f, run)))
            out.append(d)
    return pd.DataFrame(out)


def summarise(df, by):
    g = []
    for key, sub in df.groupby(by, dropna=False):
        n = len(sub)
        fail = (sub["contact"].astype(int) | sub["grounding"].astype(int)).astype(bool)
        k = int(sub["contact"].sum())
        kf = int(fail.sum())
        lo, hi = cp_interval(kf, n)
        d = dict(zip(by, key if isinstance(key, tuple) else (key,)))
        d.update(n=n, contacts=k, failures=kf, p_fail=kf / n, p_lo=lo, p_hi=hi,
                 clr_q05=float(np.percentile(sub["clr"], 5)), clr_q50=float(np.median(sub["clr"])),
                 max_rudder_mean=float(sub["max_rudder"].mean()),
                 cpu_plan=float(sub["cpu_plan"].dropna().mean()) if sub["cpu_plan"].notna().any() else float("nan"),
                 pred_p=float(sub["pred_p"].dropna().mean()) if sub["pred_p"].notna().any() else float("nan"),
                 pred_q05=float(sub["pred_q05"].dropna().mean()) if sub["pred_q05"].notna().any() else float("nan"),
                 nominal_clr=float(sub["nominal_clr"].dropna().mean()) if sub["nominal_clr"].notna().any() else float("nan"))
        g.append(d)
    return pd.DataFrame(g)


def write_tex_table(df, path, cols, header, fmt):
    lines = ["\\begin{tabular}{" + "l" * (len(cols) - sum(1 for c in cols if c in fmt)) + "r" * sum(1 for c in cols if c in fmt) + "}",
             "\\toprule", " & ".join(header) + " \\\\", "\\midrule"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            cells.append(fmt[c](v) if c in fmt else str(v))
        lines.append(" & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def pct(v):
    return "--" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{100 * v:.0f}"


# ----------------------------------------------------------------------------- figures
def fig_bench(S, out):
    import matplotlib.pyplot as plt
    fs.setup()
    vessels = [v for v in ("gms", "kvlcc2") if v in set(S["vessel"])]
    Ds = sorted(set(S["D_L"]))
    show = [m for m in ("V1", "POL", "RCP") if m in set(S["method"])]
    if not vessels or not Ds or not show:
        return None
    fig, axes = plt.subplots(len(vessels), len(Ds), figsize=(fs.DOUBLE_IN, 1.75 * len(vessels) + 0.3),
                             sharex=True, sharey=True, squeeze=False)
    for i, v in enumerate(vessels):
        for j, D in enumerate(Ds):
            ax = axes[i, j]
            for q, m in enumerate(show):
                sub = S[(S.vessel == v) & (S.D_L == D) & (S.method == m)].sort_values("Uc_U")
                if sub.empty:
                    continue
                x = sub["Uc_U"].values + (q - 1) * 0.025
                y = 100 * sub["p_fail"].values
                ax.errorbar(x, y, yerr=[100 * (sub["p_fail"] - sub["p_lo"]).values, 100 * (sub["p_hi"] - sub["p_fail"]).values],
                            fmt="o-", color=fs.CAT[q], ms=4, lw=1.2, elinewidth=0.8, capsize=0,
                            label=LABEL[m], mec="white", mew=0.8)
            ax.set_title(f"{'GMS' if v == 'gms' else 'KVLCC2'}, D = {D:g}L", fontsize=8)
            if j == 0:
                ax.set_ylabel("Contact or grounding (%)")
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
    T = S[S["pred_p"].notna()]
    if T.empty:
        return None
    fam = {"V1": 0, "V1-STIFF": 0, "RCP0": 0, "CCP": 0, "POL": 1, "RCP": 2}
    names = {0: "TV-LQR execution", 1: "v1 + policy", 2: "RCP (ours)"}
    fig, axes = plt.subplots(1, 2, figsize=(fs.DOUBLE_IN, 2.6))
    for f in (0, 1, 2):
        sub = T[T["method"].map(fam) == f]
        if sub.empty:
            continue
        axes[0].scatter(100 * sub["pred_p"], 100 * sub["p_fail"], s=14, color=fs.CAT[f], label=names[f],
                        edgecolor="white", linewidth=0.6, zorder=3)
        q = sub[sub["pred_q05"].notna()]
        axes[1].scatter(q["pred_q05"], q["clr_q05"], s=14, color=fs.CAT[f], edgecolor="white", linewidth=0.6, zorder=3)
    axes[0].plot([0, 100], [0, 100], color=fs.INK2, lw=0.9, ls=(0, (6, 4)))
    axes[0].set_xlabel("Predicted contact probability (%)")
    axes[0].set_ylabel("Observed failure rate (%)")
    axes[0].legend(loc="upper left", fontsize=6.5)
    lim = [min(T["pred_q05"].min(), T["clr_q05"].min()) - 1, max(T["pred_q05"].max(), T["clr_q05"].max()) + 1]
    axes[1].plot(lim, lim, color=fs.INK2, lw=0.9, ls=(0, (6, 4)))
    axes[1].set_xlabel("Predicted 5 % quantile of min. clearance (m)")
    axes[1].set_ylabel("Observed 5 % quantile (m)")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(Path(out) / f"fig_rcp_calibration.{ext}")
    plt.close(fig)
    return "fig_rcp_calibration"


def fig_robust(S, out):
    import matplotlib.pyplot as plt
    fs.setup()
    if S.empty or "truth" not in S:
        return None
    truths = list(dict.fromkeys(S["truth"]))
    ucs = sorted(set(S["Uc_U"]))
    fig, axes = plt.subplots(1, len(ucs), figsize=(fs.DOUBLE_IN, 2.3), sharey=True, squeeze=False)
    for j, uc in enumerate(ucs):
        ax = axes[0, j]
        for q, m in enumerate([m for m in ("V1", "RCP") if m in set(S["method"])]):
            sub = S[(S.Uc_U == uc) & (S.method == m)].set_index("truth").reindex(truths)
            x = np.arange(len(truths)) + (q - 0.5) * 0.18
            ax.errorbar(x, 100 * sub["p_fail"], yerr=[100 * (sub["p_fail"] - sub["p_lo"]), 100 * (sub["p_hi"] - sub["p_fail"])],
                        fmt="o", color=fs.CAT[0 if m == "V1" else 2], ms=4, elinewidth=0.8, label=LABEL[m],
                        mec="white", mew=0.8)
        ax.set_xticks(np.arange(len(truths)))
        ax.set_xticklabels([t.replace("_", " ") for t in truths], rotation=35, ha="right", fontsize=6.5)
        ax.set_title(f"$U_c/U$ = {uc:+.1f}", fontsize=8)
        if j == 0:
            ax.set_ylabel("Contact or grounding (%)")
            ax.legend(loc="upper left", fontsize=6.5)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(Path(out) / f"fig_rcp_robust.{ext}")
    plt.close(fig)
    return "fig_rcp_robust"


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="results/v2")
    ap.add_argument("--out", default="results/v2/rcp_summary")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    root, out = Path(a.root), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    macros = {}
    report = {}
    # --- synthetic benchmark (+ extra)
    rows = load(root / "rcp_bench") + load(root / "rcp_bench_extra")
    bench_keys = ["vessel", "D_L", "Uc_U", "z", "off_L", "width_B"]
    R = runs_frame(rows, bench_keys)
    if not R.empty:
        # scenes without any passage: the best nominal clearance of the two nominal planners (V1 multistart
        # NLP, RCP0 sequential convex) is negative, or a nominal planner returned no plan. Every navigator
        # must fail there; they are reported separately and excluded from the pooled rates.
        scene = ["vessel", "D_L", "Uc_U"]
        noplan = {tuple(r["case"].get(k) for k in scene) for r in rows
                  if r["case"].get("method") in ("V1", "RCP0") and r["result"].get("status") == "no plan"}
        best = R[R.method.isin(["V1", "RCP0"])].groupby(scene)["plan_margin"].max()
        infeasible = {k for k, v in best.items() if v is not None and v < 0} | noplan
        R["feasible"] = [tuple(x) not in infeasible for x in R[scene].itertuples(index=False, name=None)]
        macros["BenchInfeasible"] = str(len(infeasible))
        report["bench_infeasible_scenes"] = sorted([list(map(str, k)) for k in infeasible])
        R_all = R
        R = R[R["feasible"]].copy()
        R["method_z"] = np.where(R["method"].eq("RCP") & R["z"].ne(2.0), "RCP-z" + R["z"].astype(str), R["method"])
        S = summarise(R.assign(method=R["method_z"]), ["vessel", "D_L", "Uc_U", "method"])
        S.to_csv(out / "rcp_bench_summary.csv", index=False)
        RA = R_all.assign(method=np.where(R_all["method"].eq("RCP") & R_all["z"].ne(2.0), "RCP-z" + R_all["z"].astype(str), R_all["method"]))
        S_all = summarise(RA, ["vessel", "D_L", "Uc_U", "method"])
        S_all["feasible"] = [tuple(x) not in infeasible for x in S_all[scene].itertuples(index=False, name=None)]
        S_all.to_csv(out / "rcp_bench_summary_all.csv", index=False)
        P = summarise(R.assign(method=R["method_z"]), ["method"]).set_index("method")
        P.to_csv(out / "rcp_bench_pooled.csv")
        report["bench_pooled"] = P.reset_index().to_dict("records")
        for m in P.index:
            tag = m.replace("-", "").replace(".", "")
            macros[f"Bench{tag}Fail"] = pct(P.loc[m, "p_fail"])
            macros[f"Bench{tag}N"] = str(int(P.loc[m, "n"]))
        if "V1" in P.index and "RCP" in P.index:
            if P.loc["RCP", "p_fail"] > 0:
                macros["BenchReduction"] = f"{P.loc['V1', 'p_fail'] / P.loc['RCP', 'p_fail']:.1f}"
            else:     # no RCP failure: ratio to the upper 95 % bound of the RCP failure rate
                macros["BenchReduction"] = f"more than {P.loc['V1', 'p_fail'] / P.loc['RCP', 'p_hi']:.0f}"
        # scenes where RCP has the lowest failure rate (ties count)
        best = 0
        nsc = 0
        for _, sub in S[S.method.isin(METHOD_ORDER)].groupby(["vessel", "D_L", "Uc_U"]):
            if "RCP" in set(sub.method):
                nsc += 1
                best += int(sub.loc[sub.method == "RCP", "p_fail"].iloc[0] <= sub["p_fail"].min() + 1e-12)
        macros["BenchScenes"] = str(nsc)
        macros["BenchRCPBest"] = str(best)
        # nominal planners: v1 multistart NLP vs RCP phase 1 (nominal SCP), per scene
        g = R[R.method.isin(["V1", "RCP0"])].groupby(["vessel", "D_L", "Uc_U", "method"])[["plan_margin", "cpu_plan"]].first().unstack("method")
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
        cpu = R[R.method == "RCP"].groupby(["vessel", "D_L", "Uc_U"])["cpu_plan"].first()
        if len(cpu):
            macros["RCPcpuMedian"] = f"{cpu.median():.0f}"
            macros["RCPcpuMax"] = f"{cpu.max():.0f}"
        fig_bench(S_all[S_all.method.isin(METHOD_ORDER)], out)
        fig_calibration(S, out)
        piv = S_all[S_all.method.isin(METHOD_ORDER)].pivot_table(index=["vessel", "D_L", "Uc_U"], columns="method", values="p_fail")
        piv = piv[[m for m in METHOD_ORDER if m in piv.columns]].reset_index()
        piv["vessel"] = [("" if (v, d, u) not in infeasible else "*") + v for v, d, u in zip(piv["vessel"], piv["D_L"], piv["Uc_U"])]
        cols = list(piv.columns)
        write_tex_table(piv, out / "tab_rcp_bench.tex", cols,
                        ["Hull", "$D/L$", "$U_c/U$"] + [LABEL[m] for m in cols[3:]],
                        {**{m: pct for m in cols[3:]}, "D_L": lambda v: f"{v:g}", "Uc_U": lambda v: f"{v:+.1f}",
                         "vessel": lambda v: ("$^*$" if v.startswith("*") else "") + ("GMS" if v.lstrip("*") == "gms" else "KVLCC2")})
        cal = S[S["pred_p"].notna()]
        if len(cal):
            macros["CalibMAE"] = f"{100 * np.mean(np.abs(cal['pred_p'] - cal['p_fail'])):.1f}"
    # --- diagnosis of nominal plans (V1 under each error component)
    rows = load(root / "rcp_diag")
    Rd = runs_frame(rows, ["vessel", "D_L", "Uc_U"])
    if not Rd.empty:
        Sd = summarise(Rd, ["truth", "Uc_U"])
        Sd.to_csv(out / "rcp_diag_summary.csv", index=False)
        report["diag"] = Sd.to_dict("records")
        for _, r in Sd.iterrows():
            tag = f"Diag{str(r['truth']).capitalize()}{'Up' if r['Uc_U'] < 0 else ('Down' if r['Uc_U'] > 0 else 'Still')}"
            macros[tag + "Fail"] = pct(r["p_fail"])
            macros[tag + "Pred"] = pct(r["pred_p"])
        piv = Sd.pivot_table(index="truth", columns="Uc_U", values=["p_fail", "pred_p"]).reindex(
            [t for t in ("scale", "direction", "field", "all") if t in set(Sd["truth"])])
        lines = ["\\begin{tabular}{l" + "rr" * len(piv["p_fail"].columns) + "}", "\\toprule",
                 "Error component & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{$U_c/U={u:+.1f}$}}" for u in piv["p_fail"].columns) + " \\\\",
                 " & " + " & ".join("MC & pred." for _ in piv["p_fail"].columns) + " \\\\", "\\midrule"]
        for t, r in piv.iterrows():
            lines.append(t + " & " + " & ".join(f"{pct(r[('p_fail', u)])} & {pct(r[('pred_p', u)])}" for u in piv["p_fail"].columns) + " \\\\")
        lines += ["\\bottomrule", "\\end{tabular}"]
        (out / "tab_rcp_diag.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # --- robustness
    rows = load(root / "rcp_robust")
    Rr = runs_frame(rows, ["vessel", "D_L", "Uc_U"])
    if not Rr.empty:
        Sr = summarise(Rr, ["truth", "Uc_U", "method"])
        Sr.to_csv(out / "rcp_robust_summary.csv", index=False)
        fig_robust(Sr, out)
        report["robust"] = Sr.to_dict("records")
        Pr = summarise(Rr, ["truth", "method"])
        for _, r in Pr.iterrows():
            t = "".join(w.capitalize() for w in str(r["truth"]).replace("_", " ").split())
            macros[f"Robust{t}{r['method'].replace('-', '')}Fail"] = pct(r["p_fail"])
        rc = Pr[Pr.method == "RCP"]
        if len(rc):
            macros["RobustRCPWorstFail"] = pct(rc["p_fail"].max())
            macros["RobustRCPWorstTruth"] = str(rc.loc[rc["p_fail"].idxmax(), "truth"]).replace("_", " ")
        v1 = Pr[Pr.method == "V1"]
        if len(v1):
            macros["RobustVoneBestFail"] = pct(v1["p_fail"].min())
    # --- St. Louis
    site_tabs = {}
    for name in ("rcp_site", "rcp_site_swap"):
        rows = load(root / name)
        Rs = runs_frame(rows, ["survey", "prior", "scale", "direction"])
        if Rs.empty:
            continue
        Ss = summarise(Rs, ["survey", "prior", "scale", "direction", "method"])
        Ss.to_csv(out / f"{name}_summary.csv", index=False)
        Ps = summarise(Rs, ["method"]).set_index("method")
        tag = "Site" if name == "rcp_site" else "Swap"
        for m in Ps.index:
            t = m.replace("-", "")
            macros[f"{tag}{t}Fail"] = pct(Ps.loc[m, "p_fail"])
            macros[f"{tag}{t}ClrQfive"] = f"{Ps.loc[m, 'clr_q05']:.1f}"
            macros[f"{tag}{t}ClrMed"] = f"{Ps.loc[m, 'clr_q50']:.1f}"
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
                    cells += [pct(t.loc[m, "p_fail"]), f"{t.loc[m, 'clr_q05']:.1f}", f"{t.loc[m, 'clr_q50']:.1f}"]
                else:
                    cells += ["--", "--", "--"]
            lines.append(LABEL[m] + " & " + " & ".join(cells) + " \\\\")
        lines += ["\\bottomrule", "\\end{tabular}"]
        (out / "tab_rcp_site.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # --- anatomy figure numbers (experiments/v2/fig_rcp_anatomy.py writes its json into the summary folder)
    an = out / "fig_rcp_anatomy.json"
    if an.exists():
        A = json.loads(an.read_text())
        for tag, key in (("Vone", "v1"), ("RCP", "rcp")):
            macros[f"Anat{tag}SdOne"] = f"{A[key]['sd_n_bridge1']:.1f}"
            macros[f"Anat{tag}SdTwo"] = f"{A[key]['sd_n_bridge2']:.1f}"
            macros[f"Anat{tag}Nominal"] = f"{A[key]['nominal_clearance']:.1f}"
            macros[f"Anat{tag}RiskMargin"] = f"{A[key]['risk_margin']:.1f}"
            macros[f"Anat{tag}Run"] = f"{A[key]['run_clearance']:.1f}"
        macros["AnatRCPcpu"] = f"{A['rcp']['cpu']:.0f}"
    # --- macros (LaTeX command names: letters only)
    digits = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six",
              "7": "seven", "8": "eight", "9": "nine"}

    def cname(k):
        return "".join(digits.get(ch, ch) for ch in k if ch.isalnum())
    lines = [f"% generated by experiments/v2/aggregate_rcp.py from {root} -- do not edit"]
    for k, v in sorted(macros.items()):
        lines.append(f"\\newcommand{{\\{cname(k)}}}{{{v}}}")
    (out / "rcp_macros.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "rcp_report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print(f"wrote {len(macros)} macros, report and figures to {out}")
    if a.check:
        ok = (out / "rcp_macros.tex").exists() and len(macros) > 0
        print("CHECK PASSED" if ok else "CHECK FAILED")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
