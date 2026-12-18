"""Numbers for the manuscript's benchmark and real-error tables, from the archived run records.

  python experiments/v2/paper_tables.py > manuscript/evidence/paper_tables.md

Benchmark: 23 feasible scenes (GMS D2 +0.8 has no passage), runs paired by (scene, run index); exact McNemar
on discordant runs vs RCP, Holm over the listed comparisons; per-scene 5 % clearance quantile, sign test of
RCP higher vs lower. RH-CE: the 7 feasible GMS scenes of rcp_bench_extra (25 runs, paired with RCP's first 25).
Real errors: rcp_semireal + rcp_info_semireal (V2 error model), failures per survey pair and per bridge.
"""
import glob
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

ROOT = Path(__file__).absolute().parents[2]


def load(d):
    last = {}
    for f in glob.glob(str(ROOT / f"results/v2/{d}/results*.jsonl")):
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            if r.get("ok"):
                last[r["id"]] = r
    return list(last.values())


def runs_by(R, key, extra=lambda c: True):
    out = defaultdict(lambda: defaultdict(dict))
    for r in R:
        c = r["case"]
        if not extra(c):
            continue
        res = r.get("result") or {}
        fl = res.get("run_fields")
        if not fl:
            continue
        ik, ifl, ic = fl.index("k"), fl.index("failure"), fl.index("clr")
        icb = fl.index("clr_bridge") if "clr_bridge" in fl else None
        for run in res.get("runs") or []:
            out[c["method"]][key(c)][run[ik]] = (bool(run[ifl]), float(run[ic]), run[icb] if icb is not None else None)
    return out


def holm(ps):
    order = np.argsort(ps)
    adj = np.empty(len(ps))
    m = len(ps)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * ps[i]))
        adj[i] = run
    return adj


def bench():
    scene = lambda c: (c["vessel"], float(c["D_L"]), float(c["Uc_U"]))  # noqa: E731
    R = runs_by(load("rcp_bench") + load("rcp_info_bench"), scene)
    infeasible = {("gms", 2.0, 0.8)}
    scenes = sorted(s for s in R["RCP"] if s not in infeasible)
    rows = []
    for m in ["V1", "ILOS", "LQG", "CC-LQG", "HFB", "FUS-RCP", "HIST-RCP", "POL", "POL0", "RCP0", "CCP", "V1-LQI", "V1-STIFF"]:
        a_only = b_only = fa = fb = n = 0
        hi = lo = 0
        for s in scenes:
            ks = sorted(set(R["RCP"][s]) & set(R[m][s]))
            for k in ks:
                x, y = R[m][s][k][0], R["RCP"][s][k][0]
                fa += x
                fb += y
                a_only += x and not y
                b_only += y and not x
                n += 1
            q_m = np.percentile([R[m][s][k][1] for k in ks], 5)
            q_r = np.percentile([R["RCP"][s][k][1] for k in ks], 5)
            hi += q_r > q_m + 0.05
            lo += q_r < q_m - 0.05
        p = binomtest(a_only, a_only + b_only, 0.5).pvalue if a_only + b_only else 1.0
        ps = binomtest(hi, hi + lo, 0.5).pvalue if hi + lo else 1.0
        rows.append([m, n, fa, fb, a_only, b_only, p, hi, lo, ps])
    adj = holm(np.array([r[6] for r in rows]))
    print("## Benchmark, 23 feasible scenes, paired with RCP\n")
    print("| navigator | runs | failures | RCP failures | only navigator | only RCP | McNemar p | Holm p | scenes RCP q05 higher | lower | sign p |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for r, pa in zip(rows, adj):
        print(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} | {r[6]:.2g} | {pa:.2g} | {r[7]} | {r[8]} | {r[9]:.2g} |")
    # RH-CE
    E = runs_by(load("rcp_bench_extra"), scene)
    a_only = b_only = fa = fb = n = hi = lo = 0
    for s in sorted(E["RH-CE"]):
        if s in infeasible:
            continue
        ks = sorted(E["RH-CE"][s])
        for k in ks:
            x, y = E["RH-CE"][s][k][0], R["RCP"][s][k][0]
            fa += x
            fb += y
            a_only += x and not y
            b_only += y and not x
            n += 1
        q_m = np.percentile([E["RH-CE"][s][k][1] for k in ks], 5)
        q_r = np.percentile([R["RCP"][s][k][1] for k in ks], 5)
        hi += q_r > q_m + 0.05
        lo += q_r < q_m - 0.05
    p = binomtest(a_only, a_only + b_only, 0.5).pvalue if a_only + b_only else 1.0
    print(f"\nRH-CE (7 feasible GMS scenes, 25 runs each): runs {n}, failures {fa}, RCP {fb}, only RH-CE {a_only}, only RCP {b_only}, McNemar p {p:.2g}; scenes RCP q05 higher {hi}, lower {lo}")
    if "V1-RH" in E:                                   # re-planning from the measured state, no current estimate
        fv = sum(E["V1-RH"][s][k][0] for s in E["V1-RH"] if s not in infeasible for k in E["V1-RH"][s])
        nv = sum(len(E["V1-RH"][s]) for s in E["V1-RH"] if s not in infeasible)
        fr = sum(E["RH-CE"][s][k][0] for s in E["RH-CE"] if s not in infeasible for k in E["RH-CE"][s])
        print(f"V1-RH (same 7 scenes): runs {nv}, failures {fv} (RH-CE {fr})")


def real_errors():
    pair = lambda c: (c["geom"]["name"], "/".join(sorted((c["prior"], c["truth"]))), c["prior"], c["truth"], c["direction"], c["n0"], c["discharge"])  # noqa: E731
    recs = load("rcp_semireal") + load("rcp_info_semireal")
    R = runs_by(recs, pair)
    noplan = defaultdict(lambda: defaultdict(int))        # a navigator without a plan fails every run (n_mc)
    for r in recs:
        res = r.get("result") or {}
        if not res.get("runs"):
            noplan[r["case"]["method"]][pair(r["case"])[1]] += int(r["case"].get("n_mc", 10))
    meths = ["V1", "LQG", "CC-LQG", "HFB", "POL", "POL0", "HIST-RCP", "FUS-RCP", "RCP"]
    print("\n## Real survey errors (V2 error model): failures per survey pair (no-plan cases count as failures of all their runs)\n")
    print("| navigator | 2016/2020 | 2016/2024 | 2020/2024 | total | runs | contacts at bridge 1 | at bridge 2 | location not recorded |")
    print("|---|---|---|---|---|---|---|---|---|")
    for m in meths:
        per = defaultdict(int, {k: v for k, v in noplan[m].items()})
        n = sum(noplan[m].values())
        b1 = b2 = unk = 0
        for k, d in R[m].items():
            for kk, (f, clr, cb) in d.items():
                n += 1
                if f:
                    per[k[1]] += 1
                    if k[0] == "real":
                        if cb is None or None in cb or cb[0] == cb[1]:
                            unk += 1               # both bridge clearances recorded as equal (e.g. 0, 0): location unknown
                        elif cb[1] < cb[0]:
                            b2 += 1
                        else:
                            b1 += 1
        print(f"| {m} | {per['2016/2020']} | {per['2016/2024']} | {per['2020/2024']} | {sum(per.values())} | {n} | {b1} | {b2} | {unk} |")
    # configuration-level comparison with RCP (the acceptance rule of the paper: sign test p < 0.05 over the
    # configurations and the same direction in each of the three survey pairs); no-plan cases fail every run
    cfg = defaultdict(lambda: defaultdict(int))
    for r in recs:
        c, res = r["case"], r.get("result") or {}
        k = pair(c)
        if not res.get("runs"):
            cfg[c["method"]][k] += int(c.get("n_mc", 10))
    for m in meths:
        for k, d in R[m].items():
            cfg[m][k] += sum(int(f) for f, _, _ in d.values())
    print("\nConfiguration-level comparison with RCP (configurations with fewer failures for the navigator : for RCP; sign test; survey pairs)\n")
    print("| navigator | failures | RCP | configs nav fewer | configs RCP fewer | sign p | pairs nav fewer | pairs RCP fewer | rule met (RCP better) |")
    print("|---|---|---|---|---|---|---|---|---|")
    keys = set(cfg["RCP"]) | set(R["RCP"])
    for m in meths:
        if m == "RCP":
            continue
        ks = sorted(keys | set(cfg[m]))
        nf = sum(cfg[m][k] for k in ks)
        rf = sum(cfg["RCP"][k] for k in ks)
        a_ = sum(cfg[m][k] < cfg["RCP"][k] for k in ks)
        b_ = sum(cfg[m][k] > cfg["RCP"][k] for k in ks)
        ps = binomtest(a_, a_ + b_, 0.5).pvalue if a_ + b_ else 1.0
        pp = defaultdict(lambda: [0, 0])
        for k in ks:
            pp[k[1]][0] += cfg[m][k]
            pp[k[1]][1] += cfg["RCP"][k]
        pa = sum(v[0] < v[1] for v in pp.values())
        pb = sum(v[0] > v[1] for v in pp.values())
        rule = "yes" if ps < 0.05 and pb == 3 else "no"
        print(f"| {m} | {nf} | {rf} | {a_} | {b_} | {ps:.2g} | {pa} | {pb} | {rule} |")


if __name__ == "__main__":
    bench()
    real_errors()
