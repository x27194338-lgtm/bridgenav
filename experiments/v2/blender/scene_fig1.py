"""Figure 1 hero scene: two river bridges whose navigable openings are offset laterally by half a ship length,
the inland vessel between them in a following current, and the 100 benchmark passages of the tracked plan drawn
on the water, with every contact marked where the hull touched a pier.

Run: blender -b -P experiments/v2/blender/scene_fig1.py -- <scene3d.npz> <out.png> [preview|final]
Positions, headings, tracks and contacts come from scene3d.npz (experiments/v2/scene_export.py); pier footprints
and opening widths are those of the simulation; deck girders, side spans and superstructure are illustrative.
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
YC = (0.0, 52.5)                      # opening centres of bridge 1 and bridge 2 (offset 0.5L)
k = int(d["hero_k"])
XS = float(os.environ.get("FIG1_XS", "-150"))   # where the vessel is shown (m after the first bridge axis)

res = (3600, 1500) if QUALITY == "final" else (1500, 625)
C.reset(samples=320 if QUALITY == "final" else 40, res=res, threads=6)
C.world("#f3f5f7", 0.9)
C.sun(elev_deg=40, azim_deg=-150, energy=3.3, angle_deg=3.0)


def ellipse_fade(xc, yc, ax, ay, r0=0.72):
    """Node group: 1 inside an ellipse, smoothly 0 at its border (a vignette in the water plane)."""
    ng = bpy.data.node_groups.new("Fade", "ShaderNodeTree")
    ng.interface.new_socket(name="Fade", in_out="OUTPUT", socket_type="NodeSocketFloat")
    n, l = ng.nodes, ng.links
    out = n.new("NodeGroupOutput")
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(geo.outputs["Position"], sep.inputs[0])

    def op(kind, a, b=None, val=None):
        m = n.new("ShaderNodeMath")
        m.operation = kind
        l.new(a, m.inputs[0])
        if b is not None:
            l.new(b, m.inputs[1])
        elif val is not None:
            m.inputs[1].default_value = val
        return m.outputs[0]

    ux = op("DIVIDE", op("SUBTRACT", sep.outputs["X"], val=xc), val=ax)
    uy = op("DIVIDE", op("SUBTRACT", sep.outputs["Y"], val=yc), val=ay)
    r = op("SQRT", op("ADD", op("MULTIPLY", ux, ux), op("MULTIPLY", uy, uy)))
    mr = n.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHERSTEP"
    mr.clamp = True
    mr.inputs["From Min"].default_value = r0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    l.new(r, mr.inputs["Value"])
    l.new(mr.outputs["Result"], out.inputs["Fade"])
    return ng


FADE = [float(v) for v in os.environ.get("FIG1_FADE", "170,40,360,200,0.55").split(",")]
fade = ellipse_fade(FADE[0], FADE[1], FADE[2], FADE[3], r0=FADE[4])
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
    runs=C.material("runs", "#20262b", rough=0.6, alpha=0.13, fade=fade),
    hero=C.material("herorun", "#1c2125", rough=0.5, alpha=0.85, fade=fade),
    plan=C.material("plan", "#ffffff", rough=0.5, alpha=0.85, fade=fade, emission=("#ffffff", 0.3)),
    flow=C.material("flow", "#f4f7f9", rough=0.6, alpha=0.8, fade=fade, emission=("#ffffff", 0.1)),
    accent=C.material("accent", "#c0533a", rough=0.5, emission=("#c0533a", 0.4)),
)

# ------------------------------------------------------------------ water
C.mesh_object("water", [(-520, -260, 0), (760, -260, 0), (760, 320, 0), (-520, 320, 0)], [[0, 1, 2, 3]], M["water"])

# ------------------------------------------------------------------ bridges: haunched girders on a vertical curve
piers = d["piers"]
TOP_NAV, TOP_SIDE = 16.5, 9.0          # deck top over the navigation span and over the side spans


def deck_top(y, yc):
    a = abs(y - yc)
    if a <= 40:
        return TOP_NAV
    if a >= 130:
        return TOP_SIDE
    t = (a - 40) / 90
    return TOP_NAV - (TOP_NAV - TOP_SIDE) * (3 * t ** 2 - 2 * t ** 3)


def support_lines(yc):
    """Lateral positions of all supports: the two main piers of the opening and the side piers."""
    sup = [yc - 25.0, yc + 25.0]
    for side in (-1, 1):
        for kk in range(1, 9):
            sup.append(yc + side * (25.0 + 46.0 * kk))
    return sorted(sup)


def girder_depth(y, sup):
    """Haunched girder: 3.8 m over a support, 1.7 m at mid-span (parabolic)."""
    i = np.searchsorted(sup, y)
    if i == 0 or i == len(sup):
        return 3.0
    a, b = sup[i - 1], sup[i]
    t = (y - a) / (b - a)
    return 1.7 + 2.1 * (2 * t - 1) ** 2


for bi, (xb, yc) in enumerate(((0.0, YC[0]), (XB2, YC[1]))):
    sup = support_lines(yc)
    main = [P for P in piers if np.ptp(P[:, 0]) > 15 and abs(P[:, 0].mean() - xb) < 30]
    for j, P in enumerate(main):
        ym = P[:, 1].mean()
        top = deck_top(ym, yc) - girder_depth(ym, sup)
        C.prism(f"pier{bi}{j}", P, -4.0, top, M["pier"], bevel=1.0, segments=3)
        cap = np.array([[P[:, 0].min() + 3, P[:, 1].min() - 0.6], [P[:, 0].max() - 3, P[:, 1].min() - 0.6],
                        [P[:, 0].max() - 3, P[:, 1].max() + 0.6], [P[:, 0].min() + 3, P[:, 1].max() + 0.6]])
        pass
    for ys in sup:
        if abs(ys - (yc - 25.0)) < 1 or abs(ys - (yc + 25.0)) < 1 or ys < -330 or ys > 420:
            continue
        top = deck_top(ys, yc) - girder_depth(ys, sup)
        C.box(f"spier{bi}_{ys:.0f}", xb - 5.5, xb + 5.5, ys - 2.0, ys + 2.0, -4.0, top, M["pier"], bevel=0.5)
    ys_ = np.arange(-330.0, 420.0 + 1e-6, 2.5)
    verts, faces = [], []
    for i, y in enumerate(ys_):
        zt = deck_top(y, yc)
        zb = zt - girder_depth(y, sup)
        verts += [(xb - 6.0, y, zb), (xb + 6.0, y, zb), (xb + 6.0, y, zt), (xb - 6.0, y, zt)]
        if i:
            a = 4 * (i - 1)
            for q in range(4):
                faces.append([a + q, a + (q + 1) % 4, a + 4 + (q + 1) % 4, a + 4 + q])
    faces.append([3, 2, 1, 0])
    n4 = 4 * (len(ys_) - 1)
    faces.append([n4, n4 + 1, n4 + 2, n4 + 3])
    dk = C.mesh_object(f"deck{bi}", verts, faces, M["concrete"])
    C._fix_normals(dk)
    for sx in (-5.9, 5.5):
        verts, faces = [], []
        for i, y in enumerate(ys_):
            z0 = deck_top(y, yc)
            verts += [(xb + sx, y, z0), (xb + sx + 0.4, y, z0), (xb + sx + 0.4, y, z0 + 1.1), (xb + sx, y, z0 + 1.1)]
            if i:
                a = 4 * (i - 1)
                for q in range(4):
                    faces.append([a + q, a + (q + 1) % 4, a + 4 + (q + 1) % 4, a + 4 + q])
        pp = C.mesh_object(f"parapet{bi}{sx}", verts, faces, M["parapet"])
        C._fix_normals(pp)

# ------------------------------------------------------------------ passages on the water
xg = d["xg"]
win = (xg >= -330) & (xg <= 600)
lines = []
for j, y in enumerate(d["V1_y"]):
    ok = win & np.isfinite(y)
    if j != k and ok.sum() > 2:
        lines.append(np.c_[xg[ok], y[ok]])
C.polylines("runs", lines, M["runs"], radius=0.20, z=0.10)
yh = d["hero_V1_y"]
ok = win & np.isfinite(yh)
C.polyline("hero_track", np.c_[xg[ok], yh[ok]], M["hero"], radius=0.42, z=0.14)
pl = d["V1_plan"]
xs = np.arange(-330.0, 600.0, 1.0)
yp = np.interp(xs, pl[:, 0], pl[:, 1])
C.polyline("plan", np.c_[xs, yp], M["plan"], radius=0.22, z=0.16)

# ------------------------------------------------------------------ current: flat arrows on the water (following)
for yy, x0 in ((-58.0, -150.0), (-58.0, 70.0), (125.0, 60.0), (-30.0, 215.0)):
    if True:
        shaft = [(x0, yy - 0.8), (x0 + 42, yy - 0.8), (x0 + 42, yy + 0.8), (x0, yy + 0.8)]
        head = [(x0 + 42, yy - 3.6), (x0 + 55, yy), (x0 + 42, yy + 3.6)]
        C.mesh_object(f"flow{yy}{x0}", [(x, y, 0.07) for x, y in shaft], [[0, 1, 2, 3]], M["flow"])
        C.mesh_object(f"flowh{yy}{x0}", [(x, y, 0.07) for x, y in head], [[0, 1, 2]], M["flow"])


# ------------------------------------------------------------------ contacts of the tracked plan
def contact_point(Rh):
    best_ = (1e9, None)
    for P in piers:
        if min(abs(P[:, 0].mean()), abs(P[:, 0].mean() - XB2)) > 30:
            continue
        for a_ in Rh:
            for i in range(len(P)):
                p0, p1 = P[i], P[(i + 1) % len(P)]
                t = np.clip(np.dot(a_ - p0, p1 - p0) / np.dot(p1 - p0, p1 - p0), 0, 1)
                q = p0 + t * (p1 - p0)
                dd = np.linalg.norm(a_ - q)
                if dd < best_[0]:
                    best_ = (dd, q)
    return best_[1]


cpts = []
for j in np.where(d["V1_contact"])[0]:
    q = contact_point(d["V1_cpt"][j])
    if q is None:
        continue
    cpts.append(q)
    ring = [(q[0] + 1.25 * math.cos(th), q[1] + 1.25 * math.sin(th), 0.35) for th in np.linspace(0, 2 * math.pi, 24)]
    C.mesh_object(f"c{j}", ring, [list(range(24))], M["accent"])

# ------------------------------------------------------------------ the vessel on its realised track
i = int(np.argmin(np.abs(xg - XS)))
mats = dict(hull=M["hull"], deck=M["deck"], hatch=M["hatch"], super=M["super"], glass=M["glass"], trim=M["trim"])
ship = C.gms_ship("ship", L, B, mats)
C.place(ship, xg[i], yh[i], float(d["hero_V1_psi"][i]))

# ------------------------------------------------------------------ camera and label anchors
CAM = [float(v) for v in os.environ.get("FIG1_CAM", "-420,-55,105,260,38,0,48").split(",")]
cam = C.camera(tuple(CAM[:3]), tuple(CAM[3:6]), lens=CAM[6])
sc = bpy.context.scene
bpy.context.view_layer.update()
anchors = {"B1": (0.0, -95.0, 12.0), "B2": (XB2, -60.0, 12.0), "flow": (-200.0, -75.0, 0.0),
           "ship": (float(xg[i]), float(yh[i]), 10.0), "opening1": (0.0, 0.0, 0.0), "opening2": (XB2, 52.5, 0.0)}
proj = {}
for key, p in anchors.items():
    v = world_to_camera_view(sc, cam, mathutils.Vector(p))
    proj[key] = [float(v.x), float(1 - v.y)]
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
with open(os.path.splitext(OUT)[0] + "_anchors.json", "w") as f:
    json.dump(dict(anchors=proj, res=list(res), hero=k, x_ship=float(xg[i]), n_contacts=len(cpts)), f, indent=1)
print("rendered", OUT)
