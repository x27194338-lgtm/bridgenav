"""Shallow-water benchmark plumbing: geometry consistency and the ensemble calibration (no ANUGA run)."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "src"))

from bridgenav.experiment import build_synthetic  # noqa: E402
from bridgenav.hydro import reach_from_cfg, residual_stats, planner_models  # noqa: E402

CFG = dict(vessel="gms", D_L=3.0, off_L=0.5, width_B=4.0, approach_L=4.0, exit_L=3.0, pier_lat=12.0, pier_long=25.0,
           river_half_L=0.7, Vc=0.0, direction=1, oblique_deg=0.0)


def test_flow_domain_matches_navigation_scene():
    sc, x0, meta = build_synthetic(CFG)
    r = reach_from_cfg(CFG, L=meta["L"], B=meta["B"])
    assert math.isclose(sc.bank_left(0.0), r.bank_lo) and math.isclose(sc.bank_right(0.0), r.bank_hi)
    assert math.isclose(r.s_b1, meta["s_b1"]) and math.isclose(r.s_b2, meta["s_b2"]) and math.isclose(r.total, meta["total"])
    hydro_piers = {(round(np.mean([p[0] for p in q]), 3), round(np.mean([p[1] for p in q]), 3)) for q in r.piers()}
    nav_piers = set()
    for (s_b, lo, hi) in sc.openings:                   # the piers flanking each navigation span
        for yc in (lo - 0.5 * r.pier_lat, hi + 0.5 * r.pier_lat):
            nav_piers.add((round(s_b, 3), round(yc, 3)))
    assert nav_piers <= hydro_piers, (nav_piers, hydro_piers)


def _field(xg, yg, U, ang, a=1.0):
    X, Y = np.meshgrid(xg, yg, indexing="ij")
    VX = a * U * np.cos(ang(X)) + 0 * Y
    VY = a * U * np.sin(ang(X)) + 0 * Y
    return dict(xg=xg, yg=yg, VX=VX, VY=VY)


def test_calibration_recovers_scale_and_mid_scale_rotation():
    r = reach_from_cfg(CFG)
    xg = np.arange(-50.0, r.total + 50.0 + 1e-9, 5.0)
    yg = np.arange(r.bank_lo, r.bank_hi + 1e-9, 5.0)
    pred = _field(xg, yg, 1.8, lambda x: 0.0 * x)
    rng = np.random.default_rng(3)
    stats = []
    for i in range(10):
        k, ph, amp = rng.normal(0, 1 / 200.0, 16), rng.uniform(0, 2 * np.pi, 16), rng.normal(0, 1, 16) * math.sqrt(2 / 16)
        ang = lambda x, k=k, ph=ph, amp=amp: math.radians(2.0) * (amp[None, None, :] * np.cos(k * x[..., None] + ph)).sum(-1)
        f = _field(xg, yg, 1.8, ang, a=1.0 + 0.1 * rng.standard_normal())
        f["VY"] = f["VY"] + 0.02 * rng.standard_normal(f["VY"].shape)      # local (white) part
        stats.append(residual_stats(r, pred, f))
    m = planner_models(stats)
    assert 0.03 < m["mid"]["sd_scale"] < 0.2
    assert m["fit_mid"]["sd_m"] > m["fit_mid"]["sd_g"]                          # the rotation varies along the reach
    assert 0.8 < math.degrees(m["fit_mid"]["sd_m"]) < 3.5 and 80 <= m["fit_mid"]["ell"] <= 400
    assert m["lr"] > 10


def test_bed_elevation_uses_absolute_coordinates_in_anuga():
    """anuga hands quantity functions coordinates relative to the mesh corner: the bed must land where intended."""
    import anuga
    from bridgenav.hydro import elevation_function, bed_perturbation
    r = reach_from_cfg(CFG)
    xlo, xhi = -400.0, -100.0                       # offset domain, as in run_flow (the corner is not the origin)
    d = anuga.create_domain_from_regions([(xlo, r.bank_lo), (xhi, r.bank_lo), (xhi, r.bank_hi), (xlo, r.bank_hi)],
                                         {"a": [0], "b": [1], "c": [2], "e": [3]}, maximum_triangle_area=400.0)
    bed = dict(sd=0.75, ell_x=150.0, ell_y=60.0, taper=30.0, K=64, seed=11)
    d.set_quantity("elevation", elevation_function(r, bed, d.geo_reference.get_xllcorner(), d.geo_reference.get_yllcorner()),
                   location="centroids")
    c = d.get_centroid_coordinates(absolute=True)
    want = -r.depth(c[:, 1]) + bed_perturbation(bed, r)(c[:, 0], c[:, 1])
    assert np.allclose(d.quantities["elevation"].centroid_values, want, atol=1e-9)


def test_bed_perturbation_statistics_and_taper():
    from bridgenav.hydro import bed_perturbation
    r = reach_from_cfg(CFG)
    x = np.linspace(0.0, 2000.0, 401)
    y = np.full_like(x, 0.5 * (r.bank_lo + r.bank_hi))
    vals = np.concatenate([bed_perturbation(dict(sd=0.75, ell_x=150.0, ell_y=60.0, seed=s), r)(x, y) for s in range(60)])
    assert 0.6 < np.std(vals) < 0.9
    edge = bed_perturbation(dict(sd=0.75, ell_x=150.0, ell_y=60.0, seed=1), r)(x, np.full_like(x, r.bank_lo))
    assert np.allclose(edge, 0.0)
