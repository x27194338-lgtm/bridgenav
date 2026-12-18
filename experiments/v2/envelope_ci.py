"""Uncertainty of the empirical operating envelope (GMS, D = 3L, W = 4B).

The envelope of a navigator is the strongest following current Uc/U before its failure rate first
exceeds a level (1 % or 5 %), with linear interpolation between grid points (aggregate_info.sec_envelope).
Each grid point has 100 runs (RH-CE: 25), so the rate at a point is uncertain. This script draws
the failure probability at every grid point from its Jeffreys posterior Beta(f + 1/2, n - f + 1/2),
recomputes the crossing for each draw, and reports the 2.5/50/97.5 % points of the crossing and the
probability that RCP's crossing exceeds each other navigator's (draws independent across navigators).

A draw whose rate already exceeds the level at the first grid point (0.5 U) gets the crossing 0.5 U
(a conservative floor, since lower currents were not run); a draw that never exceeds it gets 0.95 U.

Input: results/v2/info_summary/C_envelope.csv (server results). Output: manuscript/evidence/envelope_ci.md.
Usage: python experiments/v2/envelope_ci.py [--draws 20000] [--seed 1]
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def crossing(u, r, level):
    if r[0] > level:
        return u[0]
    for i in range(1, len(u)):
        if r[i] > level:
            return u[i - 1] + (level - r[i - 1]) * (u[i] - u[i - 1]) / max(r[i] - r[i - 1], 1e-12)
    return u[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--csv", default=str(ROOT / "results/v2/info_summary/C_envelope.csv"))
    ap.add_argument("--out", default=str(ROOT / "manuscript/evidence/envelope_ci.md"))
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    t = pd.read_csv(a.csv)
    t = t[t.width_B == 4.0]
    draws, point = {}, {}
    for m, g in t.groupby("method"):
        g = g.sort_values("Uc_U")
        u, f, n = g.Uc_U.to_numpy(), g.fail.to_numpy(), g.n.to_numpy()
        P = rng.beta(f[None, :] + 0.5, n[None, :] - f[None, :] + 0.5, size=(a.draws, len(u)))
        for lev in (0.01, 0.05):
            draws[m, lev] = np.array([crossing(u, p, lev) for p in P])
            point[m, lev] = crossing(u, f / n, lev)
        point[m, "n"] = f"{int(n.min())}" if n.min() == n.max() else f"{int(n.min())}-{int(n.max())}"
    methods = sorted({m for m, _ in draws})
    lines = ["# Operating envelope with uncertainty (GMS, D = 3L, W = 4B)", "",
             f"Jeffreys-posterior draws per grid point: {a.draws}, seed {a.seed}. Grid: "
             + ", ".join(f"{x:g}" for x in sorted(t.Uc_U.unique())) + " U.", "",
             "| method | runs per point | 1 %: point | 1 %: 95 % interval | P(RCP higher), 1 % | 5 %: point | 5 %: 95 % interval | P(RCP higher), 5 % |",
             "|---|---|---|---|---|---|---|---|"]
    for m in methods:
        row = [m, point[m, "n"]]
        for lev in (0.01, 0.05):
            d = draws[m, lev]
            lo, hi = np.percentile(d, [2.5, 97.5])
            pr = "–" if m == "RCP" else f"{np.mean(draws['RCP', lev] > d):.3f}"
            row += [f"{point[m, lev]:.3f}", f"[{lo:.3f}, {hi:.3f}]", pr]
        lines.append("| " + " | ".join(row) + " |")
    lines += ["", "Point values reproduce `C_envelope_crossings.csv` where the rate first exceeds the level inside the grid."]
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
