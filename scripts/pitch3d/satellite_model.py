"""Stylised C-band SAR Earth-observation satellite (in the style of Sentinel-1).

Builds the model from scratch with Blender's Python API (bpy 4.2), exports it as a
compact JSON mesh for the three.js pitch page and renders a 1280x720 preview.

Run from the repo root with a Python that has the `bpy` module:
    python scripts/pitch3d/satellite_model.py            # export + render
    python scripts/pitch3d/satellite_model.py --no-render

Outputs:
    app/pitch/models/satellite.json   one part per material, three.js axes (+Y up), metres
    app/pitch/renders/satellite.png   Cycles CPU preview

Blender modelling frame (Z-up): SAR antenna along X with its radiating face towards -Z,
solar wings along +/-Y. Export converts to three.js: (x, y, z) -> (x, z, -y), which is a
proper rotation, so triangle winding stays outward-facing.
"""

import json
import math
import sys
from pathlib import Path

# isort: off
import bpy  # must come first: it makes bmesh and mathutils importable
import bmesh
from mathutils import Matrix, Vector
# isort: on

ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = ROOT / "app" / "pitch" / "models" / "satellite.json"
OUT_PNG = ROOT / "app" / "pitch" / "renders" / "satellite.png"

# Materials: sRGB colour, roughness, metalness, emissive (sRGB).
MATERIALS = {
    "bus_foil": ((0.85, 0.62, 0.24), 0.4, 0.8, (0, 0, 0)),
    "bus_radiator": ((0.88, 0.89, 0.9), 0.5, 0.1, (0, 0, 0)),
    "equipment": ((0.16, 0.17, 0.19), 0.6, 0.3, (0, 0, 0)),
    "nozzle": ((0.45, 0.45, 0.47), 0.35, 0.9, (0, 0, 0)),
    "dish": ((0.93, 0.93, 0.92), 0.5, 0.0, (0, 0, 0)),
    "structure": ((0.62, 0.64, 0.67), 0.35, 0.85, (0, 0, 0)),
    "solar_cells": ((0.05, 0.1, 0.32), 0.25, 0.5, (0.0, 0.01, 0.04)),
    "solar_frame": ((0.8, 0.82, 0.85), 0.3, 0.9, (0, 0, 0)),
    "sar_panel": ((0.92, 0.92, 0.9), 0.55, 0.05, (0, 0, 0)),
    "sar_tiles": ((0.7, 0.72, 0.75), 0.45, 0.3, (0, 0, 0)),
    "sar_truss": ((0.5, 0.52, 0.55), 0.4, 0.8, (0, 0, 0)),
    "hinge": ((0.12, 0.12, 0.13), 0.5, 0.6, (0, 0, 0)),
}

BMS = {name: bmesh.new() for name in MATERIALS}

# Key dimensions (Blender frame, metres)
BUS = (2.8, 2.5, 4.0)  # x, y, z
ANT_LEN, ANT_W, ANT_T = 12.0, 0.9, 0.12
ANT_TOP = -BUS[2] / 2 - 0.6  # top of antenna panels
ANT_BOTTOM = ANT_TOP - ANT_T
TILE_GAP = 0.006  # tiles sit just below the panel face
WING_Z = 0.9
WING_ROOT = BUS[1] / 2 + 0.55
PANEL_L, PANEL_W, PANEL_GAP = 1.85, 2.0, 0.06


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def mark_smooth(verts):
    for f in {f for v in verts for f in v.link_faces}:
        f.smooth = True


def box(mat, center, size, rot=None):
    """Axis-aligned (optionally rotated) box."""
    m = Matrix.Translation(center)
    if rot is not None:
        m = m @ rot
    m = m @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.create_cube(BMS[mat], size=1.0, matrix=m)


def cylinder(mat, p0, p1, r0, r1=None, seg=16, smooth=True):
    """Cylinder/cone from point p0 (radius r0) to p1 (radius r1)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    m = Matrix.Translation((p0 + p1) / 2) @ rot
    res = bmesh.ops.create_cone(
        BMS[mat],
        cap_ends=True,
        segments=seg,
        radius1=r0,
        radius2=r0 if r1 is None else r1,
        depth=d.length,
        matrix=m,
    )
    if smooth:
        mark_smooth(res["verts"])


def quad_down(mat, x0, x1, y0, y1, z):
    """Single quad at height z whose normal points to -Z."""
    bm = BMS[mat]
    vs = [bm.verts.new((x, y, z)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    f = bm.faces.new(vs)
    f.normal_update()
    if f.normal.z > 0:
        f.normal_flip()


# ---------------------------------------------------------------- bus
def build_bus():
    bx, by, bz = BUS
    box("bus_foil", (0, 0, 0), BUS)
    # white radiator panels on +/-X faces
    for s in (-1, 1):
        box("bus_radiator", (s * (bx / 2 + 0.01), 0, 0.2), (0.02, by - 0.5, bz - 1.0))
        # radiator strips (thin dark lines)
        for k in range(-2, 3):
            box("equipment", (s * (bx / 2 + 0.022), 0, 0.2 + k * 0.6), (0.006, by - 0.5, 0.03))
    # equipment boxes on top and on the +/-Y faces
    box("equipment", (0.5, 0.3, bz / 2 + 0.2), (0.9, 0.8, 0.4))
    box("equipment", (-0.6, -0.5, bz / 2 + 0.15), (0.7, 0.6, 0.3))
    box("bus_foil", (-0.7, 0.6, bz / 2 + 0.12), (0.5, 0.5, 0.24))
    for s in (-1, 1):
        box("equipment", (0.7, s * (by / 2 + 0.12), -0.9), (0.8, 0.24, 0.9))
        box("equipment", (-0.8, s * (by / 2 + 0.08), -1.3), (0.5, 0.16, 0.6))
    # star trackers (small dark cylinders with baffles)
    for x, y in ((1.0, -0.9), (1.0, -0.5)):
        cylinder("equipment", (x, y, bz / 2), (x, y, bz / 2 + 0.35), 0.1, 0.13, seg=12)
    # thruster nozzles on the bottom corners, pointing down/out
    for sx in (-1, 1):
        for sy in (-1, 1):
            base = Vector((sx * (bx / 2 - 0.2), sy * (by / 2 - 0.2), -bz / 2))
            cylinder("nozzle", base, base + Vector((0, 0, -0.08)), 0.06, seg=10)
            cylinder(
                "nozzle",
                base + Vector((0, 0, -0.08)),
                base + Vector((sx * 0.05, sy * 0.05, -0.3)),
                0.04,
                0.11,
                seg=12,
            )
    # X-band data-downlink dish on a short mast on the -X side
    mast0 = Vector((-bx / 2, -0.6, -1.2))
    mast1 = mast0 + Vector((-0.45, 0, -0.25))
    cylinder("structure", mast0, mast1, 0.035, seg=8)
    dish_dir = Vector((-0.5, 0, -1)).normalized()
    cylinder("dish", mast1, mast1 + dish_dir * 0.18, 0.06, 0.42, seg=24)
    cylinder("structure", mast1 + dish_dir * 0.18, mast1 + dish_dir * 0.5, 0.012, seg=6)
    # S-band / GNSS rod antennas on top
    for x, y in ((1.2, 1.1), (-1.2, -1.1)):
        cylinder("structure", (x, y, bz / 2), (x, y, bz / 2 + 0.7), 0.015, seg=6)
        cylinder("dish", (x, y, bz / 2 + 0.7), (x, y, bz / 2 + 0.78), 0.06, 0.03, seg=12)
    box("dish", (0.0, -0.9, bz / 2 + 0.03), (0.35, 0.35, 0.06))  # GNSS patch


# ---------------------------------------------------------------- solar wings
def build_wing(s):
    """One solar wing along s*Y (s = +1 or -1)."""
    z = WING_Z
    # solar array drive mechanism (cylinder out of the bus side)
    y_bus = BUS[1] / 2
    cylinder("structure", (0, s * y_bus, z), (0, s * (y_bus + 0.2), z), 0.18, seg=16)
    # yoke: two diagonal arms from the drive hub to the wing root
    hub = Vector((0, s * (y_bus + 0.2), z))
    for sx in (-1, 1):
        cylinder("structure", hub, (sx * 0.85, s * WING_ROOT, z), 0.035, seg=8)
    box("structure", (0, s * WING_ROOT, z), (1.8, 0.05, 0.05))
    # panels
    t, fw = 0.03, 0.045
    for i in range(5):
        y0 = WING_ROOT + 0.04 + i * (PANEL_L + PANEL_GAP)
        yc = s * (y0 + PANEL_L / 2)
        box("solar_cells", (0, yc, z), (PANEL_W - 0.04, PANEL_L - 0.04, t))
        # frame
        for sx in (-1, 1):
            box("solar_frame", (sx * (PANEL_W / 2 - fw / 2), yc, z), (fw, PANEL_L, t + 0.012))
        for sy in (-1, 1):
            box("solar_frame", (0, yc + sy * (PANEL_L / 2 - fw / 2), z), (PANEL_W, fw, t + 0.012))
        # thin string lines dividing the cells (top side only, slightly raised)
        for k in (-1, 0, 1):
            box(
                "solar_frame",
                (k * PANEL_W / 4, yc, z + t / 2 + 0.002),
                (0.012, PANEL_L - 0.1, 0.004),
            )
        for k in (-1, 1):
            box(
                "solar_frame",
                (0, yc + k * PANEL_L / 4, z + t / 2 + 0.002),
                (PANEL_W - 0.1, 0.012, 0.004),
            )
        # hinges between panels
        if i < 4:
            yh = s * (y0 + PANEL_L + PANEL_GAP / 2 - 0.02)
            for sx in (-1, 1):
                cylinder("hinge", (sx * 0.6 - 0.1, yh, z), (sx * 0.6 + 0.1, yh, z), 0.03, seg=8)


# ---------------------------------------------------------------- SAR antenna
def build_antenna():
    n = 5
    gap = 0.04
    pl = (ANT_LEN - (n - 1) * gap) / n
    zc = (ANT_TOP + ANT_BOTTOM) / 2
    cols, rows = 12, 6  # tiles per panel
    tz = ANT_BOTTOM - TILE_GAP
    for i in range(n):
        x0 = -ANT_LEN / 2 + i * (pl + gap)
        xc = x0 + pl / 2
        box("sar_panel", (xc, 0, zc), (pl, ANT_W, ANT_T))
        # radiating tiles on the Earth-facing (-Z) face
        tw, th = pl / cols, ANT_W / rows
        for c in range(cols):
            for r in range(rows):
                quad_down(
                    "sar_tiles",
                    x0 + c * tw + 0.012,
                    x0 + (c + 1) * tw - 0.012,
                    -ANT_W / 2 + r * th + 0.012,
                    -ANT_W / 2 + (r + 1) * th - 0.012,
                    tz,
                )
        # ribs on the back: two longitudinal beams + transverse ribs
        for sy in (-1, 1):
            box("sar_truss", (xc, sy * 0.32, ANT_TOP + 0.05), (pl - 0.05, 0.05, 0.1))
        for k in range(4):
            xr = x0 + 0.15 + k * (pl - 0.3) / 3
            box("sar_truss", (xr, 0, ANT_TOP + 0.035), (0.04, ANT_W - 0.06, 0.07))
        if i < n - 1:
            xh = x0 + pl + gap / 2
            for sy in (-1, 1):
                cylinder(
                    "hinge",
                    (xh, sy * 0.3 - 0.08, ANT_TOP + 0.02),
                    (xh, sy * 0.3 + 0.08, ANT_TOP + 0.02),
                    0.035,
                    seg=8,
                )
    # deployment truss from the bus bottom to the antenna back
    bz = -BUS[2] / 2
    rib_top = ANT_TOP + 0.1
    box("sar_truss", (0, 0, (bz + rib_top) / 2), (1.6, 0.7, bz - rib_top))  # central mount
    for sx in (-1, 1):
        for sy in (-1, 1):
            p0 = (sx * 1.2, sy * 1.0, bz)
            cylinder("sar_truss", p0, (sx * 4.3, sy * 0.32, rib_top), 0.035, seg=8)
            cylinder("sar_truss", p0, (sx * 2.2, sy * 0.32, rib_top), 0.03, seg=8)
        # long tie along the antenna back
        cylinder("sar_truss", (sx * 0.8, 0, rib_top), (sx * 5.6, 0, rib_top), 0.03, seg=8)


# ---------------------------------------------------------------- scene
def make_material(name, spec, render_scale_metal=1.0):
    col, rough, metal, emis = spec
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*[srgb_to_linear(c) for c in col], 1)
    bsdf.inputs["Roughness"].default_value = rough
    # Preview only: the render world is black, so pure metals would look nearly black.
    bsdf.inputs["Metallic"].default_value = metal * render_scale_metal
    if any(emis):
        bsdf.inputs["Emission Color"].default_value = (*[srgb_to_linear(c) for c in emis], 1)
        bsdf.inputs["Emission Strength"].default_value = 1.0
    return mat


def build_objects():
    objs = []
    for name, bm in BMS.items():
        if not bm.verts:
            continue
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(make_material(name, MATERIALS[name], 0.55))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob["export"] = True
        objs.append(ob)
    return objs


def b2t(v):
    """Blender (Z-up) -> three.js (Y-up)."""
    return (v[0], v[2], -v[1])


def export_json(objs):
    deps = bpy.context.evaluated_depsgraph_get()
    parts = []
    for ob in objs:
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()  # modifiers applied
        me.transform(ob.matrix_world)  # transforms applied
        me.calc_loop_triangles()
        pos, idx, remap = [], [], {}
        for tri in me.loop_triangles:
            poly = me.polygons[tri.polygon_index]
            for vi in tri.vertices:
                # smooth faces share vertices, flat faces get their own (crisp normals)
                key = vi if poly.use_smooth else (vi, tri.polygon_index)
                if key not in remap:
                    remap[key] = len(remap)
                    pos.extend(round(c, 3) for c in b2t(me.vertices[vi].co))
                idx.append(remap[key])
        ev.to_mesh_clear()
        col, rough, metal, emis = MATERIALS[ob.name]
        parts.append(
            {
                "name": ob.name,
                "color": list(col),
                "rough": rough,
                "metal": metal,
                "emissive": list(emis),
                "pos": pos,
                "idx": idx,
            }
        )
    antenna = [round(c, 3) + 0.0 for c in b2t((0.0, 0.0, ANT_BOTTOM - TILE_GAP))]
    data = {"name": "satellite", "antenna": antenna, "parts": parts}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    ntri = sum(len(p["idx"]) // 3 for p in parts)
    print(f"exported {OUT_JSON} ({OUT_JSON.stat().st_size / 1024:.0f} KiB, {ntri} triangles)")


def setup_render():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.film_transparent = False

    world = bpy.data.worlds.new("space")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    scene.world = world

    # Earth limb: a huge blue sphere far behind and below the satellite
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=128, ring_count=64, radius=400, location=(-120, 520, -620)
    )
    earth = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    em = bpy.data.materials.new("earth")
    em.use_nodes = True
    b = em.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.01, 0.04, 0.16, 1)
    b.inputs["Roughness"].default_value = 0.6
    b.inputs["Emission Color"].default_value = (0.02, 0.12, 0.5, 1)
    b.inputs["Emission Strength"].default_value = 0.12
    earth.data.materials.append(em)

    # strong sun + weak fill
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 5.0
    sun.data.angle = math.radians(0.6)
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    scene.collection.objects.link(sun)
    fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN"))
    fill.data.energy = 0.35
    fill.data.color = (0.6, 0.7, 1.0)
    fill.rotation_euler = (math.radians(-120), 0, math.radians(150))
    scene.collection.objects.link(fill)

    # three-quarter camera looking at the bus
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 32
    cam.location = (15.0, -16.5, 7.0)
    target = bpy.data.objects.new("target", None)
    target.location = (0, 0, -0.5)
    scene.collection.objects.link(target)
    scene.collection.objects.link(cam)
    c = cam.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    scene.camera = cam

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(OUT_PNG)
    scene.render.image_settings.file_format = "PNG"


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_bus()
    build_wing(1)
    build_wing(-1)
    build_antenna()
    objs = build_objects()
    export_json(objs)
    if "--no-render" not in sys.argv:
        setup_render()
        bpy.ops.render.render(write_still=True)
        print(f"rendered {OUT_PNG}")


if __name__ == "__main__":
    main()
