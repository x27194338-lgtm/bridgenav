"""Claim-organised report of the V2 additions (scripts/run_v2_info.sh), merged run by run with the V2 results.

Sections follow the paper's argument (manuscript/paper.md) and the pre-specified analysis plan
(manuscript/experiments.md, section D):
  A  allocation and compatibility on the benchmark (rcp_bench + rcp_info_bench): pre-specified paired comparisons
     B1-B6 on the feasible scenes (exact McNemar, Holm), scene-level sign tests of the 5 % clearance quantile
  B  information quality (rcp_robust, rcp_info_robust, rcp_sensor, rcp_prior): failures and 5 % clearance per
     truth / log-error tier; FUS-RCP vs RCP per truth (I1); RH-CE under the day-to-day tier vs nominal (I3)
  C  operating envelope (rcp_envelope, rcp_envelope_width; RH-CE on 25 runs): failure rate with Clopper-Pearson
     intervals against current strength and opening width; empirical 1 % / 5 % crossings; figure
  D  rudder reserve (rcp_reserve vs the z_d = 3 runs of rcp_bench / rcp_info_bench)
  E  real survey errors (rcp_semireal + rcp_info_semireal): configuration-level failure, sign tests
  F  prediction vs simulation of the new navigators; computation
  G  closed-form study on all scenes (rcp_info_analytic): variance decomposition, value of information

  python experiments/v2/aggregate_info.py --root results/v2 --out results/v2/info_summary --check
  python experiments/v2/aggregate_info.py --root results/v2 --add results/v2/smoke_info --out ... --smoke
--add: a second root whose addition folders replace those of --root (smoke test against the V2 results).
"""
import argparse
import json
import math
import sys
import traceback
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta as beta_dist, binomtest

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

SCENE = ["vessel", "D_L", "Uc_U", "width_B"]
FIELDS = ["k", "clr", "contact", "grounding", "bank", "max_rudder", "frac_gt20", "time", "finished", "failure",
          "clr_bridge"]
ADDITIONS = ("rcp_info_bench", "rcp_info_robust", "rcp_sensor", "rcp_prior", "rcp_envelope", "rcp_envelope_width",
             "rcp_reserve", "rcp_info_semireal", "rcp_info_analytic")
ORDER = ["V1", "LQG", "HFB", "POL", "POL0", "RCP0", "CCP", "RCP", "CC-LQG", "HIST-RCP", "FUS-V1", "FUS-RCP", "RH-CE"]
BENCH_PAIRS = [("B1", "FUS-RCP", "RCP"), ("B2", "FUS-RCP", "LQG"), ("B3", "CC-LQG", "LQG"), ("B4", "CC-LQG", "RCP"),
               ("B5", "HIST-RCP", "HFB"), ("B6", "FUS-V1", "FUS-RCP")]


# ----------------------------------------------------------------------------- loading
def _flat(v):
    return json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else v


def load(root, exp):
    """Run-level frame of one results folder (no-plan cases as failing runs). Missing folder: empty frame."""
    p = Path(root) / exp / "results.jsonl"
    if not p.exists():
        return pd.DataFrame()
    last = {}                       # the last successful record of every case id (a safety net against duplicates)
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        if r.get("ok", True):
            last[r.get("id", len(last))] = r
    rows = []
    for r in last.values():
        c, res = r["case"], r.get("result") or {}
        base = {k: _flat(v) for k, v in c.items()}
        if isinstance(c.get("truth"), dict):
            base["truth"] = c["truth"].get("name", "nominal")
        if isinstance(c.get("geom"), dict):
            base["geom"] = c["geom"].get("name")
        base.setdefault("truth", "nominal")
        base["width_B"] = float(c.get("width_B", 4.0))
        base["z_d"] = float(c.get("z_d", 3.0))
        base["exp"] = exp
        plan = res.get("plan") or {}
        pred = plan.get("pred") or {}
        base["pred_p"] = pred.get("p_contact")
        base["pred_q05"] = pred.get("q05")
        info = plan.get("info") if isinstance(plan.get("info"), dict) else {}
        base["plan_margin"] = info.get("margin")
        base["cpu"] = (plan.get("cpu_plan") or 0.0) + (plan.get("cpu_policy") or 0.0) if plan else None
        if res.get("status") == "no plan":
            k0 = int(c.get("seed_base", 0))
            for k in range(k0, k0 + int(res.get("n_expected", c.get("n_mc", 0)))):
                rows.append(dict(base, k=k, clr=np.nan, failure=1, contact=0, grounding=0, finished=0,
                                 max_rudder=np.nan, frac_gt20=np.nan, noplan=1))
            continue
        for run in res.get("runs", []):
            d = dict(zip(res.get("run_fields") or FIELDS, run))
            d.pop("clr_bridge", None)
            rows.append(dict(base, noplan=0, **d))
    return pd.DataFrame(rows)


def cp(k, n, a=0.05):
    if n == 0:
        return (float("nan"), float("nan"))
    lo = 0.0 if k == 0 else beta_dist.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta_dist.ppf(1 - a / 2, k + 1, n - k)
    return float(lo), float(hi)


def mcnemar(b, c):
    return 1.0 if b + c == 0 else float(binomtest(b, b + c, 0.5).pvalue)


def holm(ps):
    ps = np.asarray(ps, float)
    adj = np.empty_like(ps)
    run = 0.0
    for r, i in enumerate(np.argsort(ps)):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    return adj


def q05(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(np.percentile(x, 5)) if len(x) else float("nan")


def table(df, by, nav="method"):
    g = df.groupby(by + [nav]).agg(n=("failure", "size"), fail=("failure", "sum"), q05=("clr", q05),
                                   q50=("clr", "median"), rudder=("max_rudder", "mean"), gt20=("frac_gt20", "mean"))
    g["pct"] = 100 * g["fail"] / g["n"]
    return g.reset_index()


def paired(df, a, b, keys):
    """Exact McNemar on runs paired by keys + k: (a-only failures, b-only failures, p, n pairs)."""
    P = df[df.method.isin([a, b])].pivot_table(index=keys + ["k"], columns="method", values="failure", aggfunc="first")
    if a not in P or b not in P:
        return (0, 0, float("nan"), 0)
    P = P.dropna(subset=[a, b])
    x = int(((P[a] == 1) & (P[b] == 0)).sum())
    y = int(((P[a] == 0) & (P[b] == 1)).sum())
    return (x, y, mcnemar(x, y), len(P))


def scene_sign(df, a, b, keys, eps=0.05):
    """Scene-level sign test of the 5 % clearance quantile: (a higher, a lower, p)."""
    Q = df[df.method.isin([a, b])].groupby(keys + ["method"]).clr.apply(q05).unstack()
    if a not in Q or b not in Q:
        return (0, 0, float("nan"))
    d = (Q[a] - Q[b]).dropna()
    pos, neg = int((d > eps).sum()), int((d < -eps).sum())
    return (pos, neg, 1.0 if pos + neg == 0 else float(binomtest(pos, pos + neg).pvalue))


def md(df, floatfmt=2):
    """Pipe table without extra dependencies."""
    if df is None or len(df) == 0:
        return "_(no data)_\n"

    def cell(v, col):
        if isinstance(v, (float, np.floating)):
            if np.isnan(v):
                return "–"
            if np.isinf(v):
                return "inf"
            if col == "p" or col.startswith("p_"):         # p values: never print a small p as 0.00
                return f"{v:.3f}" if v >= 0.001 else f"{v:.1e}"
            return f"{v:.{floatfmt}f}"
        return str(v)
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(cell(v, c) for v, c in zip(row, cols)) + " |")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------- sections
def feasible_flags(bench):
    """Infeasible scenes as in aggregate_rcp: no positive-clearance plan from either nominal planner."""
    pm = bench[bench.method.isin(["V1", "RCP0"])].groupby(SCENE)["plan_margin"].max()
    return {k for k, v in pm.items() if v is None or (isinstance(v, float) and (math.isnan(v) or v < 0))}


def sec_bench(R, rep, out):
    b = pd.concat([R["rcp_bench"], R["rcp_info_bench"]], ignore_index=True)
    if b.empty or R["rcp_info_bench"].empty:
        rep.append("_(benchmark additions not available)_\n")
        return
    inf = feasible_flags(R["rcp_bench"]) if not R["rcp_bench"].empty else set()
    b["infeasible"] = [tuple(x) in inf for x in b[SCENE].itertuples(index=False, name=None)]
    f = b[~b.infeasible & (b.truth == "nominal")]
    t = table(f, [])
    t["order"] = t.method.map({m: i for i, m in enumerate(ORDER)})
    t = t.sort_values("order").drop(columns="order")
    lohi = [cp(int(r.fail), int(r.n)) for r in t.itertuples()]
    t["ci_lo"], t["ci_hi"] = [100 * x[0] for x in lohi], [100 * x[1] for x in lohi]
    t.to_csv(out / "A_bench_pooled.csv", index=False)
    rep.append(f"Feasible scenes: {f.groupby(SCENE).ngroups}; infeasible (flag from V2): {sorted(inf)}\n\n")
    rep.append(md(t[["method", "n", "fail", "pct", "ci_lo", "ci_hi", "q05", "q50", "rudder", "gt20"]]))
    rows = []
    for tag, a, c in BENCH_PAIRS:
        x, y, p, n = paired(f, a, c, SCENE)
        pos, neg, ps = scene_sign(f, a, c, SCENE)
        rows.append(dict(id=tag, comparison=f"{a} vs {c}", a_only=x, b_only=y, n_pairs=n, p=p, q05_higher=pos,
                         q05_lower=neg, p_sign=ps))
    P = pd.DataFrame(rows)
    ok = P.p.notna()
    P.loc[ok, "p_holm"] = holm(P.loc[ok, "p"])
    P.to_csv(out / "A_bench_paired.csv", index=False)
    rep.append("\nPre-specified paired comparisons (feasible scenes, runs paired by scene and seed; Holm over B1-B6):\n\n")
    rep.append(md(P, 3))
    per = table(f, SCENE)
    piv = per.pivot_table(index=SCENE, columns="method", values="fail")
    piv = piv[[m for m in ORDER if m in piv.columns]]
    piv.to_csv(out / "A_bench_per_scene_failures.csv")
    qv = per.pivot_table(index=SCENE, columns="method", values="q05")
    qv[[m for m in ORDER if m in qv.columns]].round(2).to_csv(out / "A_bench_per_scene_q05.csv")


def sec_info(R, rep, out):
    parts = [R[e] for e in ("rcp_robust", "rcp_info_robust", "rcp_sensor") if not R[e].empty]
    if not parts:
        rep.append("_(no data)_\n")
        return
    rob = pd.concat(parts, ignore_index=True)
    bench = R["rcp_bench"]
    if not bench.empty:      # nominal reference at the robustness scenes (GMS D3, three currents)
        nom = bench[(bench.vessel == "gms") & (bench.D_L == 3.0) & bench.Uc_U.isin([-0.3, 0.4, 0.8])]
        nom2 = R["rcp_info_bench"]
        if not nom2.empty:
            nom = pd.concat([nom, nom2[(nom2.vessel == "gms") & (nom2.D_L == 3.0) & nom2.Uc_U.isin([-0.3, 0.4, 0.8])]])
        rob = pd.concat([rob, nom.assign(truth="nominal")], ignore_index=True)
    rob = rob.drop_duplicates(subset=SCENE + ["truth", "method", "k"])
    t = table(rob, ["truth"])
    ft = t.pivot_table(index="truth", columns="method", values="fail", aggfunc="sum")
    ft = ft[[m for m in ORDER if m in ft.columns]]
    qt = t.pivot_table(index="truth", columns="method", values="q05")
    qt = qt[[m for m in ORDER if m in qt.columns]]
    ft.to_csv(out / "B_info_failures_by_truth.csv")
    qt.round(2).to_csv(out / "B_info_q05_by_truth.csv")
    rep.append("Failures by truth (GMS D3, three currents pooled; 300 runs per cell, RH-CE 75):\n\n")
    rep.append(md(ft.reset_index(), 0))
    rep.append("\n5 % clearance quantile (m) by truth:\n\n")
    rep.append(md(qt.reset_index(), 2))
    rows = []
    for tr in sorted(rob.truth.unique()):
        x, y, p, n = paired(rob[rob.truth == tr], "FUS-RCP", "RCP", ["Uc_U"])
        if n:
            rows.append(dict(truth=tr, comparison="FUS-RCP vs RCP", a_only=x, b_only=y, n_pairs=n, p=p))
    rh = pd.concat([R["rcp_sensor"], R["rcp_bench_extra"]], ignore_index=True) if not R["rcp_sensor"].empty else pd.DataFrame()
    if not rh.empty:
        rh = rh[(rh.method == "RH-CE") & (rh.vessel == "gms") & (rh.D_L == 3.0)]
        rh = rh[rh.truth.isin(["nominal", "log_day"])]
        if not rh.empty and rh.truth.nunique() == 2:
            P = rh.pivot_table(index=["Uc_U", "k"], columns="truth", values="failure", aggfunc="first").dropna()
            x = int(((P["log_day"] == 1) & (P["nominal"] == 0)).sum())
            y = int(((P["log_day"] == 0) & (P["nominal"] == 1)).sum())
            rows.append(dict(truth="log_day vs nominal", comparison="RH-CE (I3)", a_only=x, b_only=y, n_pairs=len(P),
                             p=mcnemar(x, y)))
    I = pd.DataFrame(rows)
    I.to_csv(out / "B_info_paired.csv", index=False)
    rep.append("\nI1/I3 paired comparisons per truth (runs paired by current and seed):\n\n")
    rep.append(md(I, 3))
    pr = R["rcp_prior"]
    if not pr.empty:
        d = pd.concat([pr, R["rcp_sensor"][R["rcp_sensor"].method == "FUS-RCP"].assign(log_prior="[0.02, 1.0]")]
                      if not R["rcp_sensor"].empty else [pr], ignore_index=True)
        d["log_prior"] = d["log_prior"].fillna("[0.02, 1.0]").astype(str)
        tp = table(d, ["log_prior", "truth"])
        tp.to_csv(out / "B_prior_sensitivity.csv", index=False)
        rep.append("\nFUS-RCP: sensitivity to its log-error prior (1 sd scale, misalignment deg):\n\n")
        rep.append(md(tp.pivot_table(index="truth", columns="log_prior", values="fail").reset_index(), 0))
        rep.append(md(tp.pivot_table(index="truth", columns="log_prior", values="q05").reset_index(), 2))


def sec_envelope(R, rep, out):
    env = pd.concat([R["rcp_envelope"], R["rcp_envelope_width"]], ignore_index=True)
    if env.empty:
        rep.append("_(no data)_\n")
        return
    t = table(env, ["width_B", "Uc_U"])
    lohi = [cp(int(r.fail), int(r.n)) for r in t.itertuples()]
    t["lo"], t["hi"] = [x[0] for x in lohi], [x[1] for x in lohi]
    t["rate"] = t.fail / t.n
    t.to_csv(out / "C_envelope.csv", index=False)
    cur = t[t.width_B == 4.0]
    rep.append("Failure rate (%) against the following current (GMS, D = 3L, W = 4B):\n\n")
    rep.append(md(cur.pivot_table(index="Uc_U", columns="method", values="pct").reset_index(), 2))
    rows = []
    for m, g in cur.groupby("method"):
        g = g.sort_values("Uc_U")
        for lev in (0.01, 0.05):
            u, r = g.Uc_U.to_numpy(), g.rate.to_numpy()
            x = float("nan")
            if len(u) and r[0] <= lev:
                x = float("inf")
                for i in range(1, len(u)):
                    if r[i] > lev:
                        x = float(u[i - 1] + (lev - r[i - 1]) * (u[i] - u[i - 1]) / max(r[i] - r[i - 1], 1e-12))
                        break
            rows.append(dict(method=m, level=lev, envelope_Uc_U=x))
    E = pd.DataFrame(rows).pivot_table(index="method", columns="level", values="envelope_Uc_U").reset_index()
    E.to_csv(out / "C_envelope_crossings.csv", index=False)
    rep.append("\nEmpirical envelope: strongest current before the failure rate exceeds 1 % / 5 % (inf: never):\n\n")
    rep.append(md(E, 3))
    wid = t[(t.Uc_U == 0.8)]
    rep.append("\nFailure rate (%) against the opening width at Uc = 0.8 U:\n\n")
    rep.append(md(wid.pivot_table(index="width_B", columns="method", values="pct").reset_index(), 2))
    try:
        fig_envelope(t, out)
    except Exception as e:  # noqa: BLE001
        rep.append(f"\n_(figure skipped: {e!r})_\n")


def fig_envelope(t, out, show=("LQG", "RCP", "FUS-RCP"), grey=("V1", "RH-CE")):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import figstyle as fs
    fs.setup()
    fig, axes = plt.subplots(1, 2, figsize=(fs.DOUBLE_IN, 2.5), sharey=True)
    for ax, (xkey, sel, xlabel) in zip(axes, (("Uc_U", t.width_B == 4.0, r"$U_c/U$ (following current)"),
                                              ("width_B", t.Uc_U == 0.8, r"$W/B$ (opening width)"))):
        d = t[sel]
        for m in grey:
            g = d[d.method == m].sort_values(xkey)
            if len(g):
                ax.plot(g[xkey], 100 * g.rate, color=fs.INK2, lw=1.0, ls=(0, (4, 3)), marker="o", ms=2.5)
                ax.annotate(m, (g[xkey].iloc[-1], 100 * g.rate.iloc[-1]), xytext=(3, 0), textcoords="offset points",
                            fontsize=6.5, color=fs.INK2, va="center")
        for q, m in enumerate(show):
            g = d[d.method == m].sort_values(xkey)
            if len(g):
                ax.errorbar(g[xkey], 100 * g.rate, yerr=[100 * (g.rate - g.lo), 100 * (g.hi - g.rate)], color=fs.CAT[q],
                            marker="o", ms=3.2, lw=1.4, elinewidth=0.8, capsize=0, label=m, mec="white", mew=0.6)
        ax.set_xlabel(xlabel)
        ax.grid(True, axis="y", color=fs.GRID, lw=0.5)
    axes[0].set_ylabel("Failure (%)")
    axes[0].legend(frameon=False, fontsize=7, loc="upper left")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig_envelope.{ext}", dpi=300)
    plt.close(fig)


def sec_reserve(R, rep, out):
    rs = R["rcp_reserve"]
    if rs.empty:
        rep.append("_(no data)_\n")
        return
    ref = pd.concat([R["rcp_bench"], R["rcp_info_bench"]], ignore_index=True)
    ref = ref[(ref.vessel == "kvlcc2") & ref.Uc_U.isin([0.4, 0.8]) & ref.method.isin(["RCP", "FUS-RCP"])]
    d = pd.concat([rs, ref], ignore_index=True)
    t = table(d, ["z_d"])
    t.to_csv(out / "D_reserve.csv", index=False)
    rep.append("Tanker, downbound scenes (6 scenes x 100 runs): rudder reserve z_d = 3 (V2) vs 4:\n\n")
    rep.append(md(t[["z_d", "method", "n", "fail", "q05", "q50", "rudder", "gt20"]], 3))
    for m in ("RCP", "FUS-RCP"):
        dd = d[d.method == m]
        P = dd.pivot_table(index=["D_L", "Uc_U", "k"], columns="z_d", values="failure", aggfunc="first").dropna()
        if 3.0 in P and 4.0 in P:
            x, y = int(((P[3.0] == 1) & (P[4.0] == 0)).sum()), int(((P[3.0] == 0) & (P[4.0] == 1)).sum())
            rep.append(f"\n{m}: failures only with z_d = 3: {x}, only with z_d = 4: {y}, exact p = {mcnemar(x, y):.3g}\n")


def sec_semireal(R, rep, out):
    s = pd.concat([R["rcp_semireal"], R["rcp_info_semireal"]], ignore_index=True)
    if s.empty or R["rcp_info_semireal"].empty:
        rep.append("_(no data)_\n")
        return
    s["variant"] = s["geom"].astype(str) + "_" + s["discharge"].astype(str)
    cfg = ["variant", "prior", "truth", "direction", "n0"]
    C = s.groupby(cfg + ["method"]).failure.mean().unstack("method")
    rows = []
    for v, c in C.groupby(level="variant"):
        r = dict(variant=v)
        for m in ORDER:
            if m in c:
                r[m] = 100 * c[m].mean()
        rows.append(r)
    T = pd.DataFrame(rows)
    T.to_csv(out / "E_semireal.csv", index=False)
    rep.append("Mean failure (%) over 48 configurations per variant:\n\n")
    rep.append(md(T, 1))
    tests = []
    for a, b in (("FUS-RCP", "RCP"), ("CC-LQG", "LQG"), ("HIST-RCP", "HFB"), ("FUS-RCP", "LQG")):
        if a in C and b in C:
            for v, c in C.groupby(level="variant"):
                pos, neg = int((c[a] < c[b]).sum()), int((c[a] > c[b]).sum())
                tests.append(dict(variant=v, comparison=f"{a} vs {b}", a_better=pos, a_worse=neg,
                                  p_sign=1.0 if pos + neg == 0 else float(binomtest(pos, pos + neg).pvalue)))
    rep.append("\nConfiguration-level sign tests:\n\n")
    rep.append(md(pd.DataFrame(tests), 3))


def sec_calibration(R, rep, out):
    parts = [R[e] for e in ("rcp_info_bench", "rcp_envelope", "rcp_envelope_width") if not R[e].empty]
    d = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if d.empty:
        rep.append("_(no data)_\n")
        return
    d = d[d.truth == "nominal"]
    g = d.groupby(SCENE + ["method"]).agg(n=("failure", "size"), fail=("failure", "sum"), pred=("pred_p", "first"),
                                          cpu=("cpu", "first")).reset_index()
    g = g[g.pred.notna()]
    g["exp"] = g.pred * g.n
    c = g.groupby("method").agg(obs=("fail", "sum"), exp=("exp", "sum"), scenes=("n", "size"),
                                cpu_median=("cpu", "median"), cpu_max=("cpu", "max")).reset_index()
    c["ratio"] = c.obs / c.exp.replace(0, np.nan)
    c.to_csv(out / "F_calibration_cpu.csv", index=False)
    rep.append("Observed vs model-expected failures (nominal truth) and design CPU (s, plan + policy):\n\n")
    rep.append(md(c, 2))


def sec_analytic(root, rep, out):
    p = Path(root) / "rcp_info_analytic"
    files = sorted(p.glob("info_*.json")) if p.exists() else []
    if not files:
        rep.append("_(no data)_\n")
        return
    rows = []
    for f in files:
        r = json.load(open(f))
        sc = r["scene"]
        pr = (r["plans"].get("RCP") or {})
        pol, b = pr.get("policies", {}), pr.get("prescient", {})

        def g(n, k):
            return (pol.get(n) or {}).get(k, float("nan"))
        rows.append(dict(**sc, RCP=g("cur (RCP joint)", "margin"), RCP_bias=g("cur (RCP joint)", "margin_bias"),
                         FUS=g("fus_b", "margin"), FUS_bias=g("fus_b", "margin_bias"), HIST=g("hist_b", "margin"),
                         CUR_B=g("cur_b", "margin"), bound_cur=b.get("cur (unbiased log)"),
                         bound_cur_uncal=b.get("cur (uncalibrated log)"), bound_hist=b.get("hist (uncalibrated log)"),
                         bound_fus=b.get("fus (uncalibrated log)")))
    T = pd.DataFrame(rows).sort_values(["vessel", "D_L", "Uc_U", "width_B"])
    T.to_csv(out / "G_value_of_information.csv", index=False)
    rep.append("Risk-calibrated margin (m) on RCP's plan, nominal log and log bias (2 %, 1 deg), and prescient bounds:\n\n")
    rep.append(md(T, 2))
    dec = p / "mechanism_decomp.csv"
    if dec.exists():
        D = pd.read_csv(dec)
        s = D.groupby("design").agg(scenes=("scene", "nunique"), share_coherent_min=("share coherent", "min"),
                                    share_coherent_max=("share coherent", "max"), sd_coherent_median=("sd coherent", "median"),
                                    sd_field_median=("sd field", "median")).reset_index()
        s.to_csv(out / "G_mechanism_summary.csv", index=False)
        rep.append("\nVariance decomposition at the binding piers (all scenes):\n\n")
        rep.append(md(s, 3))


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="results/v2")
    ap.add_argument("--add", default=None, help="root of the addition folders (default: --root)")
    ap.add_argument("--out", default="results/v2/info_summary")
    ap.add_argument("--check", action="store_true", help="require complete additions (check_complete --set info)")
    ap.add_argument("--smoke", action="store_true", help="smoke output: incomplete data allowed")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    add = a.add or a.root
    if a.check and not a.smoke:
        from check_complete import check_all, INFO_EXPERIMENTS
        rep_c = check_all(add, experiments=INFO_EXPERIMENTS)
        if not (rep_c and all(r["ok"] for r in rep_c)):
            print("INCOMPLETE additions: re-run scripts/run_v2_info.sh (it resumes and retries)")
            sys.exit(1)
    R = {}
    for e in ("rcp_bench", "rcp_bench_extra", "rcp_robust", "rcp_semireal"):
        R[e] = load(a.root, e)
    for e in ADDITIONS:
        R[e] = load(add, e)
    rep = ["# V2 additions: claim-organised report\n\n",
           f"V2 results: `{a.root}`; additions: `{add}`. Analysis plan: manuscript/experiments.md, section D.\n"]
    failed = []
    for title, fn in (("A. Allocation and compatibility (benchmark)", lambda: sec_bench(R, rep, out)),
                      ("B. Information quality (sensor errors, mis-specified truths, design prior)", lambda: sec_info(R, rep, out)),
                      ("C. Operating envelope", lambda: sec_envelope(R, rep, out)),
                      ("D. Rudder reserve (tanker)", lambda: sec_reserve(R, rep, out)),
                      ("E. Real survey-to-survey errors", lambda: sec_semireal(R, rep, out)),
                      ("F. Prediction vs simulation; computation", lambda: sec_calibration(R, rep, out)),
                      ("G. Closed-form study on all scenes", lambda: sec_analytic(add, rep, out))):
        rep.append(f"\n## {title}\n\n")
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            failed.append(title)
            rep.append(f"**section failed:** `{e!r}`\n\n```\n{traceback.format_exc()[-1500:]}\n```\n")
    (out / "info_report.md").write_text("".join(rep), encoding="utf-8")
    print(f"wrote {out / 'info_report.md'}" + (f"; FAILED sections: {failed}" if failed else ""))
    if failed and not a.smoke:
        sys.exit(1)
    if failed and a.smoke:
        print("SMOKE: sections failed (see report)")
        sys.exit(1)
    print("AGGREGATE OK")


if __name__ == "__main__":
    main()
