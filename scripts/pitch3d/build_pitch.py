"""Build the click-through 3D pitch intro as one self-contained HTML file.

    uv run scripts/pitch3d/build_pitch.py

Reads scripts/pitch3d/pitch_template.html and inlines three.js (app/pitch/vendor/three.min.js,
MIT licence), the models exported from Blender (app/pitch/models/*.json, made by
ship_model.py and satellite_model.py), the Earth image (app/pitch/earth.jpg, made by
earth_texture.py from the demo's own Sentinel-2 base map) and the logo. Writes app/pitch/index.html, which
opens by double-click with no server. A missing model is left out; the page then draws a
plain stand-in for it.

The scenes are illustrations, labelled as such on the page; no data is shown in them.
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PITCH = ROOT / "app" / "pitch"


def inline_svg(path: Path) -> str:
    """The SVG without its XML prolog, with ids made unique so two logos can share a page."""
    text = path.read_text(encoding="utf-8").strip()
    tag = path.stem.replace("-", "")
    return re.sub(r'(id="|url\(#)(\w+)', lambda m: f"{m.group(1)}{tag}{m.group(2)}", text)


def main() -> None:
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
    out = PITCH / "index.html"
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out}: {out.stat().st_size / 1e6:.2f} MB, models: {sorted(models) or 'none'}")


if __name__ == "__main__":
    main()
