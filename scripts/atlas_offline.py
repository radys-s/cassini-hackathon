"""Self-contained copy of the map view: app/atlas-offline/atlas.html.

    uv run scripts/atlas_offline.py      # after scripts/build_desk.py

The basemap (Sentinel-2 cloudless by EOX, CC BY-NC-SA 4.0) is bundled as a few mosaics
instead of live tiles, and there is no terrain, so the page runs where outside tile
servers are blocked (a published artifact) or with weak internet. Only the map library
and the font still load from a CDN. The output is a page fragment without <html>/<body>.
"""

import io
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "atlas-offline"
EOX = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2020_3857/default/g/{z}/{y}/{x}.jpg"


PROTO = """const world = new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad;
  i.src = new URL('atlas-img/base-world.jpg', document.baseURI).href; });
maplibregl.addProtocol('mos', async params => {
  const [z, x, y] = params.url.slice(6).split('/').map(Number), img = await world, size = 4096 / 2 ** z;
  const c = document.createElement('canvas'); c.width = c.height = 256;
  c.getContext('2d').drawImage(img, x * size, y * size, size, size, 0, 0, 256, 256);
  const blob = await new Promise(done => c.toBlob(done, 'image/jpeg', 0.9));
  return {data: await blob.arrayBuffer()};
});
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
    r = requests.get(EOX.format(z=z, x=x, y=y), timeout=60)
    r.raise_for_status()
    return (x, y), Image.open(io.BytesIO(r.content)).convert("RGB")


def mosaic(name, bbox, z, quality=82):
    x0, y1 = tile(bbox[0], bbox[1], z)
    x1, y0 = tile(bbox[2], bbox[3], z)
    jobs = [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    with ThreadPoolExecutor(8) as pool:
        tiles = dict(pool.map(get, jobs))
    img = Image.new("RGB", ((x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256))
    for (x, y), t in tiles.items():
        img.paste(t, ((x - x0) * 256, (y - y0) * 256))
    img.save(OUT / "atlas-img" / f"base-{name}.jpg", quality=quality)
    w, n = lonlat(x0, y0, z)
    e, s = lonlat(x1 + 1, y1 + 1, z)
    s = max(s, -85.0511)
    n = min(n, 85.0511)
    print(name, img.size, len(jobs), "tiles")
    return {"url": f"atlas-img/base-{name}.jpg", "corners": [[w, n], [e, n], [e, s], [w, s]]}


def main():
    (OUT / "atlas-img").mkdir(parents=True, exist_ok=True)
    html = (ROOT / "app" / "atlas.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r"const D = (\{.*\});\n", html).group(1))
    mosaic("world", (-179.9, -84, 179.9, 84), 4, 78)
    bases = [mosaic("europe", (-22, 42, 34, 71.5), 6, 80)]
    for i, p in enumerate(data["ports"]):
        b = p["bbox"]
        pad = 0.12
        bases.append(
            mosaic(f"port{i}", (b[0] - pad, b[1] - pad / 2, b[2] + pad, b[3] + pad / 2), 12)
        )
    for f in (ROOT / "app" / "atlas-img").glob("overlay-*.jpg"):
        (OUT / "atlas-img" / f.name).write_bytes(f.read_bytes())

    css = requests.get("https://unpkg.com/maplibre-gl@5.3.0/dist/maplibre-gl.css", timeout=60).text
    style = re.search(r"<style>(.*?)</style>", html, re.DOTALL).group(1)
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
        "      world: {type: 'raster', tileSize: 256, maxzoom: 4, tiles: ['mos://{z}/{x}/{y}']},\n"
        + srcs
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
        + "\n".join(
            f"      {{id: 'base{i}', type: 'raster', source: 'base{i}', {paint}}},"
            for i in range(len(bases))
        )
        + body[b:]
    )
    rep("const map = new maplibregl.Map({", PROTO + "const map = new maplibregl.Map({")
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
    rep("attributionControl: {compact: true},", "attributionControl: false,")
    page = (
        "<title>Second Look</title>\n"
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700&display=swap">\n'
        f"<style>{css}</style>\n<style>{style}</style>\n"
        '<script src="https://unpkg.com/maplibre-gl@5.3.0/dist/maplibre-gl.js"></script>\n' + body
    )
    (OUT / "atlas.html").write_text(page, encoding="utf-8")
    files = sorted(f"atlas-img/{f.name}" for f in (OUT / "atlas-img").iterdir())
    print(json.dumps(files))
    print(sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 1e6, "MB")


main()
