"""Build the click-through 3D pitch intro as one self-contained HTML file.

    uv run scripts/pitch3d/build_pitch.py
    uv run scripts/pitch3d/build_pitch.py --case   # also refresh app/pitch/case.json from app/atlas.html

Reads scripts/pitch3d/pitch_template.html and inlines three.js (app/pitch/vendor/three.min.js,
MIT licence), the models exported from Blender (app/pitch/models/*.json, made by
ship_model.py and satellite_model.py), the Earth image (app/pitch/earth.jpg, made by
earth_texture.py from the demo's own Sentinel-2 base map) and the logo. Writes app/pitch/index.html, which
opens by double-click with no server. A missing model is left out; the page then draws a
plain stand-in for it.

The 3D scenes are illustrations, labelled as such on the page. The radar step is one real case
from the demo (app/pitch/case.json): the slick line and the ships' AIS positions in the twelve
hours before the image, ships named by letter only.
"""

from __future__ import annotations

import base64
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PITCH = ROOT / "app" / "pitch"


def inline_svg(path: Path) -> str:
    """The SVG without its XML prolog, with ids made unique so two logos can share a page."""
    text = path.read_text(encoding="utf-8").strip()
    tag = path.stem.replace("-", "")
    return re.sub(r'(id="|url\(#)(\w+)', lambda m: f"{m.group(1)}{tag}{m.group(2)}", text)


CASE_ID = 3509559  # 28 km slick, 26 Sept 2024
CASE_WHERE = "Norwegian Sea"


def find_case(node, case_id: int):
    if isinstance(node, dict):
        if node.get("id") == case_id and "timeline" in node:
            return node
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = find_case(child, case_id)
            if found:
                return found
    return None


def refresh_case() -> None:
    """Cut the one case out of the built map view. Letters only: no ship identity is in it."""
    html = (ROOT / "app" / "atlas.html").read_text(encoding="utf-8")
    data, _ = json.JSONDecoder().raw_decode(html[html.index("const D = ") + 10 :])
    case = find_case(data, CASE_ID)
    line = case["lines"][0]
    timeline = case["timeline"]
    steps = -timeline["from_min"] // timeline["step_min"] + 1  # up to the image time
    ships = []
    for ship in timeline["ships"]:
        points = ship["p"][:steps]
        seen = [p for p in points if p]
        if not seen:
            continue
        entry = {"label": ship["label"], "p": points}
        if ship["label"]:
            entry["near"] = min(
                seen,
                key=lambda p: min((p[0] - q[0]) ** 2 * 0.19 + (p[1] - q[1]) ** 2 for q in line),
            )
        ships.append(entry)
    out = {
        "id": case["id"],
        "image_utc": case["image_utc"].replace("T", " ")[:16],
        "length_km": round(case["length_km"]),
        "where": CASE_WHERE,
        "hours": -timeline["from_min"] // 60,
        "steps": steps,
        "line": line,
        "ships": ships,
    }
    (PITCH / "case.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")


def main() -> None:
    if "--case" in sys.argv:
        refresh_case()
    page = (Path(__file__).parent / "pitch_template.html").read_text(encoding="utf-8")
    models = {}
    for name in ("ship", "satellite"):
        path = PITCH / "models" / f"{name}.json"
        if path.exists():
            models[name] = json.loads(path.read_text(encoding="utf-8"))
    three = (PITCH / "vendor" / "three.min.js").read_text(encoding="utf-8")
    page = page.replace("/*MODELS*/{}", json.dumps(models, separators=(",", ":")))
    page = page.replace("/*THREE*/", three.replace("</script>", "<\\/script>"))
    page = page.replace("/*MARK*/", inline_svg(PITCH / "logo-mark.svg"))
    earth = base64.b64encode((PITCH / "earth.jpg").read_bytes()).decode()
    page = page.replace("/*EARTH*/", "data:image/jpeg;base64," + earth)
    case = PITCH / "case.json"
    page = page.replace(
        "/*CASE*/null", case.read_text(encoding="utf-8") if case.exists() else "null"
    )
    out = PITCH / "index.html"
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out}: {out.stat().st_size / 1e6:.2f} MB, models: {sorted(models) or 'none'}")


if __name__ == "__main__":
    main()
