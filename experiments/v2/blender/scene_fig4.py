"""Figure 4 concept scene: how RCP keeps the clearance at the piers.

The same reach as Figure 1. Along RCP's plan two bands are drawn on the water: the +-2 sigma lateral dispersion of
the hull's midship under the tracking law alone (grey) and with RCP's feedback (deep sea blue), both from the
closed-form model (policy.npz via scene3d.npz; RCP's band is its deployed feedback). Behind the vessel, the
stations at which it has measured the current carry the true cross-channel error of one simulated passage at the
station (arrows, 100x exaggerated); ahead of it the stations are not yet measured.
Run: blender -b -P experiments/v2/blender/scene_fig4.py -- <scene3d.npz> <out.png> [preview|final]
Manuscript render (results/v2_local/renders/fig4_concept.png): FIG4_XS=150 FIG4_CAM="90,-430,330,175,42,0,40"
FIG4_FADE="175,40,450,230,0.6", quality final.
"""
import json
import math
import os
import sys

import numpy as np
import bpy
import mathutils
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
NPZ, OUT = args[0], args[1]
QUALITY = args[2] if len(args) > 2 else "preview"
d = np.load(NPZ)
L, B, XB2, U = [float(v) for v in d["meta"]]
YC = (0.0, 52.5)
XS = float(os.environ.get("FIG4_XS", "95"))
res = (3600, 1500) if QUALITY == "final" else (1500, 625)
C.reset(samples=320 if QUALITY == "final" else 40, res=res, threads=6)
C.world("#f3f5f7", 0.9)
C.sun(elev_deg=42, azim_deg=-150, energy=3.3, angle_deg=3.0)
FADE = [float(v) for v in os.environ.get("FIG4_FADE", "140,34,430,215,0.62").split(",")]
fade = C.ellipse_fade(*FADE[:4], r0=FADE[4])
M = dict(
    water=C.material("water", "#9ab1c0", rough=0.14, spec=0.55, fade=fade, bump=(0.045, 0.05)),
    concrete=C.material("concrete", "#c3c6c7", rough=0.8, fade=fade),
    pier=C.material("pier", "#a7adb1", rough=0.85, fade=fade),
    parapet=C.material("parapet", "#7f878d", rough=0.6, fade=fade),
    hull=C.material("hull", "#252e36", rough=0.45, spec=0.5),
    deck=C.material("deckv", "#3c444a", rough=0.7),
    hatch=C.material("hatch", "#535c63", rough=0.55),
    super=C.material("super", "#eef0f1", rough=0.5),
    glass=C.material("glass", "#1b2126", rough=0.15, spec=0.8),
    trim=C.material("trim", "#d8dbdd", rough=0.5),
    band_trk=C.material("band_trk", "#59616a", rough=0.6, alpha=0.16, fade=fade),
    edge_trk=C.material("edge_trk", "#2b3035", rough=0.6, alpha=0.95, fade=fade),
    band_rcp=C.material("band_rcp", "#17609a", rough=0.5, alpha=0.62, fade=fade),
    edge_rcp=C.material("edge_rcp", "#0f4672", rough=0.5, alpha=0.95, fade=fade),
    track=C.material("track", "#0f2f4a", rough=0.5, alpha=0.9, fade=fade),
    station=C.material("station", "#f7f9fa", rough=0.5, emission=("#ffffff", 0.2), fade=fade),
    station_off=C.material("station_off", "#f7f9fa", rough=0.5, alpha=0.45, fade=fade),
    arrow=C.material("arrow", "#1d2226", rough=0.5, fade=fade),
)
C.mesh_object("water", [(-520, -260, 0), (760, -260, 0), (760, 320, 0), (-520, 320, 0)], [[0, 1, 2, 3]], M["water"])
C.bridges(d["piers"], XB2, YC, M)

# ------------------------------------------------------------------ dispersion bands along RCP's plan (closed form)
pl = d["RCP_plan"]
x = np.arange(-330.0, 600.0, 2.0)
yp = np.interp(x, pl[:, 0], pl[:, 1])
s_sd = d["sd_s"]
sd_t = np.interp(x, s_sd, d["sd_v1"])
sd_r = np.interp(x, s_sd, d["sd_rcp"])
C.ribbon("band_trk", x, yp - 2 * sd_t, yp + 2 * sd_t, M["band_trk"], z=0.06)
C.ribbon("band_rcp", x, yp - 2 * sd_r, yp + 2 * sd_r, M["band_rcp"], z=0.10)
for sgn in (-1, 1):
    ye = yp + sgn * 2 * sd_t
    dash = [np.c_[x[(x >= x0) & (x < x0 + 6.0)], ye[(x >= x0) & (x < x0 + 6.0)]] for x0 in np.arange(-330.0, 600.0, 11.0)]
    C.polylines(f"edge_trk{sgn}", [q for q in dash if len(q) > 1], M["edge_trk"], radius=0.30, z=0.08)
    C.polyline(f"edge_rcp{sgn}", np.c_[x, yp + sgn * 2 * sd_r], M["edge_rcp"], radius=0.30, z=0.12)

# ------------------------------------------------------------------ the realised track and the measuring stations
xg = d["xg"]
yh = d["hero_RCP_y"]
wn = d["hero_RCP_wn"]
ok = np.isfinite(yh) & (xg <= XS) & (xg >= -330)
C.polyline("track", np.c_[xg[ok], yh[ok]], M["track"], radius=0.35, z=0.16)
for xs in np.arange(-6.0 * L, 4.0 * L + 3 * L, 15.0):
    if xs < -320 or xs > 560:
        continue
    j = int(np.argmin(np.abs(xg - xs)))
    ys = yh[j] if (np.isfinite(yh[j]) and xs <= XS) else float(np.interp(xs, pl[:, 0], pl[:, 1]))
    measured = xs <= XS
    disc = [(xs + 1.1 * math.cos(t), ys + 1.1 * math.sin(t), 0.22) for t in np.linspace(0, 2 * math.pi, 16)]
    C.mesh_object(f"st{xs:.0f}", disc, [list(range(16))], M["station"] if measured else M["station_off"])
    if measured and np.isfinite(wn[j]):
        a = 100.0 * float(wn[j])                     # lateral arrow, 100x the measured cross-channel error (m/s)
        if abs(a) > 1.5:
            sgn = np.sign(a)
            tip = ys + a
            shaft = [(xs - 0.45, ys + sgn * 1.2), (xs + 0.45, ys + sgn * 1.2), (xs + 0.45, tip - sgn * 3.0),
                     (xs - 0.45, tip - sgn * 3.0)]
            head = [(xs - 1.6, tip - sgn * 3.0), (xs + 1.6, tip - sgn * 3.0), (xs, tip)]
            C.mesh_object(f"ar{xs:.0f}", [(px, py, 0.24) for px, py in shaft], [[0, 1, 2, 3]], M["arrow"])
            C.mesh_object(f"ah{xs:.0f}", [(px, py, 0.24) for px, py in head], [[0, 1, 2]], M["arrow"])

# ------------------------------------------------------------------ the vessel (RCP) on its realised track
i = int(np.argmin(np.abs(xg - XS)))
mats = dict(hull=M["hull"], deck=M["deck"], hatch=M["hatch"], super=M["super"], glass=M["glass"], trim=M["trim"])
ship = C.gms_ship("ship", L, B, mats)
C.place(ship, xg[i], yh[i], float(d["hero_RCP_psi"][i]))

CAM = [float(v) for v in os.environ.get("FIG4_CAM", "-500,-170,400,135,30,0,50").split(",")]
cam = C.camera(tuple(CAM[:3]), tuple(CAM[3:6]), lens=CAM[6])
sc = bpy.context.scene
bpy.context.view_layer.update()
k = 430
anchors = {"B1": (0.0, -95.0, 12.0), "B2": (XB2, -60.0, 12.0), "ship": (float(xg[i]), float(yh[i]), 10.0),
           "trk_edge": (420.0, float(np.interp(420.0, x, yp - 2 * sd_t)), 0.0),
           "rcp_edge": (420.0, float(np.interp(420.0, x, yp - 2 * sd_r)), 0.0),
           "stations": (-200.0, float(np.interp(-200.0, xg, yh)), 0.0)}
proj = {}
for key, p in anchors.items():
    v = world_to_camera_view(sc, cam, mathutils.Vector(p))
    proj[key] = [float(v.x), float(1 - v.y)]
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
with open(os.path.splitext(OUT)[0] + "_anchors.json", "w") as f:
    json.dump(dict(anchors=proj, res=list(res), x_ship=float(xg[i])), f, indent=1)
print("rendered", OUT)
