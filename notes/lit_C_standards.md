# Literature C — design standards for bridge openings (compiled 2026-12-15)

Source: sub-survey; tags [V] verified in primary/near-primary text, [S] secondary, [NV] not verified.

## China — GB 50139-2014 (same rules as 2004) [V]
- 5.1.1(2): bridge downstream of a hazard (shoal, bend, confluence, port): >= 4 push-tow lengths
  (3 towed-fleet lengths); upstream: >= 2 (1.5).
- 5.1.1(4): adjacent bridge axes spacing > representative fleet length + 5 min of downstream travel
  (Class I-V) or + 3 min (Class VI-VII).
- 5.1.2(6): if impossible and no hazardous flow: gap between adjacent edges <= 50 m AND navigation
  spans aligned ("must correspond").
- Flow angle (flow vs bridge-axis normal): <= 5 deg -> Appendix C width; > 5 deg and cross-flow
  > 0.3 m/s -> widen per Appendix C; cross-flow > 0.8 m/s -> single span / no piers in fairway.
- Appendix C (via JTS 180-4-2015 [V]): one-way B_m1 = B_F + dB_m + P_d; two-way
  B_m2 = 2B_F + b + dB_m + P_d + P_u; B_F = B_s + L sin(beta), beta = 6 deg FIXED; dB_m = 0.6 B_F;
  P_u = 0.85 P_d; P_d tabulated by cross-flow (Yangtze Class I 4x4 tow: 10/25/40 m at
  0.1/0.2/0.3 m/s). Angle > 5 deg and cross-flow > 0.3 m/s: tabulated increments (+30..+140 m).
- JTS 180-4: "corridor effect" of a third close bridge; > 30 deg or > 0.8 m/s -> no piers in
  navigable water; examples Huangshi bridge 18 deg with 3 m/s current, Sutong 5->15 deg.
- Only B + L sin(beta) is geometric; speed, rudder authority, cross-flow length and offset between
  successive openings are absent.

## PIANC
- WG 121 (2014) sea channels [S]: W_BM 1.3/1.5/1.8 B; cross-current allowances up to 1.6B; bends
  dW = L^2/(aR).
- WG 141 (2019) inland [V via Söhngen & Eloot 2014]: concept / best practice / detailed design;
  detailed design triggered by sequential turns, bridges, strong cross-currents.

## USA
- USCG Bridge Administration Manual M16590.5C (2004) ch. 2 [V]: horizontal clearance = multiplier
  x B (2.5-6.5 B by current class); > 3 kn -> simulation; bridges >= 5 design-vessel lengths from
  bends; multiple bridges "close together with piers in line or far enough apart to permit tows
  passing one bridge to become properly aligned" (no distance given).
- AASHTO (FHWA-RD-91-006) [V]: AF = N PA PG PC (PF); PA = BR R_B R_C R_XC R_D; R_C = 1 + V_C/10,
  R_XC = 1 + V_XC (knots); PG normal with sigma = LOA (commentary: "very few" data points);
  spans < 2-3 LOA vulnerable; offset channel/span centrelines <= 10-15% of span.

## Europe
- EN 1991-1-7: impact forces only.
- Dutch RVW 2020 [V]: fixed bridges with piers >= 3L apart "or as close as possible"; movable
  bridges 4.5L (>= 300 m) for current <= 0.5 m/s; cross-current acceptance by simulation with
  criteria: increase in path width < B/2 AND rudder angle <= 20 deg; cross-current close to a
  bridge passage requires extra study.
- German RiReS 2011 (canals) [V]; BAW uses PeTra2D simulation for rivers.

## Research testing the rules
- Mansuy et al. 2023 (Seine, Paris): successive narrow non-aligned openings + bends = main
  bottleneck; ships must arrive "perfectly aligned" at Pont Neuf; length-only rules too restrictive.
- Liu et al. 2019 (Yangtze, two adjacent skewed bridges): effective width W cos(th) - D sin(th).
- Wang et al. 2026 Sci Rep: velocity-only cross-flow limits ignore exposure length.
- Hutchison, Gray & Mathai 2003 (SNAME): fast-time Monte Carlo for pier spacing.
- Iwai & Shoji: risk up when main span < 2-3 L or straight approach < 8 L (origin of AASHTO s8).

## Implications (our analysis)
- No code relates lateral offset dy, spacing S, current field and manoeuvring ability.
- Codes give two options: aligned & adjacent, or far apart; otherwise simulation.
- GB spacing "L + 5 min downstream travel" is time-based (implicitly includes current advection):
  testable against optimal-control requirements.
- RVW acceptance criteria (path-width increase < B/2, rudder <= 20 deg) can be used as metrics.
