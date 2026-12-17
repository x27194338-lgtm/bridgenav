"""Where the clearance variance at the piers comes from, per error component and per design (analytic).

The calibrated current error is a sum of independent parts: a speed scale of the whole flow (discharge),
a rotation of the whole flow (direction), and a short-range field (along- and cross-channel components),
so the covariance C of the stacked error is the sum of their covariances and the variance of every
hull-pier clearance item splits exactly into component contributions (plus measurement and position/
heading sensor noise). For the binding items of each design (the items within 0.5 m of the worst
risk-calibrated clearance), this script reports the standard deviation and the share of each component:
the share of the coherent part (scale + direction) for tracking alone and how much of it each kind of
feedback removes. Uses the plans cached by info_value.py (same --out).

  python experiments/v2/mechanism_decomp.py --out results/v2_local/info
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

from info_value import parse_scenes, scene_case  # noqa: E402


def components(em):
    from bridgenav.stochlin import CurrentErrorModel
    base = dict(kind=em.kind, ell_s=em.ell_s, ell_n=em.ell_n, ell=em.ell)
    return {
        "scale": CurrentErrorModel(sd_scale=em.sd_scale, sd_dir_deg=0.0, sd_t=0.0, sd_n=0.0, sd_field=0.0, **base),
        "direction": CurrentErrorModel(sd_scale=0.0, sd_dir_deg=em.sd_dir_deg, sd_t=0.0, sd_n=0.0, sd_field=0.0, **base),
        "field_along": CurrentErrorModel(sd_scale=0.0, sd_dir_deg=0.0, sd_t=em.sd_t, sd_n=0.0, sd_field=0.0, **base),
        "field_cross": CurrentErrorModel(sd_scale=0.0, sd_dir_deg=0.0, sd_t=0.0, sd_n=em.sd_n, sd_field=0.0, **base),
    }


def decompose(vessel, D_L, Uc_U, width_B, out):
    import run_rcp_bench as rb
    from run_spacing import build_case
    from bridgenav import stochlin as sl
    from bridgenav import infoset as ins
    c = scene_case(D_L, Uc_U, "V1", vessel=vessel, width_B=width_B)
    sc, x0, meta = build_case(c)
    _, u_plan = rb.merged_unc(c)
    ua = rb.resolve_unc(u_plan, abs(float(meta["Uc"])))
    em = rb.error_model(ua)
    eta = rb.eta_of(c)
    recs = {m: rb.get_plan(dict(c, method=m), sc, x0, out, ua)[0] for m in ("V1", "LQG", "POL", "HFB", "RCP")}
    comps = components(em)
    out_rows = []
    for plan_name, base, designs in (("V1", recs["V1"], (("V1 (tracking)", None, "cur"), ("LQG", recs["LQG"]["L"], "cur"),
                                                          ("POL", recs["POL"].get("L"), "cur"), ("HFB", recs["HFB"].get("L"), "hist"))),
                                     ("RCP", recs["RCP"], (("RCP plan, tracking", None, "cur"), ("RCP", recs["RCP"]["L"], "cur")))):
        if base.get("X") is None:
            continue
        pl, plan = rb.plan_objects(base, sc, float(c["ds"]))
        lm = sl.linearize(pl, plan)
        cs = sl.clearance_sensitivities(pl, plan)
        K, _ = sl.tracker_gains(pl, plan, lm)
        T0, U0, Sn, Su = ins.augmented_maps(lm, plan, K, rb.NOISE)
        args = dict(P=lm.P, Vnom=lm.Vnom, S=lm.s, Nn=plan.X[:, 0], theta=lm.theta)
        C = em.cov(lm.P, lm.Vnom, S=lm.s, Nn=plan.X[:, 0], theta=lm.theta)
        Cc = {k: m.cov(args["P"], args["Vnom"], S=args["S"], Nn=args["Nn"], theta=args["theta"]) for k, m in comps.items()}
        assert np.allclose(sum(Cc.values()), C, atol=1e-10 * max(1.0, np.abs(C).max()))
        nw = C.shape[0]
        meas = {"cur": ins.current_rows(plan, nw, eta),
                "hist": ins.history_rows(plan, T0, Sn, rb.NOISE, floor=rb.HFB_FLOOR * np.array(rb.HFB_FLOOR_SD))}
        c0, a, beta, s = ins.item_affine(lm, K, cs, T0, Sn)
        for name, L, mk in designs:
            if L is None and name not in ("V1 (tracking)", "RCP plan, tracking"):
                continue
            H, Nv, _ = meas[mk]
            BL = np.zeros((len(c0), H.shape[0])) if L is None else beta @ L
            Yw = (a + BL @ H)[:, :nw]
            parts = {k: np.einsum("ij,jk,ik->i", Yw, Ck, Yw) for k, Ck in Cc.items()}
            parts["measurement noise"] = np.sum(BL ** 2 * Nv, axis=1)
            parts["position/heading noise"] = s ** 2
            var = sum(parts.values())
            sig = np.sqrt(var)
            score = c0 - 2.0 * sig
            sel = np.where(score <= score.min() + 0.5)[0]
            row = dict(scene=f"{vessel} D{D_L:g} {Uc_U:+.2f} W{width_B:g}", plan=plan_name, design=name, margin=float(score.min()),
                       sd_binding=float(np.mean(sig[sel])), c0_binding=float(np.mean(c0[sel])))
            for k, v in parts.items():
                row["share " + k] = float(np.mean(v[sel] / var[sel]))
            row["share coherent"] = row["share scale"] + row["share direction"]
            row["sd coherent"] = float(np.mean(np.sqrt(parts["scale"][sel] + parts["direction"][sel])))
            row["sd field"] = float(np.mean(np.sqrt(parts["field_along"][sel] + parts["field_cross"][sel])))
            out_rows.append(row)
    return out_rows


def main():
    import pandas as pd
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2_local/info")
    ap.add_argument("--scenes", default=None)
    ap.add_argument("--set", default=None, choices=("bench", "envelope"))
    a = ap.parse_args()
    rows = []
    for v, d, u, w in parse_scenes(a.set or a.scenes):
        try:
            rows += decompose(v, d, u, w, a.out)
        except Exception as e:  # noqa: BLE001  (a scene without a plan: reported, not fatal)
            print(f"skip {v} D{d:g} {u:+.2f} W{w:g}: {repr(e)[:120]}")
    df = pd.DataFrame(rows)
    df.to_csv(Path(a.out) / "mechanism_decomp.csv", index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    cols = ["scene", "plan", "design", "margin", "c0_binding", "sd_binding", "sd coherent", "sd field", "share coherent",
            "share scale", "share direction", "share field_along", "share field_cross", "share measurement noise",
            "share position/heading noise"]
    print(df[cols].round(3).to_string(index=False))
    with open(Path(a.out) / "mechanism_decomp.json", "w") as f:
        json.dump(rows, f, indent=1)


if __name__ == "__main__":
    main()
