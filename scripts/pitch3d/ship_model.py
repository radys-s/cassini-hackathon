"""Detailed product tanker (about 180 m) built from scratch with Blender's bpy.

Every piece of geometry is generated here (no downloaded assets): a faired hull with
bulbous bow, transom stern, skeg and rudder; boot-topping, plate seams, rust streaks
and draft marks; deck railings, catwalk, cargo pipe network, manifold, hatches, vent
masts, mooring gear, hose cranes; a stepped accommodation block with windows, doors,
stairs, bridge wings, radar mast, antennas, funnel, life rafts and a free-fall
lifeboat; a twisted-blade propeller; and the discharge outlet on the starboard quarter.

Outputs:

* app/pitch/models/ship.json (three.js axes: +Y up, bow to +X, metres, waterline at
  y = 0, one part per material, triangulated, vertices split at sharp edges, minified).
  Extra keys: "radar" (pivot of the rotating scanner, whose bar is the separate part
  "radar_bar") and "lights" (navigation light positions and colours).
* app/pitch/renders/ship.png and ship-close.png (1280x720, Cycles CPU) as previews.

Run from the repo root with a Python that has the `bpy` module (Blender 4.2):

    python scripts/pitch3d/ship_model.py            # export + render
    python scripts/pitch3d/ship_model.py --no-render
"""

import json
import math
import random
import sys
from pathlib import Path

# bpy must be imported before bmesh and mathutils, so keep this order.
# isort: off
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
import itertools

# isort: on

ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = ROOT / "app" / "pitch" / "models" / "ship.json"
OUT_PNG = ROOT / "app" / "pitch" / "renders" / "ship.png"
OUT_PNG_CLOSE = ROOT / "app" / "pitch" / "renders" / "ship-close.png"

# name: (sRGB colour, roughness, metalness, emissive sRGB). One exported part each.
MATERIALS = {
    # hull and deck base colours are the brightest (cleanest) tone; the baked vertex
    # colours only ever darken or tint them, so the average lands a little lower
    "hull_lower": ((0.54, 0.11, 0.08), 0.8, 0.1, (0, 0, 0)),
    "boot_top": ((0.12, 0.12, 0.13), 0.7, 0.2, (0, 0, 0)),
    "hull_upper": ((0.08, 0.105, 0.165), 0.6, 0.2, (0, 0, 0)),
    "hull_seam": ((0.035, 0.045, 0.075), 0.7, 0.2, (0, 0, 0)),
    "rust": ((0.32, 0.14, 0.07), 0.9, 0.1, (0, 0, 0)),
    "draft_marks": ((0.90, 0.90, 0.86), 0.6, 0.0, (0, 0, 0)),
    "deck": ((0.56, 0.21, 0.14), 0.85, 0.1, (0, 0, 0)),
    "deck_marking": ((0.95, 0.78, 0.10), 0.7, 0.0, (0, 0, 0)),
    "superstructure": ((0.92, 0.92, 0.90), 0.6, 0.05, (0, 0, 0)),
    "window_frame": ((0.55, 0.58, 0.60), 0.5, 0.3, (0, 0, 0)),
    "glass": ((0.05, 0.09, 0.13), 0.1, 0.4, (0.04, 0.07, 0.10)),
    "doors": ((0.42, 0.45, 0.48), 0.6, 0.3, (0, 0, 0)),
    "railing": ((0.86, 0.87, 0.85), 0.5, 0.3, (0, 0, 0)),
    "funnel_band": ((0.05, 0.35, 0.75), 0.5, 0.1, (0, 0, 0)),
    "dark_steel": ((0.08, 0.08, 0.09), 0.6, 0.5, (0, 0, 0)),
    "pipes": ((0.62, 0.64, 0.62), 0.5, 0.4, (0, 0, 0)),
    "valves": ((0.78, 0.13, 0.10), 0.5, 0.3, (0, 0, 0)),
    "cranes": ((0.95, 0.72, 0.10), 0.5, 0.2, (0, 0, 0)),
    "lifeboat": ((1.00, 0.42, 0.05), 0.5, 0.0, (0, 0, 0)),
    "propeller": ((0.72, 0.52, 0.25), 0.35, 0.9, (0, 0, 0)),
    "outlet": ((0.12, 0.12, 0.13), 0.5, 0.6, (0, 0, 0)),
    "lamp": ((1.00, 0.97, 0.88), 0.3, 0.0, (1.0, 0.95, 0.8)),
    "radar_bar": ((0.16, 0.16, 0.17), 0.5, 0.4, (0, 0, 0)),
    "rope": ((0.80, 0.70, 0.45), 0.9, 0.0, (0, 0, 0)),
}

BEAM_HALF = 15.0
DECK_Z = 10.0
KEEL_Z = -6.0
TIER_H = 2.8
# Accommodation tiers bottom to top: (aft x, front x, half width). Tier 4 is the bridge.
TIERS = [
    (-82.0, -66.0, 11.0),
    (-82.0, -66.0, 11.0),
    (-81.0, -66.5, 10.0),
    (-80.0, -67.0, 9.5),
    (-75.5, -65.5, 10.5),
]
RADAR_PIVOT = Vector((-70.0, 0.0, 31.75))  # Blender coordinates (z up, port = +y)
LIGHTS = []  # (Blender position, rgb), filled while building
SCUPPERS = []  # (x, side) of each deck-edge scupper, used by the grime streaks
RNG = random.Random(7)

# Large faces of these materials are cut into a grid with at most this edge length
# (metres) so the baked per-vertex shading has enough resolution.
TESSELLATE = {"superstructure": 2.0, "deck": 2.6, "hull_upper": 2.6, "funnel_band": 2.0}
AO_RAYS = 20
AO_DIST = 4.5


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def tier_z(k):
    return DECK_Z + k * TIER_H


# ---------------------------------------------------------------- geometry accumulators
# All geometry is collected per material and turned into one Blender object per
# material at the end (fast, and it matches the "one part per material" export).
ACC = {}


def emit_raw(verts, faces, mat, refs=None):
    """Append polygons to a material. With refs (one interior point per face) each
    face is flipped if needed so its normal points away from its reference point."""
    acc = ACC.setdefault(mat, {"v": [], "f": []})
    off = len(acc["v"])
    acc["v"].extend(tuple(v) for v in verts)
    for fi, f in enumerate(faces):
        f = list(f)
        if refs is not None:
            pts = [Vector(verts[i]) for i in f]
            n = Vector((0, 0, 0))
            for a, b in zip(pts, pts[1:] + pts[:1]):  # Newell normal
                n += a.cross(b)
            c = sum(pts, Vector()) / len(pts)
            if n.dot(c - Vector(refs[fi])) < 0:
                f.reverse()
        acc["f"].append([off + i for i in f])


def emit_bm(bm, mat, matrix=None):
    if matrix is not None:
        bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)
    bm.verts.index_update()
    emit_raw([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], mat)
    bm.free()


def emit_shared(verts, faces, mats, refs=None):
    """Faces sharing one vertex list but going to different materials (hull, funnel):
    each material gets its own copy of the vertices it uses, shared within it."""
    by_mat = {}
    for fi, (f, m) in enumerate(zip(faces, mats)):
        by_mat.setdefault(m, []).append(fi)
    for m, fis in by_mat.items():
        remap, vs, fs, rs = {}, [], [], []
        for fi in fis:
            nf = []
            for vi in faces[fi]:
                if vi not in remap:
                    remap[vi] = len(vs)
                    vs.append(verts[vi])
                nf.append(remap[vi])
            fs.append(nf)
            if refs is not None:
                rs.append(refs[fi])
        emit_raw(vs, fs, m, rs if refs is not None else None)


def box(mat, center, size, rot=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0:
        bevel = min(bevel, 0.45 * min(size))
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES", profile=0.5
        )
    rm = rot if isinstance(rot, Matrix) else Euler(rot).to_matrix()
    emit_bm(bm, mat, Matrix.Translation(Vector(center)) @ rm.to_4x4())


def cyl(mat, p0, p1, r, segs=8, r2=None, caps=True, spin=0.0):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    if d.length < 1e-4:
        return
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=caps,
        cap_tris=False,
        segments=segs,
        radius1=r,
        radius2=r if r2 is None else r2,
        depth=d.length,
    )
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    m = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4() @ Matrix.Rotation(spin, 4, "Z")
    emit_bm(bm, mat, m)


def beam(mat, p0, p1, w):
    """Thin square bar between two points (rails, braces, cables)."""
    cyl(mat, p0, p1, w * 0.7071, 4, spin=math.pi / 4)


def ellipsoid(mat, center, radii, rot=(0, 0, 0), u=16, v=10):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1.0)
    bmesh.ops.scale(bm, vec=Vector(radii), verts=bm.verts)
    emit_bm(bm, mat, Matrix.Translation(Vector(center)) @ Euler(rot).to_matrix().to_4x4())


def torus(mat, center, axis, big_r, r, nu=14, nv=6):
    center = Vector(center)
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    verts, faces, refs = [], [], []
    for i in range(nu):
        a = 2 * math.pi * i / nu
        d = Vector((math.cos(a), math.sin(a), 0))
        for j in range(nv):
            b = 2 * math.pi * j / nv
            verts.append(
                center + q @ (d * (big_r + math.cos(b) * r) + Vector((0, 0, math.sin(b) * r)))
            )
    for i in range(nu):
        i2 = (i + 1) % nu
        am = 2 * math.pi * (i + 0.5) / nu
        ref = center + q @ (Vector((math.cos(am), math.sin(am), 0)) * big_r)
        for j in range(nv):
            j2 = (j + 1) % nv
            faces.append([i * nv + j, i2 * nv + j, i2 * nv + j2, i * nv + j2])
            refs.append(ref)
    emit_raw(verts, faces, mat, refs)


def loft(rings, mats, cap0=None, cap1=None):
    """Closed-ring loft. mats(i, j) -> material of side face between ring i and i+1;
    cap0/cap1 are the materials of the end caps (None leaves them open)."""
    n = len(rings[0])
    verts = [Vector(p) for r in rings for p in r]
    cents = [sum((Vector(p) for p in r), Vector()) / n for r in rings]
    faces, fm, refs = [], [], []
    for i in range(len(rings) - 1):
        for j in range(n):
            k = (j + 1) % n
            faces.append([i * n + j, (i + 1) * n + j, (i + 1) * n + k, i * n + k])
            fm.append(mats(i, j))
            refs.append((cents[i] + cents[i + 1]) / 2)
    if cap0:
        faces.append(list(range(n)))
        fm.append(cap0)
        refs.append(cents[1])
    if cap1:
        last = len(rings) - 1
        faces.append([last * n + j for j in range(n)])
        fm.append(cap1)
        refs.append(cents[-2])
    emit_shared(verts, faces, fm, refs)


def railing(pts, height=1.05, rails=3, post_every=1.8, z_off=0.0, mat="railing"):
    """Real railing: round stanchions plus thin rails along a polyline."""
    pts = [Vector(p) + Vector((0, 0, z_off)) for p in pts]
    acc = post_every
    for i, p in enumerate(pts):
        if i > 0:
            acc += (p - pts[i - 1]).length
        if acc >= post_every or i == len(pts) - 1:
            cyl(mat, p, p + Vector((0, 0, height)), 0.035, 5)
            acc = 0.0
    for k in range(rails):
        h = height * (k + 1) / rails
        for a, b in itertools.pairwise(pts):
            beam(
                mat, a + Vector((0, 0, h)), b + Vector((0, 0, h)), 0.05 if k == rails - 1 else 0.035
            )


def rect_pts(x0, x1, y0, y1, z, closed=True):
    pts = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    return pts + [pts[0]] if closed else pts


# ---------------------------------------------------------------- hull shape
def stem_x(z):
    """Forward end of the hull at height z: raked stem plus the bulbous bow nose."""
    base = 85 + 0.5 * z if z >= 0 else 85 + z * 0.667
    return base + 4.8 * math.exp(-(((z + 3.3) / 1.5) ** 2))


def entrance(z):
    """Length of the bow taper; shorter higher up gives the flared bow."""
    return 50.0 - 15.0 * clamp(z / 10.0) if z > 0 else 50.0


def stern_x(z):
    """Virtual aft end of the body at height z. Below the counter (z < -0.6) the run
    sweeps forward to leave an aperture for the propeller; above it the value runs far
    aft and the mesh is clipped at the flat transom x = -90."""
    if z < -0.6:
        return -85.0 + 5.0 * ((-0.6 - z) / 5.4) ** 1.5
    return -85.0 - 40.0 * (z + 0.6)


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
    w = BEAM_HALF * f
    # bulbous bow: an elliptical body around z = -3.3 that rounds into the nose
    if x > 66:
        rz = (z + 3.3) / 2.5
        if abs(rz) < 1:
            rb = 2.4 * math.sqrt(clamp((stem_x(z) - x) / 3.5)) * min(1.0, (x - 66) / 8)
            w = max(w, rb * math.sqrt(1 - rz * rz))
    return w


def hull_side_normal(x, z, side):
    """Outward plan-view normal and surface point of the hull side at (x, z)."""
    w = half_width(x, z)
    dw = (half_width(x + 0.25, z) - half_width(x - 0.25, z)) / 0.5
    nrm = Vector((-dw * side, side, 0)).normalized()
    return Vector((x, side * w, z)), nrm


def on_hull(x, z, side, out=0.05):
    p, n = hull_side_normal(x, z, side)
    yaw = math.atan2(n.y, n.x) - side * math.pi / 2
    return p + n * out, Euler((0, 0, yaw)).to_matrix()


def build_hull():
    # about 1.2 m between stations so the baked vertex shading has resolution
    xs = [-90 + 180 * (i / 150) for i in range(151)]
    # extra stations packed at both ends, where curvature is highest
    xs = sorted(set([round(x, 3) for x in xs] + [-89.6, -89.2, -88.6, -87.8, 88.6, 89.2, 89.6]))
    zs = [
        10,
        8.5,
        7,
        5.5,
        4.2,
        3,
        2,
        1.2,
        0.8,
        0.3,
        0,
        -0.3,
        -0.6,
        -1.2,
        -1.8,
        -2.4,
        -3.0,
        -3.6,
        -4.2,
        -4.7,
        -5.15,
        -5.5,
        -5.75,
        -5.9,
        -5.98,
    ]
    # Ring around a station: starboard side top to keel, port side back up, then
    # ND - 1 deck points across the beam (port to starboard) so the deck is not one
    # 30 m wide strip per station. Entries are (z, y factor, is_deck).
    nd = 14
    ring = [(z, -1, False) for z in zs] + [(KEEL_Z, 0, False)]
    ring += [(z, 1, False) for z in reversed(zs)]
    n_hull = len(ring)
    ring += [(DECK_Z, 1 - 2 * i / nd, True) for i in range(1, nd)]
    n = len(ring)
    verts, grid, widths = [], [], []
    for xs_i in xs:
        s = (xs_i + 90) / 180.0
        row, wrow = [], []
        for z, side, is_deck in ring:
            x0, x1 = max(stern_x(z), -90.0), stem_x(z)
            x = x0 + s * (x1 - x0)
            w = half_width(x, z) if (side or is_deck) else 0.0
            row.append(len(verts))
            verts.append(Vector((x, side * w, z)))
            wrow.append(w)
        grid.append(row)
        widths.append(wrow)
    faces, mats = [], []
    for i in range(len(xs) - 1):
        for j in range(n):
            k = (j + 1) % n
            if max(widths[i][j], widths[i][k], widths[i + 1][j], widths[i + 1][k]) < 1e-4:
                continue
            f = [grid[i][j], grid[i + 1][j], grid[i + 1][k], grid[i][k]]
            # drop collapsed corners so no face has a repeated position
            f2 = []
            for vi in f:
                if all((verts[vi] - verts[u]).length > 1e-5 for u in f2):
                    f2.append(vi)
            if len(f2) < 3:
                continue
            zc = sum(verts[v].z for v in f2) / len(f2)
            if j >= n_hull - 1:  # faces between the deck points (and the wrap-around)
                m = "deck"
            elif zc < -0.6:
                m = "hull_lower"
            elif zc < 0.8:
                m = "boot_top"
            else:
                m = "hull_upper"
            faces.append(f2)
            mats.append(m)

    # Fix winding: a midship deck face must point up.
    def newell(f):
        nn = Vector()
        pts = [verts[v] for v in f]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            nn += a.cross(b)
        return nn

    probe = min(
        (fi for fi, m in enumerate(mats) if m == "deck"),
        key=lambda fi: abs(sum(verts[v].x for v in faces[fi])),
    )
    if newell(faces[probe]).z < 0:
        faces = [list(reversed(f)) for f in faces]
    # Flat transom cap at x = -90.
    cap = [grid[0][j] for j in range(n) if widths[0][j] > 1e-3]
    if newell(cap).x > 0:
        cap.reverse()
    faces.append(cap)
    mats.append("hull_upper")
    emit_shared(verts, faces, mats)


def build_hull_details():
    # bow bulwark: a thin wall along the forecastle edge, 1.6 m high
    xs = [66 + i * 1.0 for i in range(24)] + [89.4]
    stb = [Vector((x, -half_width(x, DECK_Z), DECK_Z)) for x in xs]
    pts = stb + [Vector((p.x, -p.y, p.z)) for p in reversed(stb[:-1])]
    verts, faces = [], []
    for i, p in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        t = (b - a).normalized()
        out = t.cross(Vector((0, 0, 1))).normalized()
        inn = p - out * 0.22
        verts += [p, p + Vector((0, 0, 1.6)), inn + Vector((0, 0, 1.6)), inn]
    for i in range(len(pts) - 1):
        a, b = 4 * i, 4 * (i + 1)
        faces.append([a, b, b + 1, a + 1])  # outer
        faces.append([a + 1, b + 1, b + 2, a + 2])  # top
        faces.append([a + 2, b + 2, b + 3, a + 3])  # inner
    faces.append([0, 1, 2, 3][::-1])
    last = 4 * (len(pts) - 1)
    faces.append([last, last + 1, last + 2, last + 3])
    emit_raw(verts, faces, "hull_upper")
    # bulwark capping rail
    for a, b in itertools.pairwise(pts):
        beam(
            "railing",
            a + Vector((0, 0, 1.62)) - (b - a).cross(Vector((0, 0, 1))).normalized() * 0.11,
            b + Vector((0, 0, 1.62)) - (b - a).cross(Vector((0, 0, 1))).normalized() * 0.11,
            0.12,
        )

    for side in (-1, 1):
        # rubbing strake just below the deck edge
        prev = None
        for x in [-89.5] + [-88 + 4 * i for i in range(40)] + [72]:
            p, nrm = hull_side_normal(x, 8.4, side)
            p = p + nrm * 0.12
            if prev is not None:
                cyl("hull_seam", prev, p, 0.17, 6)
            prev = p
        # plate seams on the parallel body (vertical butts and two horizontal lines)
        for x in range(-58, 46, 9):
            box("hull_seam", (x, side * 15.03, 5.0), (0.07, 0.04, 8.4))
        for z in (3.4, 6.6):
            box("hull_seam", (-6, side * 15.03, z), (106, 0.04, 0.07))
        # scuppers at the deck edge and rust streaks running down from them
        for x in range(-56, 44, 8):
            xr = x + RNG.uniform(-2, 2)
            SCUPPERS.append((xr, side))
            box("dark_steel", (xr, side * 15.04, 9.55), (0.35, 0.06, 0.18))
            ln = RNG.uniform(1.2, 3.6)
            box("rust", (xr, side * 15.05, 9.45 - ln / 2), (RNG.uniform(0.12, 0.3), 0.04, ln))
            if RNG.random() < 0.5:
                ln2 = ln * 0.6
                box("rust", (xr + 0.35, side * 15.05, 9.45 - ln2 / 2), (0.1, 0.04, ln2))
        # draft marks: small light blocks stacked every metre at bow and stern
        for xm in (-85.0, 81.5):
            for z in range(1, 8):
                p, rm = on_hull(xm, z, side, 0.06)
                box("draft_marks", p, (0.55, 0.06, 0.12), rm)
                p2, rm2 = on_hull(xm + 0.55, z + 0.3, side, 0.06)
                box("draft_marks", p2, (0.12, 0.06, 0.5), rm2)
        # hawse pocket (recess suggested by a dark plate) with the anchor inside
        p, rm = on_hull(80.5, 7.4, side, -0.12)
        box("hull_seam", p, (2.8, 0.4, 2.4), rm, 0.12)
        p, nrm = hull_side_normal(80.5, 7.4, side)
        a0 = p + nrm * 0.15
        cyl("dark_steel", a0 + Vector((0, 0, 0.9)), a0 - Vector((0, 0, 0.8)), 0.14, 6)
        for dx in (-0.55, 0.55):
            cyl(
                "dark_steel",
                a0 - Vector((0, 0, 0.8)),
                a0 + Vector((dx, 0, -0.3)) + nrm * 0.12,
                0.17,
                5,
                0.08,
            )
        box("dark_steel", a0 - Vector((0, 0, 0.85)), (1.0, 0.25, 0.22), rm)


def build_stern_gear():
    # skeg: a fin under the stern ahead of the propeller
    prof = [(-62, -5.95), (-84.3, -5.95), (-84.3, -4.6), (-82, -2.6), (-70, -3.6)]
    rings = [[(x, y, z) for x, z in prof] for y in (-0.45, 0.45)]
    loft(rings, lambda i, j: "hull_lower", "hull_lower", "hull_lower")
    # shaft boss and the propeller hub with cone
    cyl("hull_lower", (-83.5, 0, -3), (-85.6, 0, -3), 0.75, 12, 0.6)
    prop = Vector((-86.0, 0.0, -3.0))
    cyl("propeller", (-85.6, 0, -3), (-86.5, 0, -3), 0.6, 14)
    cyl("propeller", (-86.5, 0, -3), (-87.2, 0, -3), 0.6, 14, 0.15)
    # five twisted blades: pitch angle and chord vary along the radius
    pitch = 3.4
    for b in range(5):
        th0 = 2 * math.pi * b / 5
        rings = []
        for r in [0.5 + i * 0.22 for i in range(8)] + [2.2]:
            phi = math.atan(pitch / (2 * math.pi * r))
            chord = 1.25 * math.sin(math.pi * clamp((r - 0.2) / 2.1, 0.05, 0.98)) + 0.15
            th = th0 + 0.12 * (r - 0.5)  # slight skew
            rad = Vector((0, math.cos(th), math.sin(th)))
            tang = Vector((0, -math.sin(th), math.cos(th)))
            axial = Vector((-1, 0, 0))
            cdir = tang * math.cos(phi) + axial * math.sin(phi)
            ndir = -tang * math.sin(phi) + axial * math.cos(phi)
            t = 0.09 * (1.2 - r / 2.2) + 0.02
            sec = []
            cs = [-1, -0.6, -0.2, 0.2, 0.6, 1]
            for c in cs:
                sec.append((c, (1 - c * c) * t))
            for c in reversed(cs[1:-1]):
                sec.append((c, -(1 - c * c) * t))
            centre = prop + rad * r
            rings.append([centre + cdir * (c * chord / 2) + ndir * h for c, h in sec])
        loft(rings, lambda i, j: "propeller", "propeller", "propeller")
    # rudder: a symmetric foil hanging under the counter, with its stock
    rings = []
    for z in (-5.3, 1.2):
        chord = 2.3 if z < 0 else 2.4
        sec = []
        for k in range(12):
            a = 2 * math.pi * k / 12
            c = math.cos(a)
            sec.append((-87.4 - chord * (1 - c) / 2, 0.38 * math.sin(a) * (1.1 - (1 - c) / 2), z))
        rings.append(sec)
    loft(rings, lambda i, j: "hull_lower", "hull_lower", "hull_lower")
    # discharge outlet: starboard quarter (-y in Blender), just above the waterline
    p, nrm = hull_side_normal(-78.0, 1.2, -1)
    p_in, p_out = p - nrm * 0.3, p + nrm * 0.5
    cyl("outlet", p_in, p_out, 0.3, 12)
    cyl("outlet", p - nrm * 0.1, p + nrm * 0.12, 0.45, 12)
    for k in range(8):
        a = 2 * math.pi * k / 8
        off = Vector((math.cos(a) * 0.38, 0, math.sin(a) * 0.38))
        cyl("outlet", p + off + nrm * 0.1, p + off + nrm * 0.2, 0.05, 5)
    return p_out, prop


# ---------------------------------------------------------------- deck gear
def deck_y(x, inset):
    return half_width(x, DECK_Z) - inset


def clear_of_helideck(x, y):
    return not (y < 0 and (x - 45) ** 2 + (y + 9.8) ** 2 < 4.9**2)


def deck_strip(mat, x0, x1, y, w, h):
    """Long thin deck strip, broken around the helicopter winching circle."""
    spans = [(x0, x1)]
    if y < 0 and abs(y + 9.8) < 4.9:
        dx = math.sqrt(4.9**2 - (y + 9.8) ** 2) + 0.1
        spans = [(x0, 45 - dx), (45 + dx, x1)]
    for a, b in spans:
        box(mat, ((a + b) / 2, y, DECK_Z + h / 2), (b - a, w, h))


def winch(x, y, axis_y=True):
    zt = DECK_Z
    box("dark_steel", (x, y, zt + 0.15), (2.0, 3.0, 0.3) if axis_y else (3.0, 2.0, 0.3))
    d = Vector((0, 1, 0)) if axis_y else Vector((1, 0, 0))
    c = Vector((x, y, zt + 1.0))
    cyl("pipes", c - d * 1.0, c + d * 1.0, 0.45, 12)  # rope drum
    for s in (-1.05, 1.05):
        cyl("dark_steel", c + d * (s - 0.06), c + d * (s + 0.06), 0.75, 12)
    cyl("cranes", c + d * 1.15, c + d * 1.6, 0.4, 10)  # warping head
    box("dark_steel", tuple(c - d * 1.6 + Vector((0, 0, -0.2))), (0.6, 0.6, 1.0))  # gearbox


def bollard(x, y, along_x=True):
    zt = DECK_Z
    d = Vector((0.55, 0, 0)) if along_x else Vector((0, 0.55, 0))
    base = Vector((x, y, zt))
    box(
        "dark_steel",
        tuple(base + Vector((0, 0, 0.08))),
        (1.8, 0.9, 0.16) if along_x else (0.9, 1.8, 0.16),
    )
    for s in (-1, 1):
        p = base + d * s
        cyl("dark_steel", p, p + Vector((0, 0, 0.75)), 0.24, 10)
        cyl("dark_steel", p + Vector((0, 0, 0.75)), p + Vector((0, 0, 0.85)), 0.32, 10)


def fairlead(x, side):
    y = side * deck_y(x, 0.25)
    box("dark_steel", (x, y, DECK_Z + 0.45), (1.2, 0.35, 0.9), bevel=0.1)


def valve(p, axis=(0, 0, 1), r=0.35):
    p = Vector(p)
    a = Vector(axis).normalized()
    box("valves", tuple(p), (0.5, 0.5, 0.5))
    cyl("pipes", p, p + a * 0.7, 0.04, 4)
    torus("valves", p + a * 0.7, a, r, 0.04, 10, 4)
    beam("valves", p + a * 0.7 + Vector((r, 0, 0)), p + a * 0.7 - Vector((r, 0, 0)), 0.04)


def mushroom_vent(x, y, h=1.1):
    zt = DECK_Z
    cyl("superstructure", (x, y, zt), (x, y, zt + h), 0.22, 10)
    cyl("superstructure", (x, y, zt + h), (x, y, zt + h + 0.25), 0.45, 12, 0.2)


def fire_monitor(p):
    p = Vector(p)
    cyl("valves", p, p + Vector((0, 0, 1.3)), 0.12, 8)
    box("valves", tuple(p + Vector((0, 0, 1.4))), (0.35, 0.35, 0.3))
    cyl("valves", p + Vector((0, 0, 1.45)), p + Vector((0.9, 0, 1.8)), 0.08, 8, 0.05)


def hose_crane(x, y, aim, jib_len=12.0):
    zt = DECK_Z
    cyl("cranes", (x, y, zt), (x, y, zt + 6.5), 0.75, 14)
    cyl("cranes", (x, y, zt + 6.5), (x, y, zt + 6.9), 1.0, 14)
    box("cranes", (x, y, zt + 7.7), (2.4, 2.0, 1.6), bevel=0.2)
    box("glass", (x + 0.9 * aim[0], y + 0.9 * aim[1], zt + 7.9), (0.9, 0.9, 0.6))
    d = Vector((aim[0], aim[1], 0)).normalized()
    root = Vector((x, y, zt + 8.0)) + d * 0.6
    tip = root + d * jib_len * 0.92 + Vector((0, 0, jib_len * 0.38))
    # lattice-like jib: two chords joined by braces
    side = d.cross(Vector((0, 0, 1))) * 0.35
    for s in (-1, 1):
        cyl("cranes", root + side * s, tip + side * s, 0.14, 6)
    for k in range(6):
        a = root.lerp(tip, k / 6)
        b = root.lerp(tip, (k + 1) / 6)
        beam("cranes", a - side, b + side, 0.07)
    cyl("dark_steel", tip - side * 1.2, tip + side * 1.2, 0.25, 10)  # sheave
    hook_top = tip - Vector((0, 0, 7.0))
    cyl("dark_steel", tip, hook_top, 0.03, 4)  # wire
    box("cranes", tuple(hook_top), (0.4, 0.3, 0.6))
    torus("dark_steel", hook_top - Vector((0, 0, 0.55)), side, 0.2, 0.05, 8, 4)
    # luffing cylinder
    cyl(
        "pipes",
        Vector((x, y, zt + 6.9)) + d * 0.2,
        root.lerp(tip, 0.35) - Vector((0, 0, 0.2)),
        0.12,
        6,
    )


def build_deck():
    zt = DECK_Z
    # deck railings round the main deck (bow forward of x = 66 has a bulwark)
    for side in (-1, 1):
        xs = [-89.3] + [-88 + 2.0 * i for i in range(78)]
        pts = [(x, side * deck_y(x, 0.35), zt) for x in xs if x <= 66.5]
        # gap at the pilot boarding area (x -20 .. -16), see build_extras
        railing([p for p in pts if p[0] <= -20])
        railing([p for p in pts if p[0] >= -16])
    tw = deck_y(-89.3, 0.35)
    railing([(-89.3, -tw, zt), (-89.3, -2.6, zt)])  # transom rail, gap for the lifeboat
    railing([(-89.3, 2.6, zt), (-89.3, tw, zt)])

    # deck stiffener ribs and yellow walkway lines
    for y in (-11.0, -9.5, -7.5, 7.5, 9.5, 11.0):
        deck_strip("deck", -62, 64, y, 0.16, 0.14)
    for y in (-12.6, 12.6):
        deck_strip("deck_marking", -62, 64, y, 0.3, 0.09)
    # helicopter winching circle: yellow ring with a white inner ring
    for ro, ri, mat, h in ((4.9, 4.3, "deck_marking", 0.09), (2.0, 1.75, "draft_marks", 0.09)):
        verts, faces, refs = [], [], []
        segs = 40
        for i in range(segs):
            a = 2 * math.pi * i / segs
            cd = Vector((math.cos(a), math.sin(a), 0))
            c0 = Vector((45, -9.8, zt))
            for rr in (ro, ri):
                verts += [c0 + cd * rr, c0 + cd * rr + Vector((0, 0, h))]
        for i in range(segs):
            a, b = 4 * i, 4 * ((i + 1) % segs)
            faces.append([a + 1, b + 1, b + 3, a + 3])  # top
            faces.append([a, b, b + 1, a + 1])  # outer wall
            faces.append([a + 2, a + 3, b + 3, b + 2])  # inner wall
        # orientation refs: top faces look away from a point below, walls away from
        # the ring's centre line
        refs = []
        for i in range(segs):
            am = 2 * math.pi * (i + 0.5) / segs
            cm = Vector((45, -9.8, zt)) + Vector((math.cos(am), math.sin(am), 0)) * (ro + ri) / 2
            refs += [cm - Vector((0, 0, 1)), cm, cm]
        emit_raw(verts, faces, mat, refs)

    # raised centre catwalk on trestles, with its own railings
    x0, x1 = -64.0, 70.0
    for i in range(int((x1 - x0) / 6)):
        a = x0 + i * 6
        box("pipes", (a + 3, 0, zt + 2.6), (6.0, 1.4, 0.12))
        box("pipes", (a + 3, 0.7, zt + 2.68), (6.0, 0.06, 0.3))
        box("pipes", (a + 3, -0.7, zt + 2.68), (6.0, 0.06, 0.3))
    for i in range(int((x1 - x0) / 6) + 1):
        a = x0 + i * 6
        for y in (-0.55, 0.55):
            box("pipes", (a, y, zt + 1.27), (0.18, 0.18, 2.54))
        box("pipes", (a, 0, zt + 2.45), (0.2, 1.4, 0.18))
        beam("pipes", (a, -0.55, zt + 0.2), (a, 0.55, zt + 2.3), 0.08)
    for y in (-0.7, 0.7):
        railing([(x, y, zt + 2.66) for x in range(int(x0), int(x1) + 1, 2)], 1.0, 2, 2.0)

    # cargo pipe network: six parallel lines plus a large vapour return line
    lines = [(-1.9, 0.26), (-2.7, 0.26), (-3.5, 0.26), (1.9, 0.26), (2.7, 0.26), (3.5, 0.26)]
    loops = (-30.0, 30.0)
    zp = zt + 0.75
    for y, r in lines:
        xs = [-62.0]
        for xl in loops:
            xs += [xl - 1.0, xl + 1.0]
        xs.append(70.0)
        for k in range(0, len(xs), 2):
            cyl("pipes", (xs[k], y, zp), (xs[k + 1], y, zp), r, 10)
        for xl in loops:  # expansion loops rise up and over
            top = zp + 1.4 + 0.25 * (abs(y) - 1.9)
            cyl("pipes", (xl - 1, y, zp - r), (xl - 1, y, top + r), r, 10)
            cyl("pipes", (xl + 1, y, zp - r), (xl + 1, y, top + r), r, 10)
            cyl("pipes", (xl - 1 - r, y, top), (xl + 1 + r, y, top), r, 10)
        for xf in range(-58, 70, 8):
            if all(abs(xf - xl) > 2 for xl in loops):
                cyl("pipes", (xf - 0.08, y, zp), (xf + 0.08, y, zp), r * 1.55, 10)  # flange
        for xs_ in range(-60, 70, 6):
            if all(abs(xs_ - xl) > 2 for xl in loops):
                box("dark_steel", (xs_, y, zt + 0.25), (0.25, 0.7, 0.5))  # pipe support
        for xv in (-50.0, -12.0, 14.0, 50.0):
            valve((xv, y, zp + 0.3), r=0.3)
        cyl("pipes", (70.0, y, zp), (70.4, y, zp), r * 1.6, 10)  # blind flange
    cyl("pipes", (-62, -4.6, zt + 0.95), (68, -4.6, zt + 0.95), 0.45, 12)
    for xs_ in range(-60, 68, 6):
        box("dark_steel", (xs_, -4.6, zt + 0.25), (0.3, 1.0, 0.5))
    cyl("pipes", (-62, 4.6, zt + 0.7), (68, 4.6, zt + 0.7), 0.2, 8)  # inert gas line

    # midship cargo manifold: transverse risers, valves, reducers and drip trays
    box("dark_steel", (0, 0, zt + 0.12), (8.0, 24.0, 0.24))
    for side in (-1, 1):
        yt = side * 12.6
        box("dark_steel", (0, yt, zt + 0.12), (8.0, 2.6, 0.24))  # drip tray floor
        for dy in (-1.3, 1.3):
            box("dark_steel", (0, yt + dy, zt + 0.35), (8.0, 0.08, 0.5))
        for dx in (-4.0, 4.0):
            box("dark_steel", (dx, yt, zt + 0.35), (0.08, 2.6, 0.5))
    for x in (-2.7, -0.9, 0.9, 2.7):
        cyl("pipes", (x, -12.4, zt + 1.4), (x, 12.4, zt + 1.4), 0.3, 12)
        for side in (-1, 1):
            y0 = side * 12.4
            cyl(
                "pipes", (x, y0, zt + 1.4), (x, y0 + side * 0.6, zt + 1.4), 0.3, 12, 0.45
            )  # reducer
            cyl("pipes", (x, y0 + side * 0.6, zt + 1.4), (x, y0 + side * 0.75, zt + 1.4), 0.62, 12)
            valve((x, side * 10.2, zt + 1.4), r=0.35)
            cyl("dark_steel", (x, side * 11.2, zt + 0.24), (x, side * 11.2, zt + 1.1), 0.1, 6)
        for yl, _ in lines:
            cyl("pipes", (x, yl, zp), (x, yl, zt + 1.4), 0.18, 8)
    railing(rect_pts(-4.4, 4.4, -14.2, -11.0, zt + 0.24, closed=False)[1:3], 1.0, 2)
    for side in (-1, 1):
        fire_monitor((-5.5, side * 9.0, zt))
        fire_monitor((5.5, side * 9.0, zt))

    # tank hatches, butterworth plates and P/V vent masts for six tank pairs
    for x in (-54, -38, -21, 21, 38, 55):
        for side in (-1, 1):
            y = side * 6.5
            cyl("deck", (x, y, zt), (x, y, zt + 0.55), 0.75, 16)
            cyl("pipes", (x, y, zt + 0.55), (x, y, zt + 0.7), 0.82, 16)
            box("dark_steel", (x - 0.85, y, zt + 0.6), (0.3, 0.6, 0.25))  # hinge
            for k in range(6):
                a = 2 * math.pi * k / 6
                box(
                    "dark_steel",
                    (x + math.cos(a) * 0.82, y + math.sin(a) * 0.82, zt + 0.6),
                    (0.12, 0.12, 0.3),
                )
            cyl("pipes", (x + 3.5, y, zt), (x + 3.5, y, zt + 0.25), 0.4, 10)
            vx, vy = x - 3.0, side * 8.3
            cyl("pipes", (vx, vy, zt), (vx, vy, zt + 3.6), 0.15, 8)
            cyl("pipes", (vx, vy, zt + 3.6), (vx, vy, zt + 4.1), 0.32, 10)
            cyl("dark_steel", (vx, vy, zt + 4.1), (vx, vy, zt + 4.3), 0.4, 10, 0.1)
            cyl("pipes", (vx, vy, zt + 1.2), (vx + 0.9, vy, zt + 1.2), 0.1, 6)
    # two hose-handling cranes amidships
    hose_crane(-8.0, 9.0, (1, -0.45))
    hose_crane(8.0, -9.0, (-1, 0.45))

    # forecastle: windlasses with chain to the hawse pipes, mooring winch, foremast
    for side in (-1, 1):
        y = side * 3.2
        box("dark_steel", (77, y, zt + 0.3), (3.0, 2.0, 0.6), bevel=0.1)
        cyl("dark_steel", (77, y - 1.0, zt + 1.1), (77, y + 1.0, zt + 1.1), 0.7, 14)  # gypsy
        cyl("pipes", (77, y + side * 1.0, zt + 1.1), (77, y + side * 1.9, zt + 1.1), 0.45, 12)
        cyl("dark_steel", (75.3, y, zt + 0.6), (75.3, y, zt + 1.4), 0.4, 10)  # brake
        hx, hy = 80.2, side * (deck_y(80.2, 1.0))
        a = Vector((77, y, zt + 1.5))
        b = Vector((hx, hy, zt + 0.15))
        cyl("dark_steel", (hx, hy, zt), (hx, hy, zt + 0.35), 0.5, 12)  # hawse pipe lip
        nl = 16
        for k in range(nl):
            p = a.lerp(b, (k + 0.5) / nl)
            p.z = max(p.z, zt + 0.12)
            torus(
                "dark_steel",
                p,
                (0, 0, 1) if k % 2 else (b - a).cross(Vector((0, 0, 1))),
                0.15,
                0.05,
                6,
                4,
            )
        cyl("dark_steel", (73, y, zt), (73, y, zt + 0.5), 0.35, 8)  # chain pipe
        winch(70.5, side * 5.8)
        bollard(64.0, side * deck_y(64, 1.4))
        bollard(74.0, side * deck_y(74, 1.3))
        fairlead(66.5, side)
        mushroom_vent(68.0, side * 2.0)
    cyl("superstructure", (84, 0, zt), (84, 0, zt + 10.5), 0.28, 10, 0.18)
    box("superstructure", (84, 0, zt + 8.0), (0.3, 2.2, 0.2))
    box("lamp", (84, 0, zt + 10.65), (0.35, 0.35, 0.35))
    LIGHTS.append((Vector((84, 0, zt + 10.65)), (1, 1, 1)))
    box("superstructure", (84.5, 0, zt + 5.0), (0.8, 1.2, 0.1))  # lookout platform
    fire_monitor((60.0, 0, zt + 2.66))

    # main-deck mooring gear midships and near the house
    for side in (-1, 1):
        for x in (-40.0, 30.0):
            bollard(x, side * deck_y(x, 1.4))
        for x in (-44.0, 35.0):
            fairlead(x, side)
        winch(-62.0, side * 11.5, axis_y=False)
        fire_monitor((-63.5, side * 6.0, zt))
        mushroom_vent(-63.5, side * 8.5)

    # aft mooring deck behind the house
    for side in (-1, 1):
        winch(-87.0, side * 6.8)
        bollard(-88.6, side * 9.0, along_x=False)
        bollard(-84.0, side * deck_y(-84, 1.3))
        fairlead(-86.0, side)
        mushroom_vent(-84.2, side * 4.2, 1.3)
        box("dark_steel", (-89.6, side * 4.0, zt + 0.5), (0.4, 1.2, 0.8), bevel=0.08)  # stern chock
    box("lamp", (-90.05, 0, zt + 2.0), (0.12, 0.4, 0.3))
    LIGHTS.append((Vector((-90.2, 0, zt + 2.0)), (1, 1, 1)))


# ---------------------------------------------------------------- superstructure
def windows_on_face(x_or_y, axis, span0, span1, zc, pitch, w=1.3, h=1.0, skip=(), sign=1):
    """Framed windows along one face. axis 'x' means the face is normal to x; sign is
    the direction the face looks along that axis."""
    n = int((span1 - span0) / pitch)
    start = (span0 + span1) / 2 - (n - 1) * pitch / 2
    for i in range(n):
        s = start + i * pitch
        if any(a <= s <= b for a, b in skip):
            continue
        if axis == "x":
            box("window_frame", (x_or_y + sign * 0.04, s, zc), (0.08, w + 0.24, h + 0.24))
            box("glass", (x_or_y + sign * 0.09, s, zc), (0.06, w, h))
        else:
            box("window_frame", (s, x_or_y + sign * 0.04, zc), (w + 0.24, 0.08, h + 0.24))
            box("glass", (s, x_or_y + sign * 0.09, zc), (w, 0.06, h))


def build_accommodation():
    for k, (x0, x1, hw) in enumerate(TIERS):
        z0 = tier_z(k)
        cx, lx = (x0 + x1) / 2, x1 - x0
        box("superstructure", (cx, 0, z0 + TIER_H / 2), (lx, 2 * hw, TIER_H), bevel=0.12)
        # deck plate overhang that also forms a walkway round the next tier
        ov = 0.8
        box("superstructure", (cx, 0, z0 + TIER_H), (lx + 2 * ov, 2 * hw + 2 * ov, 0.18))
        zc = z0 + 1.5
        if k < 4:
            windows_on_face(x1, "x", -hw + 1, hw - 1, zc, 2.3)
            for side in (-1, 1):
                windows_on_face(side * hw, "y", x0 + 2.4, x1 - 0.6, zc, 2.4, sign=side)
                # door near the aft corner of each side
                box("doors", (x0 + 1.2, side * (hw + 0.04), z0 + 1.05), (0.95, 0.08, 2.0))
                box("window_frame", (x0 + 1.2, side * (hw + 0.07), z0 + 2.15), (1.1, 0.06, 0.12))
            windows_on_face(
                x0, "x", -hw + 3, hw - 3, zc, 3.0, 1.0, 0.8, skip=((-4.2, 4.2),), sign=-1
            )
            box("doors", (x0 - 0.04, 5.5, z0 + 1.05), (0.08, 0.95, 2.0))
            box("doors", (x0 - 0.04, -5.5, z0 + 1.05), (0.08, 0.95, 2.0))
        else:
            # wraparound bridge windows: continuous glass with mullions and a visor
            box("glass", (x1 + 0.05, 0, zc + 0.1), (0.08, 2 * hw - 0.4, 1.35))
            for side in (-1, 1):
                box("glass", (x1 - 2.6, side * (hw + 0.05), zc + 0.1), (4.6, 0.08, 1.35))
                box("glass", (x0 + 2.5, side * (hw + 0.05), zc + 0.1), (3.0, 0.08, 1.0))
                box("doors", (x1 - 6.0, side * (hw + 0.04), z0 + 1.05), (0.95, 0.08, 2.0))
            for i in range(19):
                y = -hw + 0.2 + i * (2 * hw - 0.4) / 18
                box("window_frame", (x1 + 0.1, y, zc + 0.1), (0.06, 0.1, 1.4))
            for side in (-1, 1):
                for i in range(5):
                    box(
                        "window_frame",
                        (x1 - 4.9 + i * 1.15, side * (hw + 0.1), zc + 0.1),
                        (0.1, 0.06, 1.4),
                    )
            box("superstructure", (x1 + 0.45, 0, z0 + 2.45), (0.9, 2 * hw + 0.4, 0.1))  # visor
        # walkway railing round the plate edge (bridge roof = monkey island)
        e = ov - 0.12
        if k == 3:  # leave the sides forward open where the bridge wings join
            zr = z0 + TIER_H + 0.09
            for sd in (-1, 1):
                railing(
                    [(-71, sd * (hw + e), zr), (x0 - e, sd * (hw + e), zr), (x0 - e, sd * 3.8, zr)]
                )
        elif k == 2:  # aft rail is broken where the funnel casing passes through
            zr = z0 + TIER_H + 0.09
            railing(
                [
                    (x0 - e, -3.8, zr),
                    (x0 - e, -hw - e, zr),
                    (x1 + e, -hw - e, zr),
                    (x1 + e, hw + e, zr),
                    (x0 - e, hw + e, zr),
                    (x0 - e, 3.8, zr),
                ],
                1.0,
                3,
                1.6,
            )
        else:
            railing(rect_pts(x0 - e, x1 + e, -hw - e, hw + e, z0 + TIER_H + 0.09), 1.0, 3, 1.6)

    # external stairs: aft deck to the first walkway, and between the upper walkways
    def stair(p0, p1, width=0.8):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        side = d.cross(Vector((0, 0, 1))).normalized() * width / 2
        for s in (-1, 1):
            beam("railing", p0 + side * s, p1 + side * s, 0.12)
            beam(
                "railing",
                p0 + side * s + Vector((0, 0, 1.0)),
                p1 + side * s + Vector((0, 0, 1.0)),
                0.05,
            )
            cyl("railing", p0 + side * s, p0 + side * s + Vector((0, 0, 1.0)), 0.035, 5)
            cyl("railing", p1 + side * s, p1 + side * s + Vector((0, 0, 1.0)), 0.035, 5)
        nsteps = int(d.z / 0.22)
        for i in range(1, nsteps):
            c = p0.lerp(p1, i / nsteps)
            beam("window_frame", c - side, c + side, 0.08)

    for side in (-1, 1):
        stair((-86.2, side * 4.6, DECK_Z), (-83.0, side * 4.6, tier_z(1) + 0.09))
        for k in (1, 2):
            x0, _, hw = TIERS[k + 1]
            ywalk = side * (TIERS[k + 1][2] + 0.45)
            stair(
                (x0 + 6.5, ywalk, tier_z(k + 1) + 0.09),
                (x0 + 3.0, ywalk, tier_z(k + 2) + 0.09),
                0.7,
            )

    # bridge wings: open platforms to full beam on braces, with screens and repeaters
    zb = tier_z(4)
    for side in (-1, 1):
        y0, y1 = 10.3, 15.3
        box("superstructure", (-67.8, side * (y0 + y1) / 2, zb + 0.09), (4.6, y1 - y0, 0.18))
        box(
            "superstructure", (-65.6, side * (y0 + y1) / 2, zb + 0.65), (0.15, y1 - y0, 1.1)
        )  # screen
        box("superstructure", (-67.8, side * (y1 - 0.08), zb + 0.65), (4.6, 0.15, 1.1))
        railing([(-70.1, side * y0, zb + 0.18), (-70.1, side * (y1 - 0.15), zb + 0.18)], 1.0, 3)
        for xb in (-69.8, -65.9):
            beam(
                "superstructure",
                (xb, side * 9.55, tier_z(3) + 0.6),
                (xb, side * 14.9, zb - 0.05),
                0.22,
            )
        box("window_frame", (-66.4, side * 14.0, zb + 1.35), (0.5, 0.5, 0.35))  # repeater
        cyl(
            "window_frame", (-66.4, side * 14.0, zb + 0.18), (-66.4, side * 14.0, zb + 1.2), 0.08, 6
        )
        # navigation side light box at the wing tip (red to port = +y, green to starboard)
        box("dark_steel", (-66.4, side * 15.25, zb + 1.5), (0.6, 0.12, 0.5))
        box("lamp", (-66.2, side * 15.33, zb + 1.5), (0.25, 0.06, 0.25))
        LIGHTS.append(
            (Vector((-66.2, side * 15.4, zb + 1.5)), (1, 0.1, 0.1) if side > 0 else (0.1, 1, 0.2))
        )
        # searchlight on the wing
        cyl("dark_steel", (-67.0, side * 12.0, zb + 1.2), (-67.0, side * 12.0, zb + 1.5), 0.15, 6)
        cyl(
            "superstructure",
            (-67.3, side * 12.0, zb + 1.7),
            (-66.6, side * 12.0, zb + 1.7),
            0.25,
            12,
        )
        box("lamp", (-66.55, side * 12.0, zb + 1.7), (0.04, 0.36, 0.36))

    # monkey island: radar mast, second radar, antennas, satcom domes
    top = tier_z(5) + 0.09
    cyl("superstructure", (-70, 0, top), (-70, 0, 31.0), 0.38, 12, 0.24)
    box("superstructure", (-70, 0, 28.6), (1.6, 3.4, 0.12))  # platform
    railing(rect_pts(-70.8, -69.2, -1.7, 1.7, 28.66), 0.8, 2, 1.0)
    beam("superstructure", (-70, -4.2, 29.8), (-70, 4.2, 29.8), 0.2)  # yard
    for side in (-1, 1):
        beam("superstructure", (-70, 0, 27.4), (-70, side * 3.0, 29.7), 0.1)
        cyl("dark_steel", (-70, side * 4.0, 29.8), (-70, side * 4.0, 29.0), 0.02, 4)
    box("dark_steel", (-69.6, 0, 30.3), (0.4, 0.4, 0.3))  # masthead light bracket
    box("lamp", (-69.35, 0, 30.3), (0.12, 0.22, 0.22))
    LIGHTS.append((Vector((-69.3, 0, 30.3)), (1, 1, 1)))
    cyl("dark_steel", (-70, 0, 31.0), (-70, 0, 31.5), 0.3, 10)  # scanner gearbox
    # the rotating scanner bar is its own part so the page can spin it
    box("radar_bar", tuple(RADAR_PIVOT), (0.45, 6.4, 0.32), bevel=0.08)
    cyl("radar_bar", RADAR_PIVOT - Vector((0, 0, 0.3)), RADAR_PIVOT - Vector((0, 0, 0.12)), 0.2, 8)
    # second (static) radar forward on the bridge roof
    cyl("superstructure", (-67.3, 0, top), (-67.3, 0, top + 1.8), 0.25, 10)
    box("dark_steel", (-67.3, 0, top + 2.0), (0.4, 4.2, 0.3), bevel=0.06)
    for side in (-1, 1):
        cyl("superstructure", (-73.5, side * 3.5, top), (-73.5, side * 3.5, top + 1.3), 0.2, 8)
        ellipsoid("superstructure", (-73.5, side * 3.5, top + 1.9), (0.8, 0.8, 0.8))
        cyl("dark_steel", (-74.5, side * 7.0, top), (-74.5, side * 7.0, top + 5.0), 0.04, 4)  # whip
        cyl("dark_steel", (-72.0, side * 8.5, top), (-72.0, side * 8.5, top + 3.0), 0.03, 4)
        cyl("superstructure", (-71.8, side * 5.6, top), (-71.8, side * 5.6, top + 0.5), 0.08, 6)
        ellipsoid("superstructure", (-71.8, side * 5.6, top + 0.65), (0.22, 0.22, 0.22), u=10, v=6)
    box("superstructure", (-75.0, 0, top + 0.6), (0.8, 2.0, 1.2))  # antenna junction box

    # funnel: lofted rounded casing raked aft, blue band with a white ring logo, dark top
    zf0, zf1 = tier_z(2), 33.0
    zs = [zf0, 20.0, 24.0, 27.6, 27.6, 30.0, 30.0, 32.4, 32.4, zf1]
    rings = []
    for z in zs:
        t = (z - zf0) / (zf1 - zf0)
        cxf = -79.4 - 1.5 * t
        a, b = 3.0 - 0.35 * t, 3.4 - 0.4 * t
        ring = []
        for i in range(28):
            ang = 2 * math.pi * i / 28
            c, s = math.cos(ang), math.sin(ang)
            ring.append(
                (cxf + a * math.copysign(abs(c) ** 0.5, c), b * math.copysign(abs(s) ** 0.5, s), z)
            )
        rings.append(ring)

    def funnel_mat(i, j):
        if zs[i] >= 32.4:
            return "dark_steel"
        if zs[i] >= 27.6 and zs[i + 1] <= 30.0:
            return "funnel_band"
        return "superstructure"

    loft(rings, funnel_mat, None, "dark_steel")
    for side in (-1, 1):
        t = (28.8 - zf0) / (zf1 - zf0)
        yb = side * (3.4 - 0.4 * t + 0.03)
        torus("superstructure", (-79.4 - 1.5 * t, yb, 28.8), (0, 1, 0), 0.75, 0.13, 16, 4)
        box("superstructure", (-79.4 - 1.5 * t, yb, 28.8), (0.25, 0.08, 1.2))
    for y, r in ((-1.2, 0.5), (1.2, 0.5), (0.0, 0.35)):
        cyl("dark_steel", (-80.9, y, 32.4), (-81.0, y, 35.2 - 0.5 * abs(y)), r, 12)
        cyl(
            "dark_steel",
            (-81.0, y, 35.2 - 0.5 * abs(y)),
            (-81.0, y, 35.4 - 0.5 * abs(y)),
            r + 0.08,
            12,
        )
    box("superstructure", (-80.9, 0, 32.6), (0.15, 4.6, 0.15))  # exhaust stay
    # engine-room vent housings with louvres beside the funnel
    for side in (-1, 1):
        cx, cy, cz = -78.5, side * 6.0, tier_z(4) + 0.89
        box("superstructure", (cx, cy, cz), (3.0, 1.8, 1.6), bevel=0.1)
        for i in range(6):
            box("dark_steel", (cx - 1.0 + i * 0.4, cy + side * 0.92, cz), (0.08, 0.05, 1.2))
        cyl(
            "superstructure",
            (-81.5, side * 5.0, tier_z(2) + 0.09),
            (-81.5, side * 5.0, tier_z(2) + 1.3),
            0.3,
            10,
        )
        cyl(
            "superstructure",
            (-81.5, side * 5.0, tier_z(2) + 1.3),
            (-81.5, side * 5.0, tier_z(2) + 1.6),
            0.55,
            12,
            0.25,
        )

    # life rafts in canisters on cradles along the second walkway
    for side in (-1, 1):
        for x in (-79.5, -77.6, -75.7):
            y = side * 10.6
            z = tier_z(2) + 0.09
            box("dark_steel", (x, y, z + 0.12), (1.5, 0.8, 0.24))
            cyl("superstructure", (x - 0.7, y, z + 0.62), (x + 0.7, y, z + 0.62), 0.38, 12)
            for dx in (-0.4, 0.4):
                box("dark_steel", (x + dx, y, z + 0.62), (0.08, 0.82, 0.82))

    # provisions crane on the starboard front corner of the first walkway
    pc = Vector((-66.6, -11.4, tier_z(1) + 0.09))
    cyl("cranes", pc, pc + Vector((0, 0, 2.6)), 0.3, 10)
    box("cranes", tuple(pc + Vector((0, 0, 2.8))), (0.8, 0.8, 0.5))
    jt = pc + Vector((5.0, -1.5, 4.6))
    cyl("cranes", pc + Vector((0, 0, 2.9)), jt, 0.16, 6)
    cyl("dark_steel", jt, jt - Vector((0, 0, 3.5)), 0.02, 4)
    box("cranes", tuple(jt - Vector((0, 0, 3.6))), (0.25, 0.25, 0.3))
    fire_monitor((-65.6, 8.0, tier_z(1) + 0.09))
    fire_monitor((-65.6, -8.0, tier_z(1) + 0.09))

    # free-fall lifeboat on a stern ramp under an A-frame davit
    ang = math.radians(-22)
    rot = (0, ang, 0)
    ellipsoid("lifeboat", (-86.3, 0, 15.4), (3.4, 1.45, 1.2), rot, 20, 12)
    ellipsoid("lifeboat", (-86.0, 0, 16.1), (2.7, 1.25, 0.8), rot, 16, 10)
    rm = Euler(rot).to_matrix()
    for i in range(4):
        c = Vector((-86.0, 0, 16.0)) + rm @ Vector((-1.6 + i * 1.1, 0, 0.35))
        box("glass", tuple(c + Vector((0, 1.06, 0))), (0.5, 0.06, 0.25), rot)
        box("glass", tuple(c + Vector((0, -1.06, 0))), (0.5, 0.06, 0.25), rot)
    box(
        "superstructure",
        tuple(Vector((-86.3, 0, 15.4)) + rm @ Vector((0, 0, 0.1))),
        (6.8, 2.95, 0.12),
        rot,
    )
    for y in (-1.8, 1.8):
        box("superstructure", (-86.3, y, 14.1), (8.0, 0.35, 0.4), rot)
        box("superstructure", (-83.4, y, 12.4), (0.4, 0.4, 4.8))
        box("superstructure", (-88.8, y, 11.0), (0.4, 0.4, 2.0))
        beam("superstructure", (-88.8, y, 10.0), (-83.4, y, 14.4), 0.2)
        # davit A-frame legs and top beam
        beam("cranes", (-88.6, y * 1.25, 10.0), (-86.5, y * 0.9, 19.2), 0.3)
        beam("cranes", (-84.0, y * 1.25, tier_z(1) + 0.09), (-86.5, y * 0.9, 19.2), 0.3)
    beam("cranes", (-86.5, -1.8, 19.2), (-86.5, 1.8, 19.2), 0.35)
    cyl("dark_steel", (-86.5, 0, 19.0), (-86.5, 0, 17.2), 0.03, 4)
    box("cranes", (-86.5, 0, 17.05), (0.5, 0.4, 0.3))
    LIGHTS.append((Vector((-82.3, 0, 13.5)), (1, 1, 1)))  # stern light on the house aft face
    box("lamp", (-82.05, 0, 13.5), (0.1, 0.35, 0.3))


# ---------------------------------------------------------------- extra deck details
def build_extras():
    zt = DECK_Z
    # pilot ladder hanging from the gap in the starboard rail, with stanchions either side
    xl = -18.0
    for dx in (-2.0, 2.0):
        y = -deck_y(xl + dx, 0.35)
        cyl("railing", (xl + dx, y, zt), (xl + dx, y, zt + 1.2), 0.05, 6)
    for dx in (-0.3, 0.3):
        beam("rope", (xl + dx, -15.12, zt + 0.3), (xl + dx, -15.12, 2.0), 0.04)
    for i in range(int((zt + 0.1 - 2.0) / 0.33)):
        z = 2.0 + i * 0.33
        box("doors", (xl, -15.16, z), (0.6, 0.12, 0.05))
    # cargo hose saddles on the manifold drip trays, one per riser
    for side in (-1, 1):
        for x in (-2.7, -0.9, 0.9, 2.7):
            box("dark_steel", (x, side * 13.4, zt + 0.55), (0.7, 0.5, 0.18))
            for dx in (-0.3, 0.3):
                box("dark_steel", (x + dx, side * 13.4, zt + 0.3), (0.08, 0.4, 0.4))
    # deck lighting masts with floodlight heads, along the catwalk
    for x in (-46.0, -16.0, 16.0, 46.0):
        for side in (-1, 1):
            y = side * 1.4
            cyl("pipes", (x, y, zt), (x, y, zt + 7.0), 0.11, 8)
            box("dark_steel", (x, y + side * 0.25, zt + 7.1), (0.6, 0.35, 0.3))
            box("lamp", (x, y + side * 0.43, zt + 7.05), (0.45, 0.04, 0.2))
    # accommodation gangway stowed on the starboard deck forward of the house
    gx0, gx1, gy = -60.0, -48.0, -11.6
    for dy in (-0.45, 0.45):
        box("railing", ((gx0 + gx1) / 2, gy + dy, zt + 0.55), (gx1 - gx0, 0.1, 0.25))
        box("railing", ((gx0 + gx1) / 2, gy + dy, zt + 1.35), (gx1 - gx0, 0.05, 0.05))
        for k in range(7):
            x = gx0 + 0.3 + k * (gx1 - gx0 - 0.6) / 6
            box("railing", (x, gy + dy, zt + 0.95), (0.05, 0.05, 0.8))
    for k in range(30):
        box("window_frame", (gx0 + 0.2 + k * 0.4, gy, zt + 0.5), (0.12, 0.9, 0.04))
    for x in (gx0 + 1, gx1 - 1):
        box("dark_steel", (x, gy, zt + 0.2), (0.4, 1.2, 0.4))
    # name-board plates on the bow and the transom (left blank)
    for side in (-1, 1):
        p, rm = on_hull(72.0, 8.6, side, 0.06)
        box("hull_seam", p, (8.0, 0.08, 1.1), rm)
    box("hull_seam", (-90.05, 0, 7.6), (0.08, 9.0, 1.1))
    # mooring lines coiled on the winch drums (same drum positions as winch())
    for wx, wy, axis_y in [(70.5, 5.8, True), (-62.0, 11.5, False), (-87.0, 6.8, True)]:
        for side in (-1, 1):
            c = Vector((wx, side * wy, zt + 1.0))
            d = Vector((0, 1, 0)) if axis_y else Vector((1, 0, 0))
            for k in range(9):
                torus("rope", c + d * (-0.85 + k * 0.21), d, 0.56, 0.1, 12, 4)


# ---------------------------------------------------------------- build objects
def make_materials():
    """Preview materials: base colour multiplied by the baked "col" attribute, which
    is what the page does with the exported per-vertex colours."""
    mats = {}
    for name, (col, rough, metal, emi) in MATERIALS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        p = nt.nodes["Principled BSDF"]
        attr = nt.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "col"
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = [srgb_to_linear(c) for c in col]
        nt.links.new(attr.outputs["Color"], mul.inputs[0])
        nt.links.new(mul.outputs["Vector"], p.inputs["Base Color"])
        p.inputs["Roughness"].default_value = rough
        p.inputs["Metallic"].default_value = metal
        if any(emi):
            p.inputs["Emission Color"].default_value = (*[srgb_to_linear(c) for c in emi], 1)
            p.inputs["Emission Strength"].default_value = 3.0
        mats[name] = m
    return mats


def tessellate(acc, max_len):
    """Cut every quad whose edges exceed max_len into a bilinear grid. Edge points are
    cached per (edge, cut count) so neighbouring quads that cut a shared edge the same
    way share its vertices (no cracks on smooth surfaces)."""
    v = acc["v"]
    cache = {}

    def add(p):
        v.append(tuple(p))
        return len(v) - 1

    def edge_pts(a, b, n):
        if (a, b, n) in cache:
            return cache[(a, b, n)]
        if (b, a, n) in cache:
            return cache[(b, a, n)][::-1]
        pa, pb = Vector(v[a]), Vector(v[b])
        pts = [a] + [add(pa.lerp(pb, i / n)) for i in range(1, n)] + [b]
        cache[(a, b, n)] = pts
        return pts

    def ln(i, j):
        return (Vector(v[i]) - Vector(v[j])).length

    out = []
    for f in acc["f"]:
        if len(f) != 4:
            out.append(f)
            continue
        a, b, c, d = f
        nu = max(1, math.ceil(max(ln(a, b), ln(d, c)) / max_len))
        nv = max(1, math.ceil(max(ln(b, c), ln(a, d)) / max_len))
        if nu == 1 and nv == 1:
            out.append(f)
            continue
        pa, pb, pc, pd = (Vector(v[i]) for i in f)
        g = [[None] * (nv + 1) for _ in range(nu + 1)]
        e0, e1 = edge_pts(a, b, nu), edge_pts(d, c, nu)
        e2, e3 = edge_pts(a, d, nv), edge_pts(b, c, nv)
        for i in range(nu + 1):
            g[i][0], g[i][nv] = e0[i], e1[i]
        for j in range(nv + 1):
            g[0][j], g[nu][j] = e2[j], e3[j]
        for i in range(1, nu):
            for j in range(1, nv):
                u, w = i / nu, j / nv
                g[i][j] = add(pa.lerp(pb, u).lerp(pd.lerp(pc, u), w))
        for i in range(nu):
            for j in range(nv):
                out.append([g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]])
    acc["f"] = out


def build_objects():
    """One mesh object per material, vertices split at sharp edges (35 degrees) so the
    exported vertex list already carries the hard edges."""
    mats = make_materials()
    for name, acc in ACC.items():
        if name in TESSELLATE:
            tessellate(acc, TESSELLATE[name])
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in acc["v"]], [], acc["f"])
        me.validate()
        bm = bmesh.new()
        bm.from_mesh(me)
        sharp = [e for e in bm.edges if e.calc_face_angle(0.0) > math.radians(35)]
        bmesh.ops.split_edges(bm, edges=sharp)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mats[name])
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)


# ---------------------------------------------------------------- baked shading
def hemisphere_dirs(n):
    """Fixed cosine-weighted directions around +Z (golden-angle spiral). The same set
    is used at every vertex so neighbouring vertices get coherent, noise-free AO."""
    dirs = []
    for i in range(n):
        r = math.sqrt((i + 0.5) / n)
        a = i * 2.399963
        dirs.append(Vector((r * math.cos(a), r * math.sin(a), math.sqrt(max(0.0, 1 - r * r)))))
    return dirs


def bake_ao(objs):
    """Ambient occlusion per vertex by ray casting against the whole ship: AO_RAYS rays
    over the normal's hemisphere, a hit at distance d occludes by (1 - d / AO_DIST)."""
    verts, tris = [], []
    for obj in objs:
        me = obj.data
        me.calc_loop_triangles()
        off = len(verts)
        verts.extend(v.co.copy() for v in me.vertices)
        tris.extend([off + i for i in t.vertices] for t in me.loop_triangles)
    tree = BVHTree.FromPolygons(verts, tris, all_triangles=True)
    dirs = hemisphere_dirs(AO_RAYS)
    result = {}
    for obj in objs:
        aos = []
        for v in obj.data.vertices:
            nrm = v.normal
            if nrm.length < 0.5:
                aos.append(1.0)
                continue
            t = nrm.cross(Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else Vector((1, 0, 0)))
            t.normalize()
            b = nrm.cross(t)
            org = v.co + nrm * 0.03
            occ = 0.0
            for d in dirs:
                hit = tree.ray_cast(org, t * d.x + b * d.y + nrm * d.z, AO_DIST)
                if hit[0] is not None:
                    occ += 1.0 - hit[3] / AO_DIST
            aos.append(1.0 - occ / len(dirs))
        result[obj.name] = aos
    return result


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3 - 2 * t)


def fbm(p, s):
    """Two-octave Perlin noise, roughly -1..1."""
    return 0.65 * noise.noise(p * s) + 0.35 * noise.noise(p * (s * 2.3) + Vector((7.1, 3.3, 1.7)))


def plate_shift(x, z, side):
    """Value shift of a few percent per hull plate (about 9 m x 3.2 m)."""
    ix, iz = math.floor((x + 90) / 9.0), math.floor((z + 6) / 3.2)
    h = ((ix * 73856093) ^ (iz * 19349663) ^ ((side + 2) * 83492791)) & 0xFFFF
    return (h / 65535.0 - 0.5) * 0.09


def tint(m, c, k):
    """Blend multiplier m towards colour c by k."""
    return [a + (b - a) * k for a, b in zip(m, c)]


# grease spots: manifold, mooring winches and windlasses (Blender x, y, radius)
GREASE = [(0, 11.5, 6), (0, -11.5, 6), (0, 0, 5)]
GREASE += [(70.5, s * 5.8, 3.5) for s in (-1, 1)] + [(77, s * 3.2, 3.5) for s in (-1, 1)]
GREASE += [(-62, s * 11.5, 3.5) for s in (-1, 1)] + [(-87, s * 6.8, 3.5) for s in (-1, 1)]
HULL_MATS = ("hull_upper", "hull_lower", "boot_top", "hull_seam")


def weather(mat, p, nrm):
    """RGB multiplier for one vertex (before AO). Blender coordinates, z up."""
    x, y, z = p
    side = 1 if y >= 0 else -1
    m = [1.0, 1.0, 1.0]
    if mat in HULL_MATS and abs(y) > 1.0 and z > -5.5:
        s = 1 + plate_shift(x, z, side)
        m = [c * s for c in m]
    if mat == "hull_upper":
        # salt bleaching rises towards the bow and the deck edge; the rest is duller
        bleach = smoothstep(10, 75, x) * smoothstep(3, 9.5, z) * (0.75 + 0.25 * fbm(p, 0.15))
        m = [c * (0.8 + 0.2 * bleach) for c in m]
        # dirty band just above the boot-top (oily scum line)
        band = 1 - smoothstep(0.8, 2.8, z)
        m = tint(m, [m[0] * 0.75, m[1] * 0.7, m[2] * 0.6], band)
        # grime streaks down from the scuppers, fading with drop
        for xs, sd in SCUPPERS:
            if sd == side and abs(x - xs) < 2.5 and z < 9.6:
                k = math.exp(-(((x - xs) / 0.9) ** 2)) * math.exp(-(9.6 - z) / 3.5)
                m = tint(m, [m[0] * 0.85, m[1] * 0.7, m[2] * 0.55], 0.8 * k)
        # rust run from the hawse pocket and anchor
        if abs(x - 80.5) < 3 and z < 6.6:
            k = math.exp(-(((x - 80.5) / 1.1) ** 2)) * smoothstep(-1, 6.0, z)
            m = tint(m, [m[0] * 0.95, m[1] * 0.65, m[2] * 0.45], k)
    elif mat == "hull_seam" and x > 78:
        m = tint(m, [0.8, 0.6, 0.45], 0.6)  # stained hawse pocket plate
    elif mat == "boot_top":
        m = [c * (0.88 + 0.1 * fbm(p, 0.25)) for c in m]
    elif mat == "hull_lower":
        # faded, uneven antifouling: patchy value, sun-faded browner near the waterline
        f = fbm(p, 0.12)
        m = [c * (0.82 + 0.12 * f) for c in m]
        fade = smoothstep(-3.0, -0.6, z) * (0.5 + 0.5 * fbm(p + Vector((3, 0, 0)), 0.3))
        m = tint(m, [m[0] * 0.85, m[1] * 1.25, m[2] * 1.15], 0.6 * fade)
    elif mat == "deck":
        m = [c * (0.9 + 0.06 * fbm(p, 0.2)) for c in m]
        # rust blooming at the deck edge, around fittings and in noise blotches
        hw = half_width(clamp(x, -89.9, 89.9), DECK_Z)
        edge = 1 - smoothstep(0.3, 1.6, hw - abs(y))
        blot = smoothstep(0.2, 0.65, fbm(p, 0.35))
        weld = 0.5 * smoothstep(0.55, 0.8, abs(noise.noise(Vector((x * 0.08, y * 1.7, 0.3)))))
        rust = clamp(
            max(edge * (0.6 + 0.4 * blot), blot * 0.6, weld) + (0.3 if z > DECK_Z + 0.1 else 0)
        )
        m = tint(m, [m[0] * 0.62, m[1] * 0.74, m[2] * 0.48], 0.75 * rust)
        # darker, greasy deck round the manifold and the winches
        g = 0.0
        for gx, gy, gr in GREASE:
            d = math.hypot(x - gx, y - gy)
            g = max(g, 1 - smoothstep(gr * 0.3, gr, d))
        g *= 0.75 + 0.25 * fbm(p, 0.6)
        m = tint(m, [m[0] * 0.5, m[1] * 0.58, m[2] * 0.62], g)
    elif mat in ("superstructure", "funnel_band", "window_frame", "doors"):
        m = [c * (0.95 + 0.03 * fbm(p, 0.3)) for c in m]
        # thin rust runs down the white walls (noise stretched vertically)
        if abs(nrm.z) < 0.5:
            r = smoothstep(0.35, 0.65, noise.noise(Vector(((x + y) * 0.45, 0.5, z * 0.07))))
            m = tint(m, [m[0] * 0.86, m[1] * 0.78, m[2] * 0.68], 0.7 * r)
        # soot on the house's aft face, rising towards the funnel
        if nrm.x < -0.6 and x < -79:
            k = smoothstep(11, 27, z) * (0.6 + 0.4 * fbm(p, 0.5))
            m = tint(m, [0.55, 0.53, 0.5], 0.6 * k)
        if p.z > 29 and abs(x + 80.5) < 6 and abs(y) < 6:
            m = tint(m, [0.3, 0.29, 0.28], smoothstep(29, 33, z))
        # dirt where the walls meet the decks below
        m = [c * (0.92 + 0.08 * smoothstep(0.0, 1.2, (z - DECK_Z) % TIER_H)) for c in m]
    elif mat == "dark_steel" and p.z > 31 and abs(x + 80.5) < 4:
        m = [0.6, 0.58, 0.56]  # soot on the exhaust pipes and funnel top
    elif mat in ("pipes", "dark_steel", "valves", "cranes", "railing", "radar_bar"):
        m = [c * (0.9 + 0.08 * fbm(p, 0.4)) for c in m]
        r = smoothstep(0.4, 0.75, fbm(p, 0.9))
        if mat in ("pipes", "cranes", "railing"):
            m = tint(m, [m[0] * 0.8, m[1] * 0.64, m[2] * 0.5], 0.6 * r)
    return m


def bake_colours():
    """Store AO x weathering as a POINT colour attribute "col" (linear, for the preview
    render) and return the sRGB triples per object for the export."""
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name in MATERIALS]
    aos = bake_ao(objs)
    out = {}
    for obj in objs:
        me = obj.data
        flat = obj.name in ("lamp", "glass")
        cols = []
        for v, ao in zip(me.vertices, aos[obj.name]):
            if obj.name == "lamp":
                rgb = [1.0, 1.0, 1.0]
            else:
                a = 0.45 + 0.55 * ao
                if flat:
                    a = 0.7 + 0.3 * a
                # floor of 0.2 so soot x AO never reads as a black hole
                rgb = [clamp(c * a, 0.2) for c in weather(obj.name, v.co, v.normal)]
            cols.append(rgb)
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set(
            "color", [c for rgb in cols for c in (*map(srgb_to_linear, rgb), 1.0)]
        )
        out[obj.name] = cols
    return out


# ---------------------------------------------------------------- export
def to_three(v):
    return (v[0], v[2], -v[1])


def export_json(outlet, prop, cols):
    parts = {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.name not in MATERIALS:
            continue
        me = obj.data
        me.calc_loop_triangles()
        part = parts.setdefault(obj.name, {"pos": [], "idx": [], "col": []})
        pmap = {}
        for tri in me.loop_triangles:
            for vi in tri.vertices:
                if vi not in pmap:
                    pmap[vi] = len(part["pos"]) // 3
                    part["pos"].extend(to_three(me.vertices[vi].co))
                    part["col"].extend(cols[obj.name][vi])
                part["idx"].append(pmap[vi])

    def rr(v, nd=2):
        v = round(v, nd)
        return 0 if v == 0 else (int(v) if v == int(v) else v)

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
                "pos": [rr(c) for c in parts[name]["pos"]],
                "idx": parts[name]["idx"],
                "col": [rr(c) for c in parts[name]["col"]],
            }
        )
    data = {
        "name": "ship",
        "length": 180,
        "outlet": [rr(c) for c in to_three(outlet)],
        "prop": [rr(c) for c in to_three(prop)],
        "radar": [rr(c) for c in to_three(RADAR_PIVOT)],
        "lights": [{"pos": [rr(c) for c in to_three(p)], "color": list(col)} for p, col in LIGHTS],
        "parts": out_parts,
    }
    text = json.dumps(data, separators=(",", ":"))
    data = json.loads(text)
    # validate before overwriting the file the page reads
    ntri = 0
    for p in data["parts"]:
        nv = len(p["pos"]) // 3
        assert len(p["pos"]) % 3 == 0 and len(p["idx"]) % 3 == 0, p["name"]
        assert all(0 <= i < nv for i in p["idx"]), p["name"]
        assert len(p["col"]) == len(p["pos"]), p["name"]
        assert all(0 <= c <= 1 for c in p["col"]), p["name"]
        ntri += len(p["idx"]) // 3
    assert ntri <= 130000, ntri
    assert len(text) < 5.5e6, len(text)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(text)
    print(f"wrote {OUT_JSON} ({len(text) / 1e6:.2f} MB, {ntri} tris)")


# ---------------------------------------------------------------- render
def setup_scene():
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
    cam.data.clip_end = 5000
    scene.collection.objects.link(cam)
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    return scene, cam


def render(scene, cam, loc, target, lens, path):
    cam.data.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print(f"rendered {path}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_hull()
    build_hull_details()
    build_deck()
    build_accommodation()
    outlet, prop = build_stern_gear()
    build_extras()
    build_objects()
    cols = bake_colours()
    export_json(outlet, prop, cols)
    if "--no-render" not in sys.argv:
        scene, cam = setup_scene()
        if "--close-only" not in sys.argv:
            render(scene, cam, (-185, -125, 70), (-15, 0, 6), 40, OUT_PNG)
        render(scene, cam, (-118, -46, 30), (-78, 0, 14), 35, OUT_PNG_CLOSE)


if __name__ == "__main__":
    main()
