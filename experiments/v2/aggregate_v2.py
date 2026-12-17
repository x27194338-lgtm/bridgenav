"""Aggregate the v2 experiments into tables (CSV, LaTeX) and figures (PDF, PNG).

Usage: python experiments/v2/aggregate_v2.py --root results/v2 --out results/v2/summary [--check]
Experiment folders <root>/{spacing,crossflow,lookahead,site} (results.jsonl of the v1 runner) are
optional; a missing one is skipped. --spacing-dir etc. override single folders.
--check: exit status 1 if a loaded experiment has failed cases or if nothing was loaded.

Conventions: margin ratio = optimal margin m* / single-opening margin m0 (straight crossing,
static crab only); required spacing D_q = smallest bridge spacing with m*/m0 >= q (q = 0.9, 0.95),
interpolated on the running maximum of m*/m0 over D (m* is non-decreasing in D: a longer reach
never removes manoeuvring options); censored values are reported as "<= D_min" / "> D_max".
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).absolute().parent))
import figstyle as fs  # noqa: E402

P_LONG = 25.0          # pier length along the channel in the synthetic scenes [m]
GB_TAU = 300.0         # GB 50139: fleet length + 5 min of downstream travel (Class I-V)
RVW_L = 3.0            # Dutch RVW: fixed-bridge piers >= 3 L apart
TS_DIR = Path("results/v2")   # steady turning data (experiments/v2/repositioning_time.py)
DERIVATION_CONFIG = (0.5, 4.0)  # (offset/L, width/B) used to formulate the refined law H-R


def r_ss(vessel):
    f = TS_DIR / f"tS_{vessel}.json"
    if not f.exists():
        return np.nan
    return abs(json.loads(f.read_text())["steady"]["r_ss"])   # rad/s at 20 deg rudder


# ----------------------------------------------------------------------------- loading
def load(d):
    p = Path(d) / "results.jsonl"
    if not p.exists():
        return None, 0
    recs = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        rid = r.get("id")
        if r.get("ok") or rid not in recs:
            recs[rid] = r
    ok = [r for r in recs.values() if r.get("ok")]
    return ok, sum(1 for r in recs.values() if not r.get("ok"))


def savefig(fig, out, name):
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"{name}.{ext}")
    import matplotlib.pyplot as plt
    plt.close(fig)


def write_table(df, out, name, latex_cols=None, fmt="%.2f"):
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / f"{name}.csv", index=False)
    cols = latex_cols or list(df.columns)

    def cell(v):
        if v is None or (isinstance(v, float) and not np.isfinite(v)):
            return "--"
        if isinstance(v, (float, np.floating)):
            return fmt % v
        return str(v).replace("_", r"\_").replace("%", r"\%")
    lines = [r"\begin{tabular}{" + "l" * len(cols) + "}", r"\toprule",
             " & ".join(c.replace("_", r"\_") for c in cols) + r" \\", r"\midrule"]
    for _, row in df[cols].iterrows():
        lines.append(" & ".join(cell(row[c]) for c in cols) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    (out / f"{name}.tex").write_text("\n".join(lines), encoding="utf-8")


# ----------------------------------------------------------------------------- E1 spacing
def spacing_frame(recs):
    rows = []
    for r in recs:
        c, o = r["case"], r["result"]
        j = o.get("joint", {})
        if j.get("margin") is None:
            continue
        m = o["meta"]
        row = dict(vessel=c["vessel"], D_L=float(c["D_L"]), off_L=float(c.get("off_L", 0.0)),
                   width_B=float(c.get("width_B")), Uc_U=float(c.get("Uc_U", 0.0)),
                   xflow2=float(c.get("xflow2_deg", 0.0) or 0.0), L=m["L"], B=m["B"], W=m["width"], U=m["U"],
                   Uc=m["Uc"], Ug=m["Ug"], m0=o["m0"], margin=j["margin"], m_lo=j.get("m_lo"),
                   t_pass=j.get("passage_time"), cpu=j.get("cpu"), n_conv=j.get("n_converged"),
                   spread=j.get("start_spread"))
        for g in ("gate1", "gate2"):
            k = (o.get("gates") or {}).get(g)
            if k:
                for key in ("chi_deg", "psi_deg", "skew_deg", "drift_w_deg", "n_off", "r_deg_s"):
                    row[f"{g}_{key}"] = k[key]
                row[f"{g}_pred"] = k["crab"]["pred"]
                row[f"{g}_rep"] = k["crab"]["repositioning"]
                row[f"{g}_stat"] = k["crab"]["static"]
        rows.append(row)
    df = pd.DataFrame(rows)
    if len(df):
        df["ratio"] = df.margin / df.m0
        df["ratio_lo"] = df.m_lo / df.m0
    return df


def d_q(sub, q):
    s = sub.sort_values("D_L")
    D = s.D_L.values
    r = np.maximum.accumulate(s.ratio.values)
    if r[0] >= q:
        return D[0], "le"
    idx = np.where(r >= q)[0]
    if len(idx) == 0:
        return D[-1], "gt"
    i = idx[0]
    return D[i - 1] + (q - r[i - 1]) * (D[i] - D[i - 1]) / max(r[i] - r[i - 1], 1e-9), "eq"


def required_spacing(df, qs=(0.9, 0.95)):
    out = []
    keys = ["vessel", "off_L", "width_B"]
    for (ves, off, wid), g in df[df.xflow2 == 0].groupby(keys):
        L = g.L.iloc[0]
        U = g.U.iloc[0]
        lp = (L + P_LONG) / L
        still = g[np.isclose(g.Uc_U, 0.0)]
        for q in qs:
            d0, f0 = d_q(still, q) if len(still) > 2 else (np.nan, "na")
            # regime: largest crossing angle of the still-water optimum near D_q,0
            chi0 = np.nan
            if len(still) and np.isfinite(d0):
                near = still.iloc[(still.D_L - d0).abs().argsort()[:1]]
                chi0 = float(np.nanmax(np.abs(near[["gate1_chi_deg", "gate2_chi_deg"]].values)))
            for uc, h in g.groupby("Uc_U"):
                if len(h) < 3:
                    continue
                dq, flag = d_q(h, q)
                ug = 1.0 + uc
                pred = lp + (d0 - lp) * ug if np.isfinite(d0) and f0 == "eq" else np.nan
                Wm, Bm = float(g.W.iloc[0]), float(g.B.iloc[0])
                # corner-cutting number: crab cost of keeping the still-water crossing angle in the
                # current, relative to the width budget (1 - q)(W - B) at the target margin
                K = (L * abs(uc) * math.radians(chi0) / ((1.0 - q) * (Wm - Bm))
                     if np.isfinite(chi0) else np.nan)
                tq = (d0 - lp) * L / U if np.isfinite(d0) else np.nan
                # refined law H-R (research log 2026-12-16 23:58): straightening time 2 chi_0 / r_ss
                rr = r_ss(ves)
                if uc > 0 and np.isfinite(tq) and np.isfinite(chi0) and np.isfinite(rr) and f0 == "eq":
                    pred2 = d0 + uc * U * (tq + 2.0 * math.radians(chi0) / rr) / L
                else:
                    pred2 = pred
                out.append(dict(vessel=ves, off_L=off, width_B=wid, q=q, Uc_U=uc, Ug_U=ug, D_q=dq, flag=flag,
                                D_q_still=d0, law=pred, law_err=(pred - dq) if flag == "eq" else np.nan,
                                law2=pred2, law2_err=(pred2 - dq) if (flag == "eq" and np.isfinite(pred2)) else np.nan,
                                heldout=not (np.isclose(off, DERIVATION_CONFIG[0]) and np.isclose(wid, DERIVATION_CONFIG[1])),
                                GB=1.0 + GB_TAU * U * ug / L, RVW=RVW_L, chi_still_deg=chi0, K=K, tau_q=tq))
    return pd.DataFrame(out)


def crab_stats(df):
    obs, pred, ves = [], [], []
    for g in ("gate1", "gate2"):
        if f"{g}_skew_deg" not in df:
            continue
        m = df[f"{g}_skew_deg"].notna()
        obs += list(df.loc[m, f"{g}_skew_deg"])
        pred += list(df.loc[m, f"{g}_pred"])
        ves += list(df.loc[m, "vessel"])
    obs, pred = np.array(obs), np.array(pred)
    if not len(obs):
        return None
    err = obs - pred
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((obs - obs.mean()) ** 2)) or 1.0
    return dict(n=len(obs), r2=1 - ss_res / ss_tot, rmse=float(np.sqrt(np.mean(err ** 2))),
                max_abs=float(np.abs(err).max()), mean=float(err.mean()), obs=obs, pred=pred, ves=np.array(ves))


def loss_decomposition(row):
    """Margin loss m0 - m* split at the binding bridge into crab width, lateral offset and rest."""
    best = None
    for g in ("gate1", "gate2"):
        if f"{g}_skew_deg" not in row or pd.isna(row[f"{g}_skew_deg"]):
            continue
        b = math.radians(row[f"{g}_skew_deg"])
        chi = math.radians(row[f"{g}_chi_deg"])
        w = (row.B * math.cos(b) + row.L * abs(math.sin(b))) / max(math.cos(chi), 0.2)
        crab = 0.5 * (w - row.B)
        off = abs(row[f"{g}_n_off"])
        pred_margin = 0.5 * (row.W - w) - off
        if best is None or pred_margin < best[0]:
            best = (pred_margin, crab, off)
    if best is None:
        return None
    loss = row.m0 - row.margin
    return dict(loss=loss, crab=best[1], offset=best[2], rest=loss - best[1] - best[2])


def fig_spacing_heatmap(df, out, off=0.5, wid=4.0):
    import matplotlib.pyplot as plt
    sub = df[(np.isclose(df.off_L, off)) & (np.isclose(df.width_B, wid)) & (df.xflow2 == 0)]
    ves = [v for v in ("gms", "kvlcc2") if v in set(sub.vessel)]
    if not ves:
        return
    levels = [0.0, 0.2, 0.4, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0001]
    cmap, norm = fs.sequential_cmap(levels)
    fig, axs = plt.subplots(1, len(ves), figsize=(fs.DOUBLE_IN, 2.5), squeeze=False, sharey=True)
    pc = None
    for ax, v in zip(axs[0], ves):
        g = sub[sub.vessel == v]
        Ds = np.sort(g.D_L.unique())
        Us = np.sort(g.Uc_U.unique())
        if len(Ds) < 2 or len(Us) < 2:
            ax.set_visible(False)
            continue
        Z = np.full((len(Us), len(Ds)), np.nan)
        for i, u in enumerate(Us):
            for k, d in enumerate(Ds):
                h = g[np.isclose(g.Uc_U, u) & np.isclose(g.D_L, d)]
                if len(h):
                    Z[i, k] = float(np.clip(h.ratio.iloc[0], 0, 1.0))
        de = np.concatenate([[Ds[0] - (Ds[1] - Ds[0]) / 2], (Ds[1:] + Ds[:-1]) / 2, [Ds[-1] + (Ds[-1] - Ds[-2]) / 2]])
        ue = np.concatenate([[Us[0] - (Us[1] - Us[0]) / 2], (Us[1:] + Us[:-1]) / 2, [Us[-1] + (Us[-1] - Us[-2]) / 2]])
        pc = ax.pcolormesh(de, ue, Z, cmap=cmap, norm=norm, edgecolors=fs.SURFACE, linewidth=0.6)
        ax.grid(False)
        # D_0.9 per current (observed) and the time-compression law from still water
        rs = required_spacing(g, qs=(0.9,))
        if len(rs):
            rs = rs.sort_values("Uc_U")
            obs = rs[rs.flag == "eq"]
            ax.plot(obs.D_q, obs.Uc_U, "o", color=fs.INK, ms=3.5, mec=fs.SURFACE, mew=0.8, zorder=3,
                    label=r"$D_{0.9}$ (optimal control)")
            law = rs[np.isfinite(rs.law)]
            ax.plot(law.law, law.Uc_U, color=fs.INK, lw=1.0, ls=(0, (6, 4)), zorder=2,
                    label="time-compression law")
        ax.set_xlabel("bridge spacing $D/L$")
        ax.set_title({"gms": "GMS inland ship", "kvlcc2": "KVLCC2-form ship"}[v], color=fs.INK)
        ax.set_xlim(de[0], de[-1])
        ax.set_ylim(ue[0], ue[-1])
    if pc is None:
        import matplotlib.pyplot as plt2
        plt2.close(fig)
        return
    axs[0][0].set_ylabel("current $U_c/U$  (> 0: downbound)")
    axs[0][0].legend(loc="lower right", fontsize=6.5, facecolor=fs.SURFACE, framealpha=0.9, frameon=True,
                     edgecolor=fs.AXIS)
    cb = fig.colorbar(pc, ax=axs[0].tolist(), fraction=0.03, pad=0.015, ticks=levels[:-1] + [1.0])
    cb.set_label("margin ratio $m^*/m_0$", color=fs.INK2)
    cb.ax.tick_params(labelsize=6.5)
    savefig(fig, out, f"fig_spacing_heatmap_off{off:g}_w{wid:g}")


def fig_crab(df, out):
    import matplotlib.pyplot as plt
    st = crab_stats(df)
    if st is None:
        return None
    fig, axs = plt.subplots(1, 2, figsize=(fs.DOUBLE_IN, 2.6))
    ax = axs[0]
    for i, (v, name) in enumerate((("gms", "GMS"), ("kvlcc2", "KVLCC2"))):
        m = st["ves"] == v
        if np.any(m):
            ax.plot(st["pred"][m], st["obs"][m], "o", color=fs.CAT[i], ms=3.2, mec=fs.SURFACE, mew=0.6,
                    label=f"{name} ({int(m.sum())} crossings)", alpha=0.9)
    lim = [min(st["pred"].min(), st["obs"].min()) - 0.5, max(st["pred"].max(), st["obs"].max()) + 0.5]
    ax.plot(lim, lim, color=fs.INK2, lw=0.9, ls=(0, (6, 4)), zorder=1)
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_xlabel(r"predicted skew $\beta_w + (U_c/U)\,\chi$ [deg]")
    ax.set_ylabel(r"observed hull-track skew $\psi-\chi$ [deg]")
    ax.text(0.03, 0.97, f"$R^2$ = {st['r2']:.4f}\nRMSE = {st['rmse']:.2f} deg\nmax |err| = {st['max_abs']:.2f} deg",
            transform=ax.transAxes, va="top", fontsize=6.5, color=fs.INK)
    ax.legend(loc="lower right", fontsize=6.5)
    ax.set_title("(a) crab decomposition at the bridge axes", color=fs.INK)
    # (b) where the margin goes: GMS, offset 0.5 L, W = 4B, D = 2 L, by current
    ax = axs[1]
    sub = df[(df.vessel == "gms") & np.isclose(df.off_L, 0.5) & np.isclose(df.width_B, 4.0) & (df.xflow2 == 0)
             & np.isclose(df.D_L, 2.0)].sort_values("Uc_U")
    if len(sub):
        parts = [loss_decomposition(r) for _, r in sub.iterrows()]
        x = np.arange(len(sub))
        crab = np.array([max(p["crab"], 0) for p in parts])
        offs = np.array([p["offset"] for p in parts])
        rest = np.array([max(p["rest"], 0) for p in parts])
        w = 0.55
        ax.bar(x, crab, w, color=fs.CAT[1], label="crab width", edgecolor=fs.SURFACE, linewidth=0.8)
        ax.bar(x, offs, w, bottom=crab, color=fs.CAT[0], label="lateral offset", edgecolor=fs.SURFACE, linewidth=0.8)
        ax.bar(x, rest, w, bottom=crab + offs, color=fs.BLUE[200], label="other (turning, pier length)",
               edgecolor=fs.SURFACE, linewidth=0.8)
        ax.set_xticks(x)
        ax.set_xticklabels([f"{u:+.1f}" for u in sub.Uc_U])
        ax.set_xlabel("current $U_c/U$")
        ax.set_ylabel("margin loss $m_0-m^*$ [m]")
        ax.set_title(r"(b) GMS, $D=2L$, $\Delta=0.5L$, $W=4B$", color=fs.INK)
        ax.legend(loc="upper left", fontsize=6.5)
        ax.grid(axis="x", visible=False)
    savefig(fig, out, "fig_crab")
    return st


def fig_required_spacing(rs, out, q=0.9):
    """Rows: hulls; columns: opening widths. Solid + dots: optimal control; dotted: time-compression
    law (T2); dashed: refined law H-R; grey dashed: GB 50139 and RVW."""
    import matplotlib.pyplot as plt
    sub = rs[np.isclose(rs.q, q)]
    ves = [v for v in ("gms", "kvlcc2") if v in set(sub.vessel)]
    wids = sorted(sub.width_B.unique())
    if not ves or not wids:
        return
    fig, axs = plt.subplots(len(ves), len(wids), figsize=(fs.DOUBLE_IN, 2.3 * len(ves) + 0.3), squeeze=False)
    for r_, v in enumerate(ves):
        L, U = (105.0, 2.777) if v == "gms" else (200.0, 4.0)
        for c_, wid in enumerate(wids):
            ax = axs[r_][c_]
            g = sub[(sub.vessel == v) & np.isclose(sub.width_B, wid)]
            ymax = 0.0
            for i, off in enumerate(sorted(g.off_L.unique())[:3]):
                h = g[np.isclose(g.off_L, off)].sort_values("Ug_U")
                e = h[h.flag == "eq"]
                if not len(e):
                    continue
                ax.plot(e.Ug_U, e.D_q, "o-", color=fs.CAT[i], ms=3.2, mec=fs.SURFACE, mew=0.7, lw=1.2)
                d = h[(h.Uc_U >= 0) & np.isfinite(h.law)]
                ax.plot(d.Ug_U, d.law, color=fs.CAT[i], lw=0.9, ls=(0, (1.5, 1.5)))
                ax.plot(d.Ug_U, d.law2, color=fs.CAT[i], lw=0.9, ls=(0, (5, 2.5)))
                fs.end_label(ax, e.Ug_U.iloc[-1], e.D_q.iloc[-1], rf"$\Delta={off:g}L$")
                ymax = max(ymax, float(e.D_q.max()), float(np.nanmax(d.law2)) if len(d) else 0.0)
            ug = np.linspace(float(g.Ug_U.min()), float(g.Ug_U.max()), 50)
            gb = 1.0 + GB_TAU * U * ug / L
            ax.plot(ug, gb, color=fs.INK2, lw=0.9, ls=(0, (6, 4)))
            ax.axhline(RVW_L, color=fs.INK2, lw=0.9, ls=(0, (6, 4)))
            top = max(ymax * 1.2, 4.0)
            ax.set_ylim(0, top)
            k = int(np.argmin(np.abs(gb - 0.92 * top)))
            ax.text(ug[k], gb[k], "GB 50139 ", color=fs.INK2, fontsize=6.5, ha="right", va="center")
            ax.text(ug[0], RVW_L, " RVW 3$L$", color=fs.INK2, fontsize=6.5, va="bottom")
            ax.set_title(("GMS" if v == "gms" else "KVLCC2") + f", $W={wid:g}B$", color=fs.INK)
            if r_ == len(ves) - 1:
                ax.set_xlabel("ground speed $U_g/U$")
            if c_ == 0:
                ax.set_ylabel(rf"$D_{{{q:g}}}/L$")
    axs[0][0].plot([], [], "o-", color=fs.INK, ms=3, lw=1.2, label="optimal control")
    axs[0][0].plot([], [], color=fs.INK, lw=0.9, ls=(0, (1.5, 1.5)), label="time-compression law")
    axs[0][0].plot([], [], color=fs.INK, lw=0.9, ls=(0, (5, 2.5)), label="refined law H-R")
    axs[0][0].legend(loc="lower right", fontsize=6.5, facecolor=fs.SURFACE, frameon=True, edgecolor=fs.AXIS)
    fig.tight_layout()
    savefig(fig, out, f"fig_required_spacing_q{q:g}")


def fig_law_regime(rs, out, q=0.9):
    """Error of the time-compression law against the corner-cutting number K (theory T3)."""
    import matplotlib.pyplot as plt
    sub = rs[np.isclose(rs.q, q) & (rs.flag == "eq") & np.isfinite(rs.law) & (rs.Uc_U > 0) & np.isfinite(rs.K)]
    if not len(sub):
        return None
    fig, ax = plt.subplots(figsize=(fs.DOUBLE_IN * 0.55, 2.6))
    for i, (v, name) in enumerate((("gms", "GMS"), ("kvlcc2", "KVLCC2"))):
        h = sub[sub.vessel == v]
        if len(h):
            ax.plot(h.K, -h.law_err, "o", color=fs.CAT[i], ms=4, mec=fs.SURFACE, mew=0.7, label=name)
    ax.axhline(0.0, color=fs.AXIS, lw=0.8)
    ax.axvline(1.0, color=fs.INK2, lw=1.0, ls=(0, (6, 4)))
    ax.text(1.0, ax.get_ylim()[1], " K = 1", color=fs.INK2, fontsize=7, va="top")
    ax.set_xscale("symlog", linthresh=0.1)
    ax.set_xlabel("corner-cutting number $K$")
    ax.set_ylabel(r"$D_{0.9}$ found $-$ law  [$L$]")
    ax.legend(loc="upper left")
    savefig(fig, out, f"fig_law_regime_q{q:g}")
    return sub

def analyse_spacing(recs, out, label="spacing"):
    df = spacing_frame(recs)
    if not len(df):
        return {}
    df.to_csv(out / f"{label}_cases.csv", index=False)
    res = dict(n=len(df))
    if df.m_lo.notna().any():
        cert = df[df.m_lo.notna()]
        res["certified_frac"] = float(len(cert) / len(df))
        res["cert_gap_mean"] = float((cert.margin - cert.m_lo).mean())
        res["cert_gap_max"] = float((cert.margin - cert.m_lo).max())
    if label == "spacing":
        rs = required_spacing(df)
        write_table(rs, out, "table_required_spacing",
                    ["vessel", "off_L", "width_B", "q", "Uc_U", "D_q", "flag", "law", "law2", "GB", "chi_still_deg", "heldout"])
        fig_spacing_heatmap(df, out)
        st = fig_crab(df, out)
        if st:
            res["crab"] = {k: st[k] for k in ("n", "r2", "rmse", "max_abs", "mean")}
        for q in (0.9, 0.95):
            fig_required_spacing(rs, out, q=q)
        ref = rs[np.isclose(rs.q, 0.9) & np.isclose(rs.off_L, 0.5) & np.isclose(rs.width_B, 4.0)]
        res["gb_compare"] = {}
        for v, h in ref.groupby("vessel"):
            st0 = h[np.isclose(h.Uc_U, 0.0)]
            hi = h[h.Uc_U > 0].sort_values("Uc_U")
            if len(st0):
                d = dict(Dq_still=float(st0.D_q.iloc[0]), GB_still=float(st0.GB.iloc[0]),
                         tau_q=float(st0.tau_q.iloc[0]))
                if len(hi):
                    d.update(Uc_max=float(hi.Uc_U.iloc[-1]), Dq_max=float(hi.D_q.iloc[-1]), GB_max=float(hi.GB.iloc[-1]))
                res["gb_compare"][v] = d
        reg = fig_law_regime(rs, out)
        if reg is not None and len(reg):
            lo, hi = reg[reg.K < 1.0], reg[reg.K >= 1.0]
            res["law_regime"] = dict(n_lowK=len(lo), n_highK=len(hi),
                                     err_lowK=float((-lo.law_err).abs().mean()) if len(lo) else None,
                                     err_highK=float((-hi.law_err).mean()) if len(hi) else None)
        dn = rs[(rs.flag == "eq") & (rs.Uc_U > 0) & np.isfinite(rs.law) & np.isfinite(rs.law2)]
        for name, part in (("derivation", dn[~dn.heldout]), ("heldout", dn[dn.heldout])):
            if len(part):
                res[f"laws_{name}"] = {v: dict(n=len(h), law=float(h.law_err.abs().mean()),
                                               law2=float(h.law2_err.abs().mean()),
                                               law_max=float(h.law_err.abs().max()),
                                               law2_max=float(h.law2_err.abs().max()))
                                       for v, h in part.groupby("vessel")}
        ok = rs[(rs.flag == "eq") & np.isfinite(rs.law)]
        if len(ok):
            res["law_abs_err_L"] = dict(mean=float(ok.law_err.abs().mean()), max=float(ok.law_err.abs().max()))
            res["law_by_vessel"] = {v: float(h.law_err.abs().mean()) for v, h in ok.groupby("vessel")}
    else:   # cross-flow change at bridge 2 with aligned spans
        fig_crossflow(df, out)
        st = crab_stats(df)
        if st:
            res["crab"] = {k: st[k] for k in ("n", "r2", "rmse", "max_abs", "mean")}
    return res


def fig_crossflow(df, out):
    import matplotlib.pyplot as plt
    ves = [v for v in ("gms", "kvlcc2") if v in set(df.vessel)]
    if not ves:
        return
    fig, axs = plt.subplots(len(ves), 2, figsize=(fs.DOUBLE_IN, 2.3 * len(ves)), squeeze=False, sharex=True)
    for r_, v in enumerate(ves):
        for c_, sgn in enumerate((1, -1)):
            ax = axs[r_][c_]
            g = df[(df.vessel == v) & (np.sign(df.Uc_U) == sgn)]
            for i, ang in enumerate(sorted(g.xflow2.unique())[:3]):
                for ls, wid in (("-", 4.0), ((0, (2, 2)), 6.0)):
                    h = g[np.isclose(g.xflow2, ang) & np.isclose(g.width_B, wid)].sort_values("D_L")
                    if len(h):
                        ax.plot(h.D_L, h.ratio, color=fs.CAT[i], ls=ls, marker="o", ms=3, mec=fs.SURFACE, mew=0.6)
                        fs.end_label(ax, h.D_L.iloc[-1], h.ratio.iloc[-1], f"{ang:g} deg, W={wid:g}B")
            ax.set_ylim(0, 1.05)
            ax.set_title(f"{'GMS' if v == 'gms' else 'KVLCC2'}, {'downbound' if sgn > 0 else 'upbound'}"
                         f" $|U_c|/U$ = {abs(g.Uc_U.iloc[0]) if len(g) else 0:g}", color=fs.INK)
            ax.set_ylabel("$m^*/m_0$")
            if r_ == len(ves) - 1:
                ax.set_xlabel("bridge spacing $D/L$ (aligned spans)")
    savefig(fig, out, "fig_crossflow")


# ----------------------------------------------------------------------------- E2 look-ahead
def lookahead_frame(recs):
    rows = []
    for r in recs:
        c, o = r["case"], r["result"]
        n = o.get("nominal") or {}
        mc = [m for m in o.get("mc", []) if "min_clearance" in m]
        nav = str(c.get("nav"))
        rows.append(dict(vessel=c["vessel"], Uc_U=float(c["Uc_U"]), nav=nav, H_L=o.get("H_L"),
                         T=float(nav[1:]) if nav.startswith("T") else np.nan,
                         Hd=float(nav[1:]) if (nav.startswith("L") and nav != "Linf") else np.nan,
                         clr=n.get("min_clearance"), contact=n.get("contact"), plan_margin=o.get("plan_margin"),
                         mc_fail=float(np.mean([m.get("failure", False) for m in mc])) if mc else np.nan,
                         mc_med=float(np.median([m["min_clearance"] for m in mc])) if mc else np.nan,
                         n_replans=(n.get("rh") or {}).get("n_replans"),
                         first_neg_s=(n.get("rh") or {}).get("first_neg_s")))
    df = pd.DataFrame(rows)
    if len(df):
        # reference: the receding-horizon navigator with the whole passage in view (Linf), which
        # differs from the others only in the look-ahead; FULL (plan once) if Linf is missing
        ref = {}
        for name in ("FULL", "Linf"):
            for r in df[df.nav == name].itertuples():
                ref[(r.vessel, r.Uc_U)] = r.clr
        df["ref_nav"] = ["Linf" if ((r.vessel, r.Uc_U) in set(df[df.nav == "Linf"][["vessel", "Uc_U"]]
                                                              .itertuples(index=False, name=None))) else "FULL"
                         for r in df.itertuples()]
        df["ratio"] = [r.clr / ref.get((r.vessel, r.Uc_U), np.nan) if r.clr is not None else np.nan
                       for r in df.itertuples()]
    return df


def analyse_lookahead(recs, out):
    import matplotlib.pyplot as plt
    df = lookahead_frame(recs)
    if not len(df):
        return {}
    df.to_csv(out / "lookahead_cases.csv", index=False)
    ves = [v for v in ("gms", "kvlcc2") if v in set(df.vessel)]
    show = [u for u in (0.0, 0.4, 0.8) if u in set(df.Uc_U)]
    fig, axs = plt.subplots(2, len(ves), figsize=(fs.DOUBLE_IN, 4.6), squeeze=False)
    for k, v in enumerate(ves):
        for row, (col, xlab) in enumerate((("Hd", "distance horizon $H/L$"), ("T", "time horizon $T_h$ [s]"))):
            ax = axs[row][k]
            for i, u in enumerate(show):
                h = df[(df.vessel == v) & np.isclose(df.Uc_U, u) & df[col].notna()].sort_values(col)
                if len(h):
                    ax.plot(h[col], h.ratio.clip(lower=0), "o-", color=fs.CAT[i], ms=3.5, mec=fs.SURFACE, mew=0.8)
                    fs.end_label(ax, h[col].iloc[-1], h.ratio.clip(lower=0).iloc[-1], f"$U_c/U$={u:+.1f}")
            ax.axhline(1.0, color=fs.INK2, lw=1.0, ls=(0, (6, 4)))
            ax.set_ylim(-0.05, 1.15)
            ax.set_xlabel(xlab)
            ax.set_ylabel("clearance / full-look-ahead clearance")
            ax.set_title(("GMS" if v == "gms" else "KVLCC2") + (", distance horizon" if row == 0 else ", time horizon"),
                         color=fs.INK)
    savefig(fig, out, "fig_lookahead")
    # required look-ahead for 90 % of the full-horizon clearance (nominal runs)
    rows = []
    for (v, u), g in df[~df.nav.isin(["FULL", "Linf"])].groupby(["vessel", "Uc_U"]):
        for col in ("Hd", "T"):
            h = g[g[col].notna()].sort_values(col)
            okh = h[h.ratio >= 0.9]
            rows.append(dict(vessel=v, Uc_U=u, kind="distance [L]" if col == "Hd" else "time [s]",
                             required=float(okh[col].iloc[0]) if len(okh) else np.nan,
                             tested_max=float(h[col].max()) if len(h) else np.nan))
    tab = pd.DataFrame(rows)
    write_table(tab, out, "table_lookahead")
    return dict(n=len(df), contacts=int(df.contact.fillna(False).sum()))


# ----------------------------------------------------------------------------- E3 site
def analyse_site(recs, out):
    rows, brows = [], []
    for r in recs:
        c, o = r["case"], r["result"]
        n = o.get("nominal") or {}
        mc = [m for m in o.get("mc", []) if "min_clearance" in m]
        p = o.get("plan") or {}
        rows.append(dict(survey=str(c["survey"]), scale=float(c["scale"]), direction=int(c["direction"]), nav=o["nav"],
                         Ug_mean=o.get("Ug_mean"), H_L=o.get("H_L"), clr=n.get("min_clearance"),
                         contact=n.get("contact"), grounding=n.get("grounding"), plan_margin=p.get("margin"),
                         m_lo=p.get("m_lo"), mc_n=len(mc),
                         mc_fail=float(np.mean([m.get("failure", False) for m in mc])) if mc else np.nan,
                         mc_p05=float(np.percentile([m["min_clearance"] for m in mc], 5)) if mc else np.nan,
                         mc_med=float(np.median([m["min_clearance"] for m in mc])) if mc else np.nan))
        for b in o.get("bridges", []) or []:
            brows.append(dict(survey=str(c["survey"]), scale=float(c["scale"]), direction=int(c["direction"]),
                              bridge=b["bridge"], width=b["width"], Uc=b["Uc"], Vx=b["Vx"], chi=b["chi_deg"],
                              skew=b["skew_deg"], pred=b["crab"]["pred"], drift=b["crab"]["drift"],
                              rep=b["crab"]["repositioning"], stat=b["crab"]["static"], n_off=b["n_off"]))
    df, bd = pd.DataFrame(rows), pd.DataFrame(brows)
    if len(df):
        write_table(df.sort_values(["direction", "survey", "scale", "nav"]), out, "table_site")
    res = dict(n=len(df))
    if len(bd):
        write_table(bd, out, "table_site_bridges")
        err = bd["skew"] - bd["pred"]
        res["crab"] = dict(n=len(bd), rmse=float(np.sqrt(np.mean(err ** 2))), max_abs=float(err.abs().max()))
    return res




def crab_truncation(chi_max_deg=20.0, eps=(-0.6, 0.8), eta_max=0.15):
    """Largest error of the first-order crab decomposition (eq. crab) on a dense grid of
    alpha, U_c/U and V_x/U with |chi| <= chi_max (beta_w exact): with and without cross-flow."""
    res = []
    for em in (eta_max, 0.0):
        worst = 0.0
        etas = np.linspace(-em, em, 7) if em else [0.0]
        for ep in np.linspace(eps[0], eps[1], 29):
            for et in etas:
                a = np.radians(np.linspace(-35, 35, 281))
                chi = np.arctan2(np.sin(a) + et, np.cos(a) + ep)
                ok = np.abs(np.degrees(chi)) <= chi_max_deg
                err = np.abs(np.degrees((a - chi) - (ep * chi - et)))[ok]
                if err.size:
                    worst = max(worst, float(err.max()))
        res.append(worst)
    return res

# ----------------------------------------------------------------------------- LaTeX macros
def write_macros(report, out, tS_dir, label, sources):
    """results_macros.tex: every number the manuscript quotes, with its provenance in the header."""
    import time as _time
    M = {}
    for ves, pre in (("gms", "GMS"), ("kvlcc2", "KV")):
        f = Path(tS_dir) / f"tS_{ves}.json"
        if f.exists():
            d = json.loads(f.read_text())
            st = d["steady"]
            M[f"{pre}R"] = f"{st['R']:.0f}"
            M[f"{pre}RL"] = f"{st['R'] / d['L']:.2f}"
            M[f"{pre}T"] = f"{st['T_nomoto']:.0f}"
            M[f"{pre}loss"] = f"{100 * (1 - st['U_ss'] / d['U0']):.0f}"
            M[f"{pre}rss"] = f"{math.degrees(abs(st['r_ss'])):.2f}"
            row = [r for r in d["rows"] if abs(r["dy_L"] - 0.5) < 1e-9]
            if row:
                M[f"{pre}tS"] = f"{row[0]['t_S']:.0f}"
    sp = report.get("spacing", {})
    if sp:
        M["NcasesSpacing"] = f"{sp.get('n', 0)}"
        if "certified_frac" in sp:
            M["CertPct"] = f"{100 * sp['certified_frac']:.1f}"
            M["CertGapMean"] = f"{sp['cert_gap_mean']:.2f}"
            M["CertGapMax"] = f"{sp['cert_gap_max']:.2f}"
        c = sp.get("crab")
        if c:
            M["CrabN"] = f"{c['n']}"
            M["CrabRsq"] = f"{c['r2']:.3f}"
            M["CrabRMSE"] = f"{c['rmse']:.2f}"
            M["CrabMax"] = f"{c['max_abs']:.2f}"
        for part, tag in (("laws_heldout", "Held"), ("laws_derivation", "Deriv")):
            for v, pre in (("gms", "GMS"), ("kvlcc2", "KV")):
                d = (sp.get(part) or {}).get(v)
                if d:
                    M[f"Law{tag}{pre}"] = f"{d['law']:.2f}"
                    M[f"HR{tag}{pre}"] = f"{d['law2']:.2f}"
                    M[f"N{tag}{pre}"] = f"{d['n']}"
        for v, pre in (("gms", "GMS"), ("kvlcc2", "KV")):
            d = (sp.get("gb_compare") or {}).get(v)
            if d:
                M[f"DqStill{pre}"] = f"{d['Dq_still']:.1f}"
                M[f"GBStill{pre}"] = f"{d['GB_still']:.1f}"
                M[f"TauQ{pre}"] = f"{d['tau_q']:.0f}"
                if "Dq_max" in d:
                    M[f"DqMax{pre}"] = f"{d['Dq_max']:.1f}"
                    M[f"UcMax{pre}"] = f"{d['Uc_max']:.1f}"
        lr = sp.get("law_regime", {})
        if lr.get("err_lowK") is not None:
            M["LawErrLowK"] = f"{lr['err_lowK']:.2f}"
            M["NLowK"] = f"{lr['n_lowK']}"
        if lr.get("err_highK") is not None:
            M["LawErrHighK"] = f"{lr['err_highK']:.2f}"
            M["NHighK"] = f"{lr['n_highK']}"
        lb = sp.get("law_by_vessel", {})
        if "gms" in lb:
            M["LawErrGMS"] = f"{lb['gms']:.2f}"
        if "kvlcc2" in lb:
            M["LawErrKV"] = f"{lb['kvlcc2']:.2f}"
    st = report.get("site", {})
    if st.get("crab"):
        M["SiteCrabN"] = f"{st['crab']['n']}"
        M["SiteCrabRMSE"] = f"{st['crab']['rmse']:.2f}"
        M["SiteCrabMax"] = f"{st['crab']['max_abs']:.2f}"
    xf = report.get("crossflow", {})
    if xf.get("crab"):
        M["XfCrabRMSE"] = f"{xf['crab']['rmse']:.2f}"
    tr = crab_truncation()
    M["CrabTruncMax"] = f"{tr[0]:.2f}"
    M["CrabTruncMaxAlong"] = f"{tr[1]:.2f}"
    needed = ["CrabTruncMax", "CrabTruncMaxAlong", "GMSrss", "KVrss", "GMSR", "GMSRL", "GMST", "GMSloss", "GMStS", "KVR", "KVRL", "KVT", "KVloss", "KVtS",
              "NcasesSpacing", "CertPct", "CertGapMean", "CertGapMax", "CrabN", "CrabRsq", "CrabRMSE",
              "CrabMax", "LawErrGMS", "LawErrKV", "LawErrLowK", "NLowK", "LawErrHighK", "NHighK", "LawHeldGMS", "HRHeldGMS", "NHeldGMS",
              "LawHeldKV", "HRHeldKV", "NHeldKV", "LawDerivGMS", "HRDerivGMS", "LawDerivKV", "HRDerivKV", "DqStillGMS", "GBStillGMS", "TauQGMS",
              "DqMaxGMS", "UcMaxGMS", "DqStillKV", "GBStillKV", "TauQKV", "DqMaxKV", "UcMaxKV", "SiteCrabN", "SiteCrabRMSE", "SiteCrabMax", "XfCrabRMSE"]
    lines = ["% results_macros.tex -- generated by experiments/v2/aggregate_v2.py; do not edit by hand",
             f"% generated {_time.strftime('%Y-%m-%d %H:%M')}; data: {label}",
             "% sources: " + "; ".join(f"{k}={v}" for k, v in sources.items())]
    for k in needed:
        v = M.get(k)
        lines.append(f"\\newcommand{{\\{k}}}{{{v if v is not None else '\\textbf{??}'}}}")
    (out / "results_macros.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return M

# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="results/v2")
    ap.add_argument("--out", default="results/v2/summary")
    ap.add_argument("--spacing-dir")
    ap.add_argument("--crossflow-dir")
    ap.add_argument("--lookahead-dir")
    ap.add_argument("--site-dir")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--tS-dir", default="results/v2")
    ap.add_argument("--label", default="full v2 suite")
    a = ap.parse_args()
    fs.setup()
    global TS_DIR
    TS_DIR = Path(a.tS_dir)
    root, out = Path(a.root), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    report, failed, loaded = {}, {}, 0
    for name, fn in (("spacing", lambda r: analyse_spacing(r, out, "spacing")),
                     ("crossflow", lambda r: analyse_spacing(r, out, "crossflow")),
                     ("lookahead", lambda r: analyse_lookahead(r, out)),
                     ("site", lambda r: analyse_site(r, out))):
        d = getattr(a, f"{name}_dir") or root / name
        recs, nfail = load(d)
        if recs is None:
            continue
        loaded += 1
        failed[name] = nfail
        report[name] = fn(recs)
        report[name]["failed_cases"] = nfail
        print(f"{name}: {len(recs)} ok, {nfail} failed -> {report[name]}")
    (out / "summary_v2.json").write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")
    srcs = {n: str(getattr(a, f"{n}_dir") or root / n) for n in ("spacing", "crossflow", "lookahead", "site")}
    write_macros(report, out, a.tS_dir, a.label, srcs)
    if a.check:
        if loaded == 0:
            print("CHECK FAILED: no v2 results found")
            return 1
        if any(failed.values()):
            print(f"CHECK FAILED: failed cases {failed}")
            return 1
        print("CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
