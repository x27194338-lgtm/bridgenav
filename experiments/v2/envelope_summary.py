"""Model-predicted operating envelope from the analytic sweep of info_value.py (GMS, D = 3L, following current).

For each design and current strength: the risk-calibrated margin and the linear-model contact probability,
for the nominal log and for the V2 log-bias truth (2 %, 1 deg); the envelope is the strongest current at which
the predicted contact probability stays below a level (1 % by default), interpolated linearly in Uc/U.

  python experiments/v2/envelope_summary.py --out results/v2_local/info
"""
import argparse
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

DESIGNS = [("V1", "none (V1)", "V1 (tracking)"), ("V1", "cur, H2 (LQG)", "LQG"), ("V1", "cur (POL)", "POL"),
           ("V1", "hist (HFB)", "HFB"), ("RCP", "cur (RCP joint)", "RCP"), ("RCP", "hist_b", "HIST-RCP"),
           ("RCP", "fus_b", "FUS-RCP")]


def envelope(u, p, level):
    """Largest Uc/U (linear interpolation) before p first exceeds `level`; nan if it already does at the start."""
    u, p = np.asarray(u), np.asarray(p)
    if p[0] > level:
        return float("nan")
    for i in range(1, len(u)):
        if p[i] > level:
            return float(u[i - 1] + (level - p[i - 1]) * (u[i] - u[i - 1]) / max(p[i] - p[i - 1], 1e-12))
    return float("inf")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2_local/info")
    ap.add_argument("--D", type=float, default=3.0)
    ap.add_argument("--level", type=float, default=0.01)
    a = ap.parse_args()
    rows = []
    for f in glob.glob(str(Path(a.out) / "info_*.json")):
        r = json.load(open(f))
        sc = r["scene"]
        if sc.get("vessel", "gms") != "gms" or sc["D_L"] != a.D or sc.get("width_B", 4.0) != 4.0 or sc["Uc_U"] <= 0:
            continue
        u = sc["Uc_U"]
        for plan, key, name in DESIGNS:
            pol = (r["plans"].get(plan) or {}).get("policies", {}).get(key)
            if not pol or "margin" not in pol:
                continue
            rows.append(dict(Uc_U=u, design=name, margin=pol["margin"], p=pol["p"], margin_bias=pol["margin_bias"],
                             p_bias=pol["p_bias"]))
    df = pd.DataFrame(rows).sort_values(["design", "Uc_U"])
    pd.set_option("display.width", 220)
    print("predicted contact probability (nominal log | log bias 2 %, 1 deg)")
    t = df.pivot_table(index="Uc_U", columns="design", values=["p", "p_bias"])
    print(t.round(3).to_string())
    print("\nrisk-calibrated margin (m), nominal log")
    print(df.pivot_table(index="Uc_U", columns="design", values="margin").round(2).to_string())
    env = []
    for name, g in df.groupby("design"):
        g = g.sort_values("Uc_U")
        env.append(dict(design=name, envelope=envelope(g.Uc_U, g.p, a.level),
                        envelope_bias=envelope(g.Uc_U, g.p_bias, a.level)))
    e = pd.DataFrame(env).set_index("design")
    print(f"\nenvelope: strongest following current Uc/U with predicted contact probability <= {a.level:.0%}")
    print(e.round(3).to_string())
    df.to_csv(Path(a.out) / f"envelope_D{a.D:g}.csv", index=False)
    e.to_csv(Path(a.out) / f"envelope_D{a.D:g}_summary.csv")


if __name__ == "__main__":
    main()
