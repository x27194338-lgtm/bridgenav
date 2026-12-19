# Data behind the manuscript figures (experiments/v2/figdata.py; figures by experiments/v2/figures_paper.py)

## Fig. 1 passages (GMS, D = 3L, Uc = 0.8U, W = 4B; benchmark runs 0-99 re-simulated)

- V1: 48 of 100 passages touched a pier; median minimum clearance 0.46 m
- LQG: 16 of 100 passages touched a pier; median minimum clearance 2.78 m
- RCP: 0 of 100 passages touched a pier; median minimum clearance 3.50 m
- The first three runs of each navigator reproduce the archived benchmark clearances exactly (checked 2026-12-18).

## Fig. 3 policy (same scene, RCP's plan, closed form)

- tracker only: sd of the lateral offset 7.68 m at bridge 1, 8.62 m at bridge 2
- LQG: sd of the lateral offset 3.34 m at bridge 1, 3.38 m at bridge 2
- RCP: sd of the lateral offset 2.02 m at bridge 1, 2.87 m at bridge 2
- RCP risk-calibrated clearance of the re-solved policy: 1.98 m

## Fig. 2 St. Louis direction errors (prior rescaled to the later survey's mean speed)

- 2016 -> 2020: sd 2.54 deg, mean +2.40 deg, 5-95 % range [-1.6, +6.6] deg
- 2020 -> 2024: sd 2.59 deg, mean -3.05 deg, 5-95 % range [-7.4, +1.2] deg
- 2016 -> 2024: sd 1.70 deg, mean -0.66 deg, 5-95 % range [-3.0, +2.3] deg

## JMSE figure set (experiments/v2/figures_jmse.py, paper_jmse/figs; checked 2026-12-18 night)

Fig. 4 (mechanism), same scene as Fig. 1, data from figdata.passages (100 runs) and figdata.policy (closed form):
- realisation: run 5 (0-based), the first run in which V1 touches bridge 2; in it V1 touches, LQG and RCP do not.
- correction shown: station 59 of 91, 2.43 L after the first bridge axis (bridge 2 at 3.0 L); stations every 15 m
  from -6 L.
- weights of the measured cross-channel current error in that correction (deg of rudder per m/s):
  - RCP: first measurement (-6 L) -18.7; stations around bridge 1 (-0.9 L to +0.6 L) -4.5 to -14.2; between the
    bridges (+0.7 L to +2.1 L) +3.3 to +15.4; last station before the correction +30.8.
  - LQG: first measurement -3.5; all other earlier stations between -0.4 and -4.4; the last two +9.4 and -8.6.
- closed-form sd of the lateral offset on RCP's plan at bridge 1 / bridge 2 (as in the section above): tracking
  7.68 / 8.62 m, LQG 3.34 / 3.38 m, RCP 2.02 / 2.87 m; at the end of the passage (7 L): 9.6, 4.9 and 10.0 m (RCP
  spends no rudder after the last pier).

Fig. 2 (site): transect centres (along the sailing line, m) 2016: 1953, 2035, 2117, 2207, 2265, 2347, 2422; 2020:
1943, 2021, 2113, 2202, 2261, 2341, 2425; 2024: 1948, 2032, 2118, 2205, 2274, 2358, 2434. Arrows: the later survey's
measured depth-averaged velocity minus the earlier survey's interpolated field rescaled to the later mean speed, at a
subsample of the later survey's samples. Mean direction errors unchanged: +2.40, -3.05, -0.66 deg.

## Third visual redesign (experiments/v2/figures_v3.py -> paper_jmse/figs fig1-fig8, figA_bench; 2026-12-18 late)

Renders: experiments/v2/blender/scene_fig1.py (Fig. 1a) and scene_fig4.py (Fig. 4), Blender 4.5.18 LTS, Cycles,
input results/v2_local/figdata/scene3d.npz (experiments/v2/scene_export.py, from passages.npz and policy.npz).

Fig. 4 (concept) and Section 4.2 text, scene of Fig. 1, closed form on RCP's plan (scene3d.npz sd_*):
- sd of the lateral offset at bridge 1 / bridge 2: tracking 7.68 / 8.62 m, H2 (LQG) 3.34 / 3.38 m, RCP 2.02 / 2.87 m.
- RCP's feedback after bridge 2: max |row| 25.2 deg per m/s at 3.14 L, 1.26 at 3.71 L, <= 3e-7 from 3.86 L on
  (zero to solver precision; the stern clears bridge 2's piers when midship is at 3.62 L). LQG's rows stay 6-8.
- arrows: 100 x the realised cross-channel current error (hero run 5, RCP) at the stations behind the ship (X = 150 m).

Fig. 7 (policy anatomy), correction at station 59 of 91 (2.43 L), as in the Fig. 4 entry above:
- the 32 stations before -1.5 L (not plotted): RCP -7.32 to +3.55 deg per m/s apart from the first measurement
  (-18.65); H2 -1.57 to +0.43 apart from the first (-3.48).
- drift panel: hero run 5; RCP's deviation from its plan at bridge 2 is 9.10 m, the largest of the 100 runs
  (simulated sd 3.48 m).

Fig. 2: the St. Louis site arrays are x = N - N0, y = E - E0 (bridgenav.realscene / currents_adcp), i.e. a
north-east (NED-type) frame, consistent with the MMG convention (y to starboard). The path frame's +n therefore
points to starboard (right) of the sailing direction on the north-up chart. Panels b-d are drawn as a proper rotation
of the chart (n increasing to the left, s downwards; checked in code with an assertion); colour > 0 = measured flow
turned clockwise from the predicted one, seen from above. The St. Louis simulations are geographically faithful
(not mirrored). Synthetic-scene plan views draw y upwards (a view from below in NED terms); the manuscript now
defines n as "positive upwards in the plan views" instead of "to the left".

Fig. 3c: err = atan2 of the member's velocity minus atan2 of the forecast's: positive = anticlockwise in the plotted
(x, y-up) view. Dashed line: RCP's plan of Fig. 1 shifted into the reach frame (B1 at s_b1).

Fig. 5: counts equal Table 3 (21:2, 19:3, 7:0, 18:4); one CC-LQG scene and one HFB scene lie within +-0.05 m.
Figs. 6 and 8: numbers unchanged (envelope_ci.md, method_theory_gms.md, method_theory_kvlcc2.md).

## Figure 2 revision (2026-12-18, after the user's North et al. / Piton et al. references)

- Measured vs interpolated: for each pair the later survey's transects inside the mapped section (5 per survey:
  s = 2021, 2113, 2202, 2261, 2341 m for 2020; 2032, 2118, 2205, 2274, 2358 m for 2024) are drawn along their actual
  ADCP tracks in full colour, using the error field at the transect position (each transect smoothed across the
  channel with the 15-m Gaussian of ADCPField); the linear interpolation between transects is muted (white 40 %).
- Vectors: residual (measured later survey minus rescaled earlier survey) from the RT/RN fields at the transect
  positions, every 45 m across the channel; magnitudes at 30-m points: median 0.12 / 0.19 / 0.08 m/s, maximum
  0.48 / 0.77 / 0.19 m/s (2016-2020 / 2020-2024 / 2016-2024).
- Sign: colour and profile now positive anticlockwise seen from above (minus the +n convention), matching Fig. 3c;
  direction error range in the section -10.7 to +11.5 deg (colour bar saturates at +-8 deg, extended ends).
- Context: bed elevation of the May 2024 USGS multibeam survey (Rivers 2026, doi:10.5066/P14QYF7K; CUBE surface,
  1,020,785 soundings, UTM 15N NAD83, NAVD88), averaged in 2-m cells (`python experiments/v2/figdata.py bathy` ->
  stl_bathy.npz), Gaussian-smoothed over 10 m for the 2-m contours in b-d and hillshaded unsmoothed in a. NAD83 vs
  WGS84 UTM differ by about 1 m, negligible at figure scale. Panel a also shows the May 2024 ADCP transects.
- Panel e: markers = mean across the section at the measured transects, bars = interquartile range across the
  section there; lines = mean of the interpolated field.

## Figures 4 and 7 made consistent with the deployed policy (2026-12-19, reviewer point on Figure 7)
- Before: panels 7c-d and the blue band of Fig. 4 came from the cone program re-solved with per-station gains
  (method_theory.design), while panel 7b showed the simulated passages of the deployed block-2 policy; the arrows of
  Fig. 4 and the dots of 7a were labelled "measured" but show the true error of the simulation at the stations.
- Now (figdata.py policy): L_rcp = the deployed station-level gains of the cached RCP plan record (H Lam P, block 2),
  sd_rcp = its closed-form lateral sd; the re-solved policy is kept as L_rcp_resolved / sd_rcp_resolved; L_lqg = the
  H2 design with the tracking weights on RCP's plan (reference, not the LQG navigator, which sails V1's plan).
- Lateral sd at the two bridges (closed form, RCP's plan): tracking alone 7.68 / 8.62 m; H2 3.34 / 3.38 m; deployed
  RCP 2.14 / 3.02 m; re-solved RCP 2.02 / 2.87 m. Simulated sd of RCP at bridge 2 (100 runs): 3.48 m.
- Correction half a ship length before bridge 2 (interval 59, x = 2.43 L): deployed weights use stations up to
  x = 2.14 L (H2: 2.29 L); weights shown for -1.5 L to 2.43 L: RCP -15.7 to +20.8 deg per m/s (pairs), H2 -8.6 to
  +9.4; the 32 earlier stations: RCP -6.5 to +2.3 apart from the first pair (-9.7 each), H2 -1.6 to +0.4 apart from the
  first station (-3.5).
- Fig. 7a: dots and shading now mark the stations whose measured means enter the correction (nonzero deployed
  weight); Fig. 4 key: "current error at the stations (x100)". Fig. 4 re-rendered with the manuscript settings
  (scene_fig4.py docstring) because the blue band changed (deployed sd).
