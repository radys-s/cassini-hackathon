"""Stylised C-band SAR Earth-observation satellite (our own design, Sentinel-1 class).

Builds the model from scratch with Blender's Python API (bpy 4.2), exports it as a
compact JSON mesh for the three.js pitch page and renders two Cycles previews.

Run from the repo root with a Python that has the `bpy` module:
    python scripts/pitch3d/satellite_model.py            # export + render
    python scripts/pitch3d/satellite_model.py --no-render

Outputs:
    app/pitch/models/satellite.json         one part per material, three.js axes (+Y up), metres
    app/pitch/renders/satellite.png         three-quarter view from above
    app/pitch/renders/satellite-below.png   view from below onto the radiating face

Blender modelling frame (Z-up): SAR antenna along X with its radiating face towards -Z,
solar wings along +/-Y. Export converts to three.js: (x, y, z) -> (x, z, -y), which is a
proper rotation, so triangle winding stays outward-facing.

Detail level: crinkled multi-layer insulation (MLI) blankets with seams and tape,
radiators with louvres, access panels with fasteners, star trackers, sun sensors,
GNSS/S-band/X-band antennas, thruster clusters and propellant lines, a launch adapter
ring, solar wings with individual cells, and a SAR antenna made of slotted tiles.
"""

import itertools
import json
import math
import sys
from pathlib import Path

# isort: off
import bpy  # must come first: it makes bmesh and mathutils importable
import bmesh
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
# isort: on

ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = ROOT / "app" / "pitch" / "models" / "satellite.json"
OUT_PNG = ROOT / "app" / "pitch" / "renders" / "satellite.png"
OUT_PNG_BELOW = ROOT / "app" / "pitch" / "renders" / "satellite-below.png"
MAX_TRIS, MAX_BYTES = 70_000, 3_500_000

# Materials: sRGB colour, roughness, metalness, emissive (sRGB).
# The per-vertex `col` (ambient occlusion x surface variation, see bake_colours) can only
# darken, so foils, cells and tiles have a slightly brighter base than they appear on average.
MATERIALS = {
    "foil_gold": ((1.0, 0.78, 0.36), 0.32, 0.85, (0, 0, 0)),
    "foil_silver": ((0.9, 0.91, 0.94), 0.28, 0.9, (0, 0, 0)),
    "tape": ((0.9, 0.9, 0.88), 0.45, 0.6, (0, 0, 0)),
    "bus_radiator": ((0.9, 0.91, 0.92), 0.5, 0.05, (0, 0, 0)),
    "louvre": ((0.85, 0.86, 0.88), 0.18, 0.95, (0, 0, 0)),
    "panel": ((0.68, 0.7, 0.72), 0.45, 0.6, (0, 0, 0)),
    "equipment": ((0.16, 0.17, 0.19), 0.6, 0.3, (0, 0, 0)),
    "lens": ((0.03, 0.06, 0.12), 0.08, 0.2, (0.0, 0.01, 0.03)),
    "nozzle": ((0.45, 0.45, 0.47), 0.35, 0.9, (0, 0, 0)),
    "dish": ((0.93, 0.93, 0.92), 0.5, 0.0, (0, 0, 0)),
    "structure": ((0.62, 0.64, 0.67), 0.35, 0.85, (0, 0, 0)),
    "cable": ((0.1, 0.1, 0.11), 0.7, 0.1, (0, 0, 0)),
    "cell": ((0.05, 0.1, 0.33), 0.22, 0.5, (0.0, 0.01, 0.04)),
    "busbar": ((0.82, 0.84, 0.87), 0.3, 0.9, (0, 0, 0)),
    "solar_frame": ((0.78, 0.8, 0.83), 0.3, 0.9, (0, 0, 0)),
    "panel_back": ((0.2, 0.21, 0.23), 0.7, 0.2, (0, 0, 0)),
    "hinge": ((0.12, 0.12, 0.13), 0.5, 0.6, (0, 0, 0)),
    "sar_panel": ((0.93, 0.93, 0.91), 0.6, 0.0, (0, 0, 0)),
    "sar_tile": ((0.78, 0.8, 0.83), 0.4, 0.4, (0, 0, 0)),
    "sar_frame": ((0.22, 0.23, 0.25), 0.55, 0.4, (0, 0, 0)),
    "truss": ((0.5, 0.52, 0.55), 0.4, 0.8, (0, 0, 0)),
}

BMS = {name: bmesh.new() for name in MATERIALS}

# Key dimensions (Blender frame, metres)
BUS = (2.8, 2.5, 4.0)  # x, y, z
BX, BY, BZ = (d / 2 for d in BUS)  # half sizes
ANT_LEN, ANT_W, ANT_T = 12.0, 0.9, 0.12
ANT_TOP = -BZ - 0.6  # top (back) of antenna panels
ANT_BOTTOM = ANT_TOP - ANT_T
TILE_FACE = ANT_BOTTOM - 0.015  # radiating face of the tiles
WING_Z = 0.9
WING_ROOT = BY + 0.55
PANEL_L, PANEL_W, PANEL_GAP = 1.85, 2.0, 0.06


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# ---------------------------------------------------------------- primitives
def box(mat, center, size, rot=None):
    """Box with flat faces; `rot` is an optional 4x4 rotation about its centre."""
    m = Matrix.Translation(center)
    if rot is not None:
        m = m @ rot
    m = m @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.create_cube(BMS[mat], size=1.0, matrix=m)


def slab(mat, x0, x1, y0, y1, z0, z1):
    """Box given by its min/max corners."""
    box(mat, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0))


def solar_cell(x0, x1, y0, y1, z0, z1):
    """Cell box whose top face is inset once, so the vertex colours can draw a dark edge."""
    bm = BMS["cell"]
    before = set(bm.faces)
    slab("cell", x0, x1, y0, y1, z0, z1)
    top = [f for f in bm.faces if f not in before and all(abs(v.co.z - z1) < 1e-6 for v in f.verts)]
    bottom = [
        f for f in bm.faces if f not in before and all(abs(v.co.z - z0) < 1e-6 for v in f.verts)
    ]
    bmesh.ops.delete(bm, geom=bottom, context="FACES_ONLY")  # sits inside the busbar sheet
    bmesh.ops.inset_individual(bm, faces=top, thickness=0.016)


def _basis(axis):
    a = Vector(axis).normalized()
    t = Vector((1, 0, 0)) if abs(a.x) < 0.9 else Vector((0, 1, 0))
    u = a.cross(t).normalized()
    return a, u, a.cross(u)


def cylinder(mat, p0, p1, r0, r1=None, seg=16, smooth=True):
    """Cylinder/cone from p0 (radius r0) to p1 (radius r1); flat caps, smooth sides."""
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
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.smooth = len(f.verts) == 4  # sides smooth, caps stay flat


def lathe(mat, base, axis, profile, seg=16, closed=False):
    """Surface of revolution. `profile` is a list of (radius, height) along `axis`.

    The profile must describe a closed solid: either start and end on the axis (r=0)
    or set closed=True to join the last ring back to the first (hollow shells).
    Rings at equal height (annuli, caps) are flat, everything else is smooth.
    """
    bm = BMS[mat]
    base = Vector(base)
    a, u, v = _basis(axis)
    rings = []
    for r, h in profile:
        c = base + a * h
        if r < 1e-6:
            rings.append([bm.verts.new(c)])
        else:
            rings.append(
                [
                    bm.verts.new(
                        c
                        + (
                            u * math.cos(2 * math.pi * k / seg)
                            + v * math.sin(2 * math.pi * k / seg)
                        )
                        * r
                    )
                    for k in range(seg)
                ]
            )
    pairs = list(zip(range(len(rings)), range(1, len(rings))))
    if closed:
        pairs.append((len(rings) - 1, 0))
    faces = []
    for ia, ib in pairs:
        ra, rb = rings[ia], rings[ib]
        flat = abs(profile[ia][1] - profile[ib][1]) < 1e-6
        for k in range(seg):
            k1 = (k + 1) % seg
            if len(ra) == 1 and len(rb) == 1:
                continue
            if len(ra) == 1:
                vs = [ra[0], rb[k], rb[k1]]
            elif len(rb) == 1:
                vs = [ra[k], ra[k1], rb[0]]
            else:
                vs = [ra[k], ra[k1], rb[k1], rb[k]]
            f = bm.faces.new(vs)
            f.smooth = not flat
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def fillet(pts, d=0.06):
    """Replace each inner corner of a polyline by two points so tubes bend smoothly."""
    pts = [Vector(p) for p in pts]
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        da, dc = min(d, (b - a).length / 2), min(d, (c - b).length / 2)
        out += [b + (a - b).normalized() * da, b + (c - b).normalized() * dc]
    out.append(pts[-1])
    return out


def sweep(mat, pts, r, seg=6):
    """Closed tube of radius r along a polyline (cables, pipes, helix wire)."""
    bm = BMS[mat]
    pts = [Vector(p) for p in pts]
    n_pts = len(pts)
    tans = [(pts[min(i + 1, n_pts - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n_pts)]
    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.9 else Vector((1, 0, 0))
    n = tans[0].cross(ref).normalized()
    rings = []
    for p, t in zip(pts, tans):
        n = (n - t * n.dot(t)).normalized()  # parallel transport of the ring frame
        b = t.cross(n)
        rings.append(
            [
                bm.verts.new(
                    p
                    + (n * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg))
                    * r
                )
                for k in range(seg)
            ]
        )
    faces = []
    for ra, rb in itertools.pairwise(rings):
        for k in range(seg):
            k1 = (k + 1) % seg
            f = bm.faces.new([ra[k], ra[k1], rb[k1], rb[k]])
            f.smooth = True
            faces.append(f)
    faces += [bm.faces.new(rings[0]), bm.faces.new(rings[-1])]
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def ball(mat, center, r, seg=6):
    res = bmesh.ops.create_uvsphere(
        BMS[mat],
        u_segments=seg,
        v_segments=max(4, seg // 2 + 1),
        radius=r,
        matrix=Matrix.Translation(center),
    )
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.smooth = True


def fasteners(center, u, v, n, nu, nv, h=0.012, r=0.009, mat="structure"):
    """Grid of bolt heads around the border of a rectangle (u, v = half extents)."""
    c, u, v, n = Vector(center), Vector(u), Vector(v), Vector(n).normalized()
    for i in range(nu):
        for j in range(nv):
            if 0 < i < nu - 1 and 0 < j < nv - 1:
                continue  # border only
            p = c + u * (2 * i / (nu - 1) - 1) + v * (2 * j / (nv - 1) - 1)
            cylinder(mat, p - n * 0.004, p + n * h, r, seg=4, smooth=False)


# ---------------------------------------------------------------- MLI blankets
SEAM = 0.012  # depth of the crease where two blankets meet
CRINKLE = 0.014
# (face, blanket u, blanket v) wrapped in silver foil; the faces the top three-quarter
# view sees (+Z = 0, +X = 2, -Y = 5) stay mostly gold
SILVER_BLANKETS = {(0, 0, 1), (1, 0, 0), (3, 1, 0), (4, 1, 1), (5, 1, 2)}


def mli_face(origin, U, V, N, spacing, splits_u, splits_v, face_id):
    """Cover one bus face with crinkled foil blankets.

    The face is split into blankets (seams pulled inwards), each one a smooth
    displaced grid so the foil catches the light unevenly. Outer face edges stay
    flat so neighbouring faces meet cleanly at the bus corners. One blanket in a
    few is silver instead of gold.
    """
    origin, U, V, N = Vector(origin), Vector(U), Vector(V), Vector(N).normalized()
    Lu, Lv = U.length, V.length
    flip = U.cross(V).dot(N) < 0
    for bu in range(len(splits_u) - 1):
        for bv in range(len(splits_v) - 1):
            u0, u1 = splits_u[bu], splits_u[bu + 1]
            v0, v1 = splits_v[bv], splits_v[bv + 1]
            silver = (face_id, bu, bv) in SILVER_BLANKETS
            bm = BMS["foil_silver" if silver else "foil_gold"]
            nu = max(2, round((u1 - u0) * Lu / spacing))
            nv = max(2, round((v1 - v0) * Lv / spacing))
            # edge kinds: True = outer edge of the bus face, False = seam
            outer = {
                "u0": bu == 0,
                "u1": bu == len(splits_u) - 2,
                "v0": bv == 0,
                "v1": bv == len(splits_v) - 2,
            }
            grid = []
            for i in range(nu + 1):
                row = []
                for j in range(nv + 1):
                    fu = u0 + (u1 - u0) * i / nu
                    fv = v0 + (v1 - v0) * j / nv
                    p = origin + U * fu + V * fv
                    dists = {
                        "u0": (fu - u0) * Lu,
                        "u1": (u1 - fu) * Lu,
                        "v0": (fv - v0) * Lv,
                        "v1": (v1 - fv) * Lv,
                    }
                    near = min(dists, key=dists.get)
                    on_edge = [k for k, dd in dists.items() if dd < 1e-6]
                    if on_edge:
                        d = 0.0 if any(outer[k] for k in on_edge) else -SEAM
                    else:
                        t = min(1.0, dists[near] / 0.09)
                        edge = 0.0 if outer[near] else -SEAM
                        crinkle = CRINKLE * (
                            0.6 * noise.noise(p * 3.1)
                            + 0.4 * noise.noise(p * 11.7 + Vector((5, 1, 3)))
                        )
                        d = edge * (1 - t) + (crinkle + 0.006) * t
                    row.append(bm.verts.new(p + N * d))
                grid.append(row)
            for i in range(nu):
                for j in range(nv):
                    vs = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]]
                    if flip:
                        vs.reverse()
                    bm.faces.new(vs).smooth = True


def build_mli():
    o = (-BX, -BY, -BZ)
    # (origin, U, V, normal, spacing, seams along U, seams along V)
    faces = [
        (
            (-BX, -BY, BZ),
            (2 * BX, 0, 0),
            (0, 2 * BY, 0),
            (0, 0, 1),
            0.13,
            [0, 0.38, 1],
            [0, 0.55, 1],
        ),
        (o, (0, 2 * BY, 0), (2 * BX, 0, 0), (0, 0, -1), 0.25, [0, 1], [0, 1]),
        ((BX, -BY, -BZ), (0, 2 * BY, 0), (0, 0, 2 * BZ), (1, 0, 0), 0.2, [0, 1], [0, 0.5, 1]),
        (o, (0, 0, 2 * BZ), (0, 2 * BY, 0), (-1, 0, 0), 0.2, [0, 0.5, 1], [0, 1]),
        (
            (-BX, BY, -BZ),
            (0, 0, 2 * BZ),
            (2 * BX, 0, 0),
            (0, 1, 0),
            0.15,
            [0, 0.3, 0.68, 1],
            [0, 0.45, 1],
        ),
        (o, (2 * BX, 0, 0), (0, 0, 2 * BZ), (0, -1, 0), 0.15, [0, 0.55, 1], [0, 0.3, 0.68, 1]),
    ]
    for fid, (orig, U, V, N, sp, su, sv) in enumerate(faces):
        mli_face(orig, U, V, N, sp, su, sv, fid)
    # silver tape strips over some of the seams
    tz = BZ + 0.004
    slab(
        "tape",
        -BX + 0.38 * 2 * BX - 0.025,
        -BX + 0.38 * 2 * BX + 0.025,
        -BY + 0.1,
        BY - 0.1,
        tz,
        tz + 0.008,
    )
    slab(
        "tape",
        -BX + 0.1,
        -BX + 0.38 * 2 * BX - 0.03,
        -BY + 1.1 * BY - 0.025,
        -BY + 1.1 * BY + 0.025,
        tz,
        tz + 0.008,
    )
    for s in (-1, 1):
        ty = s * (BY + 0.004)
        for zf in (0.3, 0.68):
            zz = -BZ + zf * 2 * BZ
            slab(
                "tape",
                -BX + 0.1,
                BX - 0.1,
                min(ty, ty + s * 0.008),
                max(ty, ty + s * 0.008),
                zz - 0.025,
                zz + 0.025,
            )
        # short vertical tape pieces across the blanket edge
        for x in (-0.9, 0.2, 1.0):
            slab(
                "tape",
                x - 0.02,
                x + 0.02,
                min(ty, ty + s * 0.009),
                max(ty, ty + s * 0.009),
                -BZ + 0.68 * 2 * BZ - 0.12,
                -BZ + 0.68 * 2 * BZ + 0.12,
            )


# ---------------------------------------------------------------- bus hardware
def build_radiators():
    for s in (-1, 1):
        x_in, x_out = s * (BX + 0.035), s * (BX + 0.055)
        xa, xb = min(x_in, x_out), max(x_in, x_out)
        # white radiator panel on stand-offs
        slab("bus_radiator", xa, xb, -BY + 0.25, BY - 0.25, -1.3, 1.7)
        for y in (-0.9, 0.9):
            for z in (-1.1, 0.2, 1.5):
                cylinder(
                    "structure", (s * (BX - 0.01), y, z), (s * (BX + 0.036), y, z), 0.02, seg=6
                )
        # heat-pipe lines across the upper radiator
        for k in range(5):
            z = 0.45 + k * 0.25
            slab(
                "panel",
                min(x_out, x_out + s * 0.008),
                max(x_out, x_out + s * 0.008),
                -BY + 0.3,
                BY - 0.3,
                z - 0.012,
                z + 0.012,
            )
        # two louvre banks on the lower radiator: frame + angled polished blades
        for yc in (-0.48, 0.48):
            yw = 0.86
            fx0, fx1 = sorted((x_out, x_out + s * 0.06))
            for zz in (-1.22, 0.12):
                slab("structure", fx0, fx1, yc - yw / 2, yc + yw / 2, zz - 0.02, zz + 0.02)
            for yy in (yc - yw / 2, yc + yw / 2):
                slab("structure", fx0, fx1, yy - 0.02, yy + 0.02, -1.22, 0.12)
            for k in range(14):
                z = -1.15 + k * 0.092
                rot = Matrix.Rotation(s * math.radians(-38), 4, "Y")
                box("louvre", (s * (BX + 0.085), yc, z), (0.004, yw - 0.05, 0.085), rot)
            # actuator housing for the bank
            slab("equipment", fx0, fx1, yc - 0.08, yc + 0.08, 0.14, 0.26)


def build_top():
    top = BZ
    # electronics boxes with access panels and bolts
    for (x, y), (sx, sy, sz) in (
        ((0.45, 0.35), (0.9, 0.8, 0.36)),
        ((-0.6, -0.45), (0.7, 0.6, 0.28)),
    ):
        slab("equipment", x - sx / 2, x + sx / 2, y - sy / 2, y + sy / 2, top - 0.02, top + sz)
        slab(
            "panel",
            x - sx / 2 + 0.06,
            x + sx / 2 - 0.06,
            y - sy / 2 + 0.06,
            y + sy / 2 - 0.06,
            top + sz - 0.01,
            top + sz + 0.012,
        )
        fasteners(
            (x, y, top + sz + 0.012), (sx / 2 - 0.1, 0, 0), (0, sy / 2 - 0.1, 0), (0, 0, 1), 6, 5
        )
        # connector blocks and harness down the side
        for k in range(3):
            cx = x - sx / 2 + 0.15 + k * 0.12
            slab(
                "structure",
                cx - 0.04,
                cx + 0.04,
                y - sy / 2 - 0.04,
                y - sy / 2 + 0.01,
                top + 0.12,
                top + 0.2,
            )
            sweep(
                "cable",
                fillet(
                    [
                        (cx, y - sy / 2 - 0.02, top + 0.12),
                        (cx, y - sy / 2 - 0.12, top + 0.03),
                        (cx - 0.4, y - sy / 2 - 0.12, top + 0.03),
                    ],
                    0.05,
                ),
                0.012,
            )
    # small foil-wrapped unit
    slab("foil_silver", -0.95, -0.45, 0.35, 0.85, top - 0.02, top + 0.22)
    slab("tape", -0.95 - 0.005, -0.45 + 0.005, 0.58, 0.62, top + 0.1, top + 0.225)

    # star tracker cluster on a tilted bracket: body, hollow baffle, lens
    slab("structure", 0.75, 1.3, -1.15, -0.45, top - 0.02, top + 0.06)
    for k, (y, tilt) in enumerate(((-0.95, -25), (-0.65, 25))):
        axis = Vector((0.35, math.sin(math.radians(tilt)), 1)).normalized()
        b = Vector((1.02, y, top + 0.06))
        slab("structure", 0.95, 1.1, y - 0.07, y + 0.07, top + 0.05, top + 0.12)
        cylinder("equipment", b + axis * 0.04, b + axis * 0.2, 0.075, seg=16)
        lathe(
            "equipment",
            b + axis * 0.2,
            axis,
            [(0.07, 0), (0.12, 0.26), (0.11, 0.26), (0.06, 0.012)],
            seg=20,
            closed=True,
        )
        cylinder("lens", b + axis * 0.2, b + axis * 0.214, 0.055, seg=16)
        cylinder("structure", b + axis * 0.2 + Vector((0, 0, 0)), b + axis * 0.205, 0.072, seg=16)

    # sun sensors on the four top corners (small box + lens window)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (BX - 0.12), sy * (BY - 0.12)
            if sx > 0 and sy < 0:
                x -= 0.05
            slab("equipment", x - 0.05, x + 0.05, y - 0.05, y + 0.05, top - 0.02, top + 0.06)
            cylinder("lens", (x, y, top + 0.06), (x, y, top + 0.075), 0.03, seg=12)

    # GNSS (GPS/Galileo) patch antennas with white radomes
    for x, y in ((-0.1, -0.95), (0.1, 0.95)):
        cylinder("panel", (x, y, top - 0.01), (x, y, top + 0.03), 0.16, seg=24)
        lathe(
            "dish",
            (x, y, top + 0.03),
            (0, 0, 1),
            [(0.0, 0.0), (0.13, 0.0), (0.12, 0.03), (0.09, 0.055), (0.05, 0.07), (0.0, 0.075)],
            seg=24,
        )

    # S-band helix antenna on a mast
    hx, hy = -1.15, 1.02
    cylinder("structure", (hx, hy, top - 0.02), (hx, hy, top + 0.3), 0.025, seg=10)
    cylinder("panel", (hx, hy, top + 0.3), (hx, hy, top + 0.32), 0.12, seg=24)
    pts = []
    for k in range(73):
        a = k / 72 * 6 * 2 * math.pi
        pts.append((hx + 0.055 * math.cos(a), hy + 0.055 * math.sin(a), top + 0.33 + k / 72 * 0.4))
    sweep("structure", pts, 0.0055, seg=4)
    cylinder("dish", (hx, hy, top + 0.32), (hx, hy, top + 0.75), 0.03, seg=10)  # dielectric core

    # handling / lifting points on the top edges
    for sx in (-1, 1):
        for y in (-0.6, 0.6):
            slab(
                "structure",
                sx * BX - 0.08,
                sx * BX + 0.08,
                y - 0.06,
                y + 0.06,
                top - 0.03,
                top + 0.05,
            )
            lathe(
                "structure",
                (sx * BX, y, top + 0.05),
                (0, 0, 1),
                [(0.035, 0), (0.05, 0), (0.05, 0.05), (0.035, 0.05)],
                seg=12,
                closed=True,
            )


def build_sides():
    """Equipment, access panels and propellant lines on the +/-Y faces."""
    for s in (-1, 1):
        face = s * BY
        out = s * 1

        def sy(a, b, face=face, out=out):
            return min(face + out * a, face + out * b), max(face + out * a, face + out * b)

        # payload electronics boxes
        y0, y1 = sy(-0.02, 0.26)
        slab("equipment", 0.25, 1.15, y0, y1, -1.4, -0.45)
        y0, y1 = sy(0.24, 0.27)
        slab("panel", 0.32, 1.08, y0, y1, -1.33, -0.52)
        fasteners((0.7, face + out * 0.27, -0.925), (0.31, 0, 0), (0, 0, 0.36), (0, out, 0), 6, 5)
        y0, y1 = sy(-0.02, 0.17)
        slab("equipment", -1.1, -0.55, y0, y1, -1.65, -1.0)
        # access panels with fastener rows on the foil
        for cx, cz, w, h in ((-0.55, 0.0, 0.7, 0.55), (0.75, 1.55, 0.6, 0.45)):
            y0, y1 = sy(0.01, 0.035)
            slab("panel", cx - w / 2, cx + w / 2, y0, y1, cz - h / 2, cz + h / 2)
            fasteners(
                (cx, face + out * 0.035, cz),
                (w / 2 - 0.04, 0, 0),
                (0, 0, h / 2 - 0.04),
                (0, out, 0),
                6,
                5,
            )
            slab("equipment", cx - 0.06, cx + 0.06, *sy(0.03, 0.05), cz - 0.02, cz + 0.02)  # latch
        # propellant valve panel + lines running to the thruster clusters
        y0, y1 = sy(-0.01, 0.1)
        slab("panel", -0.25, 0.15, y0, y1, -1.8, -1.45)
        for k in range(3):
            cylinder(
                "nozzle",
                (-0.15 + k * 0.13, face + out * 0.1, -1.6),
                (-0.15 + k * 0.13, face + out * 0.16, -1.6),
                0.03,
                seg=10,
            )
        yl = face + out * 0.05
        for sx in (-1, 1):
            for k, zz in enumerate((-1.84, -1.9)):
                x_start = -0.05 + k * 0.1
                path = fillet(
                    [
                        (x_start, yl, -1.75),
                        (x_start, yl, zz),
                        (sx * (BX - 0.1), yl, zz),
                        (sx * (BX + 0.03), yl, zz),
                    ],
                    0.06,
                )
                sweep("nozzle", path, 0.011, seg=6)
            for xc in (sx * 0.5, sx * 1.0):
                slab("structure", xc - 0.02, xc + 0.02, *sy(-0.01, 0.075), -1.94, -1.8)  # clamps
        # wing-root harness running down to the electronics box
        sweep(
            "cable",
            fillet(
                [
                    (0.3, face + out * 0.05, WING_Z - 0.2),
                    (0.3, face + out * 0.05, -0.2),
                    (0.6, face + out * 0.05, -0.45),
                ],
                0.1,
            ),
            0.02,
        )
        sweep(
            "cable",
            fillet(
                [
                    (-0.3, face + out * 0.05, WING_Z - 0.2),
                    (-0.3, face + out * 0.05, -0.6),
                    (-0.6, face + out * 0.05, -1.0),
                ],
                0.1,
            ),
            0.018,
        )


def build_thrusters():
    """Four thruster clusters on the lower bus corners, three nozzles each."""
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = Vector((sx * (BX + 0.05), sy * (BY - 0.22), -BZ + 0.18))
            slab("structure", c.x - 0.06, c.x + 0.06, c.y - 0.16, c.y + 0.16, c.z - 0.1, c.z + 0.1)
            slab(
                "structure",
                min(sx * BX, c.x),
                max(sx * BX, c.x),
                c.y - 0.03,
                c.y + 0.03,
                c.z - 0.08,
                c.z + 0.08,
            )
            dirs = [Vector((sx * 0.5, 0, -1)), Vector((sx, 0, -0.15)), Vector((sx * 0.4, sy, -0.4))]
            for k, d in enumerate(dirs):
                d.normalize()
                b = c + Vector((0, (k - 1) * 0.09, 0)) + d * 0.05
                cylinder("equipment", b - d * 0.04, b + d * 0.03, 0.025, seg=10)  # valve
                lathe(
                    "nozzle",
                    b + d * 0.03,
                    d,
                    [
                        (0.014, 0),
                        (0.016, 0.02),
                        (0.03, 0.07),
                        (0.048, 0.13),
                        (0.043, 0.13),
                        (0.025, 0.07),
                        (0.01, 0.02),
                        (0.008, 0),
                    ],
                    seg=10,
                    closed=True,
                )


def build_xband():
    """Steerable X-band data-downlink dish on a two-axis gimbal (-X side, Earth-facing)."""
    base = Vector((-BX - 0.02, -0.7, -1.62))
    slab("structure", -BX - 0.06, -BX + 0.01, -0.82, -0.58, -1.74, -1.5)
    boom_end = Vector((-1.95, -0.7, -1.78))
    cylinder("structure", base, boom_end, 0.04, seg=12)
    # azimuth motor
    cylinder(
        "equipment", boom_end + Vector((0, 0, 0.04)), boom_end + Vector((0, 0, -0.1)), 0.07, seg=16
    )
    # elevation fork
    fz = boom_end.z - 0.1
    slab("structure", boom_end.x - 0.06, boom_end.x + 0.06, -0.92, -0.48, fz - 0.03, fz)
    for y in (-0.9, -0.5):
        slab("structure", boom_end.x - 0.04, boom_end.x + 0.04, y - 0.02, y + 0.02, fz - 0.2, fz)
    pivot = Vector((boom_end.x, -0.7, fz - 0.17))
    cylinder(
        "equipment", pivot + Vector((0, -0.24, 0)), pivot + Vector((0, 0.24, 0)), 0.035, seg=12
    )
    cylinder(
        "equipment", pivot + Vector((0, -0.26, 0)), pivot + Vector((0, -0.18, 0)), 0.05, seg=12
    )
    # dish: paraboloid shell looking down and outward
    axis = Vector((-0.45, 0, -1)).normalized()
    dc = pivot + axis * 0.06
    R, f, t = 0.32, 0.22, 0.012
    prof = [(R * i / 10, (R * i / 10) ** 2 / (4 * f)) for i in range(11)]
    back = [(r, h - t) for r, h in reversed(prof)]
    lathe("dish", dc, axis, prof + back, seg=28)
    lathe(
        "structure",
        dc,
        axis,
        [
            (R - 0.005, prof[-1][1] - 0.02),
            (R + 0.012, prof[-1][1] - 0.02),
            (R + 0.012, prof[-1][1] + 0.004),
            (R - 0.005, prof[-1][1] + 0.004),
        ],
        seg=28,
        closed=True,
    )
    # feed horn on three struts
    feed = dc + axis * f
    for k in range(3):
        a = 2 * math.pi * k / 3
        _, u, v = _basis(axis)
        rim = (
            dc
            + (u * math.cos(a) + v * math.sin(a)) * (R * 0.85)
            + axis * ((R * 0.85) ** 2 / (4 * f))
        )
        cylinder("structure", rim, feed, 0.007, seg=6)
    lathe(
        "equipment",
        feed - axis * 0.03,
        axis,
        [(0.02, 0), (0.05, 0.09), (0.045, 0.09), (0.0, 0.02)],
        seg=16,
    )
    # X-band and S-band low-gain horn on the bottom face
    lathe(
        "panel",
        (0.9, 0.8, -BZ + 0.01),
        (0, 0, -1),
        [(0.04, 0), (0.1, 0.16), (0.09, 0.16), (0.0, 0.03)],
        seg=16,
    )
    cylinder("equipment", (0.9, 0.8, -BZ + 0.02), (0.9, 0.8, -BZ - 0.03), 0.06, seg=12)


def build_bottom():
    """Launch adapter ring with bolts and the central antenna mount."""
    lathe(
        "structure",
        (0, 0, -BZ + 0.02),
        (0, 0, -1),
        [(0.78, 0), (0.86, 0), (0.86, 0.1), (0.93, 0.1), (0.93, 0.15), (0.78, 0.15)],
        seg=32,
        closed=True,
    )
    for k in range(24):
        a = 2 * math.pi * (k + 0.5) / 24
        p = (0.895 * math.cos(a), 0.895 * math.sin(a), -BZ - 0.13)
        cylinder("nozzle", p, (p[0], p[1], p[2] - 0.02), 0.012, seg=4, smooth=False)


# ---------------------------------------------------------------- solar wings
def build_wing(s):
    """One solar wing along s*Y (s = +1 or -1)."""
    z = WING_Z

    def ys(a, b):
        return min(s * a, s * b), max(s * a, s * b)

    # solar array drive mechanism: stepped drum out of the bus side
    lathe(
        "structure",
        (0, s * (BY - 0.02), z),
        (0, s, 0),
        [
            (0, 0),
            (0.24, 0),
            (0.24, 0.05),
            (0.17, 0.05),
            (0.17, 0.22),
            (0.2, 0.22),
            (0.2, 0.26),
            (0.12, 0.26),
            (0.12, 0.36),
            (0, 0.36),
        ],
        seg=24,
    )
    for k in range(8):  # bolt ring on the flange
        a = 2 * math.pi * k / 8
        p = Vector((0.205 * math.cos(a), s * (BY + 0.03), z + 0.205 * math.sin(a)))
        cylinder("nozzle", p, p + Vector((0, s * 0.015, 0)), 0.012, seg=4, smooth=False)
    hub = Vector((0, s * (BY + 0.34), z))
    # yoke: two arms, cross bar and braces to the wing root
    for sx in (-1, 1):
        cylinder("structure", hub, (sx * 0.85, s * (WING_ROOT - 0.02), z), 0.035, seg=10)
        cylinder(
            "structure",
            hub + Vector((sx * 0.1, 0, 0)),
            (sx * 0.3, s * (WING_ROOT - 0.02), z),
            0.022,
            seg=8,
        )
        ball("structure", (sx * 0.85, s * (WING_ROOT - 0.02), z), 0.05)
    slab("structure", -0.95, 0.95, *ys(WING_ROOT - 0.045, WING_ROOT + 0.005), z - 0.03, z + 0.03)
    # cable harness from the drive into the wing
    sweep(
        "cable",
        fillet(
            [
                (0.12, s * (BY + 0.3), z - 0.08),
                (0.4, s * (WING_ROOT - 0.1), z - 0.06),
                (0.25, s * (WING_ROOT + 0.1), z - 0.06),
            ],
            0.05,
        ),
        0.016,
    )

    t = 0.0125
    for i in range(5):
        y0 = WING_ROOT + 0.04 + i * (PANEL_L + PANEL_GAP)
        y1 = y0 + PANEL_L
        # substrate (dark grey back side) and silver busbar sheet on top
        slab("panel_back", -PANEL_W / 2, PANEL_W / 2, *ys(y0, y1), z - t, z + t)
        slab(
            "busbar",
            -PANEL_W / 2 + 0.05,
            PANEL_W / 2 - 0.05,
            *ys(y0 + 0.05, y1 - 0.05),
            z + 0.005,
            z + 0.02,
        )
        # individual cells, raised above the busbar sheet
        nx, ny, g = 8, 7, 0.014
        cw = (PANEL_W - 0.1) / nx
        ch = (PANEL_L - 0.1) / ny
        for cx in range(nx):
            for cy in range(ny):
                xa = -PANEL_W / 2 + 0.05 + cx * cw + g / 2
                ya = y0 + 0.05 + cy * ch + g / 2
                solar_cell(xa, xa + cw - g, *ys(ya, ya + ch - g), z + 0.012, z + 0.03)
        # frame, slightly larger than the substrate so no faces coincide
        fw = 0.045
        for sx in (-1, 1):
            xa = sx * (PANEL_W / 2 + 0.004)
            slab(
                "solar_frame",
                min(xa, xa - sx * fw),
                max(xa, xa - sx * fw),
                *ys(y0 - 0.004, y1 + 0.004),
                z - t - 0.004,
                z + 0.036,
            )
        for yy in (y0, y1):
            ya = yy - 0.004 if yy == y0 else yy + 0.004
            yb = ya + fw if yy == y0 else ya - fw
            slab(
                "solar_frame",
                -PANEL_W / 2,
                PANEL_W / 2,
                *ys(min(ya, yb), max(ya, yb)),
                z - t - 0.003,
                z + 0.035,
            )
        # back ribs and cable run
        for x in (-0.55, 0.55):
            slab(
                "truss", x - 0.02, x + 0.02, *ys(y0 + 0.02, y1 - 0.02), z - t - 0.03, z - t + 0.002
            )
        for yy in (y0 + 0.5, y1 - 0.5):
            slab(
                "truss",
                -PANEL_W / 2 + 0.05,
                PANEL_W / 2 - 0.05,
                *ys(yy - 0.02, yy + 0.02),
                z - t - 0.025,
                z - t + 0.002,
            )
        sweep(
            "cable",
            [(0.2, s * (y0 - 0.03), z - t - 0.045), (0.2, s * (y1 + 0.03), z - t - 0.045)],
            0.012,
        )
        for yy in (y0 + 0.3, y1 - 0.3):
            slab("hinge", 0.17, 0.23, *ys(yy - 0.02, yy + 0.02), z - t - 0.06, z - t + 0.002)
        # hold-down points (snubber cups) on the long edges
        for sx in (-1, 1):
            for yy in (y0 + 0.45, y1 - 0.45):
                xo = sx * (PANEL_W / 2 + 0.004)
                slab(
                    "hinge",
                    min(xo, xo + sx * 0.05),
                    max(xo, xo + sx * 0.05),
                    *ys(yy - 0.04, yy + 0.04),
                    z - 0.02,
                    z + 0.02,
                )
                cylinder(
                    "structure",
                    (xo + sx * 0.05, s * yy, z - 0.035),
                    (xo + sx * 0.05, s * yy, z + 0.035),
                    0.03,
                    seg=6,
                )
        # hinge line to the next panel: knuckles on a pin plus brackets
        if i < 4:
            yh = y1 + PANEL_GAP / 2
            for xc in (-0.65, 0.65):
                cylinder(
                    "structure",
                    (xc - 0.14, s * yh, z - t - 0.012),
                    (xc + 0.14, s * yh, z - t - 0.012),
                    0.009,
                    seg=8,
                )
                for k in range(3):
                    xk = xc - 0.12 + k * 0.12
                    cylinder(
                        "hinge",
                        (xk - 0.035, s * yh, z - t - 0.012),
                        (xk + 0.035, s * yh, z - t - 0.012),
                        0.022,
                        seg=8,
                    )
                    yb0 = yh - 0.06 if k % 2 == 0 else yh
                    slab("hinge", xk - 0.03, xk + 0.03, *ys(yb0, yb0 + 0.06), z - t - 0.02, z - t)
    # tip fitting
    y_tip = WING_ROOT + 0.04 + 4 * (PANEL_L + PANEL_GAP) + PANEL_L
    slab("structure", -0.3, 0.3, *ys(y_tip + 0.004, y_tip + 0.03), z - 0.03, z + 0.03)


# ---------------------------------------------------------------- SAR antenna
def build_antenna():
    n = 5
    gap = 0.04
    pl = (ANT_LEN - (n - 1) * gap) / n
    zc_top = ANT_TOP
    rim = 0.035
    cols, rows = 12, 6  # tiles per panel
    for i in range(n):
        x0 = -ANT_LEN / 2 + i * (pl + gap)
        x1 = x0 + pl
        # panel body (white thermal paint on the back), dark backplane under the tiles
        slab("sar_panel", x0, x1, -ANT_W / 2, ANT_W / 2, ANT_BOTTOM + 0.01, zc_top)
        slab(
            "sar_frame",
            x0 + 0.02,
            x1 - 0.02,
            -ANT_W / 2 + 0.02,
            ANT_W / 2 - 0.02,
            ANT_BOTTOM,
            ANT_BOTTOM + 0.02,
        )
        # raised rim around the radiating face so the tiles look inset
        e = 0.008
        zr0, zr1 = ANT_BOTTOM - 0.028, ANT_BOTTOM + 0.02
        slab("sar_frame", x0 - e, x1 + e, -ANT_W / 2 - e, -ANT_W / 2 + rim, zr0, zr1)
        slab("sar_frame", x0 - e, x1 + e, ANT_W / 2 - rim, ANT_W / 2 + e, zr0, zr1)
        slab("sar_frame", x0 - e, x0 + rim, -ANT_W / 2 + rim, ANT_W / 2 - rim, zr0, zr1)
        slab("sar_frame", x1 - rim, x1 + e, -ANT_W / 2 + rim, ANT_W / 2 - rim, zr0, zr1)
        # radiating tiles (sub-arrays) with two radiating slots each
        ix0, iw = x0 + rim + 0.005, pl - 2 * rim - 0.01
        iy0, ih = -ANT_W / 2 + rim + 0.005, ANT_W - 2 * rim - 0.01
        tw, th, g = iw / cols, ih / rows, 0.012
        for c in range(cols):
            for r in range(rows):
                xa, ya = ix0 + c * tw + g / 2, iy0 + r * th + g / 2
                # each tile is two halves; the gap between them is a real recessed slot
                # that shows the dark backplane 2.5 cm deeper
                ym, sw = ya + (th - g) / 2, 0.007
                slab("sar_tile", xa, xa + tw - g, ya, ym - sw, TILE_FACE, ANT_BOTTOM + 0.005)
                slab(
                    "sar_tile", xa, xa + tw - g, ym + sw, ya + th - g, TILE_FACE, ANT_BOTTOM + 0.005
                )
        # back ribs (painted white like the panel)
        for sy in (-1, 1):
            slab(
                "sar_panel",
                x0 + 0.03,
                x1 - 0.03,
                sy * 0.32 - 0.025,
                sy * 0.32 + 0.025,
                zc_top - 0.01,
                zc_top + 0.09,
            )
        for k in range(5):
            xr = x0 + 0.12 + k * (pl - 0.24) / 4
            slab(
                "sar_panel",
                xr - 0.02,
                xr + 0.02,
                -ANT_W / 2 + 0.04,
                ANT_W / 2 - 0.04,
                zc_top - 0.01,
                zc_top + 0.06,
            )
        # waveguide / RF cable runs with flanges at both ends
        for y in (-0.13, 0.13):
            slab(
                "structure",
                x0 + 0.08,
                x1 - 0.08,
                y - 0.025,
                y + 0.025,
                zc_top - 0.005,
                zc_top + 0.035,
            )
            for xf in (x0 + 0.1, x1 - 0.1):
                slab(
                    "structure",
                    xf - 0.015,
                    xf + 0.015,
                    y - 0.04,
                    y + 0.04,
                    zc_top - 0.005,
                    zc_top + 0.05,
                )
        sweep("cable", [(x0 + 0.05, 0.0, zc_top + 0.02), (x1 - 0.05, 0.0, zc_top + 0.02)], 0.015)
        # tile control electronics boxes on the back
        for k in range(3):
            xb = x0 + 0.4 + k * (pl - 0.8) / 2
            slab("equipment", xb - 0.12, xb + 0.12, 0.17, 0.27, zc_top - 0.005, zc_top + 0.06)
            slab("equipment", xb - 0.12, xb + 0.12, -0.27, -0.17, zc_top - 0.005, zc_top + 0.06)
        # launch hold-down brackets on the long edges
        for xh in (x0 + 0.4, x1 - 0.4):
            for sy in (-1, 1):
                ya = sy * (ANT_W / 2 + 0.006)
                slab(
                    "hinge",
                    xh - 0.06,
                    xh + 0.06,
                    min(ya, ya + sy * 0.07),
                    max(ya, ya + sy * 0.07),
                    ANT_BOTTOM + 0.02,
                    zc_top - 0.01,
                )
                cylinder(
                    "structure",
                    (xh, sy * (ANT_W / 2 + 0.045), zc_top - 0.012),
                    (xh, sy * (ANT_W / 2 + 0.045), zc_top + 0.05),
                    0.022,
                    seg=6,
                )
        # deployment hinges between panels
        if i < n - 1:
            xh = x1 + gap / 2
            for sy in (-1, 1):
                yc = sy * 0.32
                cylinder(
                    "hinge",
                    (xh, yc - 0.1, zc_top + 0.05),
                    (xh, yc + 0.1, zc_top + 0.05),
                    0.04,
                    seg=12,
                )
                for dx in (-1, 1):
                    slab(
                        "hinge",
                        xh + dx * 0.012 - 0.03,
                        xh + dx * 0.012 + 0.03,
                        yc - 0.06,
                        yc + 0.06,
                        zc_top - 0.005,
                        zc_top + 0.07,
                    )
                cylinder(
                    "structure",
                    (xh, yc - 0.13, zc_top + 0.05),
                    (xh, yc + 0.13, zc_top + 0.05),
                    0.012,
                    seg=8,
                )
            # RF cable bridge over the hinge
            sweep(
                "cable",
                fillet(
                    [
                        (xh - 0.1, 0.0, zc_top + 0.02),
                        (xh, 0.0, zc_top + 0.1),
                        (xh + 0.1, 0.0, zc_top + 0.02),
                    ],
                    0.03,
                ),
                0.013,
            )

    # deployment truss from the bus bottom to the antenna back
    bz = -BZ
    rib_top = ANT_TOP + 0.09
    slab("truss", -0.6, 0.6, -0.3, 0.3, rib_top - 0.01, bz + 0.02)  # central mount
    slab("structure", -0.7, 0.7, -0.4, 0.4, rib_top - 0.01, rib_top + 0.05)  # mount plate
    for sx in (-1, 1):
        for sy in (-1, 1):
            p0 = Vector((sx * 1.2, sy * 1.0, bz))
            slab(
                "structure",
                p0.x - 0.08,
                p0.x + 0.08,
                p0.y - 0.08,
                p0.y + 0.08,
                bz - 0.06,
                bz + 0.02,
            )
            for xe, r in ((4.3, 0.035), (2.2, 0.03)):
                pe = Vector((sx * xe, sy * 0.32, rib_top))
                cylinder("truss", p0, pe, r, seg=10)
                ball("structure", pe, r * 1.7)
                # mid-strut latch
                cylinder("hinge", p0.lerp(pe, 0.48), p0.lerp(pe, 0.54), r * 1.5, seg=10)
            ball("structure", p0 + Vector((0, 0, -0.06)), 0.06)
        # upper longerons with a zig-zag web down to the ribs
        zl = rib_top + 0.28
        for sy in (-1, 1):
            ya = sy * 0.22
            cylinder("truss", (sx * 0.65, ya, zl), (sx * 5.6, ya, zl), 0.025, seg=8)
            nodes = [sx * (0.65 + k * (5.6 - 0.65) / 7) for k in range(8)]
            for k, xn in enumerate(nodes):
                if k < len(nodes) - 1:
                    xm = (xn + nodes[k + 1]) / 2
                    cylinder("truss", (xn, ya, zl), (xm, sy * 0.32, rib_top), 0.016, seg=6)
                    cylinder(
                        "truss", (nodes[k + 1], ya, zl), (xm, sy * 0.32, rib_top), 0.016, seg=6
                    )
            cylinder("truss", (sx * 0.6, ya, zl), (sx * 0.6, ya, rib_top + 0.04), 0.03, seg=8)
        # cross ties between the two longerons
        for k in range(8):
            xn = sx * (0.65 + k * (5.6 - 0.65) / 7)
            cylinder("truss", (xn, -0.22, zl), (xn, 0.22, zl), 0.012, seg=6)
        # long tie along the antenna back
        cylinder("truss", (sx * 0.8, 0, rib_top), (sx * 5.6, 0, rib_top), 0.03, seg=8)
        # main RF feed from the bus down to the antenna
        sweep(
            "cable",
            fillet(
                [
                    (sx * 0.3, 0.32, bz + 0.02),
                    (sx * 0.3, 0.38, rib_top + 0.15),
                    (sx * 1.5, 0.38, rib_top + 0.03),
                ],
                0.1,
            ),
            0.025,
        )


def build_extras():
    """Thin antenna whips on the top face and a wire harness along the antenna truss."""
    top = BZ
    for x, y, lean in ((1.22, 0.45, 0.12), (-0.1, 0.02, -0.06), (0.38, -1.05, 0.1)):
        cylinder("equipment", (x, y, top - 0.01), (x, y, top + 0.05), 0.022, seg=10)
        tip = (x + lean, y + lean * 0.5, top + 0.95)
        cylinder("structure", (x, y, top + 0.05), tip, 0.005, seg=6)
        ball("structure", tip, 0.01, seg=6)
    zl = ANT_TOP + 0.09 + 0.28  # upper longeron height (see build_antenna)
    for sx in (-1, 1):
        for sy in (-1, 1):
            y = sy * 0.255
            sweep("cable", [(sx * 0.7, y, zl - 0.02), (sx * 5.5, y, zl - 0.02)], 0.007)
            for k in range(7):  # cable clamps
                xc = sx * (1.0 + k * 0.7)
                cylinder(
                    "hinge", (xc - 0.012, y, zl - 0.02), (xc + 0.012, y, zl - 0.02), 0.012, seg=6
                )


# ---------------------------------------------------------------- surface resolution
# Max edge length of flat faces per material, so per-vertex AO has enough samples.
SUBDIVIDE = {
    "bus_radiator": 0.25,
    "sar_panel": 0.25,
    "sar_frame": 0.3,
    "panel_back": 0.7,
    "structure": 0.35,
    "truss": 0.35,
    "equipment": 0.3,
    "panel": 0.3,
    "solar_frame": 0.4,
}


def cull_hidden():
    """Drop the backs of the SAR tiles: they sit inside the dark backplane."""
    bm = BMS["sar_tile"]
    zb = ANT_BOTTOM + 0.005
    hidden = [f for f in bm.faces if all(abs(v.co.z - zb) < 1e-6 for v in f.verts)]
    bmesh.ops.delete(bm, geom=hidden, context="FACES_ONLY")


def subdivide_flat():
    """Split long edges of flat faces until no edge is longer than the material limit."""
    for name, limit in SUBDIVIDE.items():
        bm = BMS[name]
        for _ in range(6):
            long_edges = [
                e
                for e in bm.edges
                if e.calc_length() > limit and not any(f.smooth for f in e.link_faces)
            ]
            if not long_edges:
                break
            bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=True)


# ---------------------------------------------------------------- baked vertex colours
AO_RAYS, AO_DIST, AO_MIN = 20, 1.2, 0.4
THRUSTERS = [
    Vector((sx * (BX + 0.05), sy * (BY - 0.22), -BZ + 0.18)) for sx in (-1, 1) for sy in (-1, 1)
]


def _hemisphere(n):
    """Fixed cosine-weighted directions (golden-angle spiral) around +Z."""
    golden = math.pi * (3 - math.sqrt(5))
    out = []
    for k in range(n):
        u = (k + 0.5) / n
        r, a = math.sqrt(u), k * golden
        out.append((r * math.cos(a), r * math.sin(a), math.sqrt(1 - u)))
    return out


def _hash(*vals):
    """Deterministic pseudo-random number in [0, 1) from a few floats."""
    h = 0.0
    for i, v in enumerate(vals):
        h += v * (12.9898 + 78.233 * i)
    return (math.sin(h) * 43758.5453) % 1.0


def _islands(me):
    """Connected component id per vertex (each primitive is its own island)."""
    parent = list(range(len(me.vertices)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for poly in me.polygons:
        vs = poly.vertices
        ra = find(vs[0])
        for v in vs[1:]:
            rb = find(v)
            if rb != ra:
                parent[rb] = ra
    return [find(i) for i in range(len(parent))]


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def surface_variation(name, p, rv, ri, ri2, edge, panel_r):
    """Multiplicative sRGB tint (each channel 0..1) for one vertex of material `name`.

    rv: random per vertex, ri/ri2: random per island (cell, tile, box), edge: True on the
    rim of a solar cell, panel_r: random per SAR panel.
    """
    if name == "foil_gold":
        blot = noise.noise(p * 1.7)
        v = _clamp(0.8 + 0.44 * (rv - 0.5) + 0.07 * blot, 0.45)  # bright and dark facets
        copper = _clamp(0.45 + 0.7 * noise.noise(p * 2.3 + Vector((7, 3, 1))) + 0.5 * (ri2 - 0.5))
        copper = _clamp(copper + 0.5 * (_hash(p.x * 31, p.y * 17, p.z * 23) - 0.5))
        return (v, v * (1 - 0.17 * copper), v * (1 - 0.38 * copper))
    if name == "foil_silver":
        v = _clamp(0.8 + 0.36 * (rv - 0.5) + 0.06 * noise.noise(p * 1.9), 0.45)
        return (v * 0.95, v * 0.97, v)
    if name == "tape":
        return (0.9 + 0.1 * rv,) * 3
    if name == "cell":
        v = 0.9 + 0.1 * ri
        t = (ri2 - 0.5) * 2
        if t > 0:  # towards violet
            c = (v, v * (1 - 0.16 * t), v)
        else:  # towards teal
            c = (v * (1 + 0.3 * t), v, v * (1 + 0.08 * t))
        if edge:
            c = tuple(x * 0.62 for x in c)
        return c
    if name == "sar_tile":
        v = 0.88 + 0.07 * ri + 0.05 * panel_r
        return (v, v, v * (0.98 + 0.02 * ri2))
    if name in ("bus_radiator", "sar_panel", "dish"):
        v = 0.95 + 0.05 * (0.5 + 0.5 * noise.noise(p * 2.5))
        # exhaust staining: brownish haze near the thruster clusters
        stain = max(_clamp(1 - (p - t).length / 1.1) ** 2 for t in THRUSTERS)
        return (v * (1 - 0.22 * stain), v * (1 - 0.3 * stain), v * (1 - 0.42 * stain))
    if name in ("panel_back", "equipment", "panel", "structure", "truss"):
        v = 0.93 + 0.07 * ri
        return (v, v, v)
    return (1.0, 1.0, 1.0)


def vertex_key(vi, poly):
    """Export vertex identity. Smooth faces share vertices; flat faces share them only
    with coplanar neighbours (same normal), so edges stay crisp while subdivided or
    inset flat faces do not duplicate every vertex."""
    if poly.use_smooth:
        return vi
    return (vi, *(round(c, 2) for c in poly.normal))


def bake_colours(objs):
    """Per export-vertex sRGB colour = ambient occlusion x surface variation.

    AO: from each vertex, AO_RAYS cosine-weighted rays over the normal hemisphere are
    cast against one BVH of the whole satellite; a hit at distance d occludes with
    weight 1 - d / AO_DIST. The result is mapped to AO_MIN..1. Returns, per object,
    a dict keyed like export_json (vertex index for smooth faces, (vertex, face) for
    flat ones), and writes the same colours (linear) into a corner colour attribute
    `col` so the Cycles preview shows exactly what the page shows.
    """
    verts, polys = [], []
    for ob in objs:
        off = len(verts)
        verts.extend(v.co.copy() for v in ob.data.vertices)
        polys.extend([off + i for i in p.vertices] for p in ob.data.polygons)
    bvh = BVHTree.FromPolygons(verts, polys)
    dirs = _hemisphere(AO_RAYS)

    def ao(p, n):
        _, u, w = _basis(n)
        o = p + n * 0.003
        occ = 0.0
        for x, y, z in dirs:
            hit = bvh.ray_cast(o, u * x + w * y + n * z, AO_DIST)
            if hit[0] is not None:
                occ += 1 - hit[3] / AO_DIST
        return 1 - (1 - AO_MIN) * min(1.0, occ / len(dirs))

    result = {}
    for ob in objs:
        me, name = ob.data, ob.name
        isl = _islands(me)
        # island bounding boxes (for the dark rim of solar cells)
        bbox = {}
        for v in me.vertices:
            lo, hi = bbox.setdefault(isl[v.index], [v.co.copy(), v.co.copy()])
            for a in range(3):
                lo[a], hi[a] = min(lo[a], v.co[a]), max(hi[a], v.co[a])
        cache, colours = {}, {}
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "CORNER")
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                key = vertex_key(vi, poly)
                if key not in colours:
                    v = me.vertices[vi]
                    p = v.co
                    n = (v.normal if poly.use_smooth else poly.normal).normalized()
                    ck = (vi, tuple(round(c, 3) for c in n))
                    if ck not in cache:
                        cache[ck] = ao(p, n)
                    lo, hi = bbox[isl[vi]]
                    edge = (
                        name == "cell"
                        and min(p.x - lo.x, hi.x - p.x, p.y - lo.y, hi.y - p.y) < 0.004
                    )
                    c0 = (lo + hi) / 2
                    ri = _hash(c0.x * 7.1, c0.y * 3.3, c0.z * 5.7)
                    ri2 = _hash(c0.x * 2.9, c0.y * 8.3, c0.z * 1.7 + 4)
                    rv = _hash(p.x * 13.1, p.y * 7.7, p.z * 9.3)
                    panel_r = _hash(math.floor((p.x + ANT_LEN / 2) / 2.4), 3.0)
                    var = surface_variation(name, p, rv, ri, ri2, edge, panel_r)
                    colours[key] = tuple(round(_clamp(cache[ck] * c), 2) + 0.0 for c in var)
                attr.data[li].color = (*[srgb_to_linear(c) for c in colours[key]], 1.0)
        result[name] = colours
    return result


# ---------------------------------------------------------------- scene
def make_material(name, spec, render_scale_metal=1.0):
    col, rough, metal, emis = spec
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    # base colour x baked vertex colour `col`, as the page does
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    attr = nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "col"
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[6].default_value = (*[srgb_to_linear(c) for c in col], 1)  # A
    links.new(attr.outputs["Color"], mix.inputs[7])  # B
    links.new(mix.outputs[2], bsdf.inputs["Base Color"])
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


def export_json(objs, colours):
    deps = bpy.context.evaluated_depsgraph_get()
    parts = []
    for ob in objs:
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()  # modifiers applied (there are none, so indices match ob.data)
        me.transform(ob.matrix_world)  # transforms applied
        me.calc_loop_triangles()
        pos, idx, remap, cols = [], [], {}, []
        vcol = colours[ob.name]
        for tri in me.loop_triangles:
            poly = me.polygons[tri.polygon_index]
            for vi in tri.vertices:
                key = vertex_key(vi, poly)
                if key not in remap:
                    remap[key] = len(remap)
                    pos.extend(round(c, 3) + 0.0 for c in b2t(me.vertices[vi].co))
                    cols.extend(vcol[key])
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
                "col": cols,
            }
        )
    antenna = [round(c, 3) + 0.0 for c in b2t((0.0, 0.0, TILE_FACE))]
    data = {"name": "satellite", "antenna": antenna, "parts": parts}
    text = json.dumps(data, separators=(",", ":"))

    # validate before overwriting the file the page reads
    ntri = sum(len(p["idx"]) // 3 for p in parts)
    print(" ".join(f"{p['name']}:{len(p['idx']) // 3}" for p in parts))
    for p in parts:
        nv = len(p["pos"]) // 3
        assert len(p["pos"]) % 3 == 0 and len(p["idx"]) % 3 == 0, p["name"]
        assert all(0 <= i < nv for i in p["idx"]), f"index out of range in {p['name']}"
        assert len(p["col"]) == len(p["pos"]), f"col/pos length mismatch in {p['name']}"
        assert all(0.0 <= c <= 1.0 for c in p["col"]), f"col out of 0..1 in {p['name']}"
    assert ntri <= MAX_TRIS, f"{ntri} triangles > {MAX_TRIS}"
    assert len(text) <= MAX_BYTES, f"{len(text)} bytes > {MAX_BYTES}"
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(text, encoding="utf-8")
    print(f"exported {OUT_JSON} ({len(text) / 1024:.0f} KiB, {ntri} triangles)")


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

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 32
    target = bpy.data.objects.new("target", None)
    scene.collection.objects.link(target)
    scene.collection.objects.link(cam)
    c = cam.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    scene.camera = cam
    scene.render.image_settings.file_format = "PNG"
    return cam, target, sun


def render(cam, target, loc, look_at, path):
    cam.location = loc
    target.location = look_at
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print(f"rendered {path}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_mli()
    build_radiators()
    build_top()
    build_sides()
    build_thrusters()
    build_xband()
    build_bottom()
    build_wing(1)
    build_wing(-1)
    build_antenna()
    build_extras()
    cull_hidden()
    subdivide_flat()
    objs = build_objects()
    export_json(objs, bake_colours(objs))
    if "--no-render" not in sys.argv:
        cam, target, sun = setup_render()
        # three-quarter view from above
        render(cam, target, (15.0, -16.5, 7.0), (0, 0, -0.5), OUT_PNG)
        # from below, looking up at the radiating face; Earth-shine light from below
        sun.rotation_euler = (math.radians(150), math.radians(15), math.radians(-30))
        render(cam, target, (7.5, -9.0, -9.5), (0, 0, -2.4), OUT_PNG_BELOW)


if __name__ == "__main__":
    main()
