"""Theory checks of the risk-calibrated passage policy (analytic, linear-Gaussian closed loop on RCP's plan).

Notation as in notes/v2_method_theory.md. On a fixed plan, item i's clearance deviation is
dc_i = a_i W' + beta_i L y + eps_i with y = H W' + nu (rows ordered by availability st_r; a row is usable
by interval k if st_r + lag <= k) and beta_ik = 0 after the last interval k_i that affects item i.

Per scene this script computes:
A. Information bounds, for the measured current and for the drift history.
   - Anticipative bound: kappa_inf = Var(a_i W' | all y) + s_i^2.
   - Causal-information bound: kappa_c = Var(a_i W' | rows usable by an interval <= k_i) + s_i^2.
   - Both come from the innovations e = R^-1 y (C_y = R R'). The timing gap kappa_c - kappa_inf is the
     sum of the squared covariances of a_i W' with the innovations that arrive too late.
   - Margins B_inf and B_c follow as min_i (c0_i - z sqrt(kappa)).
B. Margin budget for each information set:
     m*(z_d) <= m*(no reserve) <= B_c <= B_inf
   - actuation gap A = m*(no reserve) - m*(z_d);
   - structure/conflict gap S = B_c - m*(no reserve);
   - timing gap T = B_inf - B_c.
C. Attribution controls:
   - bounds per error component, each alone (scale, rotation, along field, cross field);
   - the history without its model-error floor;
   - optionally, the timing gaps as the field's correlation length and a between-bridge rotation's length
     vary.
D. Allocation:
   - RCP vs the H2 policy weighted by its KKT multipliers (equivalence);
   - RCP vs designer weightings tuned by an oracle within the rudder reserve:
     - 1 parameter: equal item weights and a uniform rudder weight;
     - 3 parameters: a bridge-2/bridge-1 item ratio and separate rudder weights before bridge 1 and after
       it;
     - each on all items (non-oracle) and on the items RCP makes binding (oracle).

  python experiments/v2/method_theory.py --scenes 3:0.8 --scaling --designs-nofloor
  python experiments/v2/method_theory.py --scenes bench --workers 5 --json results/v2_local/theory/bench.json
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.linalg import solve_triangular, cholesky

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

from info_value import parse_scenes, scene_case, scene_name  # noqa: E402

D_MAX = math.radians(35.0)


# ----------------------------------------------------------------------------------------------- scene setup
def setup(vessel, D_L, Uc_U, width_B, out):
    import run_rcp_bench as rb
    from run_spacing import build_case
    from bridgenav import stochlin as sl
    from bridgenav import infoset as ins
    from bridgenav.policyopt import impulse_maps
    c = scene_case(D_L, Uc_U, "V1", vessel=vessel, width_B=width_B)
    sc, x0, meta = build_case(c)
    _, u_plan = rb.merged_unc(c)
    ua = rb.resolve_unc(u_plan, abs(float(meta["Uc"])))
    em = rb.error_model(ua)
    eta = rb.eta_of(c)
    rec, _ = rb.get_plan(dict(c, method="RCP"), sc, x0, out, ua)
    if rec.get("X") is None:
        return None
    pl, plan = rb.plan_objects(rec, sc, float(c["ds"]))
    lm = sl.linearize(pl, plan)
    cs = sl.clearance_sensitivities(pl, plan)
    K, _ = sl.tracker_gains(pl, plan, lm)
    T0, _, Sn, Su = ins.augmented_maps(lm, plan, K, rb.NOISE)
    geo = dict(P=lm.P, Vnom=lm.Vnom, S=lm.s, Nn=plan.X[:, 0], theta=lm.theta)
    C = em.cov(geo["P"], geo["Vnom"], S=geo["S"], Nn=geo["Nn"], theta=geo["theta"])
    nw = C.shape[0]
    N = len(lm.A)
    c0, a, beta, s = ins.item_affine(lm, K, cs, T0, Sn)
    Kn = np.asarray(K)
    U0 = np.array([-(Kn[k] @ T0[k]) for k in range(N)])
    Psi = impulse_maps(lm, K)
    Gam = -np.einsum("kjs,ks->kj", Psi[:N], Kn[:N])
    Gam[np.arange(N), np.arange(N)] += 1.0
    floor = rb.HFB_FLOOR * np.array(rb.HFB_FLOOR_SD)
    meas = {"current": ins.current_rows(plan, nw, eta),
            "history": ins.history_rows(plan, T0, Sn, rb.NOISE, floor=floor),
            "history, no model-error floor": ins.history_rows(plan, T0, Sn, rb.NOISE, floor=(0.0, 0.0, 0.0, 0.0))}
    pier_s = np.array([p[0] for p in pl.pier_s])
    s_br = np.unique(np.round(pier_s, 0))
    item_br = np.array([int(np.argmin(np.abs(s_br - pier_s[it["pier"]]))) for it in cs])
    s_int = np.asarray(plan.s, float)[:N]
    seg = np.where(s_int < s_br[0], 0, 1)          # rudder segments: before bridge 1, from bridge 1 on
    return dict(name=scene_name(vessel, D_L, Uc_U, width_B), c=c, meta=meta, em=em, eta=eta, geo=geo, lm=lm, K=K, cs=cs,
                T0=T0, Sn=Sn, Su=np.asarray(Su, float), C=C, Ca=ins.augmented_cov(C), nw=nw, N=N, c0=c0, a=a, beta=beta,
                s=s, U0=U0, Gam=Gam, delta0=plan.X[:-1, 5], meas=meas, z=float(c.get("z", 2.0)), z_d=float(rb.Z_D),
                item_br=item_br, seg=seg, plan=plan, lag=1)


# ------------------------------------------------------------------------------------------ innovations, bounds
def innovations(Ca, meas, A0):
    """at = Cov(A0 W', e) (rows of A0 x measurement rows), the Cholesky factor R of C_y and the prior variances."""
    H, Nv, _ = meas
    R = cholesky(H @ Ca @ H.T + np.diag(Nv) + 1e-10 * np.eye(len(Nv)), lower=True)
    at = solve_triangular(R, H @ Ca @ A0.T, lower=True).T
    var = np.einsum("ij,jk,ik->i", A0, Ca, A0)
    return at, var, R


def last_interval(beta, tol=1e-12):
    """k_i: last interval whose feed-forward still affects item i (beta_ik != 0)."""
    nz = np.abs(beta) > tol * max(np.abs(beta).max(), 1e-300)
    k = np.where(nz.any(axis=1), nz.shape[1] - 1 - np.argmax(nz[:, ::-1], axis=1), -1)
    return k


def bounds(S, Ca, meas):
    """Per-item kappa_inf, kappa_c, the timing variance and the margins B_inf, B_c."""
    _, _, st = meas
    at, var, _ = innovations(Ca, meas, S["a"])
    kl = last_interval(S["beta"])
    usable = np.asarray(st) + S["lag"]                 # interval from which each row is usable (sorted)
    p = np.searchsorted(usable, kl, side="right")      # rows usable by an interval <= k_i
    cum = np.concatenate([np.zeros((at.shape[0], 1)), np.cumsum(at ** 2, axis=1)], axis=1)
    early = cum[np.arange(len(p)), p]
    total = cum[:, -1]
    s2 = S["s"] ** 2
    k_inf = np.maximum(var - total, 0.0) + s2
    k_c = np.maximum(var - early, 0.0) + s2
    z, c0 = S["z"], S["c0"]
    return dict(kappa_inf=k_inf, kappa_c=k_c, timing_var=k_c - k_inf, prior_var=var + s2,
                B_inf=float(np.min(c0 - z * np.sqrt(k_inf))), B_c=float(np.min(c0 - z * np.sqrt(k_c))),
                B_none=float(np.min(c0 - z * np.sqrt(var + s2))))


# ----------------------------------------------------------------------------------------- designs (SOCP)
def design(S, meas, Ca, z_d):
    from bridgenav import infoset as ins
    r = ins.design(S["lm"], S["K"], S["cs"], Ca, S["T0"], S["Sn"], S["Su"], S["delta0"], meas, z=S["z"], z_d=z_d)
    return r if r.get("ok") else None


# ----------------------------------------------------------------------------------- weighted H2 (fast, exact)
class WeightedH2:
    """argmin_M sum_i w_i |at_i + beta_i M|^2 + sum_k om_k |ut_k + Gam_k M|^2 + reg |M|^2 over the causal
    support (column r free on the intervals k >= st_r + lag). The free set of each column is a suffix, so
    the normal equations of all columns share one Cholesky factor of the reversed Gram matrix."""

    def __init__(self, S, Ca, meas, reg=1e-4):
        H, Nv, st = meas
        self.S, self.reg = S, reg
        self.at, _, self.R = innovations(Ca, meas, S["a"])
        self.ut, _, _ = innovations(Ca, meas, S["U0"])
        self.k_inf = np.maximum(np.einsum("ij,jk,ik->i", S["a"], Ca, S["a"]) - np.sum(self.at ** 2, axis=1), 0.0) + S["s"] ** 2
        self.kd_inf = (np.maximum(np.einsum("ij,jk,ik->i", S["U0"], Ca, S["U0"]) - np.sum(self.ut ** 2, axis=1), 0.0)
                       + np.maximum(S["Su"], 0.0))
        N = S["N"]
        self.k0 = np.minimum(np.asarray(st) + S["lag"], N)          # first free interval of each column
        self.groups = {}
        for col, k in enumerate(self.k0):
            self.groups.setdefault(int(k), []).append(col)

    def solve(self, w, om):
        S, N = self.S, self.S["N"]
        B = np.vstack([S["beta"], S["Gam"]])
        A = np.vstack([self.at, self.ut])
        wt = np.concatenate([w, om])
        keep = wt > 0
        Bw = B[keep] * np.sqrt(wt[keep])[:, None]
        Aw = A[keep] * np.sqrt(wt[keep])[:, None]
        G = Bw.T @ Bw + self.reg * np.eye(N)
        g = Bw.T @ Aw                                                 # (N, m)
        Gr = G[::-1, ::-1]
        Lc = cholesky(Gr, lower=True)
        M = np.zeros((N, A.shape[1]))
        for k, cols in self.groups.items():
            p = N - k                                                 # free intervals k..N-1 -> reversed prefix 0..p-1
            if p <= 0:
                continue
            rhs = -g[k:, cols][::-1]
            y = solve_triangular(Lc[:p, :p], rhs, lower=True)
            x = solve_triangular(Lc[:p, :p].T, y, lower=False)
            M[k:, cols] = x[::-1]
        return M

    def evaluate(self, M):
        S = self.S
        sig = np.sqrt(np.sum((self.at + S["beta"] @ M) ** 2, axis=1) + self.k_inf)
        sd = np.sqrt(np.sum((self.ut + S["Gam"] @ M) ** 2, axis=1) + self.kd_inf)
        margin = float(np.min(S["c0"] - S["z"] * sig))
        excess = float(math.degrees(np.max(np.abs(S["delta0"]) + S["z_d"] * sd - D_MAX)))
        return margin, excess, sig, sd

    def to_M(self, L):
        return L @ self.R


def tuned(wh, families, tol_deg=0.05):
    """Best margin over the given weight settings among those that keep the rudder reserve."""
    best = (-np.inf, None)
    for label, w, om in families:
        mg, ex, _, _ = wh.evaluate(wh.solve(w, om))
        if ex <= tol_deg and mg > best[0]:
            best = (mg, label)
    return best


# ------------------------------------------------------------------------------------------------- analyses
def allocation(S, rcp, tune=True):
    """Equivalence with the multiplier-weighted H2 policy, and oracle-tuned designer weightings."""
    from allocation_duality import risk_policy
    H, Nv, st = S["meas"]["current"]
    Ca = S["Ca"]
    sel = np.asarray(rcp["sel"], int)
    rp = risk_policy(S["beta"], S["a"], S["s"], S["c0"], Ca, H, Nv, st, S["U0"], S["Gam"], S["Su"], S["delta0"],
                     S["N"], sel, S["z"], S["z_d"])
    wh = WeightedH2(S, Ca, S["meas"]["current"])
    sig_i = np.sqrt(np.sum((wh.at[sel] + S["beta"][sel] @ rp["M"]) ** 2, axis=1) + wh.k_inf[sel])
    sig_d = np.sqrt(np.sum((wh.ut + S["Gam"] @ rp["M"]) ** 2, axis=1) + wh.kd_inf)
    w = np.zeros(len(S["c0"]))
    w[sel] = rp["u"] / (2.0 * sig_i)
    om = rp["ud"] / (2.0 * sig_d)
    M_dual = wh.solve(w, om)
    rel = float(np.linalg.norm(M_dual - rp["M"]) / max(np.linalg.norm(rp["M"]), 1e-12))
    m_dual, ex_dual, _, _ = wh.evaluate(M_dual)
    m_rcp, ex_rcp, _, _ = wh.evaluate(rp["M"])
    binding = sel[rp["u"] > 1e-3 * rp["u"].max()]
    q_n, r_w = 1.0 / 25.0, 1.0 / math.radians(8.0) ** 2
    n_it, N = len(S["c0"]), S["N"]
    from scipy.optimize import minimize

    def weights(items, x, three):
        """x = log10 of (rudder scale) or (bridge-2 item ratio, rudder scale before bridge 1, after bridge 1)."""
        base = np.zeros(n_it)
        base[items] = q_n
        if three:
            rb2, ra, rbw = 10.0 ** np.asarray(x, float)
        else:
            rb2, ra, rbw = 1.0, 10.0 ** float(np.ravel(x)[0]), 10.0 ** float(np.ravel(x)[0])
        w = base * np.where(S["item_br"] == 1, rb2, 1.0)
        om = np.where(S["seg"] == 0, ra, rbw) * r_w
        return w, om

    def score(items, x, three):
        mg, ex, _, _ = wh.evaluate(wh.solve(*weights(items, x, three)))
        return mg - 20.0 * max(0.0, ex - 0.05), mg, ex

    def best_of(items, three):
        """Grid, then Nelder-Mead from the three best grid points (penalised reserve): an oracle tuning."""
        grid = ([[np.log10(r), a, b] for r in (0.25, 0.5, 1.0, 2.0, 4.0) for a in np.arange(-6, 3.01, 0.5)
                 for b in np.arange(-6, 3.01, 0.5)] if three else [[a] for a in np.arange(-6, 3.01, 0.25)])
        scored = sorted(((score(items, x, three)[0], x) for x in grid), key=lambda t: -t[0])
        best = (-np.inf, None, None)
        for _, x0 in scored[:3]:
            r = minimize(lambda x: -score(items, x, three)[0], np.asarray(x0, float), method="Nelder-Mead",
                         options=dict(xatol=1e-3, fatol=1e-4, maxiter=400 if three else 100))
            sc, mg, ex = score(items, r.x, three)
            if ex <= 0.05 and mg > best[0]:
                best = (mg, [float(v) for v in np.ravel(r.x)], ex)
        return best
    allit = np.arange(n_it)
    res = {}
    for nm, items in (("all items", allit), ("binding items (oracle)", binding)):
        if not tune:                       # designer-weighting oracle skipped (expensive for long hulls)
            break
        res[f"1-parameter, {nm}"] = best_of(items, False)[:2]
        res[f"3-parameter, {nm}"] = best_of(items, True)[:2]
    # LQG on the same plan and information (state-weighted H2, uniform along the passage)
    from bridgenav.policyopt import optimize_policy_h2
    h2 = optimize_policy_h2(S["lm"], S["K"], S["C"], S["T0"][:, :, :S["nw"]], eta=S["eta"])
    m_lqg, ex_lqg, _, _ = wh.evaluate(wh.to_M(h2["L"]))
    lam = np.zeros(n_it)
    lam[sel] = rp["u"] / S["z"]
    return dict(rel_diff=rel, margin_rcp=m_rcp, margin_dual=m_dual, reserve_excess_rcp=ex_rcp, reserve_excess_dual=ex_dual,
                n_items=n_it, n_binding=int(len(binding)), share_bridge1=float(lam[S["item_br"] == 0].sum()),
                n_rudder_binding=int(np.sum(rp["ud"] > 1e-3 * max(rp["ud"].max(), 1e-12))),
                rudder_mult_sum=float(rp["ud"].sum()), lqg=(m_lqg, ex_lqg),
                tuned={k: dict(margin=v[0], setting=v[1]) for k, v in res.items()})


def components(S):
    """Bounds per error component alone (scale, global rotation, along field, cross field)."""
    from bridgenav.stochlin import CurrentErrorModel
    from bridgenav import infoset as ins
    em, g = S["em"], S["geo"]
    base = dict(kind=em.kind, ell_s=em.ell_s, ell_n=em.ell_n, ell=em.ell, ell_s_n=em.ell_s_n, ell_n_n=em.ell_n_n)
    comps = {"scale": dict(sd_scale=em.sd_scale, sd_dir_deg=0.0, sd_t=0.0, sd_n=0.0, sd_field=0.0),
             "rotation": dict(sd_scale=0.0, sd_dir_deg=em.sd_dir_deg, sd_t=0.0, sd_n=0.0, sd_field=0.0),
             "field, along": dict(sd_scale=0.0, sd_dir_deg=0.0, sd_t=em.sd_t, sd_n=0.0, sd_field=0.0),
             "field, cross": dict(sd_scale=0.0, sd_dir_deg=0.0, sd_t=0.0, sd_n=em.sd_n, sd_field=0.0)}
    out = {}
    for nm, kw in comps.items():
        Cm = CurrentErrorModel(**kw, **base).cov(g["P"], g["Vnom"], S=g["S"], Nn=g["Nn"], theta=g["theta"])
        Cam = ins.augmented_cov(Cm)
        out[nm] = {mk: {k: v for k, v in bounds(S, Cam, S["meas"][mk]).items() if k.startswith("B_")}
                   for mk in ("current", "history", "history, no model-error floor")}
    return out


def scaling(S):
    """Timing gaps as the field's correlation length (x factor) and a between-bridge rotation's length vary."""
    from bridgenav.stochlin import CurrentErrorModel
    from bridgenav import infoset as ins
    em, g = S["em"], S["geo"]
    out = {"field length factor": {}, "between-bridge rotation length (m)": {}}
    for f in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0):
        kw = dict(sd_scale=0.0, sd_dir_deg=0.0, sd_t=em.sd_t, sd_n=em.sd_n, sd_field=0.0, kind=em.kind,
                  ell_s=em.ell_s * f, ell_n=em.ell_n * f, ell=em.ell)
        Cm = CurrentErrorModel(**kw).cov(g["P"], g["Vnom"], S=g["S"], Nn=g["Nn"], theta=g["theta"])
        Cam = ins.augmented_cov(Cm)
        row = {}
        for mk in ("current", "history", "history, no model-error floor"):
            b = bounds(S, Cam, S["meas"][mk])
            row[mk] = dict(T=b["B_inf"] - b["B_c"], B_inf=b["B_inf"], B_c=b["B_c"], B_none=b["B_none"])
        out["field length factor"][f"{f:g} (ell_s {em.ell_s * f:.0f} m)"] = row
    for ld in (25.0, 50.0, 100.0, 200.0, 400.0, 800.0, 1e5):
        kw = dict(sd_scale=0.0, sd_dir_deg=0.0, sd_t=0.0, sd_n=0.0, sd_field=0.0, kind=em.kind, ell_s=em.ell_s,
                  ell_n=em.ell_n, ell=em.ell, sd_dir_mid_deg=max(em.sd_dir_deg, 2.3), ell_dir=ld)
        Cm = CurrentErrorModel(**kw).cov(g["P"], g["Vnom"], S=g["S"], Nn=g["Nn"], theta=g["theta"])
        Cam = ins.augmented_cov(Cm)
        row = {}
        for mk in ("current", "history", "history, no model-error floor"):
            b = bounds(S, Cam, S["meas"][mk])
            row[mk] = dict(T=b["B_inf"] - b["B_c"], B_inf=b["B_inf"], B_c=b["B_c"], B_none=b["B_none"])
        out["between-bridge rotation length (m)"][f"{ld:g}"] = row
    return out


def floor_sweep(S, mults=(0.0, 0.25, 0.5, 1.0, 2.0, 3.0, 5.0)):
    """History bounds as the model-error floor of the purified outputs varies (multiple of HFB_FLOOR_SD; the
    designs use 3), against the measured current's bounds: where does the history stop being competitive?"""
    import run_rcp_bench as rb
    from bridgenav import infoset as ins
    cur = bounds(S, S["Ca"], S["meas"]["current"])
    out = {"current": dict(B_c=cur["B_c"], B_inf=cur["B_inf"])}
    for f in mults:
        meas = ins.history_rows(S["plan"], S["T0"], S["Sn"], rb.NOISE, floor=f * np.array(rb.HFB_FLOOR_SD))
        b = bounds(S, S["Ca"], meas)
        out[f"history, floor x{f:g}"] = dict(B_c=b["B_c"], B_inf=b["B_inf"], T=b["B_inf"] - b["B_c"])
    return out


def analyse(scene, out, do_scaling=False, nofloor_designs=False, do_alloc=True, tune=True):
    t0 = time.time()
    S = setup(*scene, out)
    if S is None:
        return dict(scene=scene_name(*scene), error="no RCP plan")
    res = dict(scene=S["name"], N=S["N"], n_items=len(S["c0"]), budget={})
    rcp = None
    sets = ["current", "history"] + (["history, no model-error floor"] if nofloor_designs else [])
    for mk in sets:
        b = bounds(S, S["Ca"], S["meas"][mk])
        d3 = design(S, S["meas"][mk], S["Ca"], S["z_d"])
        dinf = design(S, S["meas"][mk], S["Ca"], 1e-3)
        if mk == "current":
            rcp = d3
        m3 = float(d3["margin_all"]) if d3 else float("nan")
        mi = float(dinf["margin_all"]) if dinf else float("nan")
        res["budget"][mk] = dict(tracker=b["B_none"], m_zd=m3, m_noreserve=mi, B_c=b["B_c"], B_inf=b["B_inf"],
                                 A=mi - m3, S=b["B_c"] - mi, T=b["B_inf"] - b["B_c"])
    if not nofloor_designs:
        b = bounds(S, S["Ca"], S["meas"]["history, no model-error floor"])
        res["budget"]["history, no model-error floor (bounds)"] = dict(B_c=b["B_c"], B_inf=b["B_inf"], T=b["B_inf"] - b["B_c"])
    res["components"] = components(S)
    res["floor_sweep"] = floor_sweep(S)
    if do_alloc and rcp is not None:
        res["allocation"] = allocation(S, rcp, tune=tune)
    if do_scaling:
        res["scaling"] = scaling(S)
    res["time"] = time.time() - t0
    return res


def _worker(args):
    scene, out, kw = args
    try:
        return analyse(scene, out, **kw)
    except Exception as e:  # noqa: BLE001
        return dict(scene=scene_name(*scene), error=repr(e)[:300])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2_local/info")
    ap.add_argument("--scenes", default="3:0.8")
    ap.add_argument("--json", default="")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--scaling", action="store_true")
    ap.add_argument("--designs-nofloor", action="store_true")
    ap.add_argument("--no-alloc", action="store_true")
    ap.add_argument("--no-tune", action="store_true", help="skip the designer-weighting oracle (keep the equivalence check)")
    ap.add_argument("--summary", nargs="+", help="print the tables from these JSON files and exit")
    a = ap.parse_args()
    if a.summary:
        summarise(a.summary)
        return
    scenes = []
    for spec in a.scenes.split(";"):
        scenes += parse_scenes(spec)
    kw = dict(do_scaling=a.scaling, nofloor_designs=a.designs_nofloor, do_alloc=not a.no_alloc, tune=not a.no_tune)
    jobs = [(sc, a.out, kw) for sc in scenes]
    rows = []
    if a.workers > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=a.workers) as ex:
            for r in ex.map(_worker, jobs):
                rows.append(r)
                print(json.dumps(r, default=float)[:400], flush=True)
                if a.json:
                    Path(a.json).parent.mkdir(parents=True, exist_ok=True)
                    Path(a.json).write_text(json.dumps(rows, indent=1, default=float), encoding="utf-8")
    else:
        for j in jobs:
            r = _worker(j)
            rows.append(r)
            print(json.dumps(r, indent=1, default=float), flush=True)
            if a.json:
                Path(a.json).parent.mkdir(parents=True, exist_ok=True)
                Path(a.json).write_text(json.dumps(rows, indent=1, default=float), encoding="utf-8")



# ------------------------------------------------------------------------------------------------- summary
def summarise(paths):
    """Markdown tables of the checks (budget, history floor crossover, allocation, scaling) from the JSON files."""
    rows = []
    for p in paths:
        rows += json.loads(Path(p).read_text(encoding="utf-8"))
    ok = [r for r in rows if "error" not in r]
    print(f"{len(ok)} scenes ({len(rows) - len(ok)} without a plan or failed: "
          + ", ".join(f"{r['scene']}" for r in rows if "error" in r) + ")\n")
    print("| scene | current: m*(z_d) | m*(no reserve) | B^c | B | A | S | T | history: m*(z_d) | m*(no reserve) | B^c | B | A | S | T | history without floor: B^c | B |")
    print("|---" * 17 + "|")
    for r in ok:
        c, h = r["budget"]["current"], r["budget"]["history"]
        hn = r["budget"].get("history, no model-error floor (bounds)", {})
        print(f"| {r['scene']} | " + " | ".join(f"{c[k]:.2f}" for k in ("m_zd", "m_noreserve", "B_c", "B_inf", "A", "S", "T")) + " | "
              + " | ".join(f"{h[k]:.2f}" for k in ("m_zd", "m_noreserve", "B_c", "B_inf", "A", "S", "T")) + " | "
              + f"{hn.get('B_c', float('nan')):.2f} | {hn.get('B_inf', float('nan')):.2f} |")
    print("\nFloor multiplier at which the history's B^c equals the measured current's (linear interpolation):")
    for r in ok:
        fs = r.get("floor_sweep")
        if not fs:
            continue
        cur = fs["current"]["B_c"]
        pts = sorted((float(k.split("x")[-1]), v["B_c"]) for k, v in fs.items() if k.startswith("history"))
        cross = None
        for (f0, b0), (f1, b1) in zip(pts, pts[1:]):
            if (b0 - cur) * (b1 - cur) <= 0 and b0 != b1:
                cross = f0 + (cur - b0) * (f1 - f0) / (b1 - b0)
                break
        print(f"  {r['scene']}: current B^c {cur:.2f}; history B^c " + ", ".join(f"x{f:g} {b:.2f}" for f, b in pts)
              + f"; crossover x{cross:.2f}" if cross is not None else f"  {r['scene']}: no crossover in range")
    print("\n| scene | rel. diff. SOCP vs weighted H2 | RCP | LQG (reserve excess) | 1-par. all | 3-par. all | 1-par. binding | 3-par. binding | RCP minus best designer | binding items | share bridge 1 | reserve-binding intervals | sum of reserve multipliers |")
    print("|---" * 13 + "|")
    for r in ok:
        al = r.get("allocation")
        if not al:
            continue
        t = al["tuned"]
        if not t:
            print(f"| {r['scene']} | {al['rel_diff']:.1e} | {al['margin_rcp']:.2f} | {al['lqg'][0]:.2f} ({al['lqg'][1]:+.1f}°) | – | – | – | – | – | {al['n_binding']} | {al['share_bridge1']:.2f} | {al['n_rudder_binding']} | {al['rudder_mult_sum']:.1f} |")
            continue
        best = max(v["margin"] for v in t.values() if v["margin"] is not None and np.isfinite(v["margin"]))
        print(f"| {r['scene']} | {al['rel_diff']:.1e} | {al['margin_rcp']:.2f} | {al['lqg'][0]:.2f} ({al['lqg'][1]:+.1f}°) | "
              + " | ".join(f"{t[k]['margin']:.2f}" for k in ("1-parameter, all items", "3-parameter, all items",
                                                          "1-parameter, binding items (oracle)", "3-parameter, binding items (oracle)"))
              + f" | {al['margin_rcp'] - best:.2f} | {al['n_binding']} | {al['share_bridge1']:.2f} | {al['n_rudder_binding']} | {al['rudder_mult_sum']:.1f} |")
    for r in ok:
        sc = r.get("scaling")
        if not sc:
            continue
        print(f"\nTiming gap T (m) vs correlation length, {r['scene']}:")
        for grp, d in sc.items():
            print(f"  {grp}: " + "; ".join(f"{k}: current {v['current']['T']:.2f}, history {v['history']['T']:.2f}, history no floor {v['history, no model-error floor']['T']:.2f}"
                                          for k, v in d.items()))


if __name__ == "__main__":
    main()
