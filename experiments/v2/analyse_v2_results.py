"""Independent analysis of the V2 server results (all numbers quoted in notes/v2_results_analysis.md).

Reads only the raw results.jsonl files (and the reuse manifest); runs no simulation.

    python experiments/v2/analyse_v2_results.py --root results/v2 > analysis.txt

Sections: integrity, benchmark (feasible scenes, decomposition, scene-level statistics, rudder use,
calibration), extra (re-planning, risk level), diagnosis, robustness, semireal, St. Louis.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, wilcoxon

FIELDS = ["k", "clr", "contact", "grounding", "bank", "max_rudder", "frac_gt20", "time", "finished", "failure",
          "clr_bridge"]
SCENE = ["vessel", "D_L", "Uc_U"]
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 200)


def records(root, exp):
    return [json.loads(line) for line in open(Path(root) / exp / "results.jsonl", encoding="utf-8")]


def runs(root, exp):
    rows = []
    for r in records(root, exp):
        c, res = r["case"], r["result"]
        base = {k: (json.dumps(v, sort_keys=True) if isinstance(v, dict) else v) for k, v in c.items()}
        if isinstance(c.get("truth"), dict):
            base["truth"] = c["truth"].get("name")
        if isinstance(c.get("geom"), dict):
            base["geom"] = c["geom"].get("name")
        base["id"] = r["id"]
        plan = res.get("plan") or {}
        base["pred_p"] = (plan.get("pred") or {}).get("p_contact")
        base["noplan"] = res.get("status") == "no plan"
        if base["noplan"]:
            k0 = int(c.get("seed_base", 0))
            for k in range(k0, k0 + int(res.get("n_expected", 0))):
                rows.append(dict(base, k=k, clr=np.nan, contact=0, grounding=0, failure=1, finished=0))
            continue
        for run in res["runs"]:
            d = dict(zip(res.get("run_fields") or FIELDS, run))
            cb = d.pop("clr_bridge", None) or []
            for i, v in enumerate(cb):
                d[f"clr_b{i + 1}"] = v
            rows.append(dict(base, **d))
    return pd.DataFrame(rows)


def wilson(x, n, z=1.96):
    p = x / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def mcnemar(b, c):
    return 1.0 if b + c == 0 else binomtest(b, b + c, 0.5).pvalue


def sign_p(pos, neg):
    return 1.0 if pos + neg == 0 else binomtest(pos, pos + neg, 0.5).pvalue


def head(title):
    print("\n" + "=" * 100 + "\n" + title + "\n" + "=" * 100)


def integrity(root):
    head("INTEGRITY")
    man = json.load(open(Path(root) / "rcp_robust" / "reuse_manifest.json", encoding="utf-8"))
    rob = {r["id"]: r for r in records(root, "rcp_robust")}
    ben = {r["id"]: r for r in records(root, "rcp_bench")}
    dia = {r["id"]: r for r in records(root, "rcp_diag")}
    same = sum(rob[a]["result"]["runs"] == ben[b]["result"]["runs"] for a, b in man["robust_to_bench"].items())
    print(f"robust cases reused from bench: {len(man['robust_to_bench'])}, runs identical to the source: {same}")
    print("  rule:", man["rule"])
    same = sum(dia[a]["result"]["runs"] == ben[b]["result"]["runs"]
               for a, b in man["historical_matching_runs_diag_to_bench"].items())
    print(f"diag cases simulated independently and also present in bench: "
          f"{len(man['historical_matching_runs_diag_to_bench'])}, bit-identical runs: {same}")


def bench(root):
    head("BENCHMARK (rcp_bench): 24 scenes x 11 navigators x 100 runs")
    b = runs(root, "rcp_bench")
    nom = b[b.method.isin(["V1", "RCP0"])]
    margin = {}
    for r in records(root, "rcp_bench"):
        c = r["case"]
        if c["method"] in ("V1", "RCP0"):
            m = ((r["result"].get("plan") or {}).get("info") or {}).get("margin")
            key = (c["vessel"], c["D_L"], c["Uc_U"])
            margin[key] = max(margin.get(key, -np.inf), -np.inf if m is None else m)
    infeasible = {k for k, v in margin.items() if v < 0}
    print("infeasible scenes (no positive-clearance plan from V1 or RCP0):", sorted(infeasible))
    b["infeasible"] = [tuple(x) in infeasible for x in b[SCENE].itertuples(index=False, name=None)]
    order = ["ILOS", "V1", "V1-LQI", "V1-STIFF", "RCP0", "CCP", "HFB", "POL", "LQG", "POL0", "RCP"]
    print("\nfailures per scene (of 100 runs):")
    print(b.pivot_table(index=SCENE, columns="method", values="failure", aggfunc="sum")[order].to_string())
    f = b[~b.infeasible]
    rows = []
    for m in order:
        g = f[f.method == m]
        x, n = int(g.failure.sum()), len(g)
        lo, hi = wilson(x, n)
        rows.append(dict(method=m, n=n, fail=x, pct=100 * x / n, lo=100 * lo, hi=100 * hi,
                         contact=int(g.contact.sum()), ground=int(g.grounding.sum()),
                         q01=g.clr.quantile(.01), q05=g.clr.quantile(.05), q50=g.clr.quantile(.5),
                         max_rudder=g.max_rudder.mean(), frac_gt20=100 * g.frac_gt20.mean()))
    print("\nfeasible scenes pooled:")
    print(pd.DataFrame(rows).round(2).to_string(index=False))
    print("\nfeasible failures by vessel:")
    print(f.pivot_table(index="vessel", columns="method", values="failure", aggfunc="sum")[order].to_string())

    P = f.pivot_table(index=SCENE + ["k"], columns="method", values="failure", aggfunc="first").reset_index()

    def cmp(a, c, mask, label):
        p = P[mask]
        x = int(((p[a] == 1) & (p[c] == 0)).sum())
        y = int(((p[a] == 0) & (p[c] == 1)).sum())
        print(f"  {label:48s} {a}={int(p[a].sum()):4d} {c}={int(p[c].sum()):4d}  discordant {x}:{y}  "
              f"p={mcnemar(x, y):.2g}")

    allm, down, up = P.Uc_U.notna(), P.Uc_U >= 0, P.Uc_U < 0
    print("\npaired decomposition (feasible scenes, exact McNemar, unadjusted):")
    cmp("V1", "RCP0", allm, "plan for risk, no current feedback")
    cmp("V1", "LQG", allm, "H2 current feedback on the V1 plan")
    cmp("LQG", "POL", allm, "risk objective instead of H2 (V1 plan)")
    cmp("LQG", "POL", down, "  same, downbound and still water")
    cmp("LQG", "POL", up, "  same, upbound")
    cmp("HFB", "POL", down, "history vs measured current (risk obj.), down+still")
    cmp("HFB", "LQG", allm, "HFB vs LQG")
    cmp("RCP0", "POL0", allm, "risk-optimal feedback on the RCP0 plan")
    cmp("POL0", "RCP", allm, "joint vs two-step (RCP0 plan frozen)")
    cmp("POL", "RCP", down, "joint vs V1 plan + risk policy, down+still")
    for m in ["V1", "HFB", "POL", "LQG", "POL0"]:
        cmp(m, "RCP", allm, f"{m} vs RCP")
    cmp("LQG", "RCP", P.vessel == "gms", "LQG vs RCP, GMS")
    cmp("LQG", "RCP", P.vessel == "kvlcc2", "LQG vs RCP, KVLCC2")

    print("\nconcentration of the paired evidence across scenes:")
    rng = np.random.default_rng(1)
    for a in ["LQG", "POL0", "POL", "HFB"]:
        d = P.assign(x=((P[a] == 1) & (P.RCP == 0)).astype(int), y=((P[a] == 0) & (P.RCP == 1)).astype(int))
        d = d.groupby(SCENE)[["x", "y"]].sum()
        nz = d[(d.x + d.y) > 0]
        top = nz.assign(diff=nz.x - nz.y).sort_values("diff", ascending=False).iloc[0]
        x2, y2 = int(nz.x.sum() - top.x), int(nz.y.sum() - top.y)
        per = ", ".join(f"{v[:3]} D{dl:g} {u:+.1f}: {r.x}:{r.y}" for (v, dl, u), r in nz.iterrows())
        diff = P.groupby(SCENE).apply(lambda g: g[a].sum() - g.RCP.sum()).values
        bs = np.array([rng.choice(diff, len(diff)).sum() for _ in range(20000)])
        print(f"  RCP vs {a}: {per}")
        print(f"     all {int(nz.x.sum())}:{int(nz.y.sum())}; without the most favourable scene {x2}:{y2} "
              f"p={mcnemar(x2, y2):.2g}; scene bootstrap of the failure difference {diff.sum():.0f} "
              f"95% CI [{np.percentile(bs, 2.5):.0f}, {np.percentile(bs, 97.5):.0f}]")

    Q = f.groupby(SCENE + ["method"]).clr.quantile(0.05).unstack()
    print("\nscene-level 5% clearance quantile (23 feasible scenes; |difference| > 5 cm counted):")
    for a, c, mask, label in [("RCP", "V1", None, ""), ("RCP", "HFB", None, ""), ("RCP", "LQG", None, ""),
                              ("RCP", "POL", None, ""), ("RCP", "POL0", None, ""),
                              ("LQG", "V1", None, "(H2 current feedback)"),
                              ("POL", "LQG", None, "(objective, V1 plan)"),
                              ("POL", "LQG", "down", "(objective, V1 plan, down+still)"),
                              ("POL", "HFB", None, "(measured current vs history)"),
                              ("RCP0", "V1", None, "(plan without current feedback)")]:
        q = Q if mask is None else Q[Q.index.get_level_values("Uc_U") >= 0]
        d = q[a] - q[c]
        pos, neg = int((d > 0.05).sum()), int((d < -0.05).sum())
        print(f"  {a} vs {c} {label:34s} higher in {pos:2d}, lower in {neg:2d}, sign p={sign_p(pos, neg):.2g}, "
              f"median {d.median():+.2f} m")

    F = f[(f.failure == 1) & (f.contact == 1) & f.method.isin(["V1", "HFB", "POL", "LQG", "POL0", "RCP"])]
    F = F.assign(where=np.where((F.clr_b1 <= 0) & (F.clr_b2 <= 0), "both",
                                np.where(F.clr_b1 <= 0, "bridge 1", "bridge 2")),
                 dirn=np.where(F.Uc_U < 0, "upbound", "downbound/still"))
    print("\ncontact location (feasible scenes):")
    print(F.pivot_table(index=["dirn", "where"], columns="method", values="k", aggfunc="size", fill_value=0).to_string())

    print("\nRCP failures in feasible scenes and the same seeds for other navigators (min clearance, m):")
    x = f[(f.method == "RCP") & (f.failure == 1)]
    print(x[SCENE + ["k", "clr_b1", "clr_b2", "max_rudder", "frac_gt20", "time"]].to_string(index=False))
    for _, r in x.iterrows():
        s = f[(f.vessel == r.vessel) & (f.D_L == r.D_L) & (f.Uc_U == r.Uc_U) & (f.k == r.k)]
        print(f"  seed {r.k}: " + "  ".join(f"{m}:{c:.1f}" for m, c in zip(s.method, s.clr)))
    k = f[(f.vessel == "kvlcc2") & f.method.isin(["LQG", "POL0", "RCP"]) & (f.Uc_U > 0)]
    k = k.assign(fbin=pd.cut(k.frac_gt20, [0, .1, .2, .3, .4, .5, .6, .8, 1.0], include_lowest=True))
    print("\nKVLCC2, Uc > 0: runs and failures by fraction of time with |rudder| > 20 deg")
    print(k.pivot_table(index="fbin", columns="method", values="failure", aggfunc=["size", "sum"], observed=False).to_string())
    print(k[k.method == "RCP"].groupby("fbin", observed=False).clr.agg(["median", "size"]).round(1).to_string())
    print("\nrudder use (feasible): % runs reaching 35 deg, mean fraction of time > 20 deg")
    g = f[f.method.isin(["V1", "V1-STIFF", "LQG", "HFB", "POL", "RCP0", "POL0", "RCP"])]
    print(g.assign(sat=(g.max_rudder >= 34.9) * 100.0, frac=g.frac_gt20 * 100)
          .pivot_table(index="vessel", columns="method", values=["sat", "frac"]).round(1).to_string())

    S = b.groupby(SCENE + ["method"]).agg(obs=("failure", "sum"), n=("failure", "size"), pred=("pred_p", "first"),
                                          infeasible=("infeasible", "first")).reset_index()
    S = S[~S.infeasible & S.pred.notna()]
    S["exp"] = S.pred * S.n
    print("\ncalibration, feasible scenes: observed vs model-expected failures")
    print(S.groupby("method")[["obs", "exp"]].sum().assign(ratio=lambda d: d.obs / d.exp).round(2).to_string())
    print("\ninfeasible scene: predicted contact probability and observed failures")
    I = b[b.infeasible].groupby("method").agg(fail=("failure", "sum"), pred=("pred_p", "first"))
    print(I.round(3).to_string())
    return b


def extra(root, b):
    head("EXTRA (rcp_bench_extra + matching bench runs): GMS D = 2L, 3L")
    e = runs(root, "rcp_bench_extra")
    e["label"] = np.where(e.method == "RCP", "RCP-z" + e.z.astype(str), e.method)
    bb = b[(b.vessel == "gms") & b.D_L.isin([2.0, 3.0])].assign(label=lambda d: d.method)
    cols = ["D_L", "Uc_U", "k", "label", "failure", "clr"]
    A = pd.concat([bb[cols], e[cols]])
    A = A[~((A.D_L == 2.0) & (A.Uc_U == 0.8))]
    A25 = A[A.k < 25]
    print("7 feasible scenes, shared seeds k < 25 (175 runs):")
    for m in ["V1", "V1-RH", "RH-CE", "LQG", "HFB", "POL", "POL0", "RCP-z1.0", "RCP", "RCP-z3.0"]:
        g = A25[A25.label == m]
        print(f"  {m:9s} {int(g.failure.sum()):3d}/{len(g)}  q05={g.clr.quantile(.05):5.2f} m")
    P = A25.pivot_table(index=["D_L", "Uc_U", "k"], columns="label", values="failure", aggfunc="first")
    for m in ["LQG", "POL0", "RCP", "RCP-z1.0", "RCP-z3.0", "V1-RH"]:
        x = int(((P[m] == 0) & (P["RH-CE"] == 1)).sum())
        y = int(((P[m] == 1) & (P["RH-CE"] == 0)).sum())
        print(f"  RH-CE only {x}, {m} only {y}, p={mcnemar(x, y):.3f}")
    g = A[(A.D_L == 3.0) & (A.Uc_U == 0.8)]
    print("hardest feasible GMS scene (D3, +0.8), all 100 seeds:")
    for m in ["V1", "LQG", "HFB", "POL", "POL0", "RCP-z1.0", "RCP", "RCP-z3.0"]:
        h = g[g.label == m]
        x = int(h.failure.sum())
        lo, hi = wilson(x, len(h))
        print(f"  {m:9s} {x:3d}/{len(h)}  95% CI {100 * lo:4.1f}-{100 * hi:4.1f} %")
    for r in records(root, "rcp_bench_extra"):
        c = r["case"]
        if c["method"] in ("RH-CE", "V1-RH") and c["D_L"] == 3.0 and c["Uc_U"] == 0.8:
            x = r["result"].get("rh") or []
            print(f"  {c['method']}: re-plans per run {np.mean([q['n_replans'] for q in x]):.1f}, "
                  f"CPU per run {np.mean([q['cpu'] for q in x]):.0f} s")


def diag(root):
    head("DIAGNOSIS (rcp_diag): V1 under each error component, GMS D3")
    d = runs(root, "rcp_diag")
    t = d.pivot_table(index="truth", columns="Uc_U", values="failure", aggfunc="sum")
    p = d.groupby(["truth", "Uc_U"]).pred_p.mean().unstack() * 100
    print(pd.concat([t, p.round(1)], axis=1, keys=["failures/100", "predicted %"]).to_string())


def robust(root, b):
    head("ROBUSTNESS (rcp_robust): GMS D3, Uc in {-0.3, +0.4, +0.8}, 100 runs each")
    r = runs(root, "rcp_robust")
    base = b[(b.vessel == "gms") & (b.D_L == 3.0) & b.Uc_U.isin([-0.3, 0.4, 0.8])
             & b.method.isin(["V1", "LQG", "HFB", "POL", "RCP"])].assign(truth="nominal")
    cols = ["truth", "Uc_U", "method", "k", "failure", "clr"]
    A = pd.concat([base[cols], r[cols]])
    ms = ["V1", "LQG", "HFB", "POL", "RCP"]
    truths = ["nominal", "field_half", "field_double", "ell_half", "ell_double", "band", "scale_20", "dir_5",
              "sensor_015", "sensor_030", "log_bias", "rudder_080"]
    print(A.pivot_table(index="truth", columns=["Uc_U", "method"], values="failure", aggfunc="sum").loc[truths].to_string())
    P = A.pivot_table(index=["truth", "Uc_U", "k"], columns="method", values="failure", aggfunc="first")
    print("\nRCP vs LQG per truth (LQG only : RCP only), all three currents:")
    for tr in truths:
        p = P.loc[tr]
        x, y = int(((p.LQG == 1) & (p.RCP == 0)).sum()), int(((p.LQG == 0) & (p.RCP == 1)).sum())
        print(f"  {tr:12s} {x:3d}:{y:3d}  p={mcnemar(x, y):.2g}")


def semireal(root):
    head("SEMIREAL (rcp_semireal): configuration = unit (variant, survey pair, direction, placement)")
    s = runs(root, "rcp_semireal")
    s["variant"] = s.geom + "_" + s.discharge
    s["pair"] = s.prior.astype(str) + "->" + s.truth.astype(str)
    cfg = ["variant", "prior", "truth", "direction", "n0"]
    print("no-plan configurations:")
    print(s[s.noplan][cfg + ["method"]].drop_duplicates().to_string(index=False))
    C = s.groupby(cfg + ["method"]).failure.mean().unstack("method")
    NP = s.groupby(cfg + ["method"]).noplan.max().unstack("method")
    ms = ["ILOS", "V1", "LQG", "HFB", "POL", "RCP0", "POL0", "CCP", "RCP"]
    for v in ["real_known", "real_uncertain", "tight_known", "tight_uncertain"]:
        c, keep = C.loc[v], ~NP.loc[v].any(axis=1)
        print(f"\n{v}: mean failure % over 48 configurations | over the {int(keep.sum())} with a plan for all")
        print("   " + "  ".join(f"{m}:{100 * c[m].mean():.1f}|{100 * c.loc[keep, m].mean():.1f}" for m in ms))
        for m in ["LQG", "HFB", "POL", "POL0"]:
            cc = c.loc[keep]
            pos, neg = int((cc[m] > cc.RCP).sum()), int((cc[m] < cc.RCP).sum())
            print(f"     RCP better than {m} in {pos} configurations, worse in {neg}, sign p={sign_p(pos, neg):.2g}")
    print("\nmean failure % by survey pair (prior -> truth):")
    for v in ["real_known", "real_uncertain", "tight_known", "tight_uncertain"]:
        print("\n", v)
        print((s[s.variant == v].groupby(["pair", "method"]).failure.mean().unstack()[ms[1:]] * 100).round(1).to_string())
    print("\npredicted vs observed failure % by true survey:")
    g = s[s.method.isin(["LQG", "POL0", "RCP"])].groupby(["variant", "truth", "method"]).agg(
        pred=("pred_p", "mean"), obs=("failure", "mean")) * 100
    print(g.round(1).unstack("method").to_string())


def site(root):
    head("ST. LOUIS (rcp_site, rcp_site_swap)")
    st = runs(root, "rcp_site")
    print("no-plan cases:", st[st.noplan].groupby(["method", "survey", "scale", "direction"]).size().to_dict())
    print(st.pivot_table(index=["survey", "scale", "direction"], columns="method", values="failure", aggfunc="sum").to_string())
    g = st[~st.noplan]
    print("failures with a plan, by reason:")
    print(g.groupby("method").agg(failure=("failure", "sum"), contact=("contact", "sum"),
                                  grounding=("grounding", "sum"),
                                  unfinished=("finished", lambda x: int((x == 0).sum()))).to_string())
    u = g[(g.survey.astype(str) == "2024") & (g.scale == 1.0) & (g.direction == -1)]
    print("2024 upbound: passage time median", u[u.finished == 1].time.median(), "s; unfinished runs end at",
          sorted(u[u.finished == 0].time.unique()))

    def bridges(r, measured):
        idx = (2, 3) if (r.direction == 1) == measured else (0, 1)
        v = [r.get(f"clr_b{i + 1}") for i in idx]
        v = [x for x in v if x is not None and not pd.isna(x)]
        return min(v) if v else np.nan

    g = g.assign(meas=g.apply(lambda r: bridges(r, True), axis=1), extr=g.apply(lambda r: bridges(r, False), axis=1))
    print("clearance at the measured bridges (q05 / median) and contacts anywhere:")
    for m, h in g.groupby("method"):
        print(f"  {m:5s} q05={h.meas.quantile(.05):5.1f} median={h.meas.median():5.1f}  contacts={int(h.contact.sum())}")
    sw = runs(root, "rcp_site_swap")
    print("survey swap: failures", sw.groupby("method").failure.sum().to_dict())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="results/v2")
    a = ap.parse_args()
    integrity(a.root)
    b = bench(a.root)
    extra(a.root, b)
    diag(a.root)
    robust(a.root, b)
    semireal(a.root)
    site(a.root)


if __name__ == "__main__":
    main()
