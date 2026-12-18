"""Shared Blender helpers for the manuscript's 3D scenes (run inside Blender 4.5: blender -b -P <script> -- args).

Geometry follows the experiment: X along the reach from the first bridge axis (m), Y to the left (m), Z up (m);
1 Blender unit = 1 m. Ship and bridge dimensions are those of the benchmark scene; superstructure details
(hatch covers, wheelhouse, deck girders) are illustrative only and carry no modelling meaning.
"""
import math

import bpy
import bmesh
import numpy as np


# ------------------------------------------------------------------------------------------------- colours
def srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hex_rgba(h, a=1.0):
    h = h.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(srgb_to_linear(rgb)) + (a,)


# ------------------------------------------------------------------------------------------------- scene
def reset(samples=64, res=(1600, 900), threads=6, transparent=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    sc.cycles.max_bounces = 6
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.threads_mode = "FIXED"
    sc.render.threads = threads
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "16"
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        sc.view_settings.view_transform = "Standard"
    return sc


def world(color="#eef1f4", strength=0.9):
    w = bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = hex_rgba(color)
    bg.inputs[1].default_value = strength
    return w


def sun(elev_deg=42, azim_deg=-35, energy=3.2, angle_deg=4.0):
    ld = bpy.data.lights.new("Sun", "SUN")
    ld.energy = energy
    ld.angle = math.radians(angle_deg)
    ob = bpy.data.objects.new("Sun", ld)
    bpy.context.collection.objects.link(ob)
    # a sun pointing along -Z rotated: elevation above the horizon, azimuth from +X counter-clockwise
    ob.rotation_euler = (math.radians(90 - elev_deg), 0.0, math.radians(azim_deg + 90))
    return ob


def camera(loc, target, lens=50.0, ortho_scale=None):
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    cd.clip_start, cd.clip_end = 1.0, 20000.0
    if ortho_scale:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho_scale
    cam = bpy.data.objects.new("Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = loc
    tg = bpy.data.objects.new("CamTarget", None)
    bpy.context.collection.objects.link(tg)
    tg.location = target
    c = cam.constraints.new("TRACK_TO")
    c.target = tg
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    bpy.context.scene.camera = cam
    return cam


# ------------------------------------------------------------------------------------------------- materials
def fade_group(x0, x1, y0, y1, wx, wy):
    """Node group returning a smooth 0..1 mask that fades the scene out towards the borders of a rectangle."""
    ng = bpy.data.node_groups.new("Fade", "ShaderNodeTree")
    ng.interface.new_socket(name="Fade", in_out="OUTPUT", socket_type="NodeSocketFloat")
    n, l = ng.nodes, ng.links
    out = n.new("NodeGroupOutput")
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(geo.outputs["Position"], sep.inputs[0])

    def ramp(src, a, b):
        m = n.new("ShaderNodeMapRange")
        m.interpolation_type = "SMOOTHSTEP"
        m.clamp = True
        m.inputs["From Min"].default_value = a
        m.inputs["From Max"].default_value = b
        m.inputs["To Min"].default_value = 0.0
        m.inputs["To Max"].default_value = 1.0
        l.new(src, m.inputs["Value"])
        return m.outputs["Result"]

    def mul(a, b):
        m = n.new("ShaderNodeMath")
        m.operation = "MULTIPLY"
        l.new(a, m.inputs[0])
        l.new(b, m.inputs[1])
        return m.outputs[0]

    fx = mul(ramp(sep.outputs["X"], x0, x0 + wx), ramp(sep.outputs["X"], x1, x1 - wx))
    fy = mul(ramp(sep.outputs["Y"], y0, y0 + wy), ramp(sep.outputs["Y"], y1, y1 - wy))
    l.new(mul(fx, fy), out.inputs["Fade"])
    return ng


def material(name, color, rough=0.6, metal=0.0, alpha=1.0, fade=None, emission=None, spec=0.4, coat=0.0,
             bump=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgba(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    try:
        b.inputs["Specular IOR Level"].default_value = spec
    except KeyError:
        pass
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if emission:
        b.inputs["Emission Color"].default_value = hex_rgba(emission[0])
        b.inputs["Emission Strength"].default_value = emission[1]
    a_sock = None
    if fade is not None:
        g = nt.nodes.new("ShaderNodeGroup")
        g.node_tree = fade
        if alpha < 1.0:
            mm = nt.nodes.new("ShaderNodeMath")
            mm.operation = "MULTIPLY"
            mm.inputs[1].default_value = alpha
            nt.links.new(g.outputs["Fade"], mm.inputs[0])
            a_sock = mm.outputs[0]
        else:
            a_sock = g.outputs["Fade"]
        nt.links.new(a_sock, b.inputs["Alpha"])
    else:
        b.inputs["Alpha"].default_value = alpha
    if bump is not None:
        scale, strength = bump
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = 4.0
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = strength
        nt.links.new(tex.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    try:
        m.blend_method = "BLEND"
    except AttributeError:
        pass
    return m


# ------------------------------------------------------------------------------------------------- geometry
def link(ob):
    bpy.context.collection.objects.link(ob)
    return ob


def mesh_object(name, verts, faces, mat=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me))
    if mat is not None:
        ob.data.materials.append(mat)
    return ob


def prism(name, poly, z0, z1, mat=None, bevel=0.0, segments=2):
    """Vertical prism over a convex polygon (counter-clockwise or clockwise), from z0 to z1."""
    poly = np.asarray(poly, float)
    n = len(poly)
    verts = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j, n + i])
    ob = mesh_object(name, verts, faces, mat)
    _fix_normals(ob)
    if bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = segments
        md.limit_method = "ANGLE"
    return ob


def box(name, x0, x1, y0, y1, z0, z1, mat=None, bevel=0.0, segments=2):
    return prism(name, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, mat, bevel, segments)


def _fix_normals(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


def polyline(name, pts, mat, radius=0.3, z=0.08):
    """A thin tube along a 2D polyline (list of (x, y))."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 2
    pts = np.asarray(pts, float)
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, (x, y) in enumerate(pts):
        sp.points[i].co = (float(x), float(y), z, 1.0)
    ob = link(bpy.data.objects.new(name, cu))
    ob.data.materials.append(mat)
    return ob


def polylines(name, lines, mat, radius=0.3, z=0.08):
    """Many thin tubes in one curve object (lines: list of (n, 2) arrays)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 1
    for pts in lines:
        pts = np.asarray(pts, float)
        if len(pts) < 2:
            continue
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for i, (x, y) in enumerate(pts):
            sp.points[i].co = (float(x), float(y), z, 1.0)
    ob = link(bpy.data.objects.new(name, cu))
    ob.data.materials.append(mat)
    return ob


def ribbon(name, x, y_lo, y_hi, mat, z=0.05):
    """A flat band on the water between two lateral bounds along x."""
    verts, faces = [], []
    for i, (xi, a, b) in enumerate(zip(x, y_lo, y_hi)):
        verts += [(xi, a, z), (xi, b, z)]
        if i:
            k = 2 * i
            faces.append([k - 2, k, k + 1, k - 1])
    return mesh_object(name, verts, faces, mat)


# ------------------------------------------------------------------------------------------------- vessel
def gms_ship(name, L, B, mats, freeboard=1.7, draught=2.8):
    """An inland motor cargo vessel of length L and beam B (local frame: x forward, y to port, z up, midship at
    the origin). mats: dict hull, deck, hatch, super, glass, trim. Returns the parent empty."""
    root = link(bpy.data.objects.new(name, None))
    # hull rings along x: half-breadth with a rounded bow and a slightly tapered stern; sheer rises at the bow
    xs = np.r_[np.linspace(-L / 2, -L / 2 + 6, 4), np.linspace(-L / 2 + 8, L / 2 - 16, 10),
               L / 2 - 16 + 16 * np.sin(np.linspace(0.12, 1.0, 9) * math.pi / 2)]
    rings = []
    for x in xs:
        if x > L / 2 - 16:
            t = (x - (L / 2 - 16)) / 16.0
            b = B / 2 * math.sqrt(max(1 - t ** 2, 0.0)) + 0.25
        elif x < -L / 2 + 6:
            t = (-L / 2 + 6 - x) / 6.0
            b = B / 2 * (1 - 0.12 * t)
        else:
            b = B / 2
        zd = freeboard + 0.9 * max(0.0, (x - (L / 2 - 22)) / 22.0) ** 2
        r = min(0.9, b * 0.45)
        sec = [(-b, zd), (-b, -draught + r), (-b + r, -draught), (b - r, -draught), (b, -draught + r), (b, zd)]
        rings.append([(x, yy, zz) for yy, zz in sec])
    verts, faces = [], []
    m = len(rings[0])
    for i, ring in enumerate(rings):
        verts += ring
        if i:
            for j in range(m - 1):
                a = (i - 1) * m + j
                faces.append([a, a + 1, a + m + 1, a + m])
    # deck (top) and end caps
    nr = len(rings)
    deck = [i * m + (m - 1) for i in range(nr)] + [i * m for i in range(nr)][::-1]
    faces.append(deck)
    faces.append([j for j in range(m)][::-1])
    faces.append([(nr - 1) * m + j for j in range(m)])
    hull = mesh_object(name + "_hull", verts, faces, mats["hull"], smooth=True)
    _fix_normals(hull)
    hull.parent = root
    # sheer trim line
    trim = box(name + "_trim", -L / 2 + 1, L / 2 - 14, -B / 2 - 0.02, B / 2 + 0.02, freeboard - 0.25, freeboard - 0.05,
               mats["trim"])
    trim.parent = root
    # cargo hold: coaming and hatch covers in segments
    x0h, x1h = -L / 2 + 17.0, L / 2 - 15.0
    co = box(name + "_coaming", x0h, x1h, -B / 2 + 0.85, B / 2 - 0.85, freeboard, freeboard + 1.0, mats["deck"], bevel=0.08)
    co.parent = root
    nseg = int((x1h - x0h) // 7.2)
    seg = (x1h - x0h) / nseg
    for k in range(nseg):
        hc = box(f"{name}_hatch{k}", x0h + k * seg + 0.15, x0h + (k + 1) * seg - 0.15, -B / 2 + 0.95, B / 2 - 0.95,
                 freeboard + 1.0, freeboard + 1.35, mats["hatch"], bevel=0.12)
        hc.parent = root
    # aft accommodation, raised wheelhouse with window band, short mast
    acc = box(name + "_acc", -L / 2 + 1.2, -L / 2 + 13.5, -B / 2 + 0.4, B / 2 - 0.4, freeboard, freeboard + 2.7,
              mats["super"], bevel=0.15)
    acc.parent = root
    col = box(name + "_col", -L / 2 + 5.5, -L / 2 + 8.0, -1.0, 1.0, freeboard + 2.7, freeboard + 5.2, mats["super"])
    col.parent = root
    wh = box(name + "_wh", -L / 2 + 3.5, -L / 2 + 10.0, -B / 2 + 0.9, B / 2 - 0.9, freeboard + 5.2, freeboard + 7.6,
             mats["super"], bevel=0.12)
    wh.parent = root
    gl = box(name + "_glass", -L / 2 + 3.45, -L / 2 + 10.05, -B / 2 + 0.85, B / 2 - 0.85, freeboard + 6.3,
             freeboard + 7.15, mats["glass"])
    gl.parent = root
    roof = box(name + "_roof", -L / 2 + 3.2, -L / 2 + 10.3, -B / 2 + 0.6, B / 2 - 0.6, freeboard + 7.6, freeboard + 7.8,
               mats["trim"])
    roof.parent = root
    fc = box(name + "_fore", L / 2 - 14.0, L / 2 - 9.0, -1.6, 1.6, freeboard + 0.5, freeboard + 1.4, mats["deck"], bevel=0.1)
    fc.parent = root
    return root


def place(ob, x, y, psi, z=0.0):
    ob.location = (float(x), float(y), z)
    ob.rotation_euler = (0.0, 0.0, float(psi))


# ------------------------------------------------------------------------------------------------- bridges
TOP_NAV, TOP_SIDE = 16.5, 9.0          # deck top over the navigation span and over the side spans (illustrative)


def deck_top(y, yc):
    a = abs(y - yc)
    if a <= 40:
        return TOP_NAV
    if a >= 130:
        return TOP_SIDE
    t = (a - 40) / 90
    return TOP_NAV - (TOP_NAV - TOP_SIDE) * (3 * t ** 2 - 2 * t ** 3)


def support_lines(yc):
    sup = [yc - 25.0, yc + 25.0]
    for side in (-1, 1):
        for kk in range(1, 9):
            sup.append(yc + side * (25.0 + 46.0 * kk))
    return sorted(sup)


def girder_depth(y, sup):
    i = np.searchsorted(sup, y)
    if i == 0 or i == len(sup):
        return 3.0
    a, b = sup[i - 1], sup[i]
    t = (y - a) / (b - a)
    return 1.7 + 2.1 * (2 * t - 1) ** 2


def bridges(piers, xb2, yc_list, M, y_range=(-330.0, 420.0)):
    """Both bridges: main piers with the simulation's footprints, side piers and a haunched deck on a vertical curve
    (spans outside the navigable opening have too little air draft to be passed)."""
    for bi, (xb, yc) in enumerate(((0.0, yc_list[0]), (xb2, yc_list[1]))):
        sup = support_lines(yc)
        main = [P for P in piers if np.ptp(P[:, 0]) > 15 and abs(P[:, 0].mean() - xb) < 30]
        for j, P in enumerate(main):
            ym = P[:, 1].mean()
            prism(f"pier{bi}{j}", P, -4.0, deck_top(ym, yc) - girder_depth(ym, sup), M["pier"], bevel=1.0, segments=3)
        for ys in sup:
            if abs(ys - (yc - 25.0)) < 1 or abs(ys - (yc + 25.0)) < 1 or ys < y_range[0] or ys > y_range[1]:
                continue
            box(f"spier{bi}_{ys:.0f}", xb - 5.5, xb + 5.5, ys - 2.0, ys + 2.0, -4.0,
                deck_top(ys, yc) - girder_depth(ys, sup), M["pier"], bevel=0.5)
        ys_ = np.arange(y_range[0], y_range[1] + 1e-6, 2.5)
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
        dk = mesh_object(f"deck{bi}", verts, faces, M["concrete"])
        _fix_normals(dk)
        for sx in (-5.9, 5.5):
            verts, faces = [], []
            for i, y in enumerate(ys_):
                z0 = deck_top(y, yc)
                verts += [(xb + sx, y, z0), (xb + sx + 0.4, y, z0), (xb + sx + 0.4, y, z0 + 1.1), (xb + sx, y, z0 + 1.1)]
                if i:
                    a = 4 * (i - 1)
                    for q in range(4):
                        faces.append([a + q, a + (q + 1) % 4, a + 4 + (q + 1) % 4, a + 4 + q])
            pp = mesh_object(f"parapet{bi}{sx}", verts, faces, M["parapet"])
            _fix_normals(pp)


def ellipse_fade(xc, yc, ax, ay, r0=0.62):
    """Node group: 1 inside an ellipse, smoothly 0 at its border (a vignette in the water plane)."""
    ng = bpy.data.node_groups.new("FadeE", "ShaderNodeTree")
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
