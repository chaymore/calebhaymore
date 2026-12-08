"""Builds the room scene from code. Run with Blender's Python module (bpy).

    python build_room.py --out DIR [--stills] [--samples N] [--blend]

Axes: +X east (window), +Y north (bookshelf), -Y south (desk), -X west (door, mirror, rack). Z up. Metres.
"""
import bpy, bmesh, math, random, sys, os, argparse
from mathutils import Vector, Euler, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=".")
ap.add_argument("--stills", action="store_true")
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--res", type=int, default=1280)
ap.add_argument("--views", default="north,east,south,west")
ap.add_argument("--blend", action="store_true")
ap.add_argument("--bake", action="store_true", help="bake light into one texture per group and export room.glb")
ap.add_argument("--bake-res", type=int, default=2048)
ap.add_argument("--bake-samples", type=int, default=48)
ap.add_argument("--only", default="", help="comma list of groups to bake")
args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art, library
art.CACHE = os.path.join(os.path.abspath(args.out), "art")

R = random.Random(7)
W, D, H = 3.8, 3.6, 2.5            # room: x width, y depth, height
HX, HY = W / 2, D / 2

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
COL = scene.collection
GROUP = ["room"]                   # current label group; objects get it as a custom property


# ----------------------------------------------------------------------------- materials
def _principled(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes["Principled BSDF"]


def _set(b, key, val):
    if key in b.inputs:
        b.inputs[key].default_value = val


_cache = {}


def flat(name, color, rough=0.6, metal=0.0, emit=None, emit_strength=0.0, sheen=0.0, bump=0.0, bump_scale=200.0):
    if name in _cache:
        return _cache[name]
    m, nt, b = _principled(name)
    _set(b, "Base Color", (*color, 1))
    _set(b, "Roughness", rough)
    _set(b, "Metallic", metal)
    if sheen:
        _set(b, "Sheen Weight", sheen)
    if emit:
        _set(b, "Emission Color", (*emit, 1))
        _set(b, "Emission Strength", emit_strength)
    if bump:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = bump_scale
        n.inputs["Detail"].default_value = 4
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.002
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        nt.links.new(n.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    _cache[name] = m
    return m


def wood(name, dark, light, axis="x", scale=6.0, rough=0.45, stretch=14.0):
    """Wood with the grain running along `axis` of the object."""
    key = (name, axis)
    if key in _cache:
        return _cache[key]
    m, nt, b = _principled(f"{name}_{axis}")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    s = [scale * stretch] * 3
    s["xyz".index(axis)] = scale
    mp.inputs["Scale"].default_value = s
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 1.0
    n.inputs["Detail"].default_value = 8
    n.inputs["Roughness"].default_value = 0.62
    n.inputs["Distortion"].default_value = 0.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.32
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (*light, 1)
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.08
    bp.inputs["Distance"].default_value = 0.002
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(n.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    _set(b, "Roughness", rough)
    _cache[key] = m
    return m


def floor_mat():
    m, nt, b = _principled("floorboards")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.37
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = 1.35
    br.inputs["Row Height"].default_value = 0.115
    br.inputs["Mortar Size"].default_value = 0.0025
    br.inputs["Color1"].default_value = (0.36, 0.20, 0.10, 1)
    br.inputs["Color2"].default_value = (0.50, 0.30, 0.15, 1)
    br.inputs["Mortar"].default_value = (0.06, 0.03, 0.015, 1)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (3.0, 60.0, 3.0)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 1.0
    n.inputs["Detail"].default_value = 8
    n.inputs["Distortion"].default_value = 0.5
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 0.75
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.45, 0.45, 0.45, 1)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.12
    bp.inputs["Distance"].default_value = 0.003
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(br.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    _set(b, "Roughness", 0.38)
    return m


def strings_mat():
    m, nt, b = _principled("racket_strings")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.0
    br.inputs["Scale"].default_value = 90.0
    br.inputs["Mortar Size"].default_value = 0.012
    br.inputs["Brick Width"].default_value = 0.5
    br.inputs["Row Height"].default_value = 0.5
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nt.links.new(br.outputs["Fac"], b.inputs["Alpha"])
    _set(b, "Base Color", (0.9, 0.88, 0.8, 1))
    return m


M_OAK = lambda a="x": wood("oak", (0.30, 0.17, 0.08), (0.55, 0.36, 0.19), a)
M_WALNUT = lambda a="x": wood("walnut", (0.11, 0.055, 0.03), (0.27, 0.15, 0.08), a, rough=0.35)
M_PINE = lambda a="x": wood("pine", (0.52, 0.36, 0.19), (0.72, 0.55, 0.33), a, rough=0.5)
M_LOG = lambda a="z": wood("log", (0.34, 0.19, 0.08), (0.60, 0.40, 0.19), a, scale=3.0, rough=0.62, stretch=9.0)
M_PLASTER = flat("chinking", (0.64, 0.57, 0.44), rough=0.95, bump=0.5, bump_scale=160)   # the mortar between the logs
M_CEIL = M_PINE("y")
M_TRIM = M_PINE("z")
M_BARK = flat("bark", (0.10, 0.07, 0.05), rough=0.95, bump=1.2, bump_scale=90)
M_IRON = flat("forged_iron", (0.03, 0.03, 0.032), rough=0.7, metal=0.6)
M_BRASS = flat("brass", (0.78, 0.57, 0.24), rough=0.32, metal=1.0)
M_BLACK = flat("black_metal", (0.025, 0.025, 0.028), rough=0.45, metal=0.9)
M_PAPER = flat("paper", (0.86, 0.82, 0.70), rough=0.8)
M_WHITE = flat("white_paper", (0.90, 0.89, 0.84), rough=0.8)
M_CORK = flat("cork", (0.50, 0.33, 0.18), rough=0.95, bump=0.6, bump_scale=300)
M_MIRROR = flat("mirror_glass", (0.9, 0.9, 0.9), rough=0.02, metal=1.0)
M_TERRA = flat("terracotta", (0.55, 0.24, 0.13), rough=0.85, bump=0.2)
M_LEAF = flat("leaf", (0.07, 0.22, 0.07), rough=0.45)
M_CERAMIC = flat("ceramic", (0.85, 0.82, 0.74), rough=0.25)
M_RUBBER = flat("rubber", (0.04, 0.04, 0.04), rough=0.8)


def leather_mat(name, color):
    """Worn leather: uneven colour, a fine crease grain, a soft sheen, lighter where edges rub."""
    if name in _cache:
        return _cache[name]
    m, nt, b = _principled(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 7.0; n.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3; ramp.color_ramp.elements[0].color = (*[c * 0.72 for c in color], 1)
    ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = (*[min(1, c * 1.2) for c in color], 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")         # pointiness: high on convex edges, where leather wears
    wear = nt.nodes.new("ShaderNodeMapRange")
    wear.inputs["From Min"].default_value = 0.5; wear.inputs["From Max"].default_value = 0.56
    nt.links.new(geo.outputs["Pointiness"], wear.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMixRGB"); mix.inputs["Color2"].default_value = (*[min(1, c * 1.9 + 0.05) for c in color], 1)
    nt.links.new(wear.outputs["Result"], mix.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.feature = "DISTANCE_TO_EDGE"; vor.inputs["Scale"].default_value = 140.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    grain = nt.nodes.new("ShaderNodeMath"); grain.operation = "POWER"; grain.inputs[1].default_value = 0.35
    nt.links.new(vor.outputs["Distance"], grain.inputs[0])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35; bump.inputs["Distance"].default_value = 0.0015
    nt.links.new(grain.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.32; rough.inputs["To Max"].default_value = 0.55
    nt.links.new(n.outputs["Fac"], rough.inputs["Value"]); nt.links.new(rough.outputs["Result"], b.inputs["Roughness"])
    _set(b, "Sheen Weight", 0.15)
    _set(b, "Coat Weight", 0.12)
    _cache[name] = m
    return m


def cloth(name, color, sheen=0.4):
    return flat("cloth_" + name, color, rough=0.9, sheen=sheen, bump=0.5, bump_scale=700)


BOOK_COLORS = [(0.42, 0.07, 0.06), (0.06, 0.10, 0.25), (0.07, 0.20, 0.12), (0.62, 0.42, 0.08), (0.75, 0.68, 0.52),
               (0.03, 0.03, 0.035), (0.72, 0.28, 0.06), (0.05, 0.25, 0.28), (0.30, 0.14, 0.07), (0.55, 0.50, 0.42),
               (0.20, 0.06, 0.16), (0.50, 0.12, 0.10), (0.12, 0.17, 0.30), (0.78, 0.60, 0.22), (0.24, 0.26, 0.20)]


def book_mat(i):
    return flat(f"book_{i}", BOOK_COLORS[i % len(BOOK_COLORS)], rough=0.62)


# ----------------------------------------------------------------------------- geometry helpers
def _finish(name, bm, mat, loc, rot):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    COL.objects.link(ob)
    if mat:
        mesh.materials.append(mat)
    ob.location = loc
    if rot:
        ob.rotation_euler = Euler(rot)
    ob["group"] = GROUP[0]
    return ob


def box(name, size, loc, mat, bevel=0.004, rot=None, segs=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    b = min(bevel, min(size) * 0.45)
    if b > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, segments=segs, profile=0.5, affect="EDGES")
        if segs > 2:
            for f in bm.faces:
                f.smooth = True
    return _finish(name, bm, mat, loc, rot)


def cyl(name, r1, r2, h, loc, mat, seg=28, rot=None, caps=True):
    """Cylinder or cone frustum along local Z, centred. r1 bottom, r2 top."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=h)
    for f in bm.faces:
        f.smooth = abs(f.normal.z) < 0.95
    for e in bm.edges:
        if len(e.link_faces) == 2 and (e.link_faces[0].smooth != e.link_faces[1].smooth):
            e.smooth = False
    return _finish(name, bm, mat, loc, rot)


def sphere(name, r, loc, mat, scale=(1, 1, 1), rot=None, seg=24):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    for v in bm.verts:
        v.co.x *= scale[0]; v.co.y *= scale[1]; v.co.z *= scale[2]
    for f in bm.faces:
        f.smooth = True
    return _finish(name, bm, mat, loc, rot)


def prism(name, pts, depth, loc, mat, rot=None, bevel=0.0):
    """Extrudes a 2D outline (local x,z) by `depth` along local y, centred on y."""
    bm = bmesh.new()
    vs = [bm.verts.new((p[0], -depth / 2, p[1])) for p in pts]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co.y += depth
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, profile=0.5, affect="EDGES")
    return _finish(name, bm, mat, loc, rot)


def group(name):
    GROUP[0] = name


def image_mat(path, rough=0.6):
    key = ("img", path, rough)
    if key in _cache:
        return _cache[key]
    m, nt, b = _principled("img_" + os.path.basename(path))
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path)
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    _set(b, "Roughness", rough)
    _cache[key] = m
    return m


def decal(name, w, h, loc, rot, path, rough=0.6):
    """A flat picture, w wide and h tall, facing local -Y. Decals bake into their own sharp texture."""
    bm = bmesh.new()
    vs = [bm.verts.new(c) for c in ((-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2))]
    f = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, co in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = co
    ob = _finish(name, bm, image_mat(path, rough), loc, rot)
    ob["detail"] = 1
    return ob


def skinned_ball(name, r, loc, rot, path):
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=r, calc_uvs=True)
    for f in bm.faces:
        f.smooth = True
    ob = _finish(name, bm, image_mat(path, 0.7), loc, rot)
    ob["detail"] = 1
    return ob


UP = lambda yaw=0.0: (-math.pi / 2, 0, math.pi + yaw)      # decal lying flat, read from the north side
SOUTH_WALL = (0, 0, math.pi)                                # decal on the south wall, facing the room


BOOK_SCALE = 1.55                                           # books are drawn larger than life so the spines can be read


def titled_book(x_left, y_front, z, b, s=BOOK_SCALE):
    """One of Caleb's books, standing with a printed spine. Returns the x of its right side."""
    w, h, d = b["w"] * s, b["h"] * s, b["d"] * s
    spec = {k: v for k, v in b.items() if k not in ("w", "h", "d")}
    c = Vector((x_left + w / 2, y_front + d / 2, z + h / 2))
    box("own_book", (w, d, h), c, flat("cover_" + spec.get("bg", "#222222"), art.lin(spec.get("bg", "#222222")), rough=0.6), bevel=0.0015)
    box("own_book_pages", (w * 0.8, d * 0.96, h * 0.97), c + Vector((0, 0.005, 0)), M_PAPER, bevel=0)
    decal("spine", w - 0.003, h - 0.003, (c.x, y_front - 0.0004, c.z), None, art.spine(spec, w - 0.003, h - 0.003))
    return x_left + w + 0.0008


def own_shelf(items, x, y_front, z):
    for it in items:
        if "case" not in it:
            x = titled_book(x, y_front, z, it)
            continue
        books = it["books"]
        inner = sum(b["w"] + 0.0008 for b in books)
        hh, dd, t = max(b["h"] for b in books), max(b["d"] for b in books), 0.004
        m = flat("case_" + it["case"], art.lin(it["colour"]), rough=0.7)
        cx = x + t + inner / 2
        box("case_bottom", (inner + 2 * t, dd + 0.01, t), (cx, y_front + dd / 2, z + t / 2), m, bevel=0.001)
        for sx in (x + t / 2, x + t + inner + t / 2):
            box("case_side", (t, dd + 0.01, hh + 0.008), (sx, y_front + dd / 2, z + (hh + 0.008) / 2), m, bevel=0.001)
        if it["case"] == "tolkien":       # a tray with a tall front lip that carries the name
            lip = 0.07
            box("case_lip", (inner + 2 * t, t, lip), (cx, y_front - 0.006, z + lip / 2), m, bevel=0.001)
            decal("case_label", inner, lip - 0.01, (cx, y_front - 0.0086, z + lip / 2), None,
                  art.plate(it["label"], inner, lip - 0.01, it["colour"], library.GOLD, "cinzel", 0.34, 0.04), rough=0.7)
        else:
            box("case_top", (inner + 2 * t, dd + 0.01, t), (cx, y_front + dd / 2, z + hh + 0.008 + t / 2), m, bevel=0.001)
        bx = x + t
        for b in books:
            bx = titled_book(bx, y_front + 0.003, z + t, b)
        x = x + inner + 2 * t + 0.001
    return x



# ----------------------------------------------------------------------------- shell
LOGS = 12                                              # logs per wall, floor to ceiling
LOG_R = H / LOGS / 2 * 0.93                            # half height of a log; the gap between logs shows the mortar
LOG_D = 0.034                                          # how far a log bulges out of the mortar
DOOR_Y0, DOOR_Y1, DOOR_TOP = -HY + 0.1, -HY + 1.0, 2.05 + 0.09


def log_run(name, axis, plane, a0, a1, z, inward):
    """One hewn log along a wall: a squashed cylinder whose face lies on the wall plane."""
    length = a1 - a0
    mid = (a0 + a1) / 2
    if axis == "x":
        ob = cyl(name, LOG_R, LOG_R, length, (mid, plane + inward * LOG_D, z), M_LOG("z"), seg=18, rot=(0, math.pi / 2, 0), caps=False)
        ob.scale = (1, LOG_D / LOG_R, 1)
    else:
        ob = cyl(name, LOG_R, LOG_R, length, (plane + inward * LOG_D, mid, z), M_LOG("z"), seg=18, rot=(math.pi / 2, 0, 0), caps=False)
        ob.scale = (LOG_D / LOG_R, 1, 1)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return ob


def build_shell():
    group("room")
    T = 0.28
    fl = box("floor", (W + 2 * T, D + 2 * T, 0.1), (0, 0, -0.05), floor_mat(), bevel=0)
    box("ceiling", (W + 2 * T, D + 2 * T, 0.1), (0, 0, H + 0.05), M_CEIL, bevel=0)
    S = LOG_D * 1.2                                   # the mortar sits this far behind the face of the logs
    box("wall_n", (W + 2 * T, T, H), (0, HY + S + T / 2, H / 2), M_PLASTER, bevel=0)
    box("wall_s", (W + 2 * T, T, H), (0, -HY - S - T / 2, H / 2), M_PLASTER, bevel=0)
    box("wall_w", (T, D, H), (-HX - S - T / 2, 0, H / 2), M_PLASTER, bevel=0)
    # east wall with a window opening: y -0.95..0.95, z 0.95..2.28
    wy, z0, z1 = 0.46, 0.95, 2.15
    x = HX + T / 2 + S
    box("wall_e_low", (T, D, z0), (x, 0, z0 / 2), M_PLASTER, bevel=0)
    box("wall_e_top", (T, D, H - z1), (x, 0, (H + z1) / 2), M_PLASTER, bevel=0)
    side = HY - wy
    box("wall_e_l", (T, side, z1 - z0), (x, -wy - side / 2, (z0 + z1) / 2), M_PLASTER, bevel=0)
    box("wall_e_r", (T, side, z1 - z0), (x, wy + side / 2, (z0 + z1) / 2), M_PLASTER, bevel=0)
    # hewn logs: their faces are where a plaster wall used to be, so everything hung on a wall still sits on it
    for k in range(LOGS):
        z = (k + 0.5) * H / LOGS
        lo, hi = z - LOG_R, z + LOG_R
        log_run("log_n", "x", HY, -HX - 0.04, HX + 0.04, z, +1)
        log_run("log_s", "x", -HY, -HX - 0.04, HX + 0.04, z, -1)
        if hi > z0 - 0.02 and lo < z1 + 0.02:          # the window cuts the east wall
            log_run("log_e", "y", HX, -HY, -wy, z, +1)
            log_run("log_e", "y", HX, wy, HY, z, +1)
        else:
            log_run("log_e", "y", HX, -HY, HY, z, +1)
        if lo < DOOR_TOP:                              # the door cuts the west wall at its south end
            log_run("log_w", "y", -HX, DOOR_Y1 + 0.09, HY, z, -1)
        else:
            log_run("log_w", "y", -HX, -HY, HY, z, -1)
    # ceiling beams
    for by in (-1.15, 0.0, 1.15):
        box("ceiling_beam", (W + 0.1, 0.15, 0.17), (0, by, H - 0.085), M_LOG("x"), bevel=0.02)
    # an iron lantern hangs from the middle beam and lights the whole room
    lz = H - 0.62
    cyl("lantern_chain", 0.006, 0.006, H - 0.17 - lz - 0.16, (0, 0, (H - 0.17 + lz + 0.16) / 2), M_IRON, seg=8)
    cyl("lantern_cap", 0.02, 0.11, 0.07, (0, 0, lz + 0.16), M_IRON, seg=20)
    cyl("lantern_glass", 0.075, 0.075, 0.2, (0, 0, lz + 0.03), flat("lantern_glow", (0.95, 0.75, 0.45), rough=0.3, emit=(1.0, 0.62, 0.3), emit_strength=6.0), seg=16)
    cyl("lantern_base", 0.09, 0.07, 0.03, (0, 0, lz - 0.085), M_IRON, seg=20)
    for k in range(4):
        a_ = k * math.pi / 2 + math.pi / 4
        box("lantern_bar", (0.012, 0.012, 0.24), (0.078 * math.cos(a_), 0.078 * math.sin(a_), lz + 0.03), M_IRON, bevel=0.002)
    add_point("lantern_light", (0, 0, lz), (1.0, 0.64, 0.34), 55, 0.08)

    # window frame and mullions, set at the outside face of the reveal
    group("window")
    fx = HX + T - 0.06
    ft = 0.055
    box("win_frame_top", (0.07, 2 * wy, ft), (fx, 0, z1 - ft / 2), M_TRIM)
    box("win_frame_bot", (0.07, 2 * wy, ft), (fx, 0, z0 + ft / 2), M_TRIM)
    box("win_frame_l", (0.07, ft, z1 - z0 - 2 * ft), (fx, -wy + ft / 2, (z0 + z1) / 2), M_TRIM)
    box("win_frame_r", (0.07, ft, z1 - z0 - 2 * ft), (fx, wy - ft / 2, (z0 + z1) / 2), M_TRIM)
    box("win_mullion_v", (0.05, 0.04, z1 - z0 - 2 * ft), (fx, 0, (z0 + z1) / 2), M_TRIM)
    box("win_mullion_h", (0.045, 2 * wy - 2 * ft, 0.035), (fx, 0, z0 + (z1 - z0) * 0.62), M_TRIM)
    box("win_sill", (T + 0.06, 2 * wy + 0.1, 0.035), (HX + T / 2 - 0.03, 0, z0 + 0.012), M_TRIM)
    # inner casing
    cw = 0.08
    box("win_case_top", (0.02, 2 * wy + 2 * cw, cw), (HX - 0.01, 0, z1 + cw / 2), M_TRIM)
    box("win_case_l", (0.02, cw, z1 - z0), (HX - 0.01, -wy - cw / 2, (z0 + z1) / 2), M_TRIM)
    box("win_case_r", (0.02, cw, z1 - z0), (HX - 0.01, wy + cw / 2, (z0 + z1) / 2), M_TRIM)

    # rug
    group("room")
    box("rug_border", (1.9, 1.3, 0.012), (0.0, 0.0, 0.006), cloth("rug_red", (0.30, 0.05, 0.04), 0.2), bevel=0.003)
    box("rug_band", (1.74, 1.14, 0.013), (0.0, 0.0, 0.0075), cloth("rug_cream", (0.62, 0.52, 0.36), 0.2), bevel=0.002)
    box("rug_field", (1.64, 1.04, 0.014), (0.0, 0.0, 0.009), cloth("rug_navy", (0.06, 0.09, 0.17), 0.2), bevel=0.002)
    box("rug_inner", (1.1, 0.56, 0.015), (0.0, 0.0, 0.0105), cloth("rug_red", (0.30, 0.05, 0.04), 0.2), bevel=0.002)
    box("rug_centre", (0.72, 0.24, 0.016), (0.0, 0.0, 0.012), cloth("rug_cream", (0.62, 0.52, 0.36), 0.2), bevel=0.002)


# ----------------------------------------------------------------------------- small props
def book(x, y, z, w, d, h, ci, axis="up", lean=0.0, yaw=0.0):
    """A book with its spine facing -Y. (x,y,z) is the centre of the bottom of the book."""
    m = book_mat(ci)
    if axis == "up":
        rot = (0, lean, yaw)
        off = Vector((math.sin(lean) * h / 2, 0, math.cos(lean) * h / 2 + abs(math.sin(lean)) * w / 2))
        c = Vector((x, y, z)) + off
        box("book", (w, d, h), c, m, bevel=0.002, rot=rot)
        box("book_pages", (w * 0.78, d * 0.96, h * 0.965), c + Vector((0, 0.006, 0)), M_PAPER, bevel=0, rot=rot)
        if R.random() < 0.55:
            lab = flat("label_gold", (0.75, 0.6, 0.3), rough=0.4) if R.random() < 0.5 else M_PAPER
            lz = (R.random() - 0.3) * h * 0.5
            p = c + Euler(rot).to_matrix() @ Vector((0, -d / 2 - 0.0005, lz))
            box("book_label", (w * 0.8, 0.001, h * R.uniform(0.06, 0.2)), p, lab, bevel=0, rot=rot)
    else:  # lying flat: w is thickness
        box("book", (h, d, w), (x, y, z + w / 2), m, bevel=0.002, rot=(0, 0, yaw))
        box("book_pages", (h * 0.965, d * 0.96, w * 0.78), (x, y + 0.004, z + w / 2), M_PAPER, bevel=0, rot=(0, 0, yaw))


def trophy(x, y, z, s=1.0, mat=None):
    mat = mat or M_BRASS
    box("trophy_base", (0.09 * s, 0.09 * s, 0.035 * s), (x, y, z + 0.0175 * s), M_WALNUT("x"))
    cyl("trophy_stem", 0.012 * s, 0.008 * s, 0.07 * s, (x, y, z + 0.07 * s), mat)
    cyl("trophy_cup", 0.018 * s, 0.05 * s, 0.11 * s, (x, y, z + 0.16 * s), mat)


def frame(name, w, h, loc, rot, mat_frame, mat_inner, t=0.02, border=0.03, picture=None):
    """Picture frame in the local XZ plane, facing local -Y. `picture` is a function (w, h) -> image path."""
    box(name, (w, t, h), loc, mat_frame, rot=rot)
    c = Vector(loc) + Euler(rot).to_matrix() @ Vector((0, -t / 2 - 0.001, 0))
    box(name + "_inner", (w - 2 * border, 0.004, h - 2 * border), c, mat_inner, bevel=0, rot=rot)
    if picture:
        pw, ph = w - 2 * border - 0.004, h - 2 * border - 0.004
        decal(name + "_art", pw, ph, Vector(loc) + Euler(rot).to_matrix() @ Vector((0, -t / 2 - 0.0036, 0)), rot, picture(pw, ph))


def mug(x, y, z, mat=None):
    cyl("mug", 0.038, 0.04, 0.09, (x, y, z + 0.045), mat or M_CERAMIC)
    cyl("mug_coffee", 0.034, 0.034, 0.004, (x, y, z + 0.086), flat("coffee", (0.05, 0.025, 0.01), rough=0.1))
    box("mug_handle", (0.012, 0.035, 0.05), (x, y + 0.05, z + 0.045), mat or M_CERAMIC, bevel=0.005)


def plant(x, y, z, s=1.0):
    cyl("pot", 0.075 * s, 0.1 * s, 0.16 * s, (x, y, z + 0.08 * s), M_TERRA)
    cyl("pot_soil", 0.092 * s, 0.092 * s, 0.01, (x, y, z + 0.152 * s), flat("soil", (0.04, 0.025, 0.015), rough=1))
    for i in range(9):
        a = i * 2.4
        hgt = R.uniform(0.28, 0.5) * s
        tilt = R.uniform(0.05, 0.3)
        r = 0.035 * s
        ob = cyl("leaf", 0.03 * s, 0.004, hgt, (x + math.cos(a) * r, y + math.sin(a) * r, z + 0.15 * s + hgt / 2 * math.cos(tilt)),
                 M_LEAF, seg=8, rot=(tilt * math.sin(a), -tilt * math.cos(a), a))
        ob.scale = (1, 0.25, 1)


# ----------------------------------------------------------------------------- north: bookshelf
def build_bookshelf():
    """North wall: a two-bay case that holds every book Caleb has read, in the order he read them."""
    group("bookshelf")
    bw, bd, t = 1.8, 0.36, 0.03
    levels = [0.09, 0.52, 0.95, 1.38]
    bh = 1.82
    y0 = HY - bd            # front face plane
    yc = HY - bd / 2
    box("case_back", (bw, 0.012, bh), (0, HY - 0.008, bh / 2), M_OAK("z"))
    for sx in (-1, 1):
        box("case_side", (t, bd, bh), (sx * (bw / 2 - t / 2), yc, bh / 2), M_OAK("z"))
    box("case_div", (0.025, bd - 0.02, bh - 0.05), (0, yc + 0.01, bh / 2), M_OAK("z"))
    box("case_top", (bw + 0.06, bd + 0.03, 0.04), (0, yc - 0.015, bh), M_OAK("x"))
    box("case_plinth", (bw, bd - 0.02, 0.09), (0, yc + 0.01, 0.045), M_OAK("x"))
    for z in levels[1:]:
        box("shelf", (bw - 2 * t, bd - 0.015, 0.025), (0, yc + 0.0075, z - 0.0125), M_OAK("x"))
    bays = [(-bw / 2 + t, -0.0125), (0.0125, bw / 2 - t)]

    def bookend(x, z, m=M_BLACK):
        box("bookend", (0.006, 0.12, 0.17), (x, y0 + 0.1, z + 0.085), m, bevel=0.001)
        box("bookend_foot", (0.1, 0.12, 0.004), (x - 0.05, y0 + 0.1, z + 0.002), m, bevel=0.001)

    def cap_and_ball(x, z):
        cyl("ball_stand", 0.03, 0.022, 0.012, (x + 0.05, y0 + 0.12, z + 0.006), M_WALNUT("x"))
        skinned_ball("baseball", 0.037, (x + 0.05, y0 + 0.12, z + 0.012 + 0.035), (0.0, 0.0, BALL_YAW), art.baseball("Kore"))
        cap_x, cap_y = x + 0.22, y0 + 0.19
        capm = flat("cap_black", (0.012, 0.012, 0.014), rough=0.95, sheen=0.05, bump=0.4, bump_scale=700)
        sphere("cap_crown", 0.088, (cap_x, cap_y + 0.012, z + 0.05), capm, scale=(1.0, 0.9, 0.95))
        box("cap_front", (0.125, 0.03, 0.075), (cap_x, cap_y - 0.07, z + 0.058), capm, bevel=0.012, rot=(-0.2, 0, 0))
        box("cap_brim", (0.165, 0.085, 0.007), (cap_x, cap_y - 0.118, z + 0.016), capm, bevel=0.003, rot=(0.06, 0, 0))
        decal("cap_text", 0.092, 0.034, (cap_x, cap_y - 0.0895, z + 0.06), (-0.2, 0, 0), art.cap_front(0.092, 0.034), rough=0.9)

    def trophies(x, z):
        trophy(x + 0.07, y0 + 0.17, z, 1.4)
        trophy(x + 0.2, y0 + 0.15, z, 1.05, flat("silver", (0.7, 0.7, 0.72), rough=0.3, metal=1))

    def globe(x, z):
        gx = x + 0.15
        cyl("globe_base", 0.07, 0.05, 0.02, (gx, y0 + 0.18, z + 0.01), M_WALNUT("x"))
        cyl("globe_stem", 0.008, 0.008, 0.06, (gx, y0 + 0.18, z + 0.05), M_BRASS)
        sphere("globe", 0.115, (gx, y0 + 0.18, z + 0.19), flat("globe_sea", (0.10, 0.22, 0.30), rough=0.35))
        sphere("globe_land", 0.1158, (gx, y0 + 0.18, z + 0.19), flat("globe_land", (0.55, 0.45, 0.25), rough=0.5), scale=(0.72, 0.9, 0.62), rot=(0.3, 0.2, 0.5))

    def brass_elephant(x, z):
        elephant(x + 0.21, y0 + 0.17, z, 1.15, yaw=0.0)

    def tennis(x, z):
        ball = flat("tennis", (0.62, 0.75, 0.10), rough=0.9, sheen=0.5)
        for k, (dx, dy) in enumerate(((0.05, 0.12), (0.12, 0.17), (0.085, 0.14))):
            sphere("tennis_ball", 0.033, (x + dx, y0 + dy, z + 0.033 + (0.055 if k == 2 else 0)), ball)

    # (level, bay) in reading order: top shelf first, left bay then right bay
    slots = [(3, 0, trophies), (3, 1, cap_and_ball), (2, 0, brass_elephant), (2, 1, globe),
             (1, 0, tennis), (1, 1, None), (0, 0, None), (0, 1, None)]
    budget = 0.6                                          # metres of books per bay; the rest of the bay holds an object
    books = list(library.READ)
    for li, bi, obj in slots:
        z = levels[li]
        x0, x1 = bays[bi]
        x = x0 + 0.01
        room_for = 0.34 if obj is brass_elephant else 0.26     # space the object needs after the books
        limit = x0 + ((x1 - x0) - room_for if obj else (x1 - x0) - 0.03)
        while books and x + books[0]["w"] * BOOK_SCALE <= min(limit, x1 - 0.01):
            x = titled_book(x, y0 + 0.03, z, books.pop(0))
        if obj:
            bookend(x + 0.008, z, M_BRASS if li % 2 else M_BLACK)
            if x + 0.02 + room_for - 0.02 <= x1:
                obj(x + 0.02, z)
    assert not books, f"{len(books)} books did not fit on the shelf"
    # on top of the case
    plant(-0.62, yc, bh + 0.02, 0.62)
    box("top_box", (0.46, 0.26, 0.2), (0.5, yc, bh + 0.12), flat("archive_box", (0.36, 0.28, 0.18), rough=0.9), bevel=0.005)
    box("top_box_lid", (0.48, 0.28, 0.05), (0.5, yc, bh + 0.235), flat("archive_box", (0.36, 0.28, 0.18), rough=0.9), bevel=0.005)


# ----------------------------------------------------------------------------- east: window nook
def curtain(name, y0, y1, ztop, zbot, x, mat, folds=7, amp=0.035):
    bm = bmesh.new()
    ny, nz = 72, 10
    grid = []
    for i in range(ny + 1):
        u = i / ny
        col = []
        for j in range(nz + 1):
            v = j / nz
            a = amp * (0.55 + 0.45 * v)
            xx = x + a * math.sin(u * folds * 2 * math.pi) + 0.006 * math.sin(u * 37 + v * 5)
            col.append(bm.verts.new((xx, y0 + (y1 - y0) * u, ztop + (zbot - ztop) * v)))
        grid.append(col)
    for i in range(ny):
        for j in range(nz):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.smooth = True
    return _finish(name, bm, mat, (0, 0, 0), None)


WEST_FACE = (0, 0, -math.pi / 2)                 # decal on the east wall, facing the room


def build_nook():
    """East wall: a piano on the north half, a window in the middle, a reading chair on the south half."""
    # ---- window dressing
    group("window")
    lin = flat("linen_curtain", (0.80, 0.70, 0.52), rough=0.95, sheen=0.3, bump=0.3, bump_scale=500)
    curtain("curtain_l", -0.86, -0.5, 2.285, 0.9, HX - 0.07, lin, folds=5)
    curtain("curtain_r", 0.5, 0.86, 2.285, 0.9, HX - 0.07, lin, folds=5)
    cyl("curtain_rod", 0.012, 0.012, 1.9, (HX - 0.07, 0, 2.30), M_BRASS, rot=(math.pi / 2, 0, 0))
    for sy in (-1, 1):
        sphere("rod_finial", 0.025, (HX - 0.07, sy * 0.96, 2.30), M_BRASS)
    zz = 0.97
    for k, w in enumerate((0.03, 0.022, 0.035)):  # paperbacks on the sill
        book(HX + 0.13, -0.2, zz, w, 0.11, 0.18, 6 + k * 3, axis="flat", yaw=1.57 + R.uniform(-0.1, 0.1))
        zz += w
    plant(HX + 0.12, 0.2, 0.97, 0.45)
    # the two balls under the window
    skinned_ball("basketball", 0.12, (HX - 0.2, 0.2, 0.12), (0.4, 0.2, 2.2), art.basketball())
    skinned_ball("soccer_ball", 0.11, (HX - 0.3, -0.1, 0.11), (0.5, 0.3, 2.6), art.soccer_ball())

    # ---- digital piano, north half. It faces west, set a little off the wall.
    group("piano")
    satin = flat("keyboard_black", (0.018, 0.018, 0.02), rough=0.35)
    pw, pd = 1.34, 0.3                                 # length along the wall, depth of the body
    py = HY - 0.16 - pw / 2                            # centre along the wall
    xb_back = HX - 0.16                                # body back face
    xb = xb_back - pd / 2                              # body centre
    xf = xb_back - pd                                  # body front face (where the keys start)
    top = 0.79                                         # top of the body
    # stand: two side panels joined by a back panel, the usual furniture stand of a home digital piano
    for sy in (-1, 1):
        box("stand_side", (pd + 0.02, 0.03, top - 0.13), (xb, py + sy * (pw / 2 - 0.03), (top - 0.13) / 2), satin, bevel=0.006)
        box("stand_foot", (pd + 0.12, 0.05, 0.035), (xb - 0.05, py + sy * (pw / 2 - 0.03), 0.0175), satin, bevel=0.008)
    box("stand_back", (0.02, pw - 0.1, 0.36), (xb_back - 0.03, py, 0.38), satin, bevel=0.004)
    box("pedal_box", (0.16, 0.36, 0.05), (xb - 0.04, py, 0.12), satin, bevel=0.01)
    for k in (-1, 0, 1):
        box("pedal", (0.11, 0.035, 0.012), (xf - 0.02, py + k * 0.09, 0.13), M_BRASS, bevel=0.004, rot=(0, -0.12, 0))
    # body
    box("keyboard_body", (pd, pw, 0.12), (xb, py, top - 0.06), satin, bevel=0.012)
    kd = 0.15                                          # depth of the keys
    kw = pw - 0.1
    box("key_bed", (kd + 0.02, kw + 0.01, 0.03), (xf - kd / 2 + 0.01, py, top - 0.1), satin, bevel=0.004)
    box("keys", (kd, kw, 0.022), (xf - kd / 2, py, top - 0.073), flat("key_white", (0.86, 0.85, 0.82), rough=0.25), bevel=0.002)
    decal("key_lines", kw - 0.004, kd - 0.004, (xf - kd / 2, py, top - 0.0618), UP(math.pi / 2), art.piano_keys(kw - 0.004, kd - 0.004), rough=0.25)
    step = kw / 52
    for i in range(51):                                # black keys: none after E and B
        if i % 7 in (1, 4):
            continue
        y = py + kw / 2 - (i + 1) * step
        box("black_key", (0.09, step * 0.56, 0.012), (xf - 0.05, y, top - 0.056), satin, bevel=0.0015)
    box("cheek", (kd + 0.02, 0.05, 0.05), (xf - kd / 2 + 0.01, py + pw / 2 - 0.025, top - 0.075), satin, bevel=0.008)
    box("cheek", (kd + 0.02, 0.05, 0.05), (xf - kd / 2 + 0.01, py - pw / 2 + 0.025, top - 0.075), satin, bevel=0.008)
    # control strip: a small screen, a row of buttons, speaker grilles
    box("lcd", (0.004, 0.11, 0.035), (xf + 0.004, py + 0.42, top - 0.03), flat("lcd", (0.05, 0.12, 0.14), rough=0.1, emit=(0.4, 0.8, 0.9), emit_strength=0.4), bevel=0.001, rot=(0, -0.35, 0))
    for k in range(6):
        cyl("button", 0.007, 0.007, 0.006, (xf + 0.03, py + 0.25 - k * 0.032, top + 0.001), flat("button_grey", (0.25, 0.25, 0.26), rough=0.4), seg=10)
    for sy in (-1, 1):
        box("grille", (0.09, 0.3, 0.002), (xb + 0.05, py + sy * 0.4, top + 0.0005), flat("grille", (0.006, 0.006, 0.007), rough=0.9, bump=0.6, bump_scale=900), bevel=0)
    plate_ = art.plate("H A Y M O R E", 0.16, 0.016, "#121214", "#cfcfd2", "oswald", 0.6, 0.12)
    decal("keyboard_name", 0.16, 0.016, (xf + 0.03, py - 0.36, top + 0.0011), UP(math.pi / 2), plate_, rough=0.3)
    # music rest with City of Stars
    box("music_rest", (0.01, 0.6, 0.24), (xb + 0.05, py, top + 0.12), satin, bevel=0.003, rot=(0, 0.2, 0))
    box("music_ledge", (0.045, 0.6, 0.012), (xb + 0.025, py, top + 0.006), satin, bevel=0.003)
    decal("sheet_music", 0.44, 0.3, (xb + 0.043, py, top + 0.155), (-0.2, 0, -math.pi / 2), art.sheet_music(0.44, 0.3, "City of Stars"), rough=0.8)
    # headphones hanging from a hook on the side
    hx, hy = xf + 0.04, py - pw / 2 - 0.015
    cyl("hook", 0.004, 0.004, 0.03, (hx, hy - 0.012, top - 0.1), M_BRASS, seg=8, rot=(math.pi / 2, 0, 0))
    band = [Vector((hx, hy - 0.03, top - 0.1)) + Vector((0, -0.035 * math.sin(a), -0.09 * (1 - math.cos(a)))) for a in [k * math.pi / 8 for k in range(9)]]
    tube("headphone_band", band, [0.008] * len(band), satin, seg=8)
    for e in (band[0], band[-1]):
        cyl("ear_cup", 0.045, 0.045, 0.03, e + Vector((0, 0, -0.04)), satin, seg=20, rot=(0, math.pi / 2, 0))
    # bench
    bx_ = xf - kd - 0.34
    pad = flat("bench_vinyl", (0.02, 0.02, 0.022), rough=0.45, bump=0.3, bump_scale=400)
    box("bench_seat", (0.32, 0.6, 0.04), (bx_, py, 0.47), satin, bevel=0.008)
    box("bench_pad", (0.31, 0.58, 0.06), (bx_, py, 0.515), pad, bevel=0.025)
    for sy in (-1, 1):                                 # X legs
        for s in (-1, 1):
            box("bench_leg", (0.025, 0.035, 0.55), (bx_, py + sy * 0.24, 0.23), satin, bevel=0.005, rot=(s * 0.55, 0, 0))

    # ---- reading chair, south half: a leather club chair turned toward the middle of the room
    group("nook")
    # ---- an antique recliner: an oak Morris chair with a reclined back and loose leather cushions
    leather = leather_mat("chair_leather", (0.31, 0.12, 0.045))
    oak = M_OAK("z")
    cx, cy = HX - 0.62, -HY + 0.62
    yaw = math.atan2(cy, cx)                           # its front (local -x) points at the centre of the room
    rm = Euler((0, 0, yaw)).to_matrix()

    def cp(v):                                         # chair-local: -x is the front, y is across, z is up
        return Vector((cx, cy, 0)) + rm @ Vector(v)

    def rot(rx=0.0, ry=0.0):                           # local tilt, then the chair's turn
        return (rx, ry, yaw)
    fx, bx, sy_, arm_z = -0.36, 0.3, 0.33, 0.62
    for x_ in (fx, bx):                                # four square posts up to the arms
        for sy in (-1, 1):
            box("morris_post", (0.06, 0.06, arm_z), cp((x_, sy * sy_, arm_z / 2)), oak, bevel=0.006, rot=rot())
    for sy in (-1, 1):
        box("morris_arm", (0.86, 0.13, 0.035), cp(((fx + bx) / 2 - 0.02, sy * sy_, arm_z + 0.0175)), M_OAK("x"), bevel=0.01, rot=rot())
        sphere("morris_corbel", 0.03, cp((fx - 0.01, sy * sy_, arm_z - 0.03)), oak, scale=(1, 0.8, 1.2))
        box("morris_rail_low", (bx - fx, 0.035, 0.07), cp(((fx + bx) / 2, sy * sy_, 0.16)), M_OAK("x"), bevel=0.004, rot=rot())
        box("morris_rail_seat", (bx - fx, 0.035, 0.09), cp(((fx + bx) / 2, sy * sy_, 0.34)), M_OAK("x"), bevel=0.004, rot=rot())
        for k in range(4):                             # slats under each arm
            sx_ = fx + 0.12 + k * (bx - fx - 0.24) / 3
            box("morris_slat", (0.05, 0.022, arm_z - 0.39), cp((sx_, sy * sy_, 0.39 + (arm_z - 0.39) / 2)), oak, bevel=0.003, rot=rot())
        for k in range(3):                             # the pegs that set the angle of the back
            cyl("morris_peg", 0.008, 0.008, 0.05, cp((bx + 0.06 - k * 0.05, sy * sy_, arm_z + 0.06)), M_WALNUT("z"), seg=10, rot=rot())
    box("morris_front_rail", (0.035, 2 * sy_, 0.09), cp((fx, 0, 0.34)), M_OAK("y"), bevel=0.004, rot=rot())
    box("morris_back_rail", (0.035, 2 * sy_, 0.09), cp((bx, 0, 0.34)), M_OAK("y"), bevel=0.004, rot=rot())
    box("seat_cushion", (0.64, 0.6, 0.12), cp((-0.04, 0, 0.43)), leather, bevel=0.045, rot=rot(), segs=4)
    # the back: two stiles and slats, leaning back from a pivot at the rear of the seat
    lean = 0.42
    tm = Euler((0, -lean, 0)).to_matrix()
    pivot = Vector((bx - 0.03, 0, 0.42))
    bh_ = 0.72
    for sy in (-1, 1):
        box("morris_stile", (0.045, 0.045, bh_), cp(pivot + tm @ Vector((0, sy * (sy_ - 0.06), bh_ / 2))), oak, bevel=0.005, rot=rot(0, -lean))
    for k in range(4):
        box("morris_back_slat", (0.02, 2 * sy_ - 0.14, 0.06), cp(pivot + tm @ Vector((0.005, 0, 0.18 + k * 0.15))), M_OAK("y"), bevel=0.003, rot=rot(0, -lean))
    box("morris_back_top", (0.05, 2 * sy_ - 0.06, 0.05), cp(pivot + tm @ Vector((0, 0, bh_ - 0.02))), M_OAK("y"), bevel=0.008, rot=rot(0, -lean))
    box("back_cushion", (0.11, 0.56, 0.64), cp(pivot + tm @ Vector((-0.07, 0, 0.36))), leather, bevel=0.045, rot=rot(0, -lean), segs=4)
    cyl("brace_rod", 0.009, 0.009, 2 * sy_ + 0.1, cp((bx + 0.11, 0, arm_z + 0.06)), M_BRASS, seg=10, rot=rot(math.pi / 2, 0))
    box("chair_pillow", (0.12, 0.36, 0.3), cp((0.05, 0.1, 0.62)), cloth("pillow_cream", (0.72, 0.64, 0.50)), bevel=0.055, rot=rot(0, -lean + 0.1), segs=4)
    bl = cloth("blanket_plaid", (0.30, 0.08, 0.07))
    box("blanket_over_arm", (0.46, 0.17, 0.03), cp((0.0, -sy_, arm_z + 0.05)), bl, bevel=0.014, rot=rot(), segs=3)
    box("blanket_drop", (0.46, 0.03, 0.34), cp((0.0, -sy_ - 0.085, arm_z - 0.12)), bl, bevel=0.012, rot=rot(), segs=3)
    box("footstool", (0.4, 0.5, 0.11), cp((-0.86, 0.0, 0.36)), leather, bevel=0.045, rot=rot(), segs=4)
    box("footstool_frame", (0.42, 0.52, 0.06), cp((-0.86, 0.0, 0.28)), M_OAK("x"), bevel=0.006, rot=rot())
    for sx in (-1, 1):
        for sy in (-1, 1):
            box("footstool_leg", (0.04, 0.04, 0.26), cp((-0.86 + sx * 0.18, sy * 0.23, 0.13)), oak, bevel=0.004, rot=rot())
    # a log-round side table by the window with the open book and a mug
    tx, ty = HX - 0.3, -0.45
    cyl("stump", 0.2, 0.17, 0.548, (tx, ty, 0.274), M_BARK, seg=22)          # a log round from the woodpile
    cyl("stump_top", 0.172, 0.172, 0.025, (tx, ty, 0.56), M_PINE("x"), seg=40)
    cyl("stump_rings", 0.11, 0.11, 0.026, (tx, ty, 0.56), M_OAK("x"), seg=32)
    zt = 0.5725
    # Caleb's Taiwanese edition of 三體, cover up
    bw_, bh_, bt_ = 0.148, 0.21, 0.026
    byaw = -0.5
    box("santi", (bh_, bw_, bt_), (tx - 0.03, ty - 0.06, zt + bt_ / 2), flat("santi_cover", art.lin("#8a1f3c"), rough=0.4), bevel=0.002, rot=(0, 0, byaw))
    box("santi_pages", (bh_ - 0.006, bw_ - 0.006, bt_ * 0.86), (tx - 0.028, ty - 0.058, zt + bt_ / 2), M_PAPER, bevel=0, rot=(0, 0, byaw))
    decal("santi_cover_art", bw_ - 0.002, bh_ - 0.002, (tx - 0.03, ty - 0.06, zt + bt_ + 0.0005), (-math.pi / 2, 0, -math.pi / 2 + byaw), art.three_body_cover(bw_ - 0.002, bh_ - 0.002), rough=0.35)
    mug(tx + 0.03, ty + 0.1, zt)
    # El Capitan above the chair
    frame("el_capitan", 0.72, 0.54, (HX - 0.012, -HY + 0.55, 1.62), WEST_FACE, M_OAK("x"), M_WHITE, border=0.055, picture=lambda w, h: art.photo(os.path.join(HERE, "photos", "el-capitan.jpg"), w, h))
    # floor lamp in the south-east corner, over the reader's shoulder
    lx, ly = HX - 0.2, -HY + 0.2
    cyl("lamp_base", 0.12, 0.11, 0.025, (lx, ly, 0.0125), M_BRASS)
    cyl("lamp_pole", 0.011, 0.011, 1.42, (lx, ly, 0.73), M_BRASS)
    shade = flat("lamp_shade", (0.85, 0.68, 0.42), rough=0.9, emit=(1.0, 0.50, 0.18), emit_strength=0.3)
    cyl("lamp_shade", 0.17, 0.11, 0.24, (lx, ly, 1.52), shade, caps=False)
    add_point("floor_lamp_light", (lx, ly, 1.5), (1.0, 0.62, 0.3), 14, 0.07)


# ----------------------------------------------------------------------------- south: desk
def glow_decal(name, w, h, loc, rot, path, strength=1.4):
    """A picture that gives off its own light (a switched-on screen)."""
    key = ("glow", path, strength)
    if key not in _cache:
        m, nt, b = _principled("glow_" + os.path.basename(path))
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(path)
        nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
        _set(b, "Emission Strength", strength)
        _set(b, "Roughness", 0.2)
        _cache[key] = m
    ob = decal(name, w, h, loc, rot, path)
    ob.data.materials[0] = _cache[key]
    return ob


def build_desk():
    """South wall: an oak writing desk with a monitor and an open notebook, certificates and prints above,
    and a wall calendar beside it."""
    group("desk")
    dw, dd, dh = 1.5, 0.7, 0.76
    dx = 0.0
    yc = -HY + dd / 2 + 0.02
    oak_x, oak_z = M_OAK("x"), M_OAK("z")
    box("desk_top", (dw + 0.04, dd + 0.03, 0.045), (dx, yc, dh - 0.0225), oak_x, bevel=0.008)
    for k in range(4):                                 # the top is four boards; show the joins
        box("desk_board_join", (dw + 0.04, 0.003, 0.002), (dx, yc - dd / 2 + (k + 1) * dd / 5, dh + 0.0005), flat("board_join", (0.12, 0.06, 0.03), rough=0.8), bevel=0)
    ph_ = dh - 0.045                                   # pedestal height
    for sx in (-1, 1):                                 # two pedestals of drawers
        px = dx + sx * (dw / 2 - 0.22)
        box("pedestal", (0.4, dd - 0.04, ph_), (px, yc, ph_ / 2), oak_z, bevel=0.006)
        box("pedestal_plinth", (0.42, dd - 0.02, 0.06), (px, yc + 0.005, 0.03), oak_x, bevel=0.006)
        for r_, (zz, hh) in enumerate(((0.1, 0.2), (0.33, 0.15), (0.51, 0.15))):
            fz = zz + hh / 2
            box("drawer_front", (0.35, 0.02, hh - 0.02), (px, yc + (dd - 0.04) / 2 + 0.008, fz), oak_x, bevel=0.006)
            cyl("drawer_pull", 0.015, 0.015, 0.02, (px, yc + (dd - 0.04) / 2 + 0.026, fz), M_BRASS, seg=16, rot=(math.pi / 2, 0, 0))
    box("desk_modesty", (dw - 0.84, 0.02, ph_ - 0.2), (dx, yc - dd / 2 + 0.05, (ph_ + 0.2) / 2), oak_z, bevel=0.004)
    box("desk_drawer_mid", (dw - 0.86, 0.02, 0.09), (dx, yc + (dd - 0.04) / 2 + 0.008, dh - 0.1), oak_x, bevel=0.006)
    cyl("drawer_pull", 0.015, 0.015, 0.02, (dx, yc + (dd - 0.04) / 2 + 0.026, dh - 0.1), M_BRASS, seg=16, rot=(math.pi / 2, 0, 0))
    z = dh
    alu = flat("aluminium", (0.62, 0.63, 0.65), rough=0.3, metal=1.0)
    dark = flat("bezel", (0.015, 0.015, 0.017), rough=0.2)

    # monitor on an angled aluminium stand, screen facing the room (+y)
    mx, my = dx - 0.2, -HY + 0.22
    sw, sh = 0.62, 0.355                                 # the visible screen
    mz = z + 0.17 + sh / 2
    box("monitor_back", (sw + 0.03, 0.022, sh + 0.03), (mx, my - 0.012, mz), alu, bevel=0.008)
    box("monitor_bezel", (sw + 0.022, 0.004, sh + 0.022), (mx, my + 0.001, mz), dark, bevel=0.003)
    box("monitor_screen", (sw, 0.004, sh), (mx, my + 0.0035, mz), flat("laptop_screen", (0.02, 0.02, 0.02), rough=0.15, emit=(0.95, 0.94, 0.9), emit_strength=1.2), bevel=0)
    box("monitor_foot", (0.2, 0.2, 0.007), (mx, my - 0.03, z + 0.0035), alu, bevel=0.003)
    box("monitor_arm", (0.16, 0.012, 0.25), (mx, my - 0.07, z + 0.12), alu, bevel=0.004, rot=(-0.38, 0, 0))

    # keyboard and trackpad in front of the monitor
    kx, ky = mx, yc + 0.1
    box("keyboard", (0.28, 0.115, 0.008), (kx, ky, z + 0.006), alu, bevel=0.003, rot=(-0.05, 0, 0))
    decal("keyboard_keys", 0.27, 0.105, (kx, ky, z + 0.0105), (-math.pi / 2 + 0.05, 0, math.pi), art.keyboard(0.27, 0.105))
    box("trackpad", (0.16, 0.115, 0.005), (kx + 0.24, ky, z + 0.003), flat("trackpad_glass", (0.86, 0.86, 0.87), rough=0.25), bevel=0.003)
    mug(dx - 0.62, yc - 0.12, z, flat("mug_green", art.lin("#2c4a30"), rough=0.3))
    # brass desk lamp, left corner
    lx_, ly_ = dx - 0.6, -HY + 0.16
    cyl("desk_lamp_base", 0.075, 0.08, 0.02, (lx_, ly_, z + 0.01), M_BRASS, seg=24)
    cyl("desk_lamp_stem", 0.008, 0.008, 0.36, (lx_, ly_, z + 0.19), M_BRASS, seg=10)
    box("desk_lamp_arm", (0.012, 0.2, 0.012), (lx_, ly_ + 0.1, z + 0.37), M_BRASS, bevel=0.002)
    shade = flat("desk_lamp_shade", art.lin("#2c4a30"), rough=0.35, emit=(1.0, 0.55, 0.22), emit_strength=0.0)
    cyl("desk_lamp_shade", 0.03, 0.08, 0.1, (lx_, ly_ + 0.2, z + 0.33), shade, seg=24, caps=False)
    add_point("desk_lamp_light", (lx_, ly_ + 0.2, z + 0.3), (1.0, 0.66, 0.36), 6, 0.04)

    # ---- the open notebook (the writing page)
    group("notebook")
    nx, ny, pw_, ph2 = dx + 0.38, yc + 0.02, 0.15, 0.21
    cover = flat("notebook_cover", art.lin("#5a2e1c"), rough=0.55, bump=0.3, bump_scale=500)
    box("notebook_cover", (2 * pw_ + 0.02, ph2 + 0.012, 0.004), (nx, ny, z + 0.002), cover, bevel=0.001, rot=(0, 0, 0.12))
    nm = Euler((0, 0, 0.12)).to_matrix()
    left = ["Things to write about", "", "- the fjord at dusk", "- every book on the shelf", "- tennis, and losing well", "- what case competitions", "   taught me", "", "- the piano, slowly"]
    right = ["", "Start with a question.", "Write until it is answered,", "then cut the first", "paragraph.", "", ""]
    for side, sgn, lines in (("left", -1, left), ("right", 1, right)):
        c = Vector((nx, ny, z + 0.0045)) + nm @ Vector((sgn * (pw_ / 2 + 0.002), 0, 0))
        box("notebook_pages_" + side, (pw_, ph2, 0.006), c, M_PAPER, bevel=0.001, rot=(0, sgn * -0.035, 0.12))
        decal("notebook_page_" + side, pw_ - 0.004, ph2 - 0.004, c + Vector((0, 0, 0.0032 + pw_ / 2 * 0.035 * 0.5)), (-math.pi / 2, sgn * 0.035, math.pi + 0.12),
              art.notebook_page(pw_ - 0.004, ph2 - 0.004, lines, seed=3 if side == "left" else 4, side=side), rough=0.85)
    pen_c = Vector((nx, ny, z + 0.012)) + nm @ Vector((pw_ * 0.6, -0.02, 0))
    cyl("pen", 0.005, 0.005, 0.14, pen_c, flat("pen_black", (0.02, 0.02, 0.025), rough=0.3), seg=12, rot=(math.pi / 2, 0, 0.12 + 0.4))
    cyl("pen_cap", 0.0055, 0.0055, 0.03, pen_c + Euler((0, 0, 0.52)).to_matrix() @ Vector((0, 0.06, 0)), M_BRASS, seg=12, rot=(math.pi / 2, 0, 0.12 + 0.4))

    # ---- the chair at the desk
    group("desk")
    cx, cy = dx - 0.14, yc + 0.62
    rz = 0.25
    rm = Euler((0, 0, rz)).to_matrix()

    def cp(v):
        return Vector((cx, cy, 0)) + rm @ Vector(v)
    box("chair_seat", (0.44, 0.42, 0.035), cp((0, 0, 0.45)), M_OAK("x"), bevel=0.01, rot=(0, 0, rz))
    box("chair_cushion", (0.4, 0.38, 0.045), cp((0, 0, 0.49)), cloth("chair_green", (0.10, 0.17, 0.11)), bevel=0.02, rot=(0, 0, rz))
    for sx in (-1, 1):
        box("chair_leg_f", (0.035, 0.035, 0.44), cp((sx * 0.19, -0.18, 0.22)), M_OAK("z"), rot=(0, 0, rz))
        box("chair_leg_b", (0.035, 0.035, 0.95), cp((sx * 0.19, 0.19, 0.475)), M_OAK("z"), rot=(0, 0, rz))
    for zz2 in (0.66, 0.78, 0.9):
        box("chair_slat", (0.38, 0.018, 0.06), cp((0, 0.19, zz2)), M_OAK("x"), rot=(0, 0, rz))

    # ---- certificates and prints above the desk
    group("awards")
    wy = -HY + 0.012
    seal = (138, 100, 18)
    frame("cert_marriott", 0.36, 0.28, (dx - 0.5, wy, 1.6), SOUTH_WALL, M_WALNUT("x"), M_WHITE, border=0.025,
          picture=lambda w, h: art.certificate(w, h, ["MARRIOTT SCHOOL OF BUSINESS", "First Place", "Marriott Case Competition", "2025"], seal))
    frame("cert_ballard", 0.36, 0.28, (dx + 0.5, wy, 1.6), SOUTH_WALL, M_WALNUT("x"), M_WHITE, border=0.025,
          picture=lambda w, h: art.certificate(w, h, ["BALLARD CENTER", "Third Place", "Ballard Center Case Competition", "2025"], seal))
    frame("print_wasatch", 0.4, 0.54, (dx, wy, 1.78), SOUTH_WALL, M_OAK("x"), M_WHITE, border=0.04,
          picture=lambda w, h: art.ridge_poster(w, h))
    frame("print_court", 0.24, 0.18, (dx - 0.5, wy, 2.0), SOUTH_WALL, M_BLACK, M_WHITE, border=0.02, picture=lambda w, h: art.court_print(w, h))
    frame("print_shapes", 0.24, 0.18, (dx + 0.5, wy, 2.0), SOUTH_WALL, M_BLACK, M_WHITE, border=0.02, picture=lambda w, h: art.shapes_print(w, h))
    for x_ in (dx - 0.5, dx + 0.5, dx):
        sphere("picture_nail", 0.005, (x_, -HY + 0.004, 2.14 if x_ != dx else 2.07), M_BRASS, seg=8)

    # ---- a wall calendar beside the desk (the calendar page)
    group("calendar")
    import datetime as _dt
    today = _dt.date.today()
    month_file = ("jan feb mar apr may jun jul aug sep oct nov dec").split()[today.month - 1]
    site_root = os.path.normpath(os.path.join(HERE, "..", ".."))
    cal_w, cal_h, cal_x, cal_top = 0.34, 0.48, dx - 1.12, 1.82
    box("calendar_board", (cal_w + 0.01, 0.004, cal_h + 0.006), (cal_x, -HY + 0.004, cal_top - cal_h / 2), flat("calendar_card", (0.8, 0.78, 0.72), rough=0.8), bevel=0.001)
    decal("calendar_page", cal_w, cal_h, (cal_x, -HY + 0.0075, cal_top - cal_h / 2), SOUTH_WALL,
          art.wall_calendar(cal_w, cal_h, os.path.join(site_root, "public", "calendar", "webb", month_file + ".jpg"), today.year, today.month), rough=0.7)
    box("calendar_binding", (cal_w + 0.02, 0.012, 0.022), (cal_x, -HY + 0.01, cal_top + 0.008), flat("binding_green", art.lin("#1b2e1e"), rough=0.5), bevel=0.003)
    for k in range(9):
        cyl("calendar_ring", 0.0045, 0.0045, 0.004, (cal_x - cal_w / 2 + 0.03 + k * (cal_w - 0.06) / 8, -HY + 0.017, cal_top + 0.008), M_BRASS, seg=10, rot=(math.pi / 2, 0, 0))
    hang = [Vector((cal_x - 0.1, -HY + 0.012, cal_top + 0.02)), Vector((cal_x, -HY + 0.008, cal_top + 0.12)), Vector((cal_x + 0.1, -HY + 0.012, cal_top + 0.02))]
    tube("calendar_string", hang, [0.0018] * 3, flat("cord_white", (0.85, 0.85, 0.82), rough=0.9), seg=6)
    sphere("calendar_nail", 0.006, (cal_x, -HY + 0.006, cal_top + 0.12), M_IRON, seg=10)


# ----------------------------------------------------------------------------- soft shapes: clothes and shoes
def rings_mesh(name, rings, mat, caps=(True, True), ngon_caps=False, loc=(0, 0, 0)):
    """A smooth surface through closed rings of points (all rings the same length). Caps close the ends."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    n, m = len(rings[0]), len(rings)
    for i in range(m - 1):
        for j in range(n):
            f = bm.faces.new((vs[i][j], vs[i][(j + 1) % n], vs[i + 1][(j + 1) % n], vs[i + 1][j]))
            f.smooth = True
            for l, (a, b) in zip(f.loops, ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))):
                l[uv].uv = (a / n, b / (m - 1))
    for k, end in enumerate((0, m - 1)):
        if not caps[k]:
            continue
        if ngon_caps:
            f = bm.faces.new(vs[end] if k else list(reversed(vs[end])))
            f.smooth = True
        else:
            c = sum((v.co for v in vs[end]), Vector()) / n
            cv = bm.verts.new(c)
            for j in range(n):
                f = bm.faces.new((vs[end][j], vs[end][(j + 1) % n], cv))
                f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    ob = _finish(name, bm, mat, loc, None)
    return ob


def soften(ob, levels=1):
    """Applies a subdivision surface, so a coarse cage becomes a soft, rounded form."""
    mod = ob.modifiers.new("soften", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def tube(name, path, radii, mat, seg=14, squash=1.0, caps=(True, True), side_hint=None):
    """A tube along a list of points, with a radius at each point. squash flattens it along the axis
    away from side_hint (cloth lies flat)."""
    rings = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        if side_hint is not None:
            side = side_hint - t * side_hint.dot(t)
        else:
            side = t.cross(Vector((0, 0, 1)))
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        side.normalize()
        up = side.cross(t).normalized()
        r = radii[i]
        rings.append([p + side * (math.cos(a) * r) + up * (math.sin(a) * r * squash)
                      for a in (2 * math.pi * k / seg for k in range(seg))])
    return rings_mesh(name, rings, mat, caps)


def plaid(name, base, stripe, line, scale=55.0):
    """A flannel check: two sets of soft bands that cross, plus thin lines."""
    if name in _cache:
        return _cache[name]
    m, nt, b = _principled(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])

    def band(axis, k, sharp):
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = k
        nt.links.new(sep.outputs[axis], mul.inputs[0])
        sn = nt.nodes.new("ShaderNodeMath"); sn.operation = "SINE"
        nt.links.new(mul.outputs[0], sn.inputs[0])
        gt = nt.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = sharp
        nt.links.new(sn.outputs[0], gt.inputs[0])
        return gt
    bx, bz = band("X", scale, 0.35), band("Z", scale, 0.35)
    lx, lz = band("X", scale * 3.0, 0.93), band("Z", scale * 3.0, 0.93)
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    nt.links.new(bx.outputs[0], add.inputs[0]); nt.links.new(bz.outputs[0], add.inputs[1])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position = 0.0; e[0].color = (*base, 1)
    e[1].position = 1.0; e[1].color = (*[c * 0.35 for c in stripe], 1)
    mid = e.new(0.5); mid.color = (*stripe, 1)
    ramp.color_ramp.interpolation = "CONSTANT"
    sc = nt.nodes.new("ShaderNodeMath"); sc.operation = "MULTIPLY"; sc.inputs[1].default_value = 0.5
    nt.links.new(add.outputs[0], sc.inputs[0]); nt.links.new(sc.outputs[0], ramp.inputs["Fac"])
    lines = nt.nodes.new("ShaderNodeMath"); lines.operation = "MAXIMUM"
    nt.links.new(lx.outputs[0], lines.inputs[0]); nt.links.new(lz.outputs[0], lines.inputs[1])
    mix = nt.nodes.new("ShaderNodeMixRGB"); mix.inputs["Color2"].default_value = (*line, 1)
    nt.links.new(lines.outputs[0], mix.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    _set(b, "Roughness", 0.92)
    _set(b, "Sheen Weight", 0.4)
    _cache[name] = m
    return m


def garment(name, kind, at, top, yaw, mat, length, half_w, depth, sleeve=0.6, seed=0, trim=None):
    """A top hanging from a hanger. at: (x, y) of the hanger hook; top: z of the shoulders' highest point.

    Garment-local axes: x across the shoulders, -y is the front, z is up. kind: shirt, polo, blazer, denim, sweater, field.
    """
    r = random.Random(seed)
    rm = Euler((0, 0, yaw)).to_matrix()
    O = Vector((at[0], at[1], 0))
    W = lambda p: O + rm @ Vector(p)
    n, rows = 28, 22
    folds, ph = r.choice((5, 6, 7)), r.uniform(0, 6.28)
    tail = 0.045 if kind in ("shirt",) else 0.0
    rings = []
    for i in range(rows):
        t = i / (rows - 1)
        dz = 0.012 + t * length
        # half width: narrow neck, sloped shoulders, straight body, a slight flare at the hem
        hw = half_w * (0.36 + 0.64 * min(1.0, dz / 0.06) ** 0.6) * (1 + 0.04 * t * t)
        hd = depth * (0.55 + 0.45 * min(1.0, dz / 0.08)) * (1 - 0.15 * t)
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n
            cx, cy = math.cos(a), math.sin(a)
            amp = (0.002 + 0.011 * t) * (1.4 if kind in ("sweater", "field") else 1.0)
            fold = amp * math.sin(folds * a + ph + 3.0 * t)
            nx, ny = cx / hw, cy / hd
            nl = math.hypot(nx, ny)
            x = hw * cx + fold * nx / nl
            y = hd * cy + fold * ny / nl
            z = top - dz - 0.2 * max(0.0, abs(x) - 0.06) * max(0.0, 1 - dz / 0.2)
            if tail and t > 0.82:
                z -= tail * (1 - (x / hw) ** 2) * (t - 0.82) / 0.18
            ring.append(W((x, y, z)))
        rings.append(ring)
    body = soften(rings_mesh(name, rings, mat), 1)
    hem_z = top - 0.012 - length

    # sleeves hang from the shoulders, a little forward, slightly bent at the elbow
    sl = 0.22 if kind == "polo" else length * sleeve
    for s in (-1, 1):
        sx = s * half_w * 0.94
        z0 = top - 0.045 - 0.2 * max(0.0, abs(sx) - 0.06) * 0.75
        p = [Vector((sx, 0.0, z0)), Vector((sx + s * 0.03, -0.004, z0 - sl * 0.25)), Vector((sx + s * 0.035, -0.012, z0 - sl * 0.55)),
             Vector((sx + s * 0.028, -0.026, z0 - sl * 0.82)), Vector((sx + s * 0.022, -0.03, z0 - sl))]
        rad = [0.06, 0.05, 0.045, 0.04, 0.037] if kind != "polo" else [0.06, 0.057, 0.055, 0.054, 0.053]
        sq = 0.62 if kind in ("shirt", "polo") else 0.78
        soften(tube(name + "_sleeve", [W(q) for q in p], rad, mat, seg=12, squash=sq, side_hint=rm @ Vector((1, 0, 0))), 1)
        if kind in ("shirt", "denim", "field", "sweater"):            # cuff
            e = p[-1]
            cuff = [e + Vector((0, 0, 0.012)), e - Vector((0, 0, 0.03))]
            soften(tube(name + "_cuff", [W(q) for q in cuff], [0.039, 0.039], trim or mat, seg=12, squash=sq, side_hint=rm @ Vector((1, 0, 0))), 1)

    # neck and front details
    front = lambda x, z, off=0.0: W((x, -depth * 0.55 - 0.004 - off, z))
    if kind in ("shirt", "denim", "polo", "field"):
        col = trim or mat
        for s in (-1, 1):                                            # collar points fold down onto the shoulders
            prism(name + "_collar", [(0.0, 0.0), (s * 0.075, -0.015), (s * 0.05, -0.07), (s * 0.012, -0.035)], 0.008,
                  W((0, -depth * 0.32, top + 0.006)), col, rot=(0.0, 0, yaw), bevel=0.0025)
        soften(tube(name + "_collar_band", [W((0, 0, top - 0.004)), W((0, 0, top + 0.024))], [0.068, 0.072], col, seg=18, squash=0.5, side_hint=rm @ Vector((1, 0, 0))), 1)
    if kind in ("shirt", "denim", "polo", "field", "blazer"):         # placket and buttons
        btn = flat("button_" + kind, (0.85, 0.83, 0.78) if kind in ("shirt", "polo") else (0.14, 0.1, 0.07), rough=0.3, metal=0.3 if kind == "denim" else 0.0)
        nb = 2 if kind in ("polo", "blazer") else 6
        z_start = top - (0.06 if kind != "blazer" else 0.38)
        span = 0.12 if kind == "polo" else (0.14 if kind == "blazer" else length - 0.12)
        if kind not in ("blazer",):
            box(name + "_placket", (0.03, 0.004, span + 0.02), front(0, z_start - span / 2), trim or mat, bevel=0.0015, rot=(0, 0, yaw))
        for b_ in range(nb):
            zb = z_start - b_ * span / max(1, nb - 1)
            cyl(name + "_button", 0.0065, 0.0065, 0.004, front(0, zb, 0.004), btn, seg=12, rot=(math.pi / 2, 0, yaw))
    if kind == "blazer":                                              # lapels, pocket flaps, chest pocket
        for s in (-1, 1):
            prism(name + "_lapel", [(0, 0.0), (s * 0.085, -0.02), (s * 0.1, -0.12), (s * 0.03, -0.33), (s * 0.006, -0.33)], 0.006,
                  front(0, top - 0.01), mat, rot=(0, 0, yaw), bevel=0.002)
            box(name + "_flap", (0.13, 0.005, 0.04), front(s * 0.11, top - 0.53), mat, bevel=0.003, rot=(0, 0, yaw))
        box(name + "_breast_pocket", (0.09, 0.004, 0.018), front(-0.1, top - 0.2), mat, bevel=0.002, rot=(0, 0, yaw))
        box(name + "_shirt_v", (0.06, 0.002, 0.14), front(0, top - 0.09, -0.002), flat("shirt_under", (0.85, 0.85, 0.83), rough=0.8), bevel=0.001, rot=(0, 0, yaw))
    if kind in ("denim", "field"):                                    # chest pockets with flaps
        for s in (-1, 1):
            box(name + "_pocket", (0.11, 0.005, 0.12), front(s * 0.1, top - 0.19), mat, bevel=0.004, rot=(0, 0, yaw))
            box(name + "_pocket_flap", (0.115, 0.007, 0.035), front(s * 0.1, top - 0.13, 0.003), trim or mat, bevel=0.003, rot=(0, 0, yaw))
    if kind == "sweater":                                             # ribbed neck and hem
        soften(tube(name + "_neck_rib", [W((0, 0, top - 0.002)), W((0, 0, top + 0.016))], [0.075, 0.075], trim or mat, seg=18, squash=0.55, side_hint=rm @ Vector((1, 0, 0))), 1)
        hem = [[W((half_w * 1.04 * math.cos(2 * math.pi * k / 28), depth * 0.5 * math.sin(2 * math.pi * k / 28), hem_z + dz)) for k in range(28)] for dz in (0.0, 0.05)]
        soften(rings_mesh(name + "_hem_rib", hem, trim or mat, caps=(False, False)), 1)
    return body


def trousers(name, at, top, yaw, mat, width=0.2, drop=0.42, seed=0):
    """Trousers folded over the hanger bar: an upside-down U of cloth with both halves hanging down."""
    r = random.Random(seed)
    rm = Euler((0, 0, yaw)).to_matrix()
    O = Vector((at[0], at[1], top))
    outline = []
    th, gap = 0.016, 0.012
    for k in range(12):                                     # outside of the fold
        a = math.pi * k / 11
        outline.append((-(gap + th) * math.cos(a), (gap + th) * math.sin(a)))
    outline = [(-(gap + th), -drop)] + outline + [((gap + th) * 1.05, -drop * 0.96)]
    inner = [(gap * math.cos(math.pi * k / 11), gap * math.sin(math.pi * k / 11)) for k in range(12)]
    outline += [(gap, -drop * 0.96)] + inner + [(-gap, -drop)]
    rings = []
    for i in range(9):
        x = -width / 2 + width * i / 8
        wob = 0.003 * math.sin(i * 1.9 + r.uniform(0, 3))
        rings.append([O + rm @ Vector((x, y + wob * (1 if y > 0 else -1), z)) for (y, z) in outline])
    return soften(rings_mesh(name, rings, mat, ngon_caps=True), 1)


def hanger(name, at, top, yaw, half_w, bar=False):
    rm = Euler((0, 0, yaw)).to_matrix()
    O = Vector((at[0], at[1], 0))
    W = lambda p: O + rm @ Vector(p)
    steel = flat("hanger_steel", (0.6, 0.6, 0.6), rough=0.3, metal=1)
    hook = [W((0, 0, top + 0.045)), W((0.012, 0, top + 0.075)), W((0.0, 0, top + 0.09)), W((-0.016, 0, top + 0.08)), W((-0.018, 0, top + 0.064))]
    tube(name + "_hook", hook, [0.0028] * 5, steel, seg=8)
    arm = [W((-half_w, 0, top - 0.05)), W((-half_w * 0.5, 0, top - 0.02)), W((0, 0, top + 0.005)), W((half_w * 0.5, 0, top - 0.02)), W((half_w, 0, top - 0.05))]
    soften(tube(name, arm, [0.009, 0.011, 0.012, 0.011, 0.009], M_PINE("x"), seg=10, squash=0.7), 1)
    cyl(name + "_neck", 0.004, 0.004, 0.045, W((0, 0, top + 0.026)), steel, seg=8)
    if bar:
        cyl(name + "_bar", 0.005, 0.005, 2 * half_w - 0.02, W((0, 0, top - 0.06)), M_PINE("x"), seg=10, rot=(0, math.pi / 2, yaw))


def sneaker(name, c, yaw, upper, sole, style, tag_text=None, mirror=1):
    """A shoe lying on its sole, toe toward +x of its own frame. style: 'skate' (chunky, low), 'dress', 'runner'."""
    rm = Euler((0, 0, yaw)).to_matrix()
    W = lambda p: Vector(c) + rm @ Vector(p)
    L = {"skate": 0.29, "dress": 0.3, "runner": 0.29}[style]
    sole_h = {"skate": 0.032, "dress": 0.016, "runner": 0.034}[style]
    hmax = {"skate": 0.068, "dress": 0.058, "runner": 0.066}[style]
    wmax = {"skate": 0.05, "dress": 0.045, "runner": 0.048}[style]

    def half_width(u):                                     # u: 0 at the heel, 1 at the toe
        heel = 0.82 + 0.18 * math.sin(min(1.0, u / 0.25) * math.pi / 2)
        toe = math.cos(max(0.0, (u - 0.72) / 0.28) * math.pi / 2) ** 0.55
        waist = 1 - 0.13 * math.exp(-((u - 0.45) / 0.12) ** 2)
        return wmax * heel * toe * waist + 0.004

    def spring(u):                                         # the toe lifts off the ground
        return 0.016 * max(0.0, (u - 0.78) / 0.22) ** 2

    def height(u):                                         # top line: low toe box, rising instep, collar at the heel
        if u > 0.62:
            return hmax * (0.34 + 0.66 * (1 - (u - 0.62) / 0.38) ** 1.4) * (1 - 0.6 * max(0.0, (u - 0.9) / 0.1))
        return hmax * (1.0 - 0.06 * math.cos(u / 0.62 * math.pi))

    n, rows = 20, 26
    sole_rings, up_rings = [], []
    for i in range(rows):
        u = i / (rows - 1)
        x = -L / 2 + L * u
        hw = half_width(u)
        sr, ur = [], []
        for k in range(n):
            a = 2 * math.pi * k / n
            # sole: a rounded slab
            sr.append(W((x, mirror * (hw + 0.004) * math.cos(a), spring(u) + sole_h / 2 + sole_h / 2 * max(-1.0, min(1.0, 1.6 * math.sin(a))))))
            # upper: flat underneath, an arch on top
            s = math.sin(a)
            yy = hw * math.cos(a) * (1 - 0.1 * max(0.0, s))
            zz = sole_h * 0.85 + (height(u) * max(0.0, s) ** 0.75 if s > 0 else 0.004 * s)
            ur.append(W((x, mirror * yy, spring(u) + zz)))
        sole_rings.append(sr)
        up_rings.append(ur)
    sm = flat("sole_" + style + str(sole), sole, rough=0.55, bump=0.2, bump_scale=300)
    um = flat("upper_" + style + str(upper), upper, rough=0.35 if style == "dress" else 0.8, bump=0.25 if style != "dress" else 0.05, bump_scale=900)
    soften(rings_mesh(name + "_sole", sole_rings, sm), 1)
    soften(rings_mesh(name + "_upper", up_rings, um), 1)
    # the opening: a padded collar around a dark hollow, near the heel
    cx_ = -L / 2 + L * 0.2
    ztop = sole_h * 0.85 + height(0.2)
    ring = [W((cx_ + 0.055 * math.cos(2 * math.pi * k / 18), mirror * 0.032 * math.sin(2 * math.pi * k / 18), ztop - 0.004)) for k in range(18)]
    hole = [W((cx_ + 0.05 * math.cos(2 * math.pi * k / 18), mirror * 0.027 * math.sin(2 * math.pi * k / 18), ztop + 0.002)) for k in range(18)]
    dark = flat("shoe_inside", (0.02, 0.018, 0.016), rough=1)
    rings_mesh(name + "_hollow", [ring, hole], dark, caps=(False, True))
    collar_path = ring + ring[:1]
    tube(name + "_collar", [p + Vector((0, 0, 0.004)) for p in collar_path], [0.008] * len(collar_path), um if style == "dress" else flat("collar_pad" + str(upper), tuple(c_ * 0.92 for c_ in upper), rough=0.85), seg=8, caps=(False, False))
    # tongue and laces across the instep
    lace_m = flat("laces" + style + str(upper), (0.92, 0.92, 0.9) if style != "dress" else (0.1, 0.07, 0.05), rough=0.9)
    for j in range(5 if style != "dress" else 3):
        u = 0.36 + j * 0.065
        x = -L / 2 + L * u
        z = sole_h * 0.85 + height(u) + spring(u) + 0.0025
        hw = half_width(u) * 0.55
        for s in (-1, 1):
            p0, p1 = W((x - 0.012, -hw * s, z - 0.002)), W((x + 0.012, hw * s, z - 0.002))
            ob = cyl(name + "_lace", 0.0024, 0.0024, (p1 - p0).length, (p0 + p1) / 2, lace_m, seg=6)
            ob.rotation_euler = (p1 - p0).to_track_quat("Z", "Y").to_euler()
    if tag_text:                                           # small black labels: heel tab and the outer side
        hz = sole_h * 0.85 + height(0.0) * 0.55
        decal(name + "_heel_tag", 0.03, 0.012, W((-L / 2 + 0.0, 0, hz + 0.01)), (0, 0, yaw - math.pi / 2), art.tag(tag_text, 0.03, 0.012), rough=0.6)
        side = W((-L / 2 + L * 0.3, -mirror * (half_width(0.3) + 0.0006), sole_h + 0.03))
        decal(name + "_side_tag", 0.03, 0.011, side, (0, 0, yaw if mirror > 0 else yaw + math.pi), art.tag(tag_text, 0.03, 0.011), rough=0.6)
    if style == "dress":                                   # a toe cap seam
        u = 0.83
        seam = [W((-L / 2 + L * u + 0.008 * math.cos(math.pi * k / 10 - math.pi / 2), mirror * half_width(u) * math.sin(math.pi * k / 10 - math.pi / 2) * 1.0, sole_h * 0.85 + spring(u) + height(u) * max(0.0, math.cos(math.pi * k / 10 - math.pi / 2)) ** 0.75 + 0.0015)) for k in range(11)]
        tube(name + "_seam", seam, [0.0015] * len(seam), flat("seam_dark", (0.05, 0.03, 0.02), rough=0.6), seg=6)


# ----------------------------------------------------------------------------- Caleb's own objects
def bronze_mat():
    """Dark cast brass: brown metal, darker in the carved recesses, lighter where hands rub the high points."""
    if "bronze" in _cache:
        return _cache["bronze"]
    m, nt, b = _principled("bronze")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    wear = nt.nodes.new("ShaderNodeMapRange")
    wear.inputs["From Min"].default_value = 0.47; wear.inputs["From Max"].default_value = 0.56
    nt.links.new(geo.outputs["Pointiness"], wear.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = (0.05, 0.028, 0.016, 1)
    mix.inputs["Color2"].default_value = (0.34, 0.2, 0.1, 1)
    nt.links.new(wear.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.feature = "DISTANCE_TO_EDGE"; vor.inputs["Scale"].default_value = 260.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.5; bump.inputs["Distance"].default_value = 0.0008
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    _set(b, "Metallic", 0.75)
    _set(b, "Roughness", 0.42)
    _cache["bronze"] = m
    return m


def elephant(x, y, z, s=1.0, yaw=0.0):
    """Caleb's brass elephant: carved saddle blanket, raised trunk, ivory tusks. Real length about 13 cm; s scales it."""
    br = bronze_mat()
    ivory = flat("tusk_ivory", (0.92, 0.9, 0.84), rough=0.25)
    rm = Euler((0, 0, yaw)).to_matrix()
    P = lambda vx, vy, vz: Vector((x, y, z)) + rm @ (Vector((vx, vy, vz)) * s)
    sphere("elephant_body", 0.06 * s, P(0, 0, 0.078), br, scale=(1.12, 0.62, 0.72), rot=(0, 0, yaw), seg=28)
    sphere("elephant_blanket", 0.061 * s, P(0.005, 0, 0.082), flat("bronze_blanket", (0.07, 0.04, 0.022), rough=0.5, metal=0.7, bump=1.0, bump_scale=420),
           scale=(0.82, 0.66, 0.68), rot=(0, 0, yaw), seg=28)
    sphere("elephant_head", 0.034 * s, P(-0.066, 0, 0.098), br, scale=(1.0, 0.92, 1.05), rot=(0, 0, yaw), seg=24)
    for sy in (-1, 1):
        sphere("elephant_ear", 0.03 * s, P(-0.055, sy * 0.03, 0.098), br, scale=(0.35, 0.95, 1.1), rot=(0, 0, yaw + sy * 0.35), seg=18)
        sphere("elephant_eye", 0.0035 * s, P(-0.093, sy * 0.017, 0.108), flat("eye_dark", (0.01, 0.01, 0.01), rough=0.3), seg=8)
        tusk = [P(-0.09, sy * 0.012, 0.078), P(-0.104, sy * 0.014, 0.06), P(-0.112, sy * 0.016, 0.05), P(-0.118, sy * 0.016, 0.046)]
        tube("elephant_tusk", tusk, [0.0045 * s, 0.0038 * s, 0.0028 * s, 0.0012 * s], ivory, seg=10)
        for sx in (-1, 1):                              # legs
            cyl("elephant_leg", 0.0115 * s, 0.0105 * s, 0.06 * s, P(sx * 0.038, sy * 0.022, 0.03), br, seg=14, rot=(0, 0, yaw))
    trunk = [P(-0.096, 0, 0.098), P(-0.112, 0, 0.078), P(-0.118, 0, 0.055), P(-0.132, 0, 0.044), P(-0.148, 0, 0.05), P(-0.158, 0, 0.068), P(-0.162, 0, 0.082)]
    soften(tube("elephant_trunk", trunk, [0.012 * s, 0.01 * s, 0.009 * s, 0.0075 * s, 0.0065 * s, 0.006 * s, 0.006 * s], br, seg=12), 1)
    tail = [P(0.065, 0, 0.09), P(0.075, 0, 0.07), P(0.077, 0, 0.045)]
    tube("elephant_tail", tail, [0.004 * s, 0.0035 * s, 0.003 * s], br, seg=8)


def cowrie_necklace(path_pts, group_name):
    """A strand of cowrie shells along a path: runs of cream shells and of glossy speckled brown ones."""
    group(group_name)
    cream = flat("cowrie_cream", (0.86, 0.8, 0.56), rough=0.18)
    brown = flat("cowrie_brown", (0.16, 0.08, 0.04), rough=0.15, bump=0.4, bump_scale=900)
    slit = flat("cowrie_slit", (0.02, 0.015, 0.01), rough=0.5)
    pts = [Vector(p) for p in path_pts]
    seg_len = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
    total, step = sum(seg_len), 0.024
    d, i, acc, k = 0.0, 0, 0.0, 0
    while d < total:
        while i < len(seg_len) - 1 and acc + seg_len[i] < d:
            acc += seg_len[i]; i += 1
        t = (d - acc) / seg_len[i]
        p = pts[i].lerp(pts[i + 1], t)
        tang = (pts[i + 1] - pts[i]).normalized()
        q = tang.to_track_quat("X", "Z")
        m = brown if (k // 6) % 3 == 1 else cream
        sh = sphere("cowrie", 0.0115, p, m, scale=(1.0, 0.72, 0.62), seg=14)
        sh.rotation_euler = (q @ Euler((k * 0.9, 0, 0)).to_quaternion()).to_euler()
        if m is cream and k % 2 == 0:
            ob = box("cowrie_slit", (0.016, 0.0015, 0.002), p + (q @ Vector((0, 0, -0.0074))), slit, bevel=0)
            ob.rotation_euler = sh.rotation_euler
        d += step; k += 1


def build_keepsakes():
    # --- the hanging scroll on the north wall, between the bookshelf and the keyboard
    group("room")
    sw, sh, mw = 0.36, 1.24, 0.42
    sx, sz_top = 1.42, 2.22
    wy = HY - 0.006
    img = art.hanging_scroll(os.path.join(HERE, "photos", "scroll-painting.jpg"), sw, sh, mw)
    decal("hanging_scroll", mw, sh, (sx, wy - 0.002, sz_top - sh / 2), None, img, rough=0.75)
    pine = M_PINE("x")
    cyl("scroll_roller", 0.016, 0.016, mw + 0.1, (sx, wy - 0.02, sz_top - sh - 0.01), pine, seg=20, rot=(0, math.pi / 2, 0))
    for e in (-1, 1):
        cyl("scroll_knob", 0.02, 0.02, 0.03, (sx + e * (mw / 2 + 0.06), wy - 0.02, sz_top - sh - 0.01), pine, seg=20, rot=(0, math.pi / 2, 0))
    cyl("scroll_top_rod", 0.006, 0.006, mw, (sx, wy - 0.01, sz_top + 0.005), pine, seg=12, rot=(0, math.pi / 2, 0))
    cord = [Vector((sx - 0.12, wy - 0.012, sz_top + 0.008)), Vector((sx - 0.05, wy - 0.012, sz_top + 0.09)), Vector((sx, wy - 0.01, sz_top + 0.11)),
            Vector((sx + 0.05, wy - 0.012, sz_top + 0.09)), Vector((sx + 0.12, wy - 0.012, sz_top + 0.008))]
    tube("scroll_cord", cord, [0.0025] * 5, flat("cord_white", (0.85, 0.85, 0.82), rough=0.9), seg=6)
    sphere("scroll_nail", 0.006, (sx, wy - 0.006, sz_top + 0.11), M_BRASS, seg=10)

    # --- the cowrie necklace hung over the top corner of the mirror
    x = -HX
    my, mw_, mh, lean = -0.08, 0.62, 1.72, 0.11
    mc = Vector((x + 0.03 + math.sin(lean) * mh / 2 + 0.02, my, math.cos(lean) * mh / 2))
    corner = mc + Euler((0, lean, 0)).to_matrix() @ Vector((0.04, mw_ / 2 - 0.06, mh / 2 + 0.012))
    loop = []
    for k in range(41):
        a = 2 * math.pi * k / 40
        loop.append(corner + Vector((0.01 + 0.012 * math.sin(a), 0.075 * math.sin(a), -0.36 * (1 - math.cos(a)) / 2)))
    cowrie_necklace(loop, "mirror")

    # --- the ocarina lying on the windowsill, painted side up
    group("window")
    porcelain = flat("ocarina_glaze", (0.92, 0.91, 0.88), rough=0.08)
    ox, oy, oz, oyaw = HX + 0.11, 0.06, 0.97 + 0.012, 0.35
    rm = Euler((0, 0, oyaw)).to_matrix()
    L = 0.17
    rings = []
    for i in range(16):
        u = i / 15                                     # 0 at the wide end, 1 at the tip
        hw = 0.012 + 0.032 * (1 - u) ** 0.9
        hh = 0.008 + 0.01 * (1 - u)
        rings.append([Vector((ox, oy, oz + hh)) + rm @ Vector((-L / 2 + L * u, hw * math.cos(a), hh * math.sin(a)))
                      for a in [2 * math.pi * k / 18 for k in range(18)]])
    soften(rings_mesh("ocarina", rings, porcelain), 1)
    box("ocarina_mouth", (0.045, 0.022, 0.016), Vector((ox, oy, oz + 0.008)) + rm @ Vector((-L / 2 - 0.012, -0.026, 0)), porcelain, bevel=0.006, rot=(0, 0, oyaw))
    decal("ocarina_paint", 0.05, 0.1, Vector((ox, oy, oz + 0.0192)) + rm @ Vector((-0.01, 0, 0)), (-math.pi / 2, 0, oyaw - math.pi / 2), art.ocarina_paint(0.05, 0.1), rough=0.1)
    dark = flat("hole_dark", (0.03, 0.03, 0.03), rough=0.6)
    for hx_, hy_ in ((-0.05, 0.02), (-0.03, -0.015), (-0.005, 0.018), (0.02, -0.01), (0.04, 0.012), (0.058, -0.004), (-0.065, -0.018)):
        cyl("ocarina_hole", 0.0035, 0.0035, 0.002, Vector((ox, oy, oz + 0.0195)) + rm @ Vector((hx_, hy_, 0)), dark, seg=10)
    cord = [Vector((ox, oy, oz)) + rm @ Vector(v) for v in ((-L / 2 + 0.01, 0.035, 0.0), (-L / 2 - 0.01, 0.07, -0.006), (-L / 2 - 0.04, 0.09, -0.01), (-L / 2 - 0.07, 0.08, -0.011))]
    tube("ocarina_cord", cord, [0.0022] * 4, flat("cord_red", (0.75, 0.16, 0.12), rough=0.8), seg=6)

    # --- the family photo standing on the end of the digital piano
    group("piano")
    pw = 1.34
    py = HY - 0.16 - pw / 2
    xb = HX - 0.16 - 0.15
    top = 0.79
    fw, fh = 0.18, 0.23
    tilt = -0.2                                        # leans back on its easel leg
    fc = Vector((xb + 0.04, py + 0.52, top + fh / 2 * math.cos(tilt)))
    linen = flat("frame_linen", (0.66, 0.6, 0.5), rough=0.7, bump=0.5, bump_scale=600)
    box("family_frame", (fw, 0.014, fh), fc, linen, bevel=0.003, rot=(tilt, 0, -math.pi / 2))
    face = fc + Euler((tilt, 0, -math.pi / 2)).to_matrix() @ Vector((0, -0.0075, 0))
    decal("family_photo", fw - 0.002, fh - 0.002, face, (tilt, 0, -math.pi / 2), os.path.join(HERE, "photos", "family-photo.jpg"), rough=0.3)
    box("frame_easel", (0.012, 0.004, 0.18), fc + Vector((0.05, 0, -0.02)), linen, bevel=0.001, rot=(0, 0.45, 0))


# ----------------------------------------------------------------------------- west: door, mirror, rack
def build_west():
    x = -HX
    # door (facing west: left is south, so the door is at negative y)
    group("door")
    dy0, dy1, dz = -HY + 0.1, -HY + 1.0, 2.05
    dyc = (dy0 + dy1) / 2
    cw = 0.09
    box("door_case_l", (0.03, cw, dz), (x + 0.015, dy0 - cw / 2, dz / 2), M_TRIM)
    box("door_case_r", (0.03, cw, dz), (x + 0.015, dy1 + cw / 2, dz / 2), M_TRIM)
    box("door_case_top", (0.03, dy1 - dy0 + 2 * cw, cw), (x + 0.015, dyc, dz + cw / 2), M_TRIM)
    dm = wood("door_wood", (0.20, 0.08, 0.05), (0.38, 0.18, 0.11), "z", rough=0.55)
    span = dy1 - dy0
    for k in range(5):                                  # five vertical planks
        w_ = span / 5
        box("door_plank", (0.04, w_ - 0.004, dz), (x + 0.012, dy0 + w_ * (k + 0.5), dz / 2), dm, bevel=0.004)
    for bz in (0.3, 1.75):                              # battens and a brace on the inside face
        box("door_batten", (0.025, span - 0.08, 0.12), (x + 0.045, dyc, bz), dm, bevel=0.006)
    brace = math.atan2(1.75 - 0.3 - 0.12, span - 0.2)
    box("door_brace", (0.025, math.hypot(span - 0.2, 1.75 - 0.3 - 0.12), 0.1), (x + 0.045, dyc, (0.3 + 1.75) / 2), dm, bevel=0.006, rot=(brace, 0, 0))
    for hz in (0.3, 1.75):                              # strap hinges on the hinge side
        box("door_strap", (0.006, 0.42, 0.035), (x + 0.06, dy0 + 0.21, hz), M_IRON, bevel=0.002)
        cyl("door_pintle", 0.012, 0.012, 0.09, (x + 0.03, dy0 + 0.01, hz), M_IRON, seg=10)
    box("door_latch_bar", (0.01, 0.2, 0.02), (x + 0.062, dy1 - 0.14, 1.05), M_IRON, bevel=0.003)
    box("door_latch_keeper", (0.03, 0.03, 0.04), (x + 0.05, dy1 + 0.03, 1.05), M_IRON, bevel=0.004)
    cyl("door_pull_ring", 0.035, 0.035, 0.006, (x + 0.065, dy1 - 0.11, 0.95), M_IRON, seg=20, rot=(0, math.pi / 2, 0), caps=False)
    # leaning floor mirror
    group("mirror")
    my, mw, mh, lean = -0.08, 0.62, 1.72, 0.11
    mc = Vector((x + 0.03 + math.sin(lean) * mh / 2 + 0.02, my, math.cos(lean) * mh / 2))
    rot = (0, lean, 0)
    box("mirror_frame", (0.035, mw, mh), mc, M_WALNUT("z"), bevel=0.008, rot=rot)
    box("mirror_glass", (0.004, mw - 0.09, mh - 0.09), mc + Euler(rot).to_matrix() @ Vector((0.018, 0, 0)), M_MIRROR, bevel=0, rot=rot)

    # clothing rack
    group("rack")
    ry0, ry1, rx, rh = HY - 1.38, HY - 0.3, x + 0.42, 1.68
    for yy in (ry0, ry1):
        cyl("rack_post", 0.014, 0.014, rh, (rx, yy, rh / 2), M_BLACK)
        cyl("rack_foot", 0.014, 0.014, 0.5, (rx, yy, 0.014), M_BLACK, rot=(0, math.pi / 2, 0))
    cyl("rack_rail", 0.014, 0.014, ry1 - ry0 + 0.06, (rx, (ry0 + ry1) / 2, rh), M_BLACK, rot=(math.pi / 2, 0, 0))
    box("rack_shelf", (0.4, ry1 - ry0, 0.018), (rx, (ry0 + ry1) / 2, 0.16), M_PINE("y"))
    gyaw = 0.42                                          # garments hang across the rail, turned a little toward the room
    gtop = rh - 0.075
    lin = art.lin
    wardrobe = [
        ("blazer_navy", "blazer", cloth("blazer_navy", lin("#1b2236")), None, 0.74, 0.225, 0.085, 0.82),
        ("oxford_white", "shirt", cloth("oxford_white", lin("#ecebe6")), None, 0.76, 0.205, 0.05, 0.8),
        ("oxford_blue", "shirt", cloth("oxford_blue", lin("#9fb6d3")), None, 0.76, 0.205, 0.05, 0.8),
        ("flannel", "shirt", plaid("flannel_plaid", lin("#7a1f1c"), lin("#2b2f3a"), lin("#d9cdb0")), cloth("flannel_trim", lin("#5c1715")), 0.74, 0.21, 0.055, 0.78),
        ("chinos", "trousers", cloth("chinos_khaki", lin("#b9a27a")), None, 0.0, 0.0, 0.0, 0.0),
        ("denim_jacket", "denim", flat("denim", lin("#3d5878"), rough=0.85, bump=0.6, bump_scale=900), flat("denim_seam", lin("#4f6d92"), rough=0.85), 0.6, 0.225, 0.075, 0.82),
        ("sweater_oat", "sweater", flat("knit_oat", lin("#cdb994"), rough=0.95, sheen=0.5, bump=0.9, bump_scale=420), flat("knit_rib", lin("#bfa983"), rough=0.95, bump=1.0, bump_scale=900), 0.62, 0.225, 0.08, 0.84),
        ("field_jacket", "field", cloth("field_olive", lin("#4d5233")), cloth("field_trim", lin("#3f4329")), 0.7, 0.23, 0.085, 0.83),
    ]
    step = (ry1 - ry0 - 0.16) / (len(wardrobe) - 1)
    for i, (nm, kind, m, trim, length, hw, dep, slv) in enumerate(wardrobe):
        gy = ry0 + 0.08 + i * step
        yaw = gyaw + R.uniform(-0.06, 0.06)
        if kind == "trousers":
            hanger("hanger_" + nm, (rx, gy), gtop, yaw, 0.19, bar=True)
            trousers("garment_" + nm, (rx, gy), gtop - 0.06, yaw, m, width=0.24, drop=0.46, seed=i)
            continue
        hanger("hanger_" + nm, (rx, gy), gtop, yaw, hw * 0.92)
        garment("garment_" + nm, kind, (rx, gy), gtop, yaw, m, length, hw, dep, sleeve=slv, seed=i, trim=trim)
    # shoes on the rack shelf: toes point into the room
    shelf_z = 0.169
    pairs = [("vans", "skate", (0.92, 0.92, 0.9), (0.95, 0.94, 0.9), "VANS", ry0 + 0.14),
             ("dress", "dress", art.lin("#5a3420"), art.lin("#2a1a10"), None, ry0 + 0.48),
             ("runner", "runner", art.lin("#1f2a44"), (0.9, 0.9, 0.88), None, ry0 + 0.82)]
    for nm, style, up, so, tg, yy in pairs:
        for k, (dy, yw, mir) in enumerate(((0.0, 0.05, 1), (0.125, -0.03, -1))):
            sneaker(f"shoe_{nm}_{k}", (rx + 0.02, yy + dy, shelf_z), yw, up, so, style, tag_text=tg, mirror=mir)
    # tennis racket leaning between the mirror and the rack: dark green frame with copper at the throat
    ty = 0.31
    tl = 0.2                                            # lean away from the wall
    base = Vector((x + 0.2, ty, 0.0))
    rmat = Euler((0, tl, 0)).to_matrix()
    grip = flat("racket_grip", (0.02, 0.02, 0.02), rough=0.9, bump=0.5, bump_scale=400)
    fr = flat("racket_frame", (0.02, 0.075, 0.05), rough=0.25, metal=0.55)
    copper = flat("racket_copper", (0.42, 0.17, 0.06), rough=0.3, metal=0.7)
    cyl("racket_butt", 0.02, 0.02, 0.012, base + rmat @ Vector((0, 0, 0.006)), flat("butt_cap", (0.8, 0.8, 0.78), rough=0.4), rot=(0, tl, 0), seg=14)
    cyl("racket_handle", 0.0165, 0.0155, 0.19, base + rmat @ Vector((0, 0, 0.107)), grip, rot=(0, tl, 0), seg=8)
    cyl("racket_shaft", 0.013, 0.013, 0.05, base + rmat @ Vector((0, 0, 0.225)), fr, rot=(0, tl, 0), seg=12)
    hz, a_, b_ = 0.535, 0.125, 0.165                    # head centre height, half width, half height
    for sy in (-1, 1):                                  # the open throat: two arms from the shaft to the head
        p0 = Vector((0, sy * 0.008, 0.245))
        p1 = Vector((0, sy * a_ * 0.8, hz - b_ * 0.62))
        mid, dvec = (p0 + p1) / 2, (p1 - p0)
        ob = cyl("racket_throat", 0.0085, 0.0085, dvec.length, base + rmat @ mid, copper, seg=10)
        ob.rotation_euler = (rmat @ dvec.to_track_quat("Z", "Y").to_matrix()).to_euler()
    bpy.ops.mesh.primitive_torus_add(major_radius=a_, minor_radius=0.0095, major_segments=48, minor_segments=10)
    head = bpy.context.object
    head.name = "racket_head"
    head.data.materials.append(fr)
    bpy.ops.object.shade_smooth()
    head.scale = (1, b_ / a_, 1)
    head.rotation_euler = (rmat @ Euler((math.pi / 2, 0, math.pi / 2)).to_matrix()).to_euler()
    head.location = base + rmat @ Vector((0, 0, hz))
    head["group"] = "rack"
    ob = cyl("racket_strings", a_ - 0.006, a_ - 0.006, 0.002, base + rmat @ Vector((0, 0, hz)), strings_mat(), seg=48)
    ob.scale = (1, b_ / a_, 1)
    ob.rotation_euler = head.rotation_euler
    box("racket_bumper", (0.024, 0.16, 0.012), base + rmat @ Vector((0, 0, hz + b_ + 0.002)), flat("bumper", (0.02, 0.02, 0.02), rough=0.6), bevel=0.004, rot=(0, tl, 0))
    ball = flat("tennis", (0.62, 0.75, 0.10), rough=0.9, sheen=0.5)
    sphere("tennis_ball", 0.033, (x + 0.33, 0.27, 0.033), ball)
    sphere("tennis_ball", 0.033, (x + 0.55, 0.2, 0.033), ball)


# ----------------------------------------------------------------------------- outside, lights, camera
def add_point(name, loc, color, watts, radius):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = watts
    ld.color = color
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    COL.objects.link(ob)
    return ob


BALL_YAW = -1.57
SUN_TRAVEL = Vector((-1.0, 0.42, -0.26)).normalized()   # direction the sunlight travels


def build_outside():
    group("outside")
    # ground far below (the room is on an upper floor) and layered ridges to the east
    box("ground", (400, 400, 0.2), (150, 0, -6), flat("valley", (0.035, 0.03, 0.022), rough=1), bevel=0)
    layers = [(55, 8, (0.035, 0.03, 0.035)), (85, 15, (0.07, 0.05, 0.07)), (125, 27, (0.14, 0.09, 0.11)), (170, 42, (0.26, 0.16, 0.15))]
    for i, (dist, peak, colr) in enumerate(layers):
        rr = random.Random(20 + i)
        pts = [(-dist * 1.6, -8)]
        n = 90
        ph = [rr.uniform(0, 6.28) for _ in range(4)]
        for k in range(n + 1):
            u = k / n * 6.28
            hgt = peak * (0.55 + 0.22 * math.sin(1.3 * u + ph[0]) + 0.13 * math.sin(3.1 * u + ph[1]) + 0.07 * math.sin(7.3 * u + ph[2]) + 0.03 * math.sin(17 * u + ph[3]))
            pts.append((-dist * 1.6 + k * dist * 3.2 / n, hgt))
        pts.append((dist * 1.6, -8))
        prism(f"ridge_{i}", pts, 0.5, (dist, 0, -6), flat(f"ridge_{i}", colr, rough=1), rot=(0, 0, math.pi / 2))
    # trees close to the window
    for k, (ty, th, tx) in enumerate([]):
        cyl(f"tree_trunk{k}", 0.18, 0.1, th + 6, (tx, ty, (th + 6) / 2 - 6), flat("bark", (0.07, 0.05, 0.03), rough=1), seg=10)
        sphere(f"tree_crown{k}", 1.9, (tx, ty, th - 1.0), flat("foliage", (0.045, 0.055, 0.02), rough=1), scale=(1, 1, 1.5), seg=14)

    world = bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    to_sun = -SUN_TRAVEL
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")          # height gradient: horizon haze to zenith
    e = ramp.color_ramp.elements
    e[0].position = 0.0; e[0].color = (1.0, 0.50, 0.20, 1)
    e[1].position = 0.55; e[1].color = (0.16, 0.26, 0.48, 1)
    mid = ramp.color_ramp.elements.new(0.12); mid.color = (0.95, 0.66, 0.42, 1)
    mid2 = ramp.color_ramp.elements.new(0.28); mid2.color = (0.50, 0.52, 0.62, 1)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = to_sun
    nrm = nt.nodes.new("ShaderNodeVectorMath"); nrm.operation = "NORMALIZE"
    nt.links.new(tc.outputs["Generated"], nrm.inputs[0])
    nt.links.new(nrm.outputs["Vector"], dot.inputs[0])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.use_clamp = True
    pw.inputs[1].default_value = 6.0
    clampn = nt.nodes.new("ShaderNodeMath"); clampn.operation = "MAXIMUM"; clampn.inputs[1].default_value = 0.0
    nt.links.new(dot.outputs["Value"], clampn.inputs[0])
    nt.links.new(clampn.outputs[0], pw.inputs[0])
    glow = nt.nodes.new("ShaderNodeMixRGB"); glow.blend_type = "ADD"
    glow.inputs["Color2"].default_value = (2.6, 1.5, 0.6, 1)
    nt.links.new(pw.outputs[0], glow.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], glow.inputs["Color1"])
    nt.links.new(glow.outputs["Color"], bg.inputs["Color"])
    lp = nt.nodes.new("ShaderNodeLightPath")
    st = nt.nodes.new("ShaderNodeMapRange")
    st.inputs["To Min"].default_value = 1.6
    st.inputs["To Max"].default_value = 0.3
    nt.links.new(lp.outputs["Is Camera Ray"], st.inputs["Value"])
    nt.links.new(st.outputs[0], bg.inputs["Strength"])

    sd = bpy.data.lights.new("sun", "SUN")
    sd.energy = 9.0
    sd.color = (1.0, 0.60, 0.30)
    sd.angle = math.radians(1.6)
    so = bpy.data.objects.new("sun", sd)
    so.rotation_euler = SUN_TRAVEL.to_track_quat("-Z", "Y").to_euler()
    COL.objects.link(so)


VIEWS = {"north": (0, 1), "east": (1, 0), "south": (0, -1), "west": (-1, 0)}


def camera_for(view):
    dx, dy = VIEWS[view]
    cd = bpy.data.cameras.new("cam_" + view)
    cd.lens = 22.9                                     # about 52 degrees tall at 16:10, enough to see the floor at the wall
    cd.sensor_width = 36
    cd.clip_start = 0.05
    ob = bpy.data.objects.new("cam_" + view, cd)
    back = 0.8
    ob.location = (-dx * back, -dy * back, 1.25)
    ob.rotation_euler = Vector((dx, dy, -0.07)).to_track_quat("-Z", "Y").to_euler()
    COL.objects.link(ob)
    return ob


build_shell()
build_bookshelf()
build_nook()
build_desk()
build_west()
build_keepsakes()
build_outside()

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = args.samples
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 5
scene.cycles.sample_clamp_indirect = 8.0
scene.render.resolution_x = args.res
scene.render.resolution_y = int(args.res * 0.625)
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass
scene.view_settings.exposure = 1.35

os.makedirs(args.out, exist_ok=True)
if args.blend:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.out, "room.blend"))
CLOSE = {"mirror": ((-0.95, -0.25, 1.45), (-1.9, 0.12, 1.35)), "sill": ((1.25, 0.25, 1.35), (2.0, 0.05, 0.95)), "scroll": ((0.95, 0.75, 1.55), (1.42, 1.8, 1.55)), "table": ((0.9, -0.2, 1.1), (1.6, -0.5, 0.55)), "elephant": ((-0.4, 0.95, 1.2), (-0.4, 1.8, 1.05)), "rack": ((-0.55, 0.35, 1.25), (-1.75, 1.0, 1.05)), "piano": ((0.5, 0.85, 1.3), (1.9, 0.98, 0.8)), "chair": ((0.2, -0.35, 1.35), (1.6, -1.2, 0.55)), "shoes": ((-1.0, 0.75, 0.75), (-1.7, 0.7, 0.2)), "shelf": ((0.0, 0.6, 1.2), (0.0, 1.8, 1.1)), "desktop": ((0.05, -0.85, 1.2), (0.05, -1.8, 0.85))}


def close_camera(v):
    eye, look = CLOSE[v]
    cd = bpy.data.cameras.new("cam_" + v)
    cd.lens = 26
    cd.clip_start = 0.05
    ob = bpy.data.objects.new("cam_" + v, cd)
    ob.location = eye
    ob.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    COL.objects.link(ob)
    return ob


if args.stills:
    for v in args.views.split(","):
        scene.camera = close_camera(v) if v in CLOSE else camera_for(v)
        scene.render.filepath = os.path.join(args.out, f"still_{v}.png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", v, flush=True)
print("OBJECTS", len(bpy.data.objects))


# ----------------------------------------------------------------------------- bake and export
# Materials the website draws itself, so they stay out of the baked textures.
LIVE = {"mirror_glass": "live_mirror", "laptop_screen": "live_screen", "racket_strings": "live_strings"}
BAKE_SIZE = {"room": 2, "bookshelf": 2, "bookshelf__detail": 2, "piano__detail": 2}        # multiplier on --bake-res


def bake_and_export():
    import json, time
    view = bpy.context.view_layer
    groups = {}
    live = []
    for ob in list(scene.objects):
        if ob.type != "MESH":
            continue
        mname = ob.data.materials[0].name if ob.data.materials else ""
        if mname in LIVE:
            ob.name = LIVE[mname] + "_" + ob.get("group", "room")
            live.append(ob)
            continue
        g = ob.get("group", "room")
        groups.setdefault(g + "__detail" if ob.get("detail") else g, []).append(ob)
    merged = {}
    for g, obs in groups.items():
        bpy.ops.object.select_all(action="DESELECT")
        for ob in obs:
            ob.select_set(True)
        view.objects.active = obs[0]
        bpy.ops.object.join()
        m = view.objects.active
        m.name = g
        m.data.name = g
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        merged[g] = m
        print("JOINED", g, len(m.data.polygons), flush=True)
    only = [x for x in args.only.split(",") if x]
    manifest = {"groups": {}, "live": [o.name for o in live]}
    scene.cycles.samples = args.bake_samples
    scene.render.bake.margin = 6
    scene.render.bake.use_clear = True
    for g, m in merged.items():
        if g == "outside":
            continue
        t0 = time.time()
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        view.objects.active = m
        # Pictures keep their own UV map ("UVMap"). The bake gets a second map, which becomes the only one on export.
        if "UVMap" not in m.data.uv_layers:
            m.data.uv_layers.new(name="UVMap")
        m.data.uv_layers["UVMap"].active_render = True
        bake_uv = m.data.uv_layers.new(name="bake")
        m.data.uv_layers.active = bake_uv
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        if g.endswith("__detail"):
            # Pictures already have clean UVs. Copy them, size each island by its real area, and pack.
            bpy.ops.object.mode_set(mode="OBJECT")
            buf = [0.0] * (2 * len(m.data.loops))
            m.data.uv_layers["UVMap"].data.foreach_get("uv", buf)
            m.data.uv_layers["bake"].data.foreach_set("uv", buf)
            m.data.uv_layers.active = m.data.uv_layers["bake"]
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.select_all(action="SELECT")
            bpy.ops.uv.average_islands_scale()
            bpy.ops.uv.pack_islands(margin=0.004)
        else:
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0015, area_weight=0.0, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        res = args.bake_res * BAKE_SIZE.get(g, 1)
        manifest["groups"][g] = {"texture": f"{g}.jpg", "size": res, "triangles": sum(len(p.vertices) - 2 for p in m.data.polygons)}
        print("UV", g, round(time.time() - t0, 1), flush=True)
        if only and g not in only:
            continue
        m.data.uv_layers["UVMap"].active_render = True
        m.data.uv_layers.active = m.data.uv_layers["bake"]
        img = bpy.data.images.new("bake_" + g, res, res, alpha=False)
        for slot in m.material_slots:
            nt = slot.material.node_tree
            n = nt.nodes.get("BAKE") or nt.nodes.new("ShaderNodeTexImage")
            n.name = "BAKE"
            n.image = img
            nt.nodes.active = n
        bpy.ops.object.bake(type="COMBINED")
        scene.render.image_settings.file_format = "JPEG"
        scene.render.image_settings.quality = 90
        img.save_render(os.path.join(args.out, f"{g}.jpg"), scene=scene)   # applies the view transform (AgX, exposure)
        print("BAKED", g, res, round(time.time() - t0, 1), flush=True)
    # export geometry only; the website applies the baked textures itself
    for g, m in merged.items():
        if g == "outside":
            continue                      # the outside keeps its materials: it is photographed below
        m.data.materials.clear()
        if "bake" in m.data.uv_layers and "UVMap" in m.data.uv_layers:
            m.data.uv_layers.remove(m.data.uv_layers["UVMap"])
    bpy.ops.object.select_all(action="DESELECT")
    for ob in list(merged.values()) + live:
        if ob.name != "outside":
            ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(args.out, "room.glb"), use_selection=True, export_yup=True,
                              export_apply=True, export_materials="NONE", export_normals=True, export_texcoords=True,
                              export_draco_mesh_compression_enable=False)
    # the view outside: one picture taken from the middle of the room, shown on a plane beyond the window
    for ob in scene.objects:
        if ob.type == "MESH":
            ob.hide_render = ob.name != "outside"
    cd = bpy.data.cameras.new("plate")
    cd.lens = 18
    cd.sensor_width = 36
    cam = bpy.data.objects.new("plate", cd)
    cam.location = (0, 0, 1.4)
    cam.rotation_euler = Vector((1, 0, 0)).to_track_quat("-Z", "Y").to_euler()
    COL.objects.link(cam)
    scene.camera = cam
    scene.cycles.samples = 48
    scene.render.resolution_x = 2048
    scene.render.resolution_y = 1280
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90
    scene.render.filepath = os.path.join(args.out, "outside.jpg")
    bpy.ops.render.render(write_still=True)
    dist = 14.0
    manifest["outside"] = {"texture": "outside.jpg", "eye": [0, 0, 1.4], "distance": dist, "width": 2 * dist * 18 / 18, "height": 2 * dist * 0.625}
    json.dump(manifest, open(os.path.join(args.out, "manifest.json"), "w"), indent=1)
    print("EXPORTED", flush=True)


if args.bake:
    bake_and_export()
