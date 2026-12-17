"""How RCP reduces the risk: plans, dispersion funnels, one perturbed passage and the policy kernel.

GMS, D = 3L, Delta = 0.5L, W = 4B, downbound U_c/U = +0.4 (synthetic benchmark scene). Computes the
v1 nominal plan (multistart NLP) and the RCP plan + policy (z = 2, blocks of two stations), then
  (a) the nominal lateral offset of both plans with the piers,
  (b) the standard deviation of the lateral offset along the passage predicted by the closed-form
      model: v1 plan with the tracker alone vs RCP plan with tracker + policy,
  (c) one perturbed passage (same current realisation and sensor noise) simulated with the full
      nonlinear model: lateral deviation from the respective plan, with the cross-channel current
      error along the track,
  (d) the policy kernel: rudder feedback per m/s of cross-channel current error, applied in the block
      before the second bridge, as a function of where the error was measured.
Writes fig_rcp_anatomy.pdf/png and fig_rcp_anatomy.json (numbers quoted in the text) to --out.
Deterministic and small (two plans, two simulations): runs locally in a few minutes.

Usage: python experiments/v2/fig_rcp_anatomy.py --out results/v2/rcp_summary [--seed 3]
"""
import argparse
import json
import math
import sys
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))
import figstyle as fs  # noqa: E402

import run_rcp_bench as rb  # noqa: E402   (calibrated error model UNC0, sensor noise NOISE)

NOISE = rb.NOISE


def lateral_sd(rp, res, Lam):
    """Closed-loop standard deviation of the lateral offset at every station (linear model)."""
    mp = res["maps"]
    T0, Psi, C, P, H, eta_q, Sn = mp["T0"], mp["Psi"], mp["C"], mp["P"], mp["H"], mp["eta_q"], mp["Sn"]
    a = T0[:, 0, :]                                     # (N+1, nw)
    beta = Psi[:, :, 0] @ H                             # (N+1, Q)
    if Lam is None:
        var = np.einsum("ij,jk,ik->i", a, C, a)
    else:
        BL = beta @ Lam
        Y = a + BL @ P
        var = np.einsum("ij,jk,ik->i", Y, C, Y) + np.sum((BL * eta_q) ** 2, axis=1)
    return np.sqrt(var + Sn[:, 0, 0])


def simulate_run(sc, ctrl, seed, ua):
    from bridgenav.closedloop import simulate
    from bridgenav.uncertainty import PerturbedCurrent
    rng = np.random.default_rng(seed)
    cur = PerturbedCurrent(sc.current, rng, **ua)
    if hasattr(ctrl, "bind_current"):
        ctrl.bind_current(cur, np.random.default_rng(seed + 7919))
    v = sc.vessel
    x0 = np.array([0.0, 0.0, float(sc.path.eval(sc.s0)[2]), v.U0, 0.0, 0.0, 0.0])
    px, py = sc.path.to_xy(sc.s0, 0.0)
    x0[0], x0[1] = float(np.ravel(px)[0]), float(np.ravel(py)[0])
    r = simulate(v, x0, ctrl, sc.piers, sc.path, (sc.s1 or sc.path.length) - 5.0, current=cur, T_max=6000.0,
                 dt=0.5, noise=NOISE, rng=rng, bank_left=sc.bank_left, bank_right=sc.bank_right)
    S, N = np.array([sc.path.project(p[0], p[1]) for p in r.X[:, :2]]).T
    wn = np.array([np.ravel(cur.velocity(x, y))[1] - np.ravel(sc.current.velocity(x, y))[1] for x, y in r.X[:, :2]])
    return dict(S=S, N=N, wn=wn, clr=float(r.min_clearance), contact=bool(r.contact))


def main():
    import matplotlib.pyplot as plt
    from run_spacing import build_case
    from bridgenav.v2tools import plan_joint_v2
    from bridgenav import stochlin as sl
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    from bridgenav.closedloop import PlanTracker
    from bridgenav.trackers import PolicyTracker
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2/rcp_summary")
    ap.add_argument("--uc", type=float, default=0.4)
    ap.add_argument("--seed", type=int, default=3)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    c = dict(vessel="gms", D_L=3.0, off_L=0.5, width_B=4.0, Uc_U=a.uc, approach_L=6.0, exit_L=4.0,
             pier_lat=12.0, pier_long=25.0)
    sc, x0, meta = build_case(c)
    s1, s2, L = meta["s_b1"], meta["s_b2"], meta["L"]
    ua = rb.resolve_unc(rb.UNC0, abs(meta["Uc"]))
    em = rb.error_model(ua)
    eta = 0.07 / math.sqrt(8.0)
    # v1 plan, risk under the tracker alone
    pl, b1, plan_v1, info = plan_joint_v2(sc, x0)
    rp0 = RiskCalibratedPlanner(sc, em, RCPConfig(z=2.0, policy=False, eta=eta, block=2), planner=pl)
    X1, d1 = plan_v1.X.copy(), plan_v1.X[:-1, 5].copy()
    mp1 = rp0._maps(X1, d1)
    res1 = dict(maps=mp1)
    sd1 = lateral_sd(rp0, res1, None)
    its1 = rp0.items(X1)
    sig1, *_ = rp0._sigma_items(its1, mp1, None)
    c01 = np.array([i["c0"] for i in its1])
    # LQG: the same v1 plan with the H2-optimal feedback on the measured current (station-wise policy)
    from bridgenav.policyopt import optimize_policy_h2
    rpb = RiskCalibratedPlanner(sc, em, RCPConfig(z=2.0, policy=False, eta=eta, block=1), planner=pl)
    mpb = rpb._maps(X1, d1)
    lq = optimize_policy_h2(mpb["lm"], mpb["K"], mpb["C"], mpb["T0"], eta=eta)
    L_lqg = lq["L"]
    Lam_lqg = np.vstack([L_lqg, np.zeros((1, L_lqg.shape[1]))])          # blocks of one station: Q = N + 1
    sd_lqg = lateral_sd(rpb, dict(maps=mpb), Lam_lqg)
    sig_lqg, *_ = rpb._sigma_items(its1, mpb, Lam_lqg)
    # RCP plan + policy
    rp = RiskCalibratedPlanner(sc, em, RCPConfig(z=2.0, policy=True, eta=eta, block=2, iters=10))
    res = rp.solve(x0)
    plan = res["plan"]
    sd2 = lateral_sd(rp, res, res["L"])
    c02 = np.array([i["c0"] for i in res["items"]])
    # prescient bound: the variance left even if every measurement were known in advance (kappa_i)
    from scipy.linalg import solve_triangular
    mpr = res["maps"]
    _, _, a2, _, sn2, _, _ = rp._sigma_items(res["items"], mpr, res["L"])
    Cz = mpr["P"] @ mpr["C"] @ mpr["P"].T + np.diag(mpr["eta_q"] ** 2)
    Rz = np.linalg.cholesky(Cz)
    at = solve_triangular(Rz, mpr["P"] @ mpr["C"] @ a2.T, lower=True).T
    kappa = np.maximum(np.einsum("ij,jk,ik->i", a2, mpr["C"], a2) - np.sum(at ** 2, axis=1), 0.0) + sn2
    prescient = float(np.min(c02 - 2.0 * np.sqrt(kappa)))
    # one perturbed passage, same seed for both
    seed = zlib.crc32(f"anatomy|{a.seed}".encode()) & 0x7FFFFFFF
    run1 = simulate_run(sc, PlanTracker(pl, plan_v1), seed, ua)
    run2 = simulate_run(sc, PolicyTracker(rp.pl, plan, rp.station_policy(res), sensor_sd=0.07, hold_rudder=True), seed, ua)
    run3 = simulate_run(sc, PolicyTracker(pl, plan_v1, L_lqg, sensor_sd=0.07, hold_rudder=False), seed, ua)
    # policy kernel: block before bridge 2, cross-channel component (y, path normal on a straight path)
    mp = res["maps"]
    b = rp.cfg.block
    k2 = int(round((s2 - 0.5 * L - plan.s[0]) / rp.cfg.ds))
    q2 = min(k2 // b, res["L"].shape[0] - 1)
    Lam = res["L"]
    s_blocks = plan.s[0] + rp.cfg.ds * (np.arange(Lam.shape[1] // 2) * b + 0.5 * (b - 1))
    kern = np.degrees(Lam[q2, 1::2])                 # deg of rudder per m/s of cross-channel error
    rec = dict(case=c, v1=dict(nominal_clearance=float(c01.min()), risk_margin=float(np.min(c01 - 2 * sig1)),
                               sd_n_bridge1=float(np.interp(s1, plan_v1.s, sd1)), sd_n_bridge2=float(np.interp(s2, plan_v1.s, sd1)),
                               run_clearance=run1["clr"], run_contact=run1["contact"]),
               lqg=dict(nominal_clearance=float(c01.min()), risk_margin=float(np.min(c01 - 2 * sig_lqg)),
                        sd_n_bridge1=float(np.interp(s1, plan_v1.s, sd_lqg)), sd_n_bridge2=float(np.interp(s2, plan_v1.s, sd_lqg)),
                        run_clearance=run3["clr"], run_contact=run3["contact"]),
               rcp=dict(nominal_clearance=float(c02.min()), risk_margin=float(plan.info["risk_margin"]),
                        sd_n_bridge1=float(np.interp(s1, plan.s, sd2)), sd_n_bridge2=float(np.interp(s2, plan.s, sd2)),
                        run_clearance=run2["clr"], run_contact=run2["contact"], cpu=res["cpu"],
                        max_rudder_sd_deg=float(plan.info["max_rudder_sd_deg"]), prescient_margin=prescient),
               unc=ua, seed=seed, policy_block=int(q2))
    (out / "fig_rcp_anatomy.json").write_text(json.dumps(rec, indent=1))
    # ------------------------------------------------------------------ figure
    fs.setup()
    fig, axs = plt.subplots(4, 1, figsize=(fs.DOUBLE_IN, 6.6), sharex=True,
                            gridspec_kw=dict(height_ratios=[1.25, 1.0, 1.15, 0.9]))
    xs = lambda s: (np.asarray(s) - s1) / L          # noqa: E731
    for ax in axs:
        for sb in (s1, s2):
            ax.axvline(xs(sb), color=fs.GRID, lw=3.0, zorder=0)
    ax = axs[0]
    for P in sc.piers:
        P = np.asarray(P)
        if np.abs(P[:, 1]).min() < 150:
            ax.fill(xs(P[:, 0]), P[:, 1], color=fs.INK, lw=0)
    ax.plot(xs(plan_v1.s), plan_v1.X[:, 0], color=fs.CAT[1], label="nominal max--min plan (v1)")
    ax.plot(xs(plan.s), plan.X[:, 0], color=fs.CAT[0], label="RCP plan")
    ax.set_ylabel("$n$ (m)")
    ax.set_ylim(-60, 120)
    ax.legend(loc="lower right", fontsize=6.5, ncol=2)          # free area below the second opening
    ax.set_title("(a) nominal plans and piers", loc="left", fontsize=8)
    ax = axs[1]
    ax.plot(xs(plan_v1.s), sd1, color=fs.CAT[1], label="V1: v1 plan, tracker")
    ax.plot(xs(plan_v1.s), sd_lqg, color=fs.CAT[2], label="LQG: v1 plan, tracker + H2 current feedback")
    ax.plot(xs(plan.s), sd2, color=fs.CAT[0], label="RCP: plan, tracker + risk-optimal current feedback")
    ax.set_ylabel("sd of $n$ (m)")
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper left", fontsize=6.0, ncol=1)
    ax.set_title("(b) closed-loop dispersion of the lateral offset (closed-form model)", loc="left", fontsize=8)
    ax = axs[2]
    def dev(run, pl_s, pl_n):
        return run["N"] - np.interp(run["S"], pl_s, pl_n)
    ax.plot(xs(run1["S"]), dev(run1, plan_v1.s, plan_v1.X[:, 0]), color=fs.CAT[1],
            label=f"v1 (min. clearance {run1['clr']:.1f} m)")
    ax.plot(xs(run2["S"]), dev(run2, plan.s, plan.X[:, 0]), color=fs.CAT[0],
            label=f"RCP (min. clearance {run2['clr']:.1f} m)")
    ax.axhline(0, color=fs.AXIS, lw=0.6)
    ax.set_ylabel("deviation (m)")
    ax.legend(loc="upper left", fontsize=6.5, ncol=2)
    ax.set_title("(c) one perturbed passage: lateral deviation from the plan", loc="left", fontsize=8)
    ax2 = ax.twinx()
    ax2.spines["right"].set_visible(True)
    ax2.plot(xs(run2["S"]), run2["wn"], color=fs.INK2, lw=0.8, ls=(0, (3, 2)))
    ax2.set_ylabel("cross-current\nerror (m/s)", color=fs.INK2, fontsize=7)
    ax2.grid(False)
    ax = axs[3]
    m = s_blocks < s2
    ax.bar(xs(s_blocks[m]), kern[m], width=0.8 * b * rp.cfg.ds / L, color=fs.CAT[0])
    ax.axhline(0, color=fs.AXIS, lw=0.6)
    ax.set_ylabel("deg per m/s")
    ax.set_xlabel("distance from the first bridge axis ($L$)")
    ax.set_title("(d) policy: rudder feedback before the second bridge per m/s of measured cross-current error",
                 loc="left", fontsize=8)
    ax.set_xlim(xs(s1 - 3.5 * L), xs(s2 + 1.5 * L))
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig_rcp_anatomy.{ext}")
    plt.close(fig)
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
