"""Stylised low-poly product tanker (about 180 m) built from scratch with Blender's bpy.

Builds the hull, deck gear, accommodation block, funnel, cranes, lifeboat, propeller
and a small discharge outlet on the starboard quarter, then:

* exports app/pitch/models/ship.json (three.js axes: +Y up, bow to +X, metres,
  waterline at y = 0, one part per material, triangulated, minified), and
* renders app/pitch/renders/ship.png (1280x720, Cycles CPU) as a preview.

Run from the repo root with a Python that has the `bpy` module (Blender 4.2):

    python scripts/pitch3d/ship_model.py            # export + render
    python scripts/pitch3d/ship_model.py --no-render
"""

import json
import math
import sys
from pathlib import Path

# bpy must be imported before bmesh and mathutils, so keep this order.
# isort: off
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

# isort: on

ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = ROOT / "app" / "pitch" / "models" / "ship.json"
OUT_PNG = ROOT / "app" / "pitch" / "renders" / "ship.png"

# name: (sRGB colour, roughness, metalness, emissive sRGB)
MATERIALS = {
    "hull_lower": ((0.45, 0.08, 0.07), 0.8, 0.1, (0, 0, 0)),
    "hull_upper": ((0.06, 0.08, 0.13), 0.6, 0.2, (0, 0, 0)),
    "deck": ((0.50, 0.18, 0.12), 0.85, 0.1, (0, 0, 0)),
    "superstructure": ((0.92, 0.92, 0.90), 0.6, 0.05, (0, 0, 0)),
    "windows": ((0.04, 0.06, 0.09), 0.2, 0.3, (0.06, 0.08, 0.10)),
    "funnel_band": ((0.05, 0.35, 0.75), 0.5, 0.1, (0, 0, 0)),
    "dark_steel": ((0.08, 0.08, 0.09), 0.6, 0.5, (0, 0, 0)),
    "pipes": ((0.62, 0.64, 0.62), 0.5, 0.4, (0, 0, 0)),
    "cranes": ((0.95, 0.72, 0.10), 0.5, 0.2, (0, 0, 0)),
    "lifeboat": ((1.00, 0.42, 0.05), 0.5, 0.0, (0, 0, 0)),
    "propeller": ((0.72, 0.52, 0.25), 0.35, 0.9, (0, 0, 0)),
    "outlet": ((0.12, 0.12, 0.13), 0.5, 0.6, (0, 0, 0)),
}

BEAM_HALF = 15.0
DECK_Z = 10.0
KEEL_Z = -6.0


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


# ---------------------------------------------------------------- materials
def make_materials():
    mats = {}
    for name, (col, rough, metal, emi) in MATERIALS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        p = m.node_tree.nodes["Principled BSDF"]
        p.inputs["Base Color"].default_value = (*[srgb_to_linear(c) for c in col], 1)
        p.inputs["Roughness"].default_value = rough
        p.inputs["Metallic"].default_value = metal
        if any(emi):
            p.inputs["Emission Color"].default_value = (*[srgb_to_linear(c) for c in emi], 1)
            p.inputs["Emission Strength"].default_value = 3.0
        mats[name] = m
    return mats


MATS = {}


def finish(name, bm, mat_names, smooth=True):
    """Turn a bmesh into an object with materials and an edge-split modifier."""
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for mn in mat_names:
        me.materials.append(MATS[mn])
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    es = obj.modifiers.new("split", "EDGE_SPLIT")
    es.split_angle = math.radians(35)
    return obj


def box(name, mat, center, size, bevel=0.0, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0:
        bevel = min(bevel, 0.45 * min(size))
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES", profile=0.5
        )
    m = Matrix.Translation(Vector(center)) @ Euler(rot).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return finish(name, bm, [mat])


def cyl(name, mat, p0, p1, r, segs=8, r2=None):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r,
        radius2=r if r2 is None else r2,
        depth=d.length,
    )
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    m = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return finish(name, bm, [mat])


def ellipsoid(name, mat, center, radii, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=8, radius=1.0)
    bmesh.ops.scale(bm, vec=Vector(radii), verts=bm.verts)
    m = Matrix.Translation(Vector(center)) @ Euler(rot).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return finish(name, bm, [mat])


# ---------------------------------------------------------------- hull shape
def stem_x(z):
    """Forward end of the hull at height z (raked stem plus a bulb hint)."""
    base = 85 + 0.5 * z if z >= 0 else 85 + z * 0.667
    return base + 4.5 * math.exp(-(((z + 3.3) / 1.4) ** 2))


def entrance(z):
    """Length of the bow taper; shorter higher up gives the flared bow."""
    return 50.0 - 15.0 * clamp(z / 10.0) if z > 0 else 50.0


def stern_x(z):
    """Aft end of the underwater body; above z = 1 the flat transom takes over."""
    if z <= 1:
        return -80.0 - 12.0 * (z + 6) / 7
    return -92.0 - 60.0 * (z - 1)


def half_width(x, z):
    fb = clamp((stem_x(z) - x) / entrance(z)) ** 0.55
    fa = clamp((x - stern_x(z)) / 30.0) ** 0.6
    fr = math.sqrt(max(0.0, 1 - ((x + 65) / 32.0) ** 2)) if x < -65 else 1.0
    f = min(fb, fa, fr)
    if z < 0:
        t = (z - KEEL_Z) / -KEEL_Z
        mid = clamp(min((stem_x(z) - x) / 40.0, (x + 80) / 25.0))
        n = 2.0 + 4.0 * mid
        f *= (1 - (1 - t) ** n) ** (1 / n)
    return BEAM_HALF * f


def build_hull():
    xs = [
        -90,
        -89.5,
        -89,
        -88,
        -87,
        -86,
        -85,
        -84,
        -82.5,
        -81,
        -79,
        -77,
        -75,
        -72,
        -69,
        -66,
        -62,
        -57,
        -50,
        -42,
        -32,
        -22,
        -12,
        -2,
        8,
        18,
        28,
        38,
        46,
        52,
        57,
        61,
        65,
        68.5,
        72,
        75,
        77.5,
        79.5,
        81,
        82.5,
        83.5,
        84.5,
        85.5,
        86.3,
        87,
        87.6,
        88.2,
        88.7,
        89.2,
        89.6,
        90,
    ]
    zs = [10, 7, 4.5, 2.5, 1.2, 0, -1, -2, -3, -3.9, -4.8, -5.4, -5.75, -5.95]
    # Ring: starboard (-y) from deck edge down, keel, port (+y) back up.
    ring = [(z, -1) for z in zs] + [(KEEL_Z, 0)] + [(z, 1) for z in reversed(zs)]
    n = len(ring)
    bm = bmesh.new()
    grid, widths = [], []
    # Stations are fractions along the hull; each height z maps them onto its own
    # [aft end, stem] range so the stem and stern profiles stay smooth, not stepped.
    for xs_i in xs:
        s = (xs_i + 90) / 180.0
        row, wrow = [], []
        for z, side in ring:
            x0, x1 = max(stern_x(z), -90.0), stem_x(z)
            x = x0 + s * (x1 - x0)
            w = half_width(x, z) if side else 0.0
            row.append(bm.verts.new((x, side * w, z)))
            wrow.append(w)
        grid.append(row)
        widths.append(wrow)
    faces = []
    for i in range(len(xs) - 1):
        for j in range(n):
            k = (j + 1) % n
            if max(widths[i][j], widths[i][k], widths[i + 1][j], widths[i + 1][k]) < 1e-4:
                continue
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][k], grid[i][k]))
            zc = sum(v.co.z for v in f.verts) / 4
            f.material_index = 2 if k == 0 else (0 if zc < 0 else 1)
            faces.append(f)
    # Fix winding: a midship deck face must point up.
    bm.normal_update()
    deck_faces = [f for f in faces if f.material_index == 2]
    probe = min(deck_faces, key=lambda f: abs(f.calc_center_median().x))
    if probe.normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=faces)
    # Flat transom cap at x = -90.
    cap = [grid[0][j] for j in range(n) if widths[0][j] > 1e-3]
    tf = bm.faces.new(cap)
    tf.material_index = 1
    bm.normal_update()
    if tf.normal.x > 0:
        bmesh.ops.reverse_faces(bm, faces=[tf])
    return finish("hull", bm, ["hull_lower", "hull_upper", "deck"])


def hull_side_normal(x, z, side):
    """Outward plan-view normal and surface point of the hull side at (x, z)."""
    w = half_width(x, z)
    dw = (half_width(x + 0.25, z) - half_width(x - 0.25, z)) / 0.5
    nrm = Vector((-dw, side, 0)).normalized()
    return Vector((x, side * w, z)), nrm


# ---------------------------------------------------------------- superstructure
def build_accommodation():
    tier_h = 2.8
    xa, xf = -82.0, -66.0
    for k in range(5):
        z0 = DECK_Z + k * tier_h
        x0 = xa if k < 4 else -78.0
        cx, lx = (x0 + xf) / 2, xf - x0
        box(f"house_{k}", "superstructure", (cx, 0, z0 + tier_h / 2), (lx, 22, tier_h), 0.25)
        # deck plate overhang, gives each level a visible line
        box(f"plate_{k}", "superstructure", (cx, 0, z0 + tier_h), (lx + 0.6, 22.6, 0.2), 0.05)
        zc = z0 + 1.5
        if k < 4:
            for i in range(9):
                y = -9 + i * 2.25
                box(f"win_f{k}_{i}", "windows", (xf + 0.05, y, zc), (0.2, 1.2, 1.0))
            for side in (-1, 1):
                for i in range(6):
                    box(
                        f"win_s{k}_{side}_{i}",
                        "windows",
                        (-80 + i * 2.4, side * 11.05, zc),
                        (1.3, 0.2, 1.0),
                    )
        else:
            box("bridge_glass", "windows", (xf + 0.05, 0, zc), (0.2, 21, 1.3))
            for side in (-1, 1):
                box(f"bridge_side_{side}", "windows", (-70, side * 11.05, zc), (6, 0.2, 1.3))
    # bridge wings to full beam, with glazing at their front
    zb = DECK_Z + 4 * tier_h
    for side in (-1, 1):
        box(f"wing_{side}", "superstructure", (-68.5, side * 13.2, zb + 1.6), (3.5, 4.4, 2.4), 0.2)
        box(f"wing_win_{side}", "windows", (-66.7, side * 13.2, zb + 1.9), (0.2, 3.8, 1.0))
        box(
            f"wing_brace_{side}",
            "superstructure",
            (-68.5, side * 13.2, zb - 0.4),
            (1.0, 4.0, 1.6),
            0.1,
        )
    # funnel with coloured band and dark top
    box("funnel", "superstructure", (-78, 0, 26.5), (6, 6.5, 13), 0.9)
    box("funnel_band", "funnel_band", (-78, 0, 29.0), (6.15, 6.65, 1.8), 0.85)
    box("funnel_top", "dark_steel", (-78, 0, 32.5), (5.4, 5.9, 0.6), 0.5)
    for y in (-1.2, 1.2):
        cyl(f"exhaust_{y}", "dark_steel", (-78, y, 32), (-78, y, 34), 0.45)
    # mast with radar on the bridge roof
    top = DECK_Z + 5 * tier_h
    cyl("mast", "superstructure", (-71, 0, top), (-71, 0, 35), 0.3)
    box("mast_yard", "superstructure", (-71, 0, 31.5), (0.3, 8, 0.25))
    box("radar_1", "superstructure", (-71, 0, 33.4), (0.5, 5.5, 0.35))
    box("radar_2", "superstructure", (-74, 0, top + 1.6), (0.4, 4.0, 0.3))
    cyl("radar_2_post", "superstructure", (-74, 0, top), (-74, 0, top + 1.5), 0.25)
    # free-fall lifeboat on a stern ramp
    ang = math.radians(-22)
    ellipsoid("lifeboat", "lifeboat", (-86.3, 0, 15.4), (3.3, 1.45, 1.3), (0, ang, 0))
    box("lifeboat_roof", "superstructure", (-86.0, 0, 16.5), (3.0, 1.6, 0.5), 0.2, (0, ang, 0))
    for y in (-1.8, 1.8):
        box(f"ramp_{y}", "superstructure", (-86.3, y, 14.1), (7.5, 0.35, 0.35), 0, (0, ang, 0))
        box(f"ramp_leg_a{y}", "superstructure", (-83.5, y, 12.6), (0.4, 0.4, 5.2))
        box(f"ramp_leg_b{y}", "superstructure", (-88.5, y, 11.4), (0.4, 0.4, 2.8))


# ---------------------------------------------------------------- deck gear
def build_deck():
    zt = DECK_Z
    # centre pipe gangway on posts
    box("gangway", "pipes", (6, 0, zt + 2.6), (140, 1.6, 0.2))
    for y in (-0.75, 0.75):
        box(f"gangway_rail_{y}", "pipes", (6, y, zt + 3.6), (140, 0.07, 0.07))
    for i in range(15):
        x = -63 + i * 10
        box(f"gangway_post_{i}", "pipes", (x, 0, zt + 1.25), (0.3, 1.2, 2.5))
    # longitudinal deck pipes
    for y in (-2.4, -1.5, 1.5, 2.4):
        cyl(f"pipe_{y}", "pipes", (-64, y, zt + 0.5), (76, y, zt + 0.5), 0.28, 6)
    cyl("pipe_big", "pipes", (-64, -3.6, zt + 0.7), (70, -3.6, zt + 0.7), 0.45, 8)
    # midship cargo manifold, transverse lines with valves
    box("manifold_platform", "pipes", (0, 0, zt + 0.25), (7, 26, 0.5))
    for x in (-2.4, -0.8, 0.8, 2.4):
        cyl(f"manifold_{x}", "pipes", (x, -12.8, zt + 1.3), (x, 12.8, zt + 1.3), 0.3, 8)
        for y in (-12.0, 12.0):
            box(f"valve_{x}_{y}", "dark_steel", (x, y, zt + 1.3), (0.9, 0.5, 0.9))
    # round tank hatches
    for x in (-55, -38, -21, 21, 38, 55):
        for y in (-6.5, 6.5):
            cyl(f"hatch_{x}_{y}", "deck", (x, y, zt), (x, y, zt + 0.6), 0.75, 10)
            cyl(f"hatch_lid_{x}_{y}", "pipes", (x, y, zt + 0.6), (x, y, zt + 0.75), 0.8, 10)
    # two hose cranes amidships
    for x, y, aim in ((-7, 9, (1, -0.5)), (7, -9, (-1, 0.5))):
        cyl(f"crane_ped_{x}", "cranes", (x, y, zt), (x, y, zt + 7), 0.8, 10)
        box(f"crane_house_{x}", "cranes", (x, y, zt + 7.8), (2.2, 2.0, 1.6), 0.2)
        d = Vector((aim[0], aim[1], 0)).normalized()
        tip = Vector((x, y, zt + 8.4)) + d * 11 + Vector((0, 0, 4))
        cyl(f"crane_jib_{x}", "cranes", (x, y, zt + 8.4), tuple(tip), 0.35, 6)
        cyl(f"crane_hook_{x}", "dark_steel", tuple(tip), tuple(tip - Vector((0, 0, 5))), 0.05, 4)
    # deck-edge railings along the parallel body
    for side in (-1, 1):
        y = side * (BEAM_HALF - 0.3)
        for zr in (zt + 0.55, zt + 1.05):
            box(f"rail_{side}_{zr}", "superstructure", (-5, y, zr), (118, 0.07, 0.07))
        for i in range(20):
            box(
                f"rail_post_{side}_{i}",
                "superstructure",
                (-64 + i * 6.2, y, zt + 0.55),
                (0.08, 0.08, 1.1),
            )
    # bow: mast, windlasses, anchor pockets
    cyl("bow_mast", "superstructure", (84, 0, zt), (84, 0, zt + 10), 0.25)
    box("bow_mast_light", "superstructure", (84, 0, zt + 8), (0.3, 2.0, 0.2))
    for y in (-3.2, 3.2):
        box(f"windlass_{y}", "dark_steel", (78, y, zt + 0.6), (2.2, 1.6, 1.2), 0.15)
    for side in (-1, 1):
        p, nrm = hull_side_normal(80, 7.3, side)
        yaw = math.atan2(nrm.y, nrm.x) - side * math.pi / 2
        box(
            f"anchor_pocket_{side}",
            "dark_steel",
            tuple(p + nrm * 0.05),
            (2.6, 0.4, 2.0),
            0.1,
            (0, 0, yaw),
        )
    # stern mooring bitts
    for side in (-1, 1):
        box(f"bitt_{side}", "dark_steel", (-88, side * 6, zt + 0.4), (0.8, 0.8, 0.8), 0.1)


def build_stern_gear():
    # rudder and propeller
    box("rudder", "hull_lower", (-88.6, 0, -2.3), (2.0, 0.6, 5.6), 0.2)
    prop = Vector((-86.0, 0.0, -3.0))
    cyl("prop_hub", "propeller", (-86.6, 0, -3), (-85.1, 0, -3), 0.6, 10)
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        c = prop + Vector((0, math.cos(a), math.sin(a))) * 1.55
        box(f"blade_{i}", "propeller", tuple(c), (0.2, 1.1, 2.1), 0, (a - math.pi / 2, 0, 0))
    # discharge outlet: starboard quarter (-y in Blender), just above the waterline
    p, nrm = hull_side_normal(-78.0, 1.2, -1)
    p_in, p_out = p - nrm * 0.3, p + nrm * 0.5
    cyl("outlet_pipe", "outlet", tuple(p_in), tuple(p_out), 0.3, 12)
    cyl("outlet_flange", "outlet", tuple(p - nrm * 0.1), tuple(p + nrm * 0.12), 0.45, 12)
    return p_out, prop


# ---------------------------------------------------------------- export
def to_three(v):
    return (v[0], v[2], -v[1])


def r3(v):
    v = round(v, 3)
    return 0 if v == 0 else (int(v) if v == int(v) else v)


def export_json(outlet, prop):
    dg = bpy.context.evaluated_depsgraph_get()
    parts = {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.name == "sea":
            continue
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        mw = obj.matrix_world
        slot_names = [m.name for m in me.materials]
        remap = {}
        for tri in me.loop_triangles:
            mname = slot_names[tri.material_index]
            part = parts.setdefault(mname, {"pos": [], "idx": []})
            pmap = remap.setdefault(mname, {})
            for vi in tri.vertices:
                if vi not in pmap:
                    pmap[vi] = len(part["pos"]) // 3
                    part["pos"].extend(to_three(mw @ me.vertices[vi].co))
                part["idx"].append(pmap[vi])
        ev.to_mesh_clear()
    out_parts = []
    for name, (col, rough, metal, emi) in MATERIALS.items():
        if name not in parts:
            continue
        out_parts.append(
            {
                "name": name,
                "color": list(col),
                "rough": rough,
                "metal": metal,
                "emissive": list(emi),
                "pos": [r3(c) for c in parts[name]["pos"]],
                "idx": parts[name]["idx"],
            }
        )
    data = {
        "name": "ship",
        "length": 180,
        "outlet": [r3(c) for c in to_three(outlet)],
        "prop": [r3(c) for c in to_three(prop)],
        "parts": out_parts,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, separators=(",", ":")))
    ntri = sum(len(p["idx"]) // 3 for p in out_parts)
    print(f"wrote {OUT_JSON} ({OUT_JSON.stat().st_size / 1e6:.2f} MB, {ntri} tris)")


# ---------------------------------------------------------------- render
def render_preview():
    scene = bpy.context.scene
    sea_mat = bpy.data.materials.new("sea")
    sea_mat.use_nodes = True
    p = sea_mat.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.005, 0.02, 0.06, 1)
    p.inputs["Roughness"].default_value = 0.25
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1500)
    me = bpy.data.meshes.new("sea")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(sea_mat)
    sea = bpy.data.objects.new("sea", me)
    scene.collection.objects.link(sea)

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.angle = math.radians(2)
    sun.rotation_euler = Euler((math.radians(45), math.radians(10), math.radians(-35)))
    scene.collection.objects.link(sun)

    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.35, 0.5, 0.75, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    scene.world = world

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 40
    cam.data.clip_end = 5000
    cam.location = Vector((-185, -125, 70))
    target = Vector((-15, 0, 6))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(OUT_PNG)
    bpy.ops.render.render(write_still=True)
    print(f"rendered {OUT_PNG}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.update(make_materials())
    build_hull()
    build_accommodation()
    build_deck()
    outlet, prop = build_stern_gear()
    export_json(outlet, prop)
    if "--no-render" not in sys.argv:
        render_preview()


if __name__ == "__main__":
    main()
