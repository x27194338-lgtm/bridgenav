"""Aggregate server results into tables (CSV) and figures (PNG).

Usage:
  python experiments/aggregate.py --margins results/margins --closedloop results/closedloop \
         --stlouis results/stlouis --out results/summary
Any of the inputs may be omitted. Reads results*.jsonl (all shards).

Reporting rules (see notes/certificate_and_baselines_review.md):
* A navigability statement is made only for CERTIFIED (verified lower bound m_lo > 0) or
  PROVEN_INFEASIBLE (outer bound m_hi < 0) cases. NO_CERTIFICATE and SOLVER_FAILURE are reported
  as UNDETERMINED, never as infeasible.
* Monte Carlo failure probabilities (failure = contact with a pier / closed span, or grounding):
  point estimate, Wilson 95 % interval, and the exact one-sided Clopper-Pearson 95 % upper bound
  (with 0 failures in n runs: 1 - 0.05^(1/n)). The bound refers to the assumed current-perturbation
  model only.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from scipy.stats import beta as beta_dist

STATUS_CODE = {"PROVEN_INFEASIBLE": 0, "SOLVER_FAILURE": 1, "NO_CERTIFICATE": 1, "CERTIFIED": 2}


def load(d):
    """All records of a results folder (all shards); per case id the last successful record is
    kept (a failed case that was retried on re-run appears twice)."""
    recs = {}
    for f in sorted(Path(d).glob("results*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            prev = recs.get(r["id"])
            if prev is None or r.get("ok") or not prev.get("ok"):
                recs[r["id"]] = r
    return list(recs.values())


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, max(0.0, c - h), min(1.0, c + h)


def cp_upper(k, n, alpha=0.05):
    """Exact one-sided Clopper-Pearson upper confidence bound for a binomial proportion."""
    if n == 0:
        return float("nan")
    if k >= n:
        return 1.0
    return float(beta_dist.ppf(1 - alpha, k + 1, n - k))


def g(d, *keys, default=np.nan):
    for k in keys:
        if not isinstance(d, dict) or d.get(k) is None:
            return default
        d = d[k]
    return d


# ----------------------------------------------------------------------------- margins
def do_margins(d, out):
    rows = load(d)
    recs, errors = [], []
    for r in rows:
        if not r.get("ok"):
            errors.append(dict(id=r.get("id"), error=r.get("error"), **{k: r["case"].get(k) for k in
                               ("vessel", "D_L", "off_L", "width_B", "Vc", "direction", "oblique_deg")}))
            continue
        c, res = r["case"], r["result"]
        j = res.get("joint", {})
        recs.append(dict(
            vessel=c["vessel"], D_L=c["D_L"], off_L=c["off_L"], width_B=c["width_B"], Vc=c["Vc"],
            direction=c["direction"], oblique=c["oblique_deg"],
            status=j.get("status"), nlp_ok=j.get("nlp_ok"), nlp_margin=g(j, "margin"),
            n_converged=j.get("n_converged"), start_spread=g(j, "start_spread"),
            m_lo=g(j, "m_lo"), m_hi=g(res, "outer", "m_hi"), gap=g(res, "gap"),
            cert1_reason=g(j, "cert1", "reason", default=""), lip_corr=g(j, "cert1", "lip_corr"),
            plan_dev=g(j, "cert1", "plan_dev"), integ_err=g(j, "cert1", "integ_err"),
            seq_m_lo=g(res, "sequential", "m_lo"), seq_certified=g(res, "sequential", "certified", default=False),
            seq_nlp=g(res, "sequential", "margin"),
            blind_planned=g(res, "blind", "margin"), blind_m_lo_true=g(res, "blind", "m_lo_true"),
            blind_open_lb_true=g(res, "blind", "cert_true_open", "clearance_lb"),
            open_plan_dev=g(j, "cert2_open", "plan_dev"), open_reached=g(j, "cert2_open", "reached", default=np.nan),
            blind_certified_true=g(res, "blind", "certified_true", default=np.nan),
            bound_violation=res.get("bound_violation"), envelope_violation=res.get("envelope_violation"),
            cpu_plan=g(j, "cpu"), cpu_bound=g(res, "outer", "cpu"), bound_giveup=g(res, "outer", "giveup_frac"),
            L=res["meta"]["L"], B=res["meta"]["B"]))
    if errors:
        pd.DataFrame(errors).to_csv(out / "margins_errors.csv", index=False)
    df = pd.DataFrame(recs)
    if df.empty:
        print("no margin results")
        return
    df["decided"] = df.status.isin(["CERTIFIED", "PROVEN_INFEASIBLE"])
    df["coupling_gain"] = df["m_lo"] - df["seq_m_lo"]
    df.to_csv(out / "margins.csv", index=False)
    print(f"margins: {len(df)} cases, {len(errors)} runner errors")
    print(df.groupby(["vessel", "status"]).size().unstack(fill_value=0).to_string())
    # consistency report
    rep = dict(n=len(df), bound_violations=int(df.bound_violation.fillna(False).sum()),
               envelope_violations=int(df.envelope_violation.fillna(False).sum()),
               max_lip_corr=float(df.lip_corr.max()), max_plan_dev=float(df.plan_dev.max()),
               max_integ_err=float(df.integ_err.max()),
               certified_with_disagreeing_starts=int(((df.status == "CERTIFIED") & (df.start_spread > 1.0)).sum()),
               median_gap_certified=float(df.loc[df.status == "CERTIFIED", "gap"].median()))
    (out / "margins_consistency.json").write_text(json.dumps(rep, indent=1))
    print("consistency:", rep)
    # status by condition, and method comparison (fraction of cases with a certified passage)
    cond = ["vessel", "width_B", "Vc", "direction", "oblique"]
    tab = df.groupby(cond).agg(n=("status", "size"),
                               certified=("status", lambda s: int((s == "CERTIFIED").sum())),
                               proven_infeasible=("status", lambda s: int((s == "PROVEN_INFEASIBLE").sum())),
                               undetermined=("decided", lambda s: int((~s).sum())),
                               seq_certified=("seq_certified", lambda s: int(np.nansum(s.astype(float)))),
                               blind_certified_true=("blind_certified_true", lambda s: int(np.nansum(s.astype(float)))))
    tab.reset_index().to_csv(out / "margins_status_by_condition.csv", index=False)
    # navigability maps: status (colour) + certified margin (text); second row: outer-bound gap
    cmap = ListedColormap(["#d7301f", "#bdbdbd", "#1a9850"])
    for (ves, wB), gdf in df.groupby(["vessel", "width_B"]):
        conds = (gdf[["Vc", "direction", "oblique"]].drop_duplicates()
                 .sort_values(["Vc", "oblique", "direction"]).values)
        nc = len(conds)
        fig, axs = plt.subplots(2, nc, figsize=(3.0 * nc, 5.8), squeeze=False)
        for i, (Vc, dr, ob) in enumerate(conds):
            h = gdf[(gdf.Vc == Vc) & (gdf.direction == dr) & (gdf.oblique == ob)].copy()
            h["code"] = h.status.map(STATUS_CODE)
            P = h.pivot_table(index="off_L", columns="D_L", values="code", aggfunc="first")
            M = h.pivot_table(index="off_L", columns="D_L", values="m_lo", aggfunc="first")
            Gp = h.pivot_table(index="off_L", columns="D_L", values="gap", aggfunc="first")
            ext = [-0.5, len(P.columns) - 0.5, -0.5, len(P.index) - 0.5]
            ax = axs[0, i]
            ax.imshow(P.values, origin="lower", aspect="auto", cmap=cmap, vmin=0, vmax=2, extent=ext)
            for yi in range(P.shape[0]):
                for xi in range(P.shape[1]):
                    val = M.values[yi, xi]
                    if np.isfinite(val):
                        ax.text(xi, yi, f"{val:.0f}", ha="center", va="center", fontsize=6)
            ttl = "still water" if Vc == 0 else f"{Vc:g} m/s {'down' if dr > 0 else 'up'}, {ob:g} deg"
            ax.set_title(ttl, fontsize=8)
            ax2 = axs[1, i]
            im = ax2.imshow(Gp.values, origin="lower", aspect="auto", cmap="viridis", vmin=0, vmax=40, extent=ext)
            for a_ in (ax, ax2):
                a_.set_xticks(range(len(P.columns)), [f"{v:g}" for v in P.columns], fontsize=7)
                a_.set_yticks(range(len(P.index)), [f"{v:g}" for v in P.index], fontsize=7)
                a_.set_xlabel("spacing D/L", fontsize=8)
            if i == 0:
                ax.set_ylabel("offset / L", fontsize=8)
                ax2.set_ylabel("gap m_hi - m_lo (m)", fontsize=8)
            plt.colorbar(im, ax=ax2, fraction=0.046)
        fig.suptitle(f"{ves}, opening {wB:g} B  (green: certified, text = m_lo [m]; red: proven infeasible;"
                     f" grey: undetermined)", fontsize=9)
        fig.tight_layout()
        fig.savefig(out / f"map_{ves}_w{wB:g}.png", dpi=150)
        plt.close(fig)
    # asymmetry down - up on the certified lower bound
    piv = df[df.Vc > 0].pivot_table(index=["vessel", "width_B", "D_L", "off_L", "Vc", "oblique"],
                                    columns="direction", values="m_lo")
    if 1 in piv.columns and -1 in piv.columns:
        piv["down_minus_up"] = piv[1] - piv[-1]
        piv.reset_index().to_csv(out / "asymmetry.csv", index=False)


# ----------------------------------------------------------------------------- closed loop
def summarise_runs(runs):
    runs = [r for r in runs if r is not None]
    n = len(runs)
    mc = np.array([r["min_clearance"] for r in runs], float) if n else np.array([])
    ct = int(sum(bool(r["contact"]) for r in runs))
    gr = int(sum(bool(r.get("grounding", False)) for r in runs))
    fl = int(sum(bool(r.get("failure", r["contact"])) for r in runs))      # contact or grounding
    unfinished = int(sum(not r.get("finished", True) for r in runs))
    p, lo, hi = wilson(fl, n)
    out = dict(n=n, contacts=ct, groundings=gr, failures=fl, failure_rate=p, failure_lo=lo, failure_hi=hi,
               failure_cp95=cp_upper(fl, n), unfinished=unfinished,
               min_bank_clr=float(np.min([r.get("min_bank_clearance", np.inf) or np.inf for r in runs])) if n else np.nan,
               clr_mean=float(np.mean(mc)) if n else np.nan,
               clr_p05=float(np.percentile(mc, 5)) if n else np.nan,
               clr_min=float(np.min(mc)) if n else np.nan,
               rudder_max_mean=float(np.mean([r["max_rudder_deg"] for r in runs])) if n else np.nan,
               frac_rudder_gt20=float(np.mean([r.get("frac_rudder_gt20", np.nan) for r in runs])) if n else np.nan)
    rh = [r["rh"] for r in runs if r.get("rh")]
    if rh:
        out.update(rh_replans=float(np.mean([x["n_replans"] for x in rh])),
                   rh_fail=float(np.mean([x["n_fail"] for x in rh])),
                   rh_fallback_runs=int(sum(x["n_fallback"] > 0 for x in rh)),
                   rh_cpu=float(np.mean([x["cpu"] for x in rh])),
                   rh_neg_pred_runs=int(sum(x["first_neg_s"] is not None for x in rh)))
    return out


def do_closedloop(d, out, name):
    rows = load(d)
    recs, per_run, errors = [], [], []
    for r in rows:
        if not r.get("ok"):
            errors.append(dict(id=r.get("id"), method=r["case"].get("method"), error=r.get("error")))
            continue
        c, res = r["case"], r["result"]
        s = summarise_runs(res.get("runs", []))
        s.update({k: c[k] for k in c if k not in ("uncertainty", "noise", "rh_kw", "bound_kw")})
        plan = res.get("plan") or {}
        s["plan_status"] = plan.get("status")
        s["plan_nlp_margin"] = plan.get("margin", np.nan)
        s["plan_m_lo"] = plan["m_lo"] if plan.get("m_lo") is not None else g(plan, "cert", "m_lo")
        s["plan_certified"] = g(plan, "cert", "certified", default=np.nan)
        s["m_hi"] = g(res, "outer", "m_hi")
        s["gap"] = res.get("gap", np.nan)
        s["bound_violation"] = res.get("bound_violation", np.nan)
        s["envelope_violation"] = res.get("envelope_violation", np.nan)
        s["failed_plan"] = bool(res.get("failed_plan", False))
        nom = res.get("nominal") or {}
        s["nominal_clr"] = nom.get("min_clearance", np.nan)
        s["nominal_contact"] = nom.get("contact", np.nan)
        s["nominal_failure"] = nom.get("failure", nom.get("contact", np.nan))
        s["scenario_id"] = res.get("scenario_id")
        if nom.get("rh"):
            s["nominal_rh_first_neg_s"] = nom["rh"].get("first_neg_s")
            s["nominal_rh_min_pred"] = nom["rh"].get("min_pred_margin")
        opens = (res.get("meta") or {}).get("openings") or []
        if (res.get("meta") or {}).get("s_b1") is not None:
            s["s_b1"] = res["meta"]["s_b1"]
        elif opens:
            s["s_b1"] = opens[0][0]
        recs.append(s)
        for k, rr in enumerate(res.get("runs", [])):
            per_run.append(dict(scenario_id=res.get("scenario_id"), method=c["method"], k=k,
                                clr=rr["min_clearance"], contact=rr["contact"],
                                failure=rr.get("failure", rr["contact"])))
    if errors:
        pd.DataFrame(errors).to_csv(out / f"{name}_errors.csv", index=False)
    df = pd.DataFrame(recs)
    if df.empty:
        print(f"no {name} results")
        return
    if "nominal_rh_first_neg_s" in df.columns and "s_b1" in df.columns:
        df["warning_dist_to_bridge1"] = df["s_b1"] - df["nominal_rh_first_neg_s"]
    df.to_csv(out / f"{name}_summary.csv", index=False)
    pr = pd.DataFrame(per_run)
    # paired differences (same Monte Carlo seeds): reference method minus each other method
    out_rows = []
    rng = np.random.default_rng(0)
    for ref in ("OURS", "OURS-RH"):
        for sid, gdf in pr.groupby("scenario_id"):
            if ref not in set(gdf.method):
                continue
            base = gdf[gdf.method == ref].set_index("k")["clr"]
            for m in sorted(set(gdf.method) - {ref}):
                o = gdf[gdf.method == m].set_index("k")["clr"]
                common = base.index.intersection(o.index)
                if len(common) < 2:
                    continue
                dlt = (base[common] - o[common]).values
                boots = [np.mean(rng.choice(dlt, len(dlt))) for _ in range(2000)]
                out_rows.append(dict(scenario_id=sid, ref=ref, other=m, n=len(dlt), mean_diff=float(dlt.mean()),
                                     ci_lo=float(np.percentile(boots, 2.5)), ci_hi=float(np.percentile(boots, 97.5))))
    pd.DataFrame(out_rows).to_csv(out / f"{name}_paired_diff.csv", index=False)
    # horizon study: RH-<k>L vs OURS-RH (identical machinery, different look-ahead)
    hz = df[df.method.astype(str).str.startswith("RH-") | (df.method == "OURS-RH")].copy()
    if not hz.empty:
        hz["horizon_L"] = hz.method.map(lambda m: np.inf if m == "OURS-RH" else float(m.split("-")[1].rstrip("L")))
        keys = [k for k in ("vessel", "survey", "scale", "D_L", "off_L", "Vc", "direction", "oblique_deg")
                if k in hz.columns]
        cols = keys + ["horizon_L", "failure_rate", "failure_cp95", "clr_mean", "clr_min", "nominal_clr",
                       "nominal_failure", "rh_fallback_runs", "rh_path_fallback_runs", "rh_cpu"]
        hz[[c for c in cols if c in hz.columns]].sort_values(keys + ["horizon_L"]).to_csv(
            out / f"{name}_horizon.csv", index=False)
    cols = [c for c in ["vessel", "survey", "scale", "D_L", "off_L", "width_B", "Vc", "direction",
                        "oblique_deg", "method", "plan_status", "plan_m_lo", "nominal_clr", "clr_mean", "clr_p05",
                        "clr_min", "contacts", "groundings", "n", "failure_cp95", "rudder_max_mean"] if c in df.columns]
    print(df[cols].round(2).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--margins")
    ap.add_argument("--closedloop")
    ap.add_argument("--stlouis")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.margins:
        do_margins(a.margins, out)
    if a.closedloop:
        do_closedloop(a.closedloop, out, "closedloop")
    if a.stlouis:
        do_closedloop(a.stlouis, out, "stlouis")


if __name__ == "__main__":
    main()
