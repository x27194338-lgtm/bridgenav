"""Schematic figures: the synthetic two-bridge scene (fig_scene) and the theory figure (fig_theory).

fig_theory (a) is computed, not drawn by hand: an S-manoeuvre of the GMS model in still water
(open-loop rudder schedule) and the same manoeuvre in a uniform following current, obtained by
translating the still-water positions by V_c t (Proposition 1). (b) is the vector diagram of the
crab decomposition with the numbers of a representative downbound crossing.

Usage: python experiments/v2/fig_schematics.py --out results/v2/summary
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
from bridgenav.experiment import make_vessel  # noqa: E402


def rect(cx, cy, psi, L, B):
    c, s = math.cos(psi), math.sin(psi)
    pts = np.array([[L / 2, B / 2], [-L / 2, B / 2], [-L / 2, -B / 2], [L / 2, -B / 2], [L / 2, B / 2]])
    return cx + c * pts[:, 0] - s * pts[:, 1], cy + s * pts[:, 0] + c * pts[:, 1]


def simulate_s_turn(v, T=330.0, dt=0.5):
    """Still-water lane change: heading autopilot (v1 HeadingPID) to +12 deg for 80 s, then back
    to 0; rudder limited to 20 deg and to the rate limit. Returns times and states."""
    from bridgenav.sim import HeadingPID
    ap = HeadingPID(kp=2.0, ki=0.0, kd=20.0, delta_max=math.radians(20.0), dt=dt)
    X = np.array([0.0, 0.0, 0.0, v.U0, 0.0, 0.0, 0.0])   # x, y, psi, u, v, r, delta
    out = [X.copy()]
    rate = v.delta_rate_max
    for k in range(int(T / dt)):
        t = k * dt
        ref = math.radians(12.0) if 20.0 <= t < 100.0 else 0.0
        tgt = ap(ref, X[2], X[5])

        def g(Z):
            x, y, psi, u, vv, r, d = Z
            ud, vd, rd = v.acc(u, vv, r, d, (0.0, 0.0), depth=v.depth)
            dd = float(np.clip((tgt - d) / dt, -rate, rate))
            return np.array([u * math.cos(psi) - vv * math.sin(psi), u * math.sin(psi) + vv * math.cos(psi), r,
                             ud, vd, rd, dd])
        k1 = g(X); k2 = g(X + dt / 2 * k1); k3 = g(X + dt / 2 * k2); k4 = g(X + dt * k3)
        X = X + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        out.append(X.copy())
    return np.arange(len(out)) * dt, np.array(out)


def fig_theory(out):
    import matplotlib.pyplot as plt
    v = make_vessel({"vessel": "gms"})
    t, X = simulate_s_turn(v)
    Uc = 1.0
    fig, axs = plt.subplots(1, 2, figsize=(fs.DOUBLE_IN, 2.9), gridspec_kw=dict(width_ratios=[1.6, 1]))
    ax = axs[0]
    xs, ys = X[:, 0], X[:, 1]
    xg = xs + Uc * t
    ax.plot(xs, ys, color=fs.CAT[0], lw=fs.LW)
    ax.plot(xg, ys, color=fs.CAT[1], lw=fs.LW)
    for k in range(0, len(t), 120):      # every 60 s: same lateral position, shifted by U_c t
        ax.plot([xs[k], xg[k]], [ys[k], ys[k]], color=fs.AXIS, lw=0.6, zorder=1)
        ax.plot(xs[k], ys[k], "o", color=fs.CAT[0], ms=3.2, mec=fs.SURFACE, mew=0.7)
        ax.plot(xg[k], ys[k], "o", color=fs.CAT[1], ms=3.2, mec=fs.SURFACE, mew=0.7)
    fs.end_label(ax, xs[-1], ys[-1], f"still water: {xs[-1]:.0f} m", dy=7)
    fs.end_label(ax, xg[-1], ys[-1], f"downbound, $U_c$ = +{Uc:g} m/s: {xg[-1]:.0f} m", dy=-7)
    ax.set_xlabel("along channel [m]")
    ax.set_ylabel("lateral [m] (exaggerated)")
    ax.set_title(f"(a) one manoeuvre, {t[-1]:.0f} s, {ys[-1]:.0f} m lateral shift (dots every 60 s)",
                 color=fs.INK, fontsize=7)
    ax.set_xlim(-40, xg[-1] + 520)
    ax.set_ylim(-10, max(ys) + 25)
    # (b) crab vector diagram (velocity triangle) for a representative downbound crossing
    ax = axs[1]
    U, uc = 1.0, 0.6
    chi = math.radians(14.0)
    alpha = math.atan2(math.sin(chi) * (U * math.cos(chi) + uc) / math.cos(chi), U)   # exact inverse below
    # solve tan(chi) = U sin(a) / (U cos(a) + uc) for a (no cross-flow, no drift)
    lo, hi = 0.0, math.radians(60.0)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if math.atan2(U * math.sin(mid), U * math.cos(mid) + uc) < chi:
            lo = mid
        else:
            hi = mid
    alpha = 0.5 * (lo + hi)
    psi = alpha
    wx, wy = U * math.cos(alpha), U * math.sin(alpha)
    gx, gy = wx + uc, wy
    sc = 1.0
    arrow = lambda a, b, c, lw: ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color=c, lw=lw,
                                                                                shrinkA=0, shrinkB=0))
    ax.plot([-0.05, 1.85], [0, 0], color=fs.AXIS, lw=0.8)
    ax.text(1.85, -0.04, "channel axis", fontsize=6.5, color=fs.INK2, ha="right", va="top")
    arrow((0, 0), (wx, wy), fs.CAT[0], 1.4)
    arrow((wx, wy), (gx, gy), fs.INK2, 1.2)
    arrow((0, 0), (gx, gy), fs.CAT[1], 1.4)
    ax.text(0.5 * wx - 0.06, 0.5 * wy + 0.05, "$U$", fontsize=7, color=fs.INK, ha="right")
    ax.text(wx + 0.5 * uc, wy + 0.03, "$U_c$", fontsize=7, color=fs.INK, ha="center", va="bottom")
    ax.text(0.72 * gx, 0.72 * gy - 0.05, "ground velocity", fontsize=6.5, color=fs.INK, ha="left", va="top")
    # hull at heading psi, drawn above the triangle
    hx, hy = rect(0.75, 0.62, psi, 1.1, 0.10)
    ax.plot(hx, hy, color=fs.INK, lw=0.8)
    tx = 0.75 + 0.75 * math.cos(chi)
    ax.plot([0.75 - 0.75 * math.cos(chi), tx], [0.62 - 0.75 * math.sin(chi), 0.62 + 0.75 * math.sin(chi)],
            color=fs.CAT[1], lw=0.8, ls=(0, (4, 3)))
    ax.text(0.75 + 0.62, 0.62 + 0.24, "hull, heading $\\psi$", fontsize=6.5, color=fs.INK)
    ax.text(0.75 + 0.66, 0.62 + 0.06, "track, course $\\chi$", fontsize=6.5, color=fs.INK)
    ax.set_title(r"(b) $U_c/U=0.6$, $\chi=14^\circ$: $\beta_g=\psi-\chi=%.1f^\circ$ (eq. 4: %.1f$^\circ$)"
                 % (math.degrees(psi - chi), math.degrees(chi) * uc / U), color=fs.INK, fontsize=7)
    ax.set_aspect("equal")
    ax.set_xlim(-0.1, 2.0)
    ax.set_ylim(-0.15, 1.05)
    ax.axis("off")
    fs_save(fig, out, "fig_theory")


def fig_scene(out):
    import matplotlib.pyplot as plt
    L, B = 105.0, 9.5
    W, D, off, p, pw = 4 * B, 3 * L, 0.5 * L, 25.0, 12.0
    fig, ax = plt.subplots(figsize=(fs.DOUBLE_IN, 1.9))
    for sb, nc in ((0.0, 0.0), (D, off)):
        for side in (-1, 1):
            y0 = nc + side * (W / 2 + pw / 2)
            ax.add_patch(plt.Rectangle((sb - p / 2, y0 - pw / 2), p, pw, color=fs.INK))
            ax.add_patch(plt.Rectangle((sb - 5, y0 + side * pw / 2 if side > 0 else y0 - pw / 2 - 60), 10, 60,
                                       color="#efefef", ec=fs.AXIS, lw=0.4))
    hx, hy = rect(-2.2 * L, -4.0, 0.0, L, B)
    ax.fill(hx, hy, color=fs.CAT[0], alpha=0.85, lw=0)
    ax.annotate("", xy=(-0.9 * L, 70), xytext=(-1.9 * L, 70), arrowprops=dict(arrowstyle="-|>", color=fs.INK2))
    ax.text(-1.4 * L, 76, r"current $U_c$ (downbound $>0$)", ha="center", fontsize=6.5, color=fs.INK2)
    ax.annotate("", xy=(D, -62), xytext=(0, -62), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=0.8))
    ax.text(D / 2, -58, r"spacing $D$", ha="center", va="bottom", fontsize=6.5)
    ax.annotate("", xy=(D + 40, off), xytext=(D + 40, 0), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=0.8))
    ax.text(D + 46, off / 2, r"offset $\Delta$", va="center", fontsize=6.5)
    ax.annotate("", xy=(-30, W / 2), xytext=(-30, -W / 2), arrowprops=dict(arrowstyle="<->", color=fs.INK, lw=0.8))
    ax.text(-36, 0, r"$W$", ha="right", va="center", fontsize=6.5)
    ax.text(-2.2 * L, -18, r"$L\times B$ hull", ha="center", va="top", fontsize=6.5)
    ax.text(0, 52, "bridge 1", ha="center", fontsize=6.5)
    ax.text(D, off + 52, "bridge 2", ha="center", fontsize=6.5)
    ax.set_aspect("equal")
    ax.set_xlim(-2.9 * L, D + 1.6 * L)
    ax.set_ylim(-75, 130)
    ax.axis("off")
    fs_save(fig, out, "fig_scene")


def fs_save(fig, out, name):
    import matplotlib.pyplot as plt
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"{name}.{ext}")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2/summary")
    a = ap.parse_args()
    fs.setup()
    out = Path(a.out)
    fig_scene(out)
    fig_theory(out)
    print("wrote", out / "fig_scene.pdf", out / "fig_theory.pdf")


if __name__ == "__main__":
    main()
