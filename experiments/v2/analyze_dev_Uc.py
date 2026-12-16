"""Analyse results/v2/dev_sweep_Uc_*.json: margin vs U_c/U per spacing, and the crab decomposition
beta_g ~= beta_w + (U_c/U) chi tested at the gate crossings.

Usage: python experiments/v2/analyze_dev_Uc.py results/v2/dev_sweep_Uc_gms.json [--fig out.png]
"""
import argparse
import json
import math

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json")
    ap.add_argument("--U", type=float, default=2.777)
    ap.add_argument("--fig", default=None)
    a = ap.parse_args()
    raw = ([json.loads(x) for x in open(a.json)] if a.json.endswith(".jsonl") else json.load(open(a.json)))
    R = [r for r in raw if r.get("margin") is not None]
    U = a.U
    Ds = sorted({r["case"]["D_L"] for r in R})
    print("margin vs U_c (rows: D/L)")
    ucs = sorted({r["case"]["Vc"] * r["case"]["direction"] for r in R})
    print("D/L  " + " ".join(f"{u:+6.1f}" for u in ucs))
    for D in Ds:
        row = {r["case"]["Vc"] * r["case"]["direction"]: r["margin"] for r in R if r["case"]["D_L"] == D}
        print(f"{D:3.1f}  " + " ".join(f"{row.get(u, float('nan')):6.2f}" for u in ucs))
    # crab decomposition at the gates
    pred, obs = [], []
    print("\ncrab decomposition at gate crossings: skew observed vs beta_w + (Uc/U) chi")
    for r in sorted(R, key=lambda r: (r["case"]["D_L"], r["case"]["Vc"] * r["case"]["direction"])):
        uc = r["case"]["Vc"] * r["case"]["direction"]
        for g in ("gate1", "gate2"):
            k = r.get(g)
            if not k:
                continue
            p = k["drift_w_deg"] + (uc / U) * k["chi_deg"]
            # exact (not small-angle) relation for the ground course of the water velocity direction
            alpha = math.radians(k["psi_deg"] - k["drift_w_deg"])
            Uw = k["u"] / max(math.cos(math.radians(k["drift_w_deg"])), 1e-6)
            chi_exact = math.degrees(math.atan2(Uw * math.sin(alpha), Uw * math.cos(alpha) + uc))
            pred.append(p)
            obs.append(k["skew_deg"])
            print(f"D={r['case']['D_L']:.1f} Uc={uc:+.1f} {g}: chi={k['chi_deg']:6.2f} psi={k['psi_deg']:6.2f} "
                  f"skew={k['skew_deg']:6.2f} pred={p:6.2f} drift_w={k['drift_w_deg']:6.2f} "
                  f"chi_from_kinematics={chi_exact:6.2f} off={k['n_off']:6.1f} r={k['r_deg_s']:5.2f}")
    pred, obs = np.array(pred), np.array(obs)
    if len(pred):
        err = obs - pred
        print(f"\nskew prediction error: mean {err.mean():+.3f} deg, max |err| {np.abs(err).max():.3f} deg, "
              f"corr {np.corrcoef(pred, obs)[0, 1]:.4f}")
    if a.fig:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))
        for D in Ds:
            pts = sorted((r["case"]["Vc"] * r["case"]["direction"] / U, r["margin"]) for r in R
                         if r["case"]["D_L"] == D)
            ax[0].plot(*zip(*pts), "o-", label=f"D = {D:g} L")
        ax[0].set_xlabel("U_c / U  (> 0: downbound)")
        ax[0].set_ylabel("optimal margin m* [m]")
        ax[0].legend()
        ax[1].plot(pred, obs, ".")
        lim = [min(pred.min(), obs.min()), max(pred.max(), obs.max())]
        ax[1].plot(lim, lim, "k--", lw=0.8)
        ax[1].set_xlabel("predicted skew beta_w + (U_c/U) chi [deg]")
        ax[1].set_ylabel("observed skew psi - chi [deg]")
        fig.tight_layout()
        fig.savefig(a.fig, dpi=150)


if __name__ == "__main__":
    main()
