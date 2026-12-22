"""Self-contained copy of the map view: app/atlas-offline/atlas.html.

    uv run scripts/atlas_offline.py      # after scripts/build_desk.py

The basemap (Sentinel-2 cloudless by EOX, CC BY-NC-SA 4.0) is bundled as a few mosaics
instead of live tiles, and there is no terrain, so the page runs where outside tile
servers are blocked (a published artifact) or with weak internet. The map library is
inlined, and so is the bundled Manrope font (app/fonts/), so nothing loads from a CDN. The
output is a full document with a charset: as a bare fragment, a browser opening it from
disk read it as Latin-1. Show it with scripts/serve_atlas.py, because file:// blocks the
page's own pictures.
"""

import base64
import io
import json
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "atlas-offline"
EOX = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2020_3857/default/g/{z}/{y}/{x}.jpg"


PROTO = """const shots = new Map();
function shot(name) {
  if (!shots.has(name)) {
    if (shots.size >= 16) shots.delete([...shots.keys()].find(k => k !== 'base-world'));
    shots.set(name, new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad;
      i.src = new URL('atlas-img/' + name + '.jpg', document.baseURI).href; }));
  }
  return shots.get(name);
}
maplibregl.addProtocol('mos', async params => {
  const parts = params.url.slice(6).split('/'), eu = parts[0] === 'e', [z, x, y] = parts.slice(eu ? 1 : 0).map(Number);
  let img, sx, sy, size;
  if (!eu && z <= 4) { img = await shot('base-world'); size = 4096 / 2 ** z; sx = x * size; sy = y * size; }
  else {
    const top = eu ? EU_Z : WORLD_Z, s = 2 ** (top - z), tx = x * s, ty = y * s, mx = Math.floor(tx / 8), my = Math.floor(ty / 8);
    img = await shot(`t${top}-${mx}-${my}`); sx = (tx - mx * 8) * 256; sy = (ty - my * 8) * 256; size = s * 256;
  }
  const c = document.createElement('canvas'); c.width = c.height = 256;
  c.getContext('2d').drawImage(img, sx, sy, size, size, 0, 0, 256, 256);
  const blob = await new Promise(done => c.toBlob(done, 'image/jpeg', 0.9));
  return {data: await blob.arrayBuffer()};
});
"""
WORLD_Z, EU_Z = 6, 9
EUROPE = (-12.0, 47.0, 32.0, 70.0)


# Without the doctype and charset the page renders in quirks mode and reads UTF-8 as
# Latin-1 ("Slick Â· 28 km"); without the viewport a phone lays it out at 980 px.
HEAD = (
    '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    "<title>Second Look</title>\n"
)
# A page opened from disk has an opaque origin: its own pictures taint the tile canvas and
# their requests are blocked, so the map stays black. scripts/serve_atlas.py serves it.
FILE_WARNING = """<div id="file-warning" hidden style="position:fixed;z-index:99;left:16px;right:16px;top:16px;\
padding:12px 16px;border-radius:12px;background:#f5a524;color:#111;font:600 14px/1.4 sans-serif">\
Opened from disk, so the map pictures cannot load. Run <code>uv run scripts/serve_atlas.py</code>
and use the address it opens.</div>
<script>if (location.protocol === 'file:') document.getElementById('file-warning').hidden = false;</script>
"""
SHOW = """const BASES = %s;
function showBase(name) {
  const b = BASES[name];
  if (!b || map.getSource('place-' + name)) return;
  showBase('area-' + name);
  map.addSource('place-' + name, {type: 'image', url: new URL(b.url, document.baseURI).href, coordinates: b.corners});
  map.addLayer({id: 'place-' + name, type: 'raster', source: 'place-' + name,
    paint: {'raster-saturation': -0.15, 'raster-contrast': 0.08, 'raster-fade-duration': 0}}, 'overlay');
}
// Zooming in anywhere near one of our places brings in its sharper picture, opened or not.
function sharpen() {
  if (!ready || map.getZoom() < 6.5) return;
  const v = map.getBounds();
  for (const [name, b] of Object.entries(BASES)) {
    if (name.startsWith('area-')) continue;
    const w = b.corners[0][0], n = b.corners[0][1], e = b.corners[2][0], s = b.corners[2][1];
    if (w < v.getEast() && e > v.getWest() && s < v.getNorth() && n > v.getSouth()) showBase(name);
  }
}
"""


def tile(lon, lat, z):
    n = 2**z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return min(max(x, 0), n - 1), min(max(y, 0), n - 1)


def lonlat(x, y, z):
    n = 2**z
    return x / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))


def get(args):
    z, x, y = args
    for attempt in range(5):
        try:
            r = requests.get(EOX.format(z=z, x=x, y=y), timeout=60)
            r.raise_for_status()
            break
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 + 3 * attempt)
    return (x, y), Image.open(io.BytesIO(r.content)).convert("RGB")


def mosaic(name, bbox, z, quality=82, limit=4096, feather=True):
    """One picture of the basemap over a box, at the finest zoom up to z that keeps it
    within `limit` pixels a side. Kept between runs. With `feather` the edges fade out
    (WebP with transparency), so the sharper picture blends into the coarser one under it."""
    while True:
        x0, y1 = tile(bbox[0], bbox[1], z)
        x1, y0 = tile(bbox[2], bbox[3], z)
        if max(x1 - x0 + 1, y1 - y0 + 1) * 256 <= limit:
            break
        z -= 1
    jobs = [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    path = OUT / "atlas-img" / f"base-{name}.{'webp' if feather else 'jpg'}"
    if path.exists():
        img = Image.open(path)
    else:
        with ThreadPoolExecutor(4) as pool:
            tiles = dict(pool.map(get, jobs))
        img = Image.new("RGB", ((x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256))
        for (x, y), t in tiles.items():
            img.paste(t, ((x - x0) * 256, (y - y0) * 256))
        if feather:
            width, height = img.size
            margin = max(int(min(width, height) * 0.14), 1)
            ramp_x = np.clip(
                np.minimum(np.arange(width), width - 1 - np.arange(width)) / margin, 0, 1
            )
            ramp_y = np.clip(
                np.minimum(np.arange(height), height - 1 - np.arange(height)) / margin, 0, 1
            )
            alpha = np.outer(ramp_y, ramp_x) ** 0.8 * 255
            img.putalpha(Image.fromarray(alpha.astype("uint8")))
            img.save(path, quality=quality, method=4)
        else:
            img.save(path, quality=quality)
    w, n = lonlat(x0, y0, z)
    e, s = lonlat(x1 + 1, y1 + 1, z)
    s = max(s, -85.0511)
    n = min(n, 85.0511)
    print(name, f"z{z}", img.size, len(jobs), "tiles")
    return {"url": f"atlas-img/{path.name}", "corners": [[w, n], [e, n], [e, s], [w, s]]}


def pyramid(z, bbox):
    """The basemap at zoom z over a box as 2048 px pictures of 8 x 8 tiles (t<z>-<mx>-<my>.jpg),
    which the page cuts back into tiles. Returns the covered box (west, south, east, north)."""
    x0, y1 = tile(bbox[0], bbox[1], z)
    x1, y0 = tile(bbox[2], bbox[3], z)
    mx0, mx1, my0, my1 = x0 // 8, x1 // 8, y0 // 8, y1 // 8
    for mx in range(mx0, mx1 + 1):
        for my in range(my0, my1 + 1):
            path = OUT / "atlas-img" / f"t{z}-{mx}-{my}.jpg"
            if path.exists():
                continue
            jobs = [(z, mx * 8 + i, my * 8 + j) for i in range(8) for j in range(8)]
            with ThreadPoolExecutor(6) as pool:
                tiles = dict(pool.map(get, jobs))
            img = Image.new("RGB", (2048, 2048))
            for (x, y), t in tiles.items():
                img.paste(t, ((x - mx * 8) * 256, (y - my * 8) * 256))
            img.save(path, quality=80)
        print(f"z{z} column {mx - mx0 + 1} of {mx1 - mx0 + 1}", flush=True)
    w, n = lonlat(mx0 * 8, my0 * 8, z)
    e, s = lonlat((mx1 + 1) * 8, (my1 + 1) * 8, z)
    return [w + 1e-6, max(s, -85.05) + 1e-6, e - 1e-6, min(n, 85.05) - 1e-6]


def inline_fonts(style: str) -> str:
    """Swap each url(fonts/<name>.woff2) for the file itself, so the font needs no request."""

    def data_uri(m: re.Match) -> str:
        raw = (ROOT / "app" / "fonts" / m.group(1)).read_bytes()
        return f"url(data:font/woff2;base64,{base64.b64encode(raw).decode()})"

    return re.sub(r"url\(fonts/([\w.-]+\.woff2)\)", data_uri, style)


def main():
    (OUT / "atlas-img").mkdir(parents=True, exist_ok=True)
    html = (ROOT / "app" / "atlas.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r"const D = (\{.*\});\n", html).group(1))
    mosaic("world", (-179.9, -84, 179.9, 84), 4, 78, feather=False)
    pyramid(WORLD_Z, (-179.9, -84, 179.9, 84))
    europe = pyramid(EU_Z, EUROPE)
    bases = []
    # A sharper picture per place, loaded only when the place is opened.
    places = {}
    for i, p in enumerate(data["ports"]):
        b = p["bbox"]
        places[f"area-port{i}"] = mosaic(
            f"area-port{i}", (b[0] - 1.1, b[1] - 0.6, b[2] + 1.1, b[3] + 0.6), 11, 80, limit=4096
        )
        places[f"port{i}"] = mosaic(
            f"port{i}", (b[0] - 0.12, b[1] - 0.06, b[2] + 0.12, b[3] + 0.06), 14, limit=4096
        )
    for i, c in enumerate(data["slicks"]["cases"]):
        xs = [q[0] for line in c["lines"] for q in line]
        ys = [q[1] for line in c["lines"] for q in line]
        dx = max(max(xs) - min(xs), 0.08) * 2.2 + 0.3
        dy = max(max(ys) - min(ys), 0.04) * 2.2 + 0.15
        places[f"slick{i}"] = mosaic(
            f"s{c['id']}",  # by detection id: the list order changes as leads arrive
            (min(xs) - dx, min(ys) - dy, max(xs) + dx, max(ys) + dy),
            11,
            80,
            limit=3072,
        )
    for i, c in enumerate(data["fishing"]["cases"]):
        xs = [e["lon"] for e in c["events"]] or [c["where"][0]]
        ys = [e["lat"] for e in c["events"]] or [c["where"][1]]
        places[f"fish{i}"] = mosaic(
            f"fish{i}",
            (min(xs) - 1.8, min(ys) - 1.0, max(xs) + 1.8, max(ys) + 1.0),
            9,
            80,
            limit=3072,
        )
    for f in (ROOT / "app" / "atlas-img").glob("overlay-*.jpg"):
        (OUT / "atlas-img" / f.name).write_bytes(f.read_bytes())

    css = requests.get("https://unpkg.com/maplibre-gl@5.3.0/dist/maplibre-gl.css", timeout=60).text
    # The map library goes into the page too, so a cold start needs no network at all.
    library = requests.get(
        "https://unpkg.com/maplibre-gl@5.3.0/dist/maplibre-gl.js", timeout=60
    ).text.replace("</script", "<\\/script")
    style = re.search(r"<style>(.*?)</style>", html, re.DOTALL).group(1)
    style = inline_fonts(style)
    body = re.search(r"<body>(.*)</body>", html, re.DOTALL).group(1)

    def rep(a, b):
        nonlocal body
        assert body.count(a) == 1, a[:60]
        body = body.replace(a, b)

    a = body.index("      sat: {type: 'raster'")
    b = body.index("    layers: [", a)
    srcs = "".join(
        f"      base{i}: {{type: 'image', url: new URL({json.dumps(x['url'])}, document.baseURI).href, "
        f"coordinates: {json.dumps(x['corners'])}}},\n"
        for i, x in enumerate(bases)
    )
    srcs = (
        f"      world: {{type: 'raster', tileSize: 256, maxzoom: {WORLD_Z}, tiles: ['mos://{{z}}/{{x}}/{{y}}']}},\n"
        f"      europe: {{type: 'raster', tileSize: 256, minzoom: {WORLD_Z + 1}, maxzoom: {EU_Z}, "
        f"bounds: {json.dumps(europe)}, tiles: ['mos://e/{{z}}/{{x}}/{{y}}']}},\n" + srcs
    )
    body = body[:a] + srcs + "    },\n" + body[b:]
    paint = (
        "paint: {'raster-saturation': -0.15, 'raster-contrast': 0.08, 'raster-fade-duration': 0}"
    )
    a = body.index("      {id: 'sat', type: 'raster'")
    b = body.index("\n", a)
    body = (
        body[:a]
        + f"      {{id: 'world', type: 'raster', source: 'world', {paint}}},\n"
        + f"      {{id: 'europe', type: 'raster', source: 'europe', {paint}}},\n"
        + "\n".join(
            f"      {{id: 'base{i}', type: 'raster', source: 'base{i}', {paint}}},"
            for i in range(len(bases))
        )
        + body[b:]
    )
    rep(
        "const map = new maplibregl.Map({",
        f"const WORLD_Z = {WORLD_Z}, EU_Z = {EU_Z};\n" + PROTO + "const map = new maplibregl.Map({",
    )
    rep("  map.setTerrain({source: 'dem', exaggeration: 1.5});\n", "")
    rep(
        "url: 'atlas-img/' + D.ports[0].passes[0].overlay",
        "url: new URL('atlas-img/' + D.ports[0].passes[0].overlay, document.baseURI).href",
    )
    rep(
        "updateImage({url: 'atlas-img/' + q.overlay,",
        "updateImage({url: new URL('atlas-img/' + q.overlay, document.baseURI).href,",
    )
    rep(
        '<a href="index.html">Method, controls and limits &rarr;</a>',
        "<span>Sentinel-2 cloudless by EOX (contains modified Copernicus Sentinel data 2020), CC BY-NC-SA 4.0</span>",
    )
    rep("attributionControl: {compact: true},", "attributionControl: false, maxZoom: 14.5,")
    rep(
        "map.on('mousedown', () => spin = false);",
        "map.on('moveend', sharpen); map.on('mousedown', () => spin = false);",
    )
    rep(
        "  $('where').textContent = p.name; $('back').style.visibility = 'visible';",
        "  $('where').textContent = p.name; $('back').style.visibility = 'visible'; showBase(p.kind + p.i);",
    )
    rep(
        "const map = new maplibregl.Map({",
        SHOW % json.dumps(places, separators=(",", ":")) + "const map = new maplibregl.Map({",
    )
    page = (
        HEAD
        + f"<style>{css}</style>\n<style>{style}</style>\n"
        + f"<script>{library}</script>\n</head>\n<body>\n"
        + FILE_WARNING
        + body
        + "</body>\n</html>\n"
    )
    (OUT / "atlas.html").write_text(page, encoding="utf-8")
    files = sorted(f"atlas-img/{f.name}" for f in (OUT / "atlas-img").iterdir())
    print(json.dumps(files))
    print(sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 1e6, "MB")


main()
