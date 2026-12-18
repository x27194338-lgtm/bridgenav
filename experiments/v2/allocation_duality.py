"""Where RCP's feedback advantage comes from: the risk-optimal policy as a dual-weighted H2 policy (analytic).

On a fixed plan, the risk-optimal causal policy of RCP solves (policyopt / infoset.design)

    max_M  t - reg |M|^2   s.t.  c0_i - z sigma_i(M) >= t   (clearance items),
                                 |delta0_k| + z_d sigma_dk(M) <= delta_max   (rudder reserve),

with every sigma a Euclidean norm of an affine function of the innovation-form policy M. Its KKT
conditions say that the optimum M* also minimises the weighted variance

    sum_i w_i sigma_i(M)^2 + sum_k v_k sigma_dk(M)^2 + reg |M|^2,
    w_i = u_i / (2 sigma_i*),  v_k = u'_k / (2 sigma_dk*),

where u_i, u'_k are the cone multipliers (sum_i u_i = z). So the risk-optimal policy is an H2 (LQG-type)
policy whose output weights sit on the binding hull-pier clearances and on the intervals where the rudder
reserve binds. The weights are the multipliers: they are not known before solving.

For each scene this script:
- re-solves the risk-optimal policy on RCP's plan and reads the multipliers;
- solves the dual-weighted H2 problem in closed form (least squares per measurement column) and compares it
  with the SOCP solution, which verifies the equivalence;
- compares risk margins, min_i (c0_i - z sigma_i) over ALL items, of policies that use the same plan and
  the same measurements:
  - the tracker alone;
  - LQG (H2 on the tracking state and rudder, uniform along the passage);
  - H2 with equal weights on all clearance items;
  - H2 with equal weights on the items the optimum makes binding;
  - the dual-weighted H2;
  - the risk-optimal policy.

  python experiments/v2/allocation_duality.py --out results/v2_local/info --scenes 3:0.8,3:0.4,3:-0.3,2:0.4,4:0.8
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

from info_value import parse_scenes, scene_case, scene_name  # noqa: E402

BUDGET = False
HISTORY = False


def risk_policy(beta, a, s, c0, Ca, H, Nv, st, U0, Gam, Su, delta0, N, sel, z, z_d, lag=1, reg=1e-4,
                delta_max=math.radians(35.0)):
    """The SOCP of policyopt.optimize_policy_meas, returning the cone multipliers as well."""
    import cvxpy as cp
    from scipy.linalg import solve_triangular
    m = H.shape[0]
    R = np.linalg.cholesky(H @ Ca @ H.T + np.diag(Nv) + 1e-10 * np.eye(m))

    def shifted(A0):
        At = solve_triangular(R, H @ Ca @ A0.T, lower=True).T
        cst = np.einsum("ij,jk,ik->i", A0, Ca, A0) - np.sum(At ** 2, axis=1)
        return At, np.maximum(cst, 0.0)
    mask = (np.asarray(st)[None, :] <= np.arange(N)[:, None] - lag).astype(float)
    M = cp.Variable((N, m))
    Mm = cp.multiply(mask, M)
    tt = cp.Variable()
    aR, ac = shifted(a)
    item_cons = []
    for i in sel:
        item_cons.append(cp.SOC((c0[i] - tt) / z, cp.hstack([aR[i] + beta[i] @ Mm, np.array([math.sqrt(s[i] ** 2 + ac[i])])])))
    U0R, uc = shifted(U0)
    rud_cons = []
    for k in range(N):
        cap = (delta_max - abs(float(delta0[k]))) / z_d
        rud_cons.append(cp.SOC(cp.Constant(max(cap, 1e-3)), cp.hstack([U0R[k] + Gam[k] @ Mm,
                                                                        np.array([math.sqrt(max(Su[k], 0.0) + uc[k])])])))
    prob = cp.Problem(cp.Maximize(tt - reg * cp.sum_squares(Mm)), item_cons + rud_cons)
    prob.solve(solver=cp.CLARABEL)
    Mv = mask * M.value

    def mult(con):
        d = con.dual_value
        return float(np.ravel(d[0] if isinstance(d, (list, tuple)) else d)[0])
    u = np.array([mult(c) for c in item_cons])
    ud = np.array([mult(c) for c in rud_cons])
    return dict(M=Mv, t=float(tt.value), u=u, ud=ud, R=R, mask=mask, aR=aR, ac=ac, U0R=U0R, uc=uc, status=prob.status)


def weighted_h2(beta, aR, ac, s, U0R, uc, Gam, Su, mask, w, v, reg=1e-4):
    """argmin_M sum_i w_i |aR_i + beta_i M|^2 + sum_k v_k |U0R_k + Gam_k M|^2 + reg |M|^2 over the causal
    support (the constant parts of the variances do not depend on M). Separable per column of M."""
    N, m = mask.shape
    A = np.vstack([aR, U0R])
    B = np.vstack([beta, Gam])
    sw = np.sqrt(np.concatenate([w, v]))[:, None]
    At, Bw = A * sw, B * sw
    M = np.zeros((N, m))
    for col in range(m):
        free = np.where(mask[:, col] > 0)[0]
        if not len(free):
            continue
        Bf = Bw[:, free]
        G = Bf.T @ Bf + reg * np.eye(len(free))
        M[free, col] = -np.linalg.solve(G, Bf.T @ At[:, col])
    return M


def margin_of(L, a, beta, s, c0, Ca, H, Nv, z):
    """Risk margin min_i (c0_i - z sigma_i) over all items, and the per-item sigma, for a policy L (None:
    tracker alone) acting on y = H W' + nu."""
    if L is None:
        Y, BL = a, np.zeros((len(c0), H.shape[0]))
    else:
        BL = beta @ L
        Y = a + BL @ H
    sig = np.sqrt(np.einsum("ij,jk,ik->i", Y, Ca, Y) + np.sum(BL ** 2 * Nv, axis=1) + s ** 2)
    return float(np.min(c0 - z * sig)), sig


def scene(vessel, D_L, Uc_U, width_B, out):
    import run_rcp_bench as rb
    from run_spacing import build_case
    from bridgenav import stochlin as sl
    from bridgenav import infoset as ins
    from bridgenav.policyopt import optimize_policy_h2
    c = scene_case(D_L, Uc_U, "V1", vessel=vessel, width_B=width_B)
    sc, x0, meta = build_case(c)
    _, u_plan = rb.merged_unc(c)
    ua = rb.resolve_unc(u_plan, abs(float(meta["Uc"])))
    em = rb.error_model(ua)
    eta = rb.eta_of(c)
    rec, cached = rb.get_plan(dict(c, method="RCP"), sc, x0, out, ua)
    if rec.get("X") is None:
        return dict(scene=scene_name(vessel, D_L, Uc_U, width_B), error="no RCP plan")
    pl, plan = rb.plan_objects(rec, sc, float(c["ds"]))
    lm = sl.linearize(pl, plan)
    cs = sl.clearance_sensitivities(pl, plan)
    K, _ = sl.tracker_gains(pl, plan, lm)
    T0, U0a, Sn, Su = ins.augmented_maps(lm, plan, K, rb.NOISE)
    C = em.cov(lm.P, lm.Vnom, S=lm.s, Nn=plan.X[:, 0], theta=lm.theta)
    nw = C.shape[0]
    Ca = ins.augmented_cov(C)
    delta0 = plan.X[:-1, 5]
    H, Nv, st = ins.current_rows(plan, nw, eta)
    z, z_d = float(c.get("z", 2.0)), float(rb.Z_D)
    N = len(lm.A)
    c0, a, beta, s = ins.item_affine(lm, K, cs, T0, Sn)
    Kn = np.asarray(K)
    U0 = np.array([-(Kn[k] @ T0[k]) for k in range(N)])
    Psi = __import__("bridgenav.policyopt", fromlist=["impulse_maps"]).impulse_maps(lm, K)
    Gam = -np.einsum("kjs,ks->kj", Psi[:N], Kn[:N])
    Gam[np.arange(N), np.arange(N)] += 1.0
    t0 = time.time()
    des = ins.design(lm, K, cs, Ca, T0, Sn, Su, delta0, (H, Nv, st), z=z, z_d=z_d)   # converged item selection
    sel = np.asarray(des["sel"], int)
    rp = risk_policy(beta, a, s, c0, Ca, H, Nv, st, U0, Gam, Su, delta0, N, sel, z, z_d)
    R, mask = rp["R"], rp["mask"]

    def L_of(M):
        return np.linalg.solve(R.T, M.T).T * mask
    sig_items = np.sqrt(np.sum((rp["aR"][sel] + beta[sel] @ rp["M"]) ** 2, axis=1) + s[sel] ** 2 + rp["ac"][sel])
    sig_rud = np.sqrt(np.sum((rp["U0R"] + Gam @ rp["M"]) ** 2, axis=1) + np.maximum(Su, 0.0) + rp["uc"])
    w_sel = rp["u"] / (2.0 * sig_items)
    w = np.zeros(len(c0))
    w[sel] = w_sel
    v = rp["ud"] / (2.0 * sig_rud)
    M_dual = weighted_h2(beta, rp["aR"], rp["ac"], s, rp["U0R"], rp["uc"], Gam, Su, mask, w, v)
    rel = float(np.linalg.norm(M_dual - rp["M"]) / max(np.linalg.norm(rp["M"]), 1e-12))
    # heuristic weightings, with LQG's rudder weight; clearance items weighted like LQG's lateral deviation
    r_w = 1.0 / math.radians(8.0) ** 2
    q_n = 1.0 / 5.0 ** 2
    v_lqg = np.full(N, r_w)
    M_all = weighted_h2(beta, rp["aR"], rp["ac"], s, rp["U0R"], rp["uc"], Gam, Su, mask, np.full(len(c0), q_n), v_lqg)
    binding = sel[rp["u"] > 1e-3 * rp["u"].max()]
    wb = np.zeros(len(c0))
    wb[binding] = q_n
    M_bind = weighted_h2(beta, rp["aR"], rp["ac"], s, rp["U0R"], rp["uc"], Gam, Su, mask, wb, v_lqg)
    h2 = optimize_policy_h2(lm, K, C, T0[:, :, :nw], eta=eta)
    L_lqg = np.hstack([h2["L"], np.zeros((N, H.shape[0] - h2["L"].shape[1]))]) if h2["L"].shape[1] < H.shape[0] else h2["L"]

    d_max = math.radians(35.0)

    def reserve_excess(L):
        """max_k (|delta0_k| + z_d sigma_dk - delta_max) in degrees (> 0: the rudder reserve is violated)."""
        if L is None:
            Yu, GL = U0, np.zeros((N, H.shape[0]))
        else:
            GL = Gam @ L
            Yu = U0 + GL @ H
        sd = np.sqrt(np.einsum("ij,jk,ik->i", Yu, Ca, Yu) + np.sum(GL ** 2 * Nv, axis=1) + np.maximum(Su, 0.0))
        return float(math.degrees(np.max(np.abs(delta0) + z_d * sd - d_max)))

    def tuned(witems):
        """Oracle-tuned heuristic: the best margin over a scale grid of the rudder weight (uniform along the
        passage) relative to the given item weights, among the policies that keep the rudder reserve (an
        upper bound for this one-parameter family under RCP's constraints)."""
        best = (-np.inf, None, None)
        for rho in np.logspace(-6, 3, 37):
            Mh = weighted_h2(beta, rp["aR"], rp["ac"], s, rp["U0R"], rp["uc"], Gam, Su, mask, witems, np.full(N, rho * r_w))
            Lh = L_of(Mh)
            if reserve_excess(Lh) > 0.05:
                continue
            mg = margin_of(Lh, a, beta, s, c0, Ca, H, Nv, z)[0]
            if mg > best[0]:
                best = (mg, float(rho), Lh)
        return best
    tuned_all = tuned(np.full(len(c0), q_n))
    tuned_bind = tuned(wb)
    pols = {"tracker alone": None, "LQG (H2 on state, uniform)": L_lqg, "H2, equal weight on all clearance items": L_of(M_all),
            "H2, equal weight on the binding items": L_of(M_bind),
            "H2, all items, rudder weight tuned within the reserve (oracle)": tuned_all[2],
            "H2, binding items, rudder weight tuned within the reserve (oracle)": tuned_bind[2],
            "H2, dual weights": L_of(M_dual), "risk-optimal (RCP)": L_of(rp["M"])}
    margins = {k: (margin_of(L, a, beta, s, c0, Ca, H, Nv, z)[0] if (L is not None or k == "tracker alone") else float("nan"))
               for k, L in pols.items()}
    excess = {k: (reserve_excess(L) if (L is not None or k == "tracker alone") else float("nan")) for k, L in pols.items()}
    # where the weight sits: per bridge (piers grouped by along-track position)
    pier_s = np.array([p[0] for p in pl.pier_s])
    s_br = np.unique(np.round(pier_s, 0))
    item_pier = np.array([it["pier"] for it in cs])
    br = np.array([int(np.argmin(np.abs(s_br - pier_s[j]))) for j in item_pier])
    lam = np.zeros(len(c0))
    lam[sel] = rp["u"] / z
    share = {f"bridge {b + 1}": float(lam[br == b].sum()) for b in range(len(s_br))}
    # where the rudder reserve binds: share of the rudder multipliers before bridge 1, between, after bridge 2
    s_int = np.asarray(plan.s, float)[:N]
    ud = rp["ud"] / max(rp["ud"].sum(), 1e-12)
    seg = {"approach to bridge 1": float(ud[s_int < s_br[0]].sum()),
           "between the bridges": float(ud[(s_int >= s_br[0]) & (s_int < s_br[-1])].sum()),
           "after bridge 2": float(ud[s_int >= s_br[-1]].sum())}
    share["rudder multipliers"] = seg
    budget = None
    if BUDGET:
        # margin budget on this plan: tracker alone, the risk-optimal policy at several rudder reserves
        # (z_d = 1e-3: no reserve), and the prescient bound (information limit: all measurements, any linear map)
        budget = {"tracker alone": margins["tracker alone"]}
        for zd in (4.0, 3.0, 2.0, 1e-3):
            r = ins.design(lm, K, cs, Ca, T0, Sn, Su, delta0, (H, Nv, st), z=z, z_d=zd)
            budget[f"risk-optimal, z_d={zd:g}"] = float(r.get("margin_all", float("nan"))) if r.get("ok") else float("nan")
        budget["prescient bound"] = float(ins.prescient(lm, K, cs, T0, Sn, Ca, (H, Nv, st), z=z))
        if HISTORY:
            # the same budget for drift-history information (no current sensor): the closest prior class
            hist = ins.history_rows(plan, T0, Sn, rb.NOISE, floor=rb.HFB_FLOOR * np.array(rb.HFB_FLOOR_SD))
            for zd in (3.0, 1e-3):
                r = ins.design(lm, K, cs, Ca, T0, Sn, Su, delta0, hist, z=z, z_d=zd)
                budget[f"history, risk-optimal, z_d={zd:g}"] = float(r.get("margin_all", float("nan"))) if r.get("ok") else float("nan")
            budget["history, prescient bound"] = float(ins.prescient(lm, K, cs, T0, Sn, Ca, hist, z=z))
    return dict(scene=scene_name(vessel, D_L, Uc_U, width_B), plan_cached=bool(cached), status=rp["status"], budget=budget,
                n_items=int(len(c0)), n_selected=int(len(sel)), n_binding=int(len(binding)),
                sum_lambda=float(lam.sum()), lambda_share=share, rudder_multiplier_sum=float(rp["ud"].sum()),
                n_rudder_binding=int(np.sum(rp["ud"] > 1e-3 * max(rp["ud"].max(), 1e-12))),
                rel_diff_dual_vs_socp=rel, t_socp=rp["t"], margins=margins, reserve_excess_deg=excess,
                tuned_rho=dict(all_items=tuned_all[1], binding_items=tuned_bind[1]), time=time.time() - t0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2_local/info")
    ap.add_argument("--scenes", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--budget", action="store_true", help="also the margin budget (rudder reserves, prescient bound)")
    ap.add_argument("--history", action="store_true", help="budget also for drift-history information")
    a = ap.parse_args()
    global BUDGET, HISTORY
    BUDGET = a.budget or a.history
    HISTORY = a.history
    rows = []
    for vessel, D_L, Uc_U, width_B in parse_scenes(a.scenes):
        r = scene(vessel, D_L, Uc_U, width_B, a.out)
        rows.append(r)
        print(json.dumps(r, indent=1), flush=True)
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("\nscene | " + " | ".join(rows[0]["margins"].keys()) if rows and "margins" in rows[0] else "")
    for r in rows:
        if "margins" in r:
            print(r["scene"], "|", " | ".join(f"{v:.2f} ({r['reserve_excess_deg'][k]:+.1f}°)" for k, v in r["margins"].items()),
                  f"| dual-vs-SOCP rel diff {r['rel_diff_dual_vs_socp']:.1e}")
    print("(margin in m; in brackets the largest rudder-reserve excess, > 0 = reserve violated)")
    for r in rows:
        if r.get("budget"):
            print("budget", r["scene"], "|", " | ".join(f"{k}: {v:.2f}" for k, v in r["budget"].items()))


if __name__ == "__main__":
    main()
