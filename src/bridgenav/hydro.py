"""Physics-based current fields at two consecutive bridges: depth-averaged shallow-water solutions (ANUGA).

The navigation benchmark of V2 draws the true current from the planner's own error model (a uniform flow plus a
Gaussian random error). Here the current comes from hydraulics instead: a straight river channel with a parabolic
cross-section and two bridges whose piers stand in rows across the whole river (the water flows through every
span; only one span per bridge is navigable). The flow accelerates between the piers, turns around them and leaves
wakes, and the field changes with the discharge, the bed roughness and the lateral distribution of the incoming
flow. A passage is planned on the solution for the forecast conditions and sailed in the solution for the true
ones, so the prediction error has physical structure and is not a sample of any planner model.

Scene coordinates are those of experiment.build_synthetic: the ship's path runs along +x from x = 0, bridge 1 at
s_b1 = approach_L * L with its navigation span centred at y = 0, bridge 2 at s_b1 + D with its navigation span at
y = off_L * L. Piers of each bridge repeat at the pitch width + pier_lat across the channel [bank_lo, bank_hi].
direction +1: the river flows along +x (a downbound passage); -1: along -x (upbound).

Solver: anuga (Geoscience Australia / ANU, open source; https://github.com/anuga-community/anuga_core).
Discharge enters through inlet operators near the upstream wall, split across the channel in proportion to
h^(5/3) (uniform-flow conveyance) times (1 + skew * eta), eta in [-1, 1] across the channel; the downstream
boundary holds the water level; banks and piers are reflective. After a spin-up the velocity is averaged in time.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, asdict

import numpy as np


@dataclass
class Reach:
    L: float = 105.0                 # ship length (m), GMS
    B: float = 9.5                   # ship beam (m)
    D_L: float = 3.0                 # bridge spacing / L
    off_L: float = 0.5               # lateral offset of the navigation spans / L
    width_B: float = 4.0             # clear span width / B
    approach_L: float = 4.0
    exit_L: float = 3.0
    pier_lat: float = 12.0           # pier width across the flow (m)
    pier_long: float = 25.0          # pier length along the flow (m)
    bank_lo: float = -110.0          # channel banks (scene y, m)
    bank_hi: float = 160.0
    h_thalweg: float = 10.0          # depth at the channel centre (m)
    h_bank: float = 4.0              # depth at the banks (m)
    margin_up: float = 400.0         # flow domain beyond the passage, upstream / downstream (m)
    margin_down: float = 300.0
    pier_clear: float = 10.0         # no pier closer than this to a bank (m)

    @property
    def D(self):
        return self.D_L * self.L

    @property
    def s_b1(self):
        return self.approach_L * self.L

    @property
    def s_b2(self):
        return self.s_b1 + self.D

    @property
    def total(self):
        return self.s_b2 + self.exit_L * self.L

    @property
    def width(self):
        return self.width_B * self.B

    def depth(self, y):
        yc = 0.5 * (self.bank_lo + self.bank_hi)
        e = np.clip((np.asarray(y, float) - yc) / (0.5 * (self.bank_hi - self.bank_lo)), -1.0, 1.0)
        return self.h_thalweg - (self.h_thalweg - self.h_bank) * e ** 2

    def mean_depth(self):
        y = np.linspace(self.bank_lo, self.bank_hi, 401)
        return float(np.mean(self.depth(y)))

    def area(self):
        return self.mean_depth() * (self.bank_hi - self.bank_lo)

    def pier_centres(self, centre):
        """Lateral centres of the piers of one bridge whose navigation span is centred at `centre`."""
        p = self.width + self.pier_lat
        first = centre + 0.5 * self.width + 0.5 * self.pier_lat
        ks = np.arange(-40, 41)
        ys = first + ks * p
        lo = self.bank_lo + self.pier_clear + 0.5 * self.pier_lat
        hi = self.bank_hi - self.pier_clear - 0.5 * self.pier_lat
        return [float(y) for y in ys if lo <= y <= hi]

    def piers(self):
        """Pier rectangles [(x0, y0), ...] (counter-clockwise) of both bridges."""
        out = []
        for xb, c in ((self.s_b1, 0.0), (self.s_b2, self.off_L * self.L)):
            for yc in self.pier_centres(c):
                x0, x1 = xb - 0.5 * self.pier_long, xb + 0.5 * self.pier_long
                y0, y1 = yc - 0.5 * self.pier_lat, yc + 0.5 * self.pier_lat
                out.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        return out

    def x_range(self, direction: int = 1):
        """Flow domain along x: margin_up on the side the river comes from, margin_down on the other."""
        if direction > 0:
            return -self.margin_up, self.total + self.margin_down
        return -self.margin_down, self.total + self.margin_up



REACH_KEYS = ("D_L", "off_L", "width_B", "approach_L", "exit_L", "pier_lat", "pier_long", "h_thalweg", "h_bank",
              "margin_up", "margin_down", "pier_clear")


def reach_from_cfg(cfg: dict, L: float = 105.0, B: float = 9.5) -> Reach:
    """Reach with the banks of experiment.build_synthetic (key river_half_L = r): bank_lo = -(r L + width),
    bank_hi = r L + width + max(off, 0), so that the navigation scene and the flow share the channel."""
    kw = {k: float(cfg[k]) for k in REACH_KEYS if k in cfg}
    r = Reach(L=L, B=B, **kw)
    h = float(cfg.get("river_half_L", 0.7))
    r.bank_lo = -(h * L + r.width)
    r.bank_hi = h * L + r.width + max(r.off_L * L, 0.0)
    return r


# ----------------------------------------------------------------------------- planner error model from an ensemble
LANES = (-15.0, 30.0, 75.0)       # lane centres across the passage corridor (m); +-12.5 m: 20 m gaps between lanes


def residual_stats(reach: Reach, pred, member, lanes=LANES, half=12.5, dx=50.0, win=10.0, edge=15.0):
    """Error of one ensemble member against the forecast solution inside the passage corridor (x in [0, total],
    y at least `edge` from the banks), relative to the forecast's mean speed Vc.

    a: discharge-scale ratio (mean along-channel speed of the member over that of the forecast).
    s, A: lane-mean direction-error profiles after removing the scale: stations every dx with windows +-win and
    lanes +-half that neither overlap nor touch (the local parts of different stations and lanes should be
    nearly independent for bridgenav.errfit).
    rel_t: along-channel residual; rel_n: cross residual without its laterally coherent part (the part the
    direction terms carry); rel_n_all: cross residual with only its global mean removed (the V2 view).
    efold_*: e-folding lengths along x (s) and across (n) of each component (t: along, n: cross, nall)."""
    xg, yg = pred["xg"], pred["yg"]
    hx, hy = float(xg[1] - xg[0]), float(yg[1] - yg[0])
    mx = (xg >= 0.0) & (xg <= reach.total)
    my = (yg >= reach.bank_lo + edge) & (yg <= reach.bank_hi - edge)
    x, y = xg[mx], yg[my]
    U0, V0 = pred["VX"][np.ix_(mx, my)], pred["VY"][np.ix_(mx, my)]
    U1, V1 = member["VX"][np.ix_(mx, my)], member["VY"][np.ix_(mx, my)]
    Vc = float(abs(np.mean(U0)))
    a = float(np.mean(U1) / np.mean(U0))
    RU, RV = U1 - a * U0, V1 - a * V0
    sp = np.maximum(np.abs(a * U0), 0.05)
    st = np.arange(x[0] + win, x[-1] - win + 1e-9, dx)
    A = np.full((len(st), len(lanes)), np.nan)
    for i, s in enumerate(st):
        ix = np.abs(x - s) < win
        for j, yl in enumerate(lanes):
            iy = np.abs(y - yl) <= half
            A[i, j] = float(np.mean(RV[np.ix_(ix, iy)]) / np.mean(sp[np.ix_(ix, iy)]))
    RVl = RV - RV.mean(axis=1, keepdims=True)          # without the laterally coherent part
    RVa = RV - RV.mean()
    return dict(a=a, Vc=Vc, s=st, A=A, rel_t=float(np.std(RU) / Vc), rel_n=float(np.std(RVl) / Vc),
                rel_n_all=float(np.std(RV) / Vc),
                efold_s_t=_efold(RU, 0, hx), efold_n_t=_efold(RU, 1, hy),
                efold_s_n=_efold(RVl, 0, hx), efold_n_n=_efold(RVl, 1, hy),
                efold_s_nall=_efold(RVa, 0, hx), efold_n_nall=_efold(RVa, 1, hy))


def _efold(R, axis, h):
    R = R - R.mean()
    var = np.mean(R ** 2)
    if var <= 0.0:
        return float(h)
    n = R.shape[axis]
    for k in range(1, n - 1):
        a, b = (R[:-k], R[k:]) if axis == 0 else (R[:, :-k], R[:, k:])
        if np.mean(a * b) / var < math.exp(-1):
            return float(k * h)
    return float(n * h)


def planner_models(stats):
    """Planner error models (run_rcp_bench `unc` dicts, amplitudes relative to the mean speed) from the residual
    statistics of a set of members.

    "mid": global + mid-scale direction error (bridgenav.errfit) and the cross field without its laterally coherent
    part; "v2": one global rotation and the cross field with only its global mean removed (V2's view). Both have
    about the same error budget. Along and cross components have their own correlation lengths (ell, ell_n for
    the along component; ell_cross, ell_cross_n for the cross component)."""
    from .errfit import fit
    rms = lambda key: float(math.sqrt(np.mean([s[key] ** 2 for s in stats])))        # noqa: E731
    length = lambda key: round(float(np.mean([s[key] for s in stats]) / math.sqrt(2.0)), 1)   # noqa: E731
    sd_scale = float(math.sqrt(np.mean([(s["a"] - 1.0) ** 2 for s in stats])))
    data = [(s["s"], s["A"]) for s in stats]
    fm, f0 = fit(data, mid=True), fit(data, mid=False)
    base = dict(rel=True, sd_scale=round(sd_scale, 4), sd_field=round(rms("rel_t"), 4), ell=length("efold_s_t"),
                ell_n=length("efold_n_t"), sd_min=0.02, spectrum="se", K=64)
    mid = dict(base, sd_dir_deg=round(math.degrees(fm["sd_g"]), 2), sd_dir_mid_deg=round(math.degrees(fm["sd_m"]), 2),
               ell_dir=float(fm["ell"]), sd_field_n=round(rms("rel_n"), 4), ell_cross=length("efold_s_n"),
               ell_cross_n=length("efold_n_n"))
    v2 = dict(base, sd_dir_deg=round(math.degrees(f0["sd_g"]), 2), sd_field_n=round(rms("rel_n_all"), 4),
              ell_cross=length("efold_s_nall"), ell_cross_n=length("efold_n_nall"))
    lr = 2.0 * (f0["nll"] - fm["nll"])
    diag = dict(ell_dir_over_local=float(fm["ell"] / max(length("efold_s_n"), 1e-9)),
                dir_total_deg=float(math.degrees(math.hypot(fm["sd_g"], fm["sd_m"]))),
                floor_deg=None)                         # filled in by the caller, which knows the mean speed
    return dict(mid=mid, v2=v2, fit_mid=fm, fit_v2=f0, lr=float(lr), diag=diag)


def bed_perturbation(bed: dict, reach: Reach):
    """dz(x, y) (m, absolute coordinates): a change of the river bed between the forecast's bathymetry and the
    true one, as left by migrating bars, dunes and scour between surveys. Squared-exponential random field (K
    random Fourier features) with standard deviation bed["sd"] and lengths bed["ell_x"], bed["ell_y"],
    tapered to zero within bed["taper"] of the banks; bed["seed"] fixes the realisation."""
    rng = np.random.default_rng(int(bed["seed"]))
    K = int(bed.get("K", 64))
    kx = rng.normal(0.0, 1.0 / float(bed["ell_x"]), K)
    ky = rng.normal(0.0, 1.0 / float(bed["ell_y"]), K)
    ph = rng.uniform(0.0, 2.0 * math.pi, K)
    amp = rng.normal(0.0, 1.0, K) * math.sqrt(2.0 / K) * float(bed["sd"])
    taper = float(bed.get("taper", 30.0))

    def dz(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        f = (amp * np.cos(np.multiply.outer(x, kx) + np.multiply.outer(y, ky) + ph)).sum(axis=-1)
        d = np.minimum(y - reach.bank_lo, reach.bank_hi - y)
        return f * np.clip(d / taper, 0.0, 1.0)
    return dz


def elevation_function(reach: Reach, bed: dict | None, xll: float, yll: float):
    """Bed elevation as anuga's quantity functions need it: their (x, y) are RELATIVE to the mesh's lower-left
    corner (xll, yll); the reach's section and the bed change are defined in absolute coordinates."""
    dz = bed_perturbation(bed, reach) if bed else None

    def elevation(x, y):
        xa, ya = np.asarray(x, float) + xll, np.asarray(y, float) + yll
        z = -reach.depth(ya)
        return z + dz(xa, ya) if dz is not None else z
    return elevation


def discharge_for(reach: Reach, mean_speed: float) -> float:
    """Discharge (m^3/s) whose cross-section mean speed is `mean_speed` (m/s)."""
    return float(mean_speed * reach.area())


def run_flow(reach: Reach, Q: float, manning: float = 0.03, skew: float = 0.0, direction: int = 1,
             t_spin: float = 1500.0, t_avg: float = 600.0, yieldstep: float = 10.0, area_max: float = 40.0,
             area_fine: float = 5.0, grid_h: float = 5.0, n_inlets: int = 9, name: str = "flow", datadir: str | None = None,
             bed: dict | None = None, verbose: bool = False):
    """Steady (time-averaged) depth-averaged velocity of the reach on the scene grid. bed: optional change of the
    river bed (bed_perturbation) relative to the reach's parabolic section.

    Returns dict(xg, yg, VX, VY (len(xg), len(yg); m/s, scene frame), H (depth), VX_last, VY_last (last
    snapshot), meta). Mesh: maximum triangle area area_max, area_fine within 60 m upstream and 200 m downstream of
    each bridge (in the flow direction)."""
    import anuga

    t0 = time.time()
    xlo, xhi = reach.x_range(direction)
    ylo, yhi = reach.bank_lo, reach.bank_hi
    up_x = xlo if direction > 0 else xhi
    bounding = [(xlo, ylo), (xhi, ylo), (xhi, yhi), (xlo, yhi)]
    tags = {"bank_lo": [0], "east": [1], "bank_hi": [2], "west": [3]}
    regions = []
    gap = 10.0          # refinement zones stop short of the banks: a thin strip would force sliver triangles
    for xb in (reach.s_b1, reach.s_b2):
        a, b = (xb - 60.0, xb + 200.0) if direction > 0 else (xb - 200.0, xb + 60.0)
        a, b = max(a, xlo + gap), min(b, xhi - gap)
        regions.append(([(a, ylo + gap), (b, ylo + gap), (b, yhi - gap), (a, yhi - gap)], area_fine))
    holes = reach.piers()
    domain = anuga.create_domain_from_regions(bounding, tags, maximum_triangle_area=area_max,
                                              interior_regions=regions, interior_holes=holes,
                                              hole_tags=[{"pier": [0, 1, 2, 3]} for _ in holes], verbose=False)
    domain.set_name(name)
    if datadir:
        domain.set_datadir(datadir)
    domain.set_store(False)
    domain.set_flow_algorithm("DE1")
    domain.set_minimum_storable_height(0.01)

    # anuga passes coordinates RELATIVE to the mesh's lower-left corner to quantity functions and stores the
    # centroids that way: shift by the geo-reference (inlet regions and holes are given in absolute coordinates)
    elevation = elevation_function(reach, bed, float(domain.geo_reference.get_xllcorner()),
                                   float(domain.geo_reference.get_yllcorner()))
    domain.set_quantity("elevation", elevation, location="centroids")
    domain.set_quantity("friction", float(manning), location="centroids")
    domain.set_quantity("stage", 0.0, location="centroids")
    U0 = Q / reach.area()

    def xmom(x, y):
        return direction * U0 * np.maximum(-elevation(x, y), 0.5)

    domain.set_quantity("xmomentum", xmom, location="centroids")
    domain.set_quantity("ymomentum", 0.0, location="centroids")

    wall = anuga.Reflective_boundary(domain)
    out = anuga.Transmissive_n_momentum_zero_t_momentum_set_stage_boundary(domain=domain, function=lambda t: 0.0)
    down_tag, up_tag = ("east", "west") if direction > 0 else ("west", "east")
    domain.set_boundary({"bank_lo": wall, "bank_hi": wall, "pier": wall, up_tag: wall, down_tag: out})

    # inflow: n_inlets operators across the channel, conveyance-weighted and skewed
    edges = np.linspace(ylo + 1.0, yhi - 1.0, n_inlets + 1)
    yc = 0.5 * (edges[:-1] + edges[1:])
    eta = (yc - 0.5 * (ylo + yhi)) / (0.5 * (yhi - ylo))
    w = reach.depth(yc) ** (5.0 / 3.0) * np.clip(1.0 + skew * eta, 0.05, None)
    w = w / w.sum()
    x_in = (up_x + 20.0, up_x + 50.0) if direction > 0 else (up_x - 50.0, up_x - 20.0)
    ops = []
    for (a, b), wi in zip(zip(edges[:-1], edges[1:]), w):
        poly = [(x_in[0], a), (x_in[1], a), (x_in[1], b), (x_in[0], b)]
        ops.append(anuga.Inlet_operator(domain, poly, Q=float(Q * wi)))

    cabs = domain.get_centroid_coordinates(absolute=True)
    cx, cy = cabs[:, 0], cabs[:, 1]
    xm = domain.quantities["xmomentum"]
    ym = domain.quantities["ymomentum"]
    st = domain.quantities["stage"]
    el = domain.quantities["elevation"]
    su = np.zeros(len(cx))
    sv = np.zeros(len(cx))
    sh = np.zeros(len(cx))
    n_avg = 0
    for t in domain.evolve(yieldstep=yieldstep, finaltime=t_spin + t_avg):
        if verbose and int(round(t)) % 300 == 0:
            print(f"  t = {t:6.0f} s  wall {time.time() - t0:6.0f} s", flush=True)
        if t > t_spin + 1e-9:
            h = np.maximum(st.centroid_values - el.centroid_values, 0.0)
            hs = np.maximum(h, 0.05)
            su += xm.centroid_values / hs
            sv += ym.centroid_values / hs
            sh += h
            n_avg += 1
    u_last = xm.centroid_values / np.maximum(st.centroid_values - el.centroid_values, 0.05)
    v_last = ym.centroid_values / np.maximum(st.centroid_values - el.centroid_values, 0.05)
    xg = np.arange(-50.0, reach.total + 50.0 + 1e-9, grid_h)
    yg = np.arange(ylo, yhi + 1e-9, grid_h)
    G = np.stack(np.meshgrid(xg, yg, indexing="ij"), -1).reshape(-1, 2)
    VX, VY, H = _to_grid(cx, cy, [su / n_avg, sv / n_avg, sh / n_avg], G, (len(xg), len(yg)))
    VXl, VYl = _to_grid(cx, cy, [u_last, v_last], G, (len(xg), len(yg)))
    meta = dict(reach=asdict(reach), Q=float(Q), manning=float(manning), skew=float(skew), direction=int(direction),
                bed=({k: (float(v) if isinstance(v, (int, float)) else v) for k, v in bed.items()} if bed else None),
                t_spin=t_spin, t_avg=t_avg, n_avg=n_avg, n_triangles=int(len(cx)), area_max=area_max,
                area_fine=area_fine, mean_speed=float(Q / reach.area()), cpu=float(time.time() - t0))
    return dict(xg=xg, yg=yg, VX=VX, VY=VY, H=H, VX_last=VXl, VY_last=VYl, meta=meta)


def _to_grid(cx, cy, values, G, shape):
    """Linear interpolation of centroid values to grid points; points without data (piers, edges) take the
    nearest centroid value."""
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    P = np.column_stack([cx, cy])
    out = []
    for v in values:
        f = LinearNDInterpolator(P, v)
        g = f(G)
        bad = ~np.isfinite(g)
        if bad.any():
            g[bad] = NearestNDInterpolator(P, v)(G[bad])
        out.append(g.reshape(shape))
    return out


def save_field(path, res):
    """Atomic write (a temporary file in the same folder, then a rename): an interrupted run never leaves a
    truncated field that a resumed run would take as done."""
    import os
    import tempfile
    from pathlib import Path
    path = Path(path)
    fd, tmp = tempfile.mkstemp(suffix=".npz", dir=str(path.parent))
    os.close(fd)
    try:
        np.savez_compressed(tmp, xg=res["xg"], yg=res["yg"], VX=res["VX"], VY=res["VY"], H=res["H"],
                            VX_last=res["VX_last"], VY_last=res["VY_last"], meta=np.array(repr(res["meta"])))
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def load_field(path):
    z = np.load(path, allow_pickle=False)
    import ast
    return dict(xg=z["xg"], yg=z["yg"], VX=z["VX"], VY=z["VY"], H=z["H"], VX_last=z["VX_last"], VY_last=z["VY_last"],
                meta=ast.literal_eval(str(z["meta"])))


def field_current(f, snapshot=False, scale=1.0):
    """currents.Gridded (CasADi B-spline) of a field; snapshot=True uses the last instantaneous solution."""
    from .currents import Gridded
    VX, VY = (f["VX_last"], f["VY_last"]) if snapshot else (f["VX"], f["VY"])
    return Gridded(f["xg"], f["yg"], scale * VX, scale * VY)


if __name__ == "__main__":
    import sys
    r = Reach()
    Q = discharge_for(r, 0.8 * 2.777)
    print(f"reach: total {r.total:.0f} m, bridges at {r.s_b1:.0f} / {r.s_b2:.0f} m, piers {len(r.piers())}, "
          f"mean depth {r.mean_depth():.2f} m, area {r.area():.0f} m^2, Q {Q:.0f} m^3/s")
    res = run_flow(r, Q, t_spin=float(sys.argv[1]) if len(sys.argv) > 1 else 900.0, t_avg=300.0,
                   area_max=float(sys.argv[2]) if len(sys.argv) > 2 else 60.0,
                   area_fine=float(sys.argv[3]) if len(sys.argv) > 3 else 8.0, verbose=True)
    print({k: v for k, v in res["meta"].items() if k != "reach"})
    save_field(sys.argv[4] if len(sys.argv) > 4 else "flow_proto.npz", res)
