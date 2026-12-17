"""Measured current fields in tight two-bridge geometry ("real-current benchmark").

The St. Louis ADCP surveys (USGS, May 2016, August 2020, May 2024; 7 transects each between s ~ 1940 and
2440 m of the downbound sailing line, around the Poplar Street bridge) give real depth-averaged
velocity fields and, between surveys, real prediction errors. The St. Louis spans are wide (169-293 m),
so failures are rare there. This module maps the measured fields into the synthetic two-bridge scene
(experiment.build_synthetic: offset openings of 4 beams), so that a ship plans with one survey (rescaled
to the mean speed of another: known discharge) and sails in the measured field of the other, through
tight openings: the error is real (non-Gaussian, non-stationary, the survey-to-survey change of the flow
pattern) and not drawn from the planner's error model.

Mapping (scene x along the straight path, y = n to the left of the path; bridge 2 at x = s_b2):
  downbound (direction +1): s_ch = S2 + (x - s_b2),  n_ch = n0 + y
  upbound   (direction -1): s_ch = S2 - (x - s_b2),  n_ch = n0 - y
  (V_x, V_y) = direction * (v_t, v_n)(s_ch, n_ch)   (channel components of the survey field)
S2 is chosen so that the critical last ~250 m before bridge 1 and both bridges lie inside the measured
section; beyond it the survey field is held constant along the channel (currents_adcp.ADCPField).
"""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np

from .currents import Gridded
from .currents_adcp import load_usgs_da_velocity, to_path_frame, ADCPField
from .pathref import RefPath
from .realscene import load_site

SURVEYS = {"2016": "data/usgs_stl_2016", "2020": "data/usgs_stl_2020", "2024": "data/usgs_stl_2024"}
CELL = "data/ienc/U37UM155/x/ENC_ROOT/U37UM155/U37UM155.000"
CENTER = (38.6220, -90.1800)
MEASURED = (1940.0, 2440.0)        # s range of the downbound sailing line covered by all three surveys


@lru_cache(maxsize=4)
def survey_field(root, survey):
    """ADCPField of one survey in the frame of the downbound St. Louis sailing line."""
    root = Path(root)
    site = load_site(str(root / CELL), *CENTER, half_m=1700.0, name="StLouis")
    sl = site.sailing_line
    if sl[0, 0] < sl[-1, 0]:
        sl = sl[::-1]
    path = RefPath(sl, ds=2.0, smooth_m=60.0)
    csv = sorted((root / SURVEYS[survey]).rglob("*DA-velocity.csv"))[0]
    x, y, vx, vy = load_usgs_da_velocity(csv, site.E0, site.N0)
    s, n, vt, vn = to_path_frame(path, x, y, vx, vy)
    return ADCPField(path, s, n, vt, vn)


def mapped_current(field, s_b2, S2, n0, direction, x_max, y_half=160.0, h=5.0, scale=1.0):
    """Gridded (CasADi B-spline) scene current from a survey field (see the module docstring)."""
    xg = np.arange(-50.0, x_max + 50.0 + h, h)
    yg = np.arange(-y_half, y_half + h, h)
    VX = np.zeros((len(xg), len(yg)))
    VY = np.zeros_like(VX)
    d = 1.0 if direction > 0 else -1.0
    for i, x in enumerate(xg):
        s_ch = S2 + d * (x - s_b2)
        pt, pn = field.profile_at(s_ch)
        for j, y in enumerate(yg):
            n_ch = n0 + d * y
            vt = float(np.interp(n_ch, field.n_grid, pt))
            vn = float(np.interp(n_ch, field.n_grid, pn))
            VX[i, j] = d * scale * vt
            VY[i, j] = d * scale * vn
    return Gridded(xg, yg, VX, VY)


def anchor(direction, D, margin=40.0):
    """Channel coordinate S2 of bridge 2: downbound near the downstream end of the measured section,
    upbound near its upstream end, so that bridge 1 (D upstream along the ship's track) and the last
    stretch before it lie inside the section."""
    lo, hi = MEASURED
    return hi - margin if direction > 0 else lo + margin


def build_semireal(sc_geom, meta, root, prior, truth, direction, n0, mean_speed, speed=None):
    """(plan scenario, truth scenario, info): sc_geom is a synthetic scene (no current) from
    experiment.build_synthetic; the plan scenario sails the prior survey rescaled to the truth's mean
    speed (known discharge), the truth scenario the measured field of the truth survey. speed: if given,
    both fields are rescaled so that the truth's mean along-channel speed is `speed` (m/s); the relative
    error structure of the pair is unchanged."""
    root = str(Path(root))
    S2 = anchor(direction, meta["D"])
    x_max = float(meta["total"])
    f_truth = survey_field(root, str(truth))
    f_prior = survey_field(root, str(prior))
    kt = 1.0 if speed is None else float(speed) / mean_speed[str(truth)]
    kp = kt * mean_speed[str(truth)] / mean_speed[str(prior)]
    cur_t = mapped_current(f_truth, meta["s_b2"], S2, n0, direction, x_max, scale=kt)
    cur_p = mapped_current(f_prior, meta["s_b2"], S2, n0, direction, x_max, scale=kp)
    info = dict(S2=S2, S1=S2 - (1 if direction > 0 else -1) * meta["D"], n0=n0, direction=direction,
                scale_prior=kp, scale_truth=kt, mean_speed=kt * mean_speed[str(truth)], measured=MEASURED)
    return replace(sc_geom, current=cur_p), replace(sc_geom, current=cur_t), info
