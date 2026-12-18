# Figure and manuscript redesign brief (2026-12-18, after the user's third figure critique)

Status: the user rejected the "maritime" figure set (figures_maritime.py) as an imitation: cluttered trajectories
and red hull outlines, competing elements, overlapping annotations, fragmented warm/blue palettes, a pastel blue
background everywhere, text inside plots, and a method figure (Fig. 4) that needs the paragraphs to be understood.
They asked for a fundamental rethink, as researcher and scientific illustrator, and for the official **JMSE (MDPI)**
template (downloaded with permission: external/mdpi_template/, MDPI_template_ACS.zip of 15 Dec 2026; class
Definitions/mdpi.cls, option `jmse`; Palatino text; full figure width = \textwidth + \extralength (4.61 cm)
via adjustwidth).

## Non-negotiables from the user
- Study the named reference figures at high resolution: Wang 2025 Figs. 1-3, 7-10, 20-24, 31-37, 38-40;
  Zuo 2026 Figs. 1-3, 4-5, 6-8, 9-14, 15, 17-18. Learn selectively; compare side by side at print size.
- Every figure: one scientific question, a message readable in seconds, deliberate hierarchy; merge/split/remove
  freely; no obligation to keep seven figures.
- Colour system: restrained, professional, meaningful; proposed vs competitors vs references vs uncertainty;
  consistent identity per method; CVD- and greyscale-safe; neutral backgrounds for plots; proper sequential and
  diverging maps with consistent limits; no default palettes, no pastel infographic backgrounds, no decorative
  maritime symbols.
- Fig. 1 (problem): no 100 tangled tracks or piles of red hulls. Aggregate (envelopes, density, representative
  configurations chosen by a transparent rule identical for all methods), keep true scale, distinguish hull
  occupancy, centreline tracks, statistical envelopes and schematics; show where the ship goes, why it is hard,
  where contacts happen, how RCP changes the outcome.
- Fig. 2 (St. Louis): fix colliding titles, dense arrows, unbalanced layout; geography -> local flow -> finding;
  measured vs interpolated must be distinguishable; do not suggest resolution the ADCP transects do not have.
- Fig. 3 (ANUGA): keep, refine streamlines, hierarchy piers/spans/flow, colour normalisation; link to navigation;
  simulated vs measured distinction.
- Fig. 4 (RCP method): fundamental redesign; the distinctive idea understandable before the maths; separate the
  conceptual overview from the quantitative mechanism if clearer; distinguish feedback weights from measured
  current values, and information timing from the onset of drift; no generic flowchart.
- Fig. 5 (benchmark): statistical design suited to paired scenes; magnitude, consistency, variability; keep
  negative cases and outliers visible; concise method identifiers.
- Fig. 6 (envelope): centre on "how much more current at 5 % failure, how reliable"; the 5 % region must be
  visible (magnify); unambiguous identification of every curve (coincident 47 % endpoints of LQG and HFB, CC-LQG
  50 % at 0.95U); RH-CE's smaller sample; predicted vs simulated; never restore the 1 % headline.
- Fig. 7 (limits): no competing shading, no text over data, no detached icon; bound, RCP, reserve effect and
  competing designs distinguishable; GMS vs tanker as a physical contrast; the bound is conditional on model,
  plan and information (no universal guarantee).
- Manuscript: JMSE template; shorter; coherent narrative; figures should let the text shrink; keep FUS-RCP,
  sensor sensitivity, hydrodynamic validation, theory tied to RCP; no overstated novelty.
- Review: render the PDF and inspect every figure at reading size and zoomed; side-by-side with references;
  verify plotted numbers; finally read the paper as an independent reviewer.

## Working plan
1. Reference study (done in part: Wang 3, 24, 35-38; Zuo 2, 4-8, 14-15) -> remaining pages, then a per-figure
   design note in this file.
2. New style module (figure standard): Palatino-matched type, 7-8 pt at final size, line weights, one palette.
3. Figures, in order: problem (Fig. 1), site + measured errors, simulated flow, RCP concept, mechanism (if
   separate), benchmark, envelope, limits.
4. JMSE port (paper_jmse/), text tightening, numbers unchanged (manuscript/evidence).
5. Render, inspect, compare, iterate; independent-reviewer read; records and memory.

## Progress (2026-12-18 late)
- figstd.py (standard: Palatino, Okabe-Ito per method + marker + line style, cmocean fields) and figures_jmse.py
  (output paper_jmse/figs) written. Done and inspected: fig_problem (corridors 5-95 %, median, plan, representative
  hull = run at the 5th percentile of min clearance for every method, contacts per bridge; panel b = hull-obstacle
  clearance along the passage, 5th percentile and median), fig_envelope (small multiples competitor vs RCP on a log
  failure axis with 5 % line and crossing markers; forest plot with Jeffreys intervals and closed-form ticks),
  fig_bench (scene x navigator matrix of RCP's q05 gain, cmocean balance, hatched = not run, counts per column),
  fig_limits (clearance below the bound, GMS and tanker, direct labels, no shading).
- figdata.passages now stores clearance profiles (cprof) and the cross-channel current error along each track (wn).
- To do: fig_mechanism (one realisation: plan view, measured current error ~ information, lateral drift ~ timing,
  feedback weights as a separate quantity), fig_site and fig_flow in the new standard, JMSE port (paper_jmse/),
  text tightening, rendered-PDF review against the references, independent-reviewer read.

## Progress (2026-12-18 night)
- Template: official MDPI LaTeX template (MDPI_template_ACS.zip, downloaded with the user's permission) unpacked to
  external/mdpi_template; paper_jmse/ uses Definitions/ from it with `\documentclass[jmse,article,submit,pdftex,
  moreauthors]{Definitions/mdpi}`. Measured in the class: \textwidth 13.86 cm, full width with the margin extension
  (adjustwidth by \extralength) 18.46 cm, \textheight 24.8 cm. figstd now uses FULL = 18.2 cm and TEXT = 13.8 cm, and
  every figure is included at its natural size (no scaling), so 8 pt labels and 7 pt ticks print at 8 and 7 pt. All
  seven PDFs are at most 18.4 cm wide (checked with PyMuPDF).
- Build: `python scripts/build_paper.py --paper paper_jmse` (the script now takes --paper); 30 pages, no undefined
  references. Figures: `python experiments/v2/figures_jmse.py problem site flow mechanism envelope bench limits`.
- All seven figures redone and inspected individually and on the page:
  - fig_problem: plan strips now share the x mapping of the clearance panel (B1/B2 aligned); neutral grey reach
    background (REACH #f2f2f2) instead of the blue-grey water tint, which stays only for the chart of fig_site.
  - fig_site: arrows are the later survey's *measured* ADCP samples minus the earlier survey's rescaled field at those
    samples (figdata.stl now stores smp_{year} and FT/FN per survey; the existing arrays were regenerated identically);
    colour is the interpolated direction error on a shared +-8 deg balance scale; profile dots at each pair's own
    later-survey transects; arrow key 0.2 m/s.
  - fig_flow: speed-weighted streamlines, navigable-span bars, +-8 deg error scale shared with fig_site.
  - fig_mechanism: five aligned panels: (a) one realisation (rule: first run in which V1 touches bridge 2 = run 5);
    (b) information: cross-channel current error, stations measured by the time of the correction shaded; (c) drift:
    deviation from each navigator's own plan (V1, RCP); (d) the policy: weights of RCP (bars) and LQG (squares) for the
    correction at 2.43 L; (e) closed-form sd of the lateral offset on RCP's plan for tracking, LQG and RCP.
  - fig_envelope: censored Jeffreys intervals (lower end at the lowest current run, RH-CE) drawn with an arrowhead.
  - fig_limits: labels inside the canvas, titles clear of the bound line.
  - Text in a method's colour uses darker shades of the light hues (figstd.tcol) for >= 4.5:1 contrast.
- Side-by-side at equal physical scale with Zuo p. 6/8/12 and Wang p. 20/23 done (sheets in results/v2_local/
  sheets_jmse/sbs*.png): type size and density comparable, our palette more restrained.

## Visual research for the third redesign (2026-12-18, after the user's critique of the 34-page PDF)

Figures opened and inspected (browser pane, full-resolution images):
- Kaufmann et al., Nature 620 (2023), drone racing (open access): Fig. 1 hero photograph with long-exposure light
  trails of both agents in the real arena; Fig. 4b oblique 3D trajectories rendered as tubes in two hues with a
  speed gradient, gates as thin 3D frames on white; Fig. 4c,d stroboscopic vehicle poses along the path at selected
  segments; Fig. 4e small 2D top view with numbered gates as a reading key; Fig. 3 raw points + box/violin with the
  median printed once per group. Lessons: one hero view that shows the physical scene; repeated poses make motion
  and drift visible; 3D for intuition, a small exact 2D projection for reading; identity by two hues only.
- Gunnarson et al., Nat. Commun. 12 (2021), navigation in vortical flow (open access): Fig. 1 and 3: the flow field
  is drawn in a diverging map that fades to white at zero, so only structures carry ink; a single black trajectory
  on top; mathematical symbols instead of words (U_inf, D, Delta x); a magnified inset linked by dashed leader lines.
- Du et al., JMSE 9 (2021) 1125, inland convoy passing bridge piers: CFD domain views and MATLAB line plots with
  default colours, boxed text inside axes -- the typical JMSE level, i.e. what to avoid.
- Wang 2025 / Zuo 2026 (Ocean Engineering, provided): maps with GIS basemaps, rainbow densities, MATLAB plots;
  useful for content (profiles along the route, densities on maps), not for visual quality.

Principles adopted:
1. Hero views: a physically credible 3D scene (Blender 4.5 LTS, Cycles, procedural geometry from the experiment's
   dimensions and data) for the problem and for the method; exact 2D projections and quantitative panels support it.
2. Hierarchy by ink: RCP is the only saturated colour; competitors share one slate grey; baselines light grey;
   one warm accent (vermilion) reserved for contacts / critical proximity. Identity by position and short labels,
   not by a palette of hues. Checked with the dataviz validator: RCP #17609A vs competitor grey #7D868C normal-vision
   dE 17.2, protan 14.6; RCP vs accent #C0533A dE 27.0; teal variants rejected (protan-identical to grey).
3. Fields fade to white at zero (diverging) or start at a near-white (sequential), so that background carries no ink.
4. Text inside figures: identifiers and symbols only, >= 8 pt at print size; explanations go to the caption.
5. Repeated poses (stroboscopic hulls) instead of a single representative hull; hull swept area instead of the
   midship point where clearance is the question.

## Third redesign, as implemented (2026-12-18 late; experiments/v2/figures_v3.py, figid.py, blender/)

| Fig. | Content | Tooling |
|---|---|---|
| 1 | (a) true-scale 3D rendering of the benchmark scene: 100 tracked-plan passages, its plan, all 48 contacts, the vessel crabbing between the bridges, current arrows; (b) true-scale plan view of RCP's hull-occupancy shares (5/50/95 %) with the tracked plan's 5 % line; (c) minimum clearance of every passage | Blender (scene_fig1.py) + matplotlib |
| 2 | chart of the St. Louis reach with the survey frame; b-d direction-error maps turned to the sailing line (proper rotation of the chart, exact corner connectors); e cross-section mean on the maps' distance axis; line styles keyed in the map titles | matplotlib |
| 3 | ANUGA reach: speed with speed-weighted streamlines (slate-teal sequential map), cross-flow, member-vs-forecast direction error; RCP's plan marks the navigable openings | matplotlib |
| 4 | RCP concept: oblique render of measured stations (arrows = 100 x measured error) behind the ship, unmeasured stations ahead, closed-form +-2 sigma bands under tracking alone and with RCP; three-entry key, no equations | Blender (scene_fig4.py) + matplotlib |
| 5 | paired scene-level gain in the 5 % clearance quantile against the four competitors (negatives kept, counts higher:lower) | matplotlib |
| 6 | operating limit with 95 % intervals and closed-form predictions; failure rate on a linear axis with RCP's Clopper-Pearson band (zero plotted at zero) | matplotlib |
| 7 | policy anatomy in one realisation: information, drift, feedback weights (RCP vs H2), closed-form dispersion | matplotlib |
| 8 | closed-form risk-calibrated clearance vs current: bound, RCP (reserve cost shaded), HIST-RCP, H2; per vessel | matplotlib |
| A1 | full benchmark matrix (moved from the main text) | matplotlib |

Rebuild: `python experiments/v2/scene_export.py`, then the two Blender scenes (commands in their headers;
final quality about 8.5 and 7 min on 6 threads), then `python experiments/v2/figures_v3.py fig1 fig2 fig3 fig4 fig5
fig6 fig7 fig8 figA_bench --out paper_jmse/figs`. The superseded fig_*.pdf/png of figures_jmse.py remain in
paper_jmse/figs but are no longer included.

## Figure 2 revision (2026-12-18, after North et al. Fig. 3a-c and Piton et al. Fig. 3)

Lessons applied: show where data exist (measured transects in full colour along their tracks, interpolation muted),
vectors only where measured and regularly spaced, physical context from real bathymetry (contours, pier scour,
hillshade), labels inside maps keyed to the profile, profile with spread (interquartile range) at the measured
positions. Everything else in the third-round figure set is unchanged.
