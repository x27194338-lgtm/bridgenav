"""Example optimal passages (illustration of the crab mechanism).

GMS, Delta = 0.5 L, W = 4B, D = 2 L, for U_c/U = -0.4 (upbound), 0 (still water) and +0.6
(downbound): the executable (stage-2, minimum steering effort, margin >= m* - 0.5 m) plan of the v1 planner
(geo / geo_crab starts), drawn in the ground frame with the hull footprint every 15 m near the
bridges and the piers; the hull-track skew at each bridge axis is annotated. Deterministic and small (three NLP solves).

Usage: python experiments/v2/fig_passages.py --out results/v2/summary
"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))
import figstyle as fs  # noqa: E402
from run_spacing import build_case  # noqa: E402
from bridgenav.v2tools import plan_joint_v2, gate_kinematics  # noqa: E402

CASES = [(-0.3, "upbound, $U_c/U=-0.3$"), (0.0, "still water"), (0.6, "downbound, $U_c/U=+0.6$")]


def hull(cx, cy, psi, L, B):
    c, s = math.cos(psi), math.sin(psi)
    p = np.array([[L / 2, B / 2], [-L / 2, B / 2], [-L / 2, -B / 2], [L / 2, -B / 2], [L / 2, B / 2]])
    return cx + c * p[:, 0] - s * p[:, 1], cy + s * p[:, 0] + c * p[:, 1]


def main():
    import matplotlib.pyplot as plt
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2/summary")
    ap.add_argument("--D", type=float, default=2.0)
    a = ap.parse_args()
    fs.setup()
    fig, axs = plt.subplots(len(CASES), 1, figsize=(fs.DOUBLE_IN, 1.45 * len(CASES) + 0.4), sharex=True)
    for ax, (uc, label) in zip(axs, CASES):
        c = dict(vessel="gms", D_L=a.D, off_L=0.5, width_B=4.0, Uc_U=uc, approach_L=6.0, exit_L=4.0,
                 pier_lat=12.0, pier_long=25.0)
        sc, x0, meta = build_case(c)
        pl, b1, plan, info = plan_joint_v2(sc, x0)
        L, B = meta["L"], meta["B"]
        s1, s2 = meta["s_b1"], meta["s_b2"]
        for P in sc.piers:
            P = np.asarray(P)
            if abs(P[:, 0].mean() - s1) < 60 or abs(P[:, 0].mean() - s2) < 60:
                if np.abs(P[:, 1]).min() < 120:
                    ax.fill(P[:, 0] - s1, P[:, 1], color=fs.INK, lw=0)
        P2 = plan if plan is not None else b1
        X, s = P2.X, P2.s
        ax.plot(s - s1, X[:, 0], color=fs.CAT[0], lw=1.0)
        for k in range(len(s)):
            if s1 - 0.6 * L <= s[k] <= s2 + 1.2 * L:
                hx, hy = hull(s[k], X[k, 0], X[k, 1], L, B)
                near = min(abs(s[k] - s1), abs(s[k] - s2)) < 0.6 * L
                ax.plot(hx - s1, hy, color=fs.CAT[1] if near else fs.BLUE[300], lw=0.5 if near else 0.35)
        txt = []
        for g, (sg, nc) in (("1", (s1, 0.0)), ("2", (s2, meta["off"]))):
            k = gate_kinematics(P2, sg, nc)
            txt.append(rf"bridge {g}: $\chi$={k['chi_deg']:.1f}$^\circ$, skew {k['skew_deg']:.1f}$^\circ$")
        ax.set_title(f"{label}: optimal margin {info['margin']:.1f} m of {0.5 * (meta['width'] - B):.2f} m"
                     f" (drawn plan {P2.margin:.1f} m)", loc="left", fontsize=7.5, color=fs.INK)
        ax.text(0.99, 0.04, "; ".join(txt), transform=ax.transAxes, ha="right", va="bottom", fontsize=7,
                color=fs.INK, bbox=dict(fc=fs.SURFACE, ec="none", pad=1.5, alpha=0.9))
        ax.set_aspect("equal")
        ax.set_xlim(-0.6 * L, a.D * L + 1.2 * L)     # the passage; the approach is not shown
        ax.set_ylim(-45, meta["off"] + 45)
        ax.set_ylabel("lateral [m]")
        ax.grid(False)
    axs[-1].set_xlabel("distance from bridge 1 [m]")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig_passages.{ext}")
    print("wrote", out / "fig_passages.pdf")


if __name__ == "__main__":
    main()
