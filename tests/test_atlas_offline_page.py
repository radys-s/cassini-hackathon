import importlib.util
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "app" / "atlas-offline" / "atlas.html"

spec = importlib.util.spec_from_file_location("serve_atlas", ROOT / "scripts" / "serve_atlas.py")
serve_atlas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve_atlas)


def test_offline_page_declares_utf8_and_viewport_before_any_text():
    head = PAGE.read_text(encoding="utf-8")[:400]
    assert head.startswith("<!doctype html>")
    assert '<meta charset="utf-8">' in head
    assert 'name="viewport"' in head
    assert head.index("charset") < head.index("<title>")


def test_offline_page_warns_when_opened_from_disk():
    page = PAGE.read_text(encoding="utf-8")
    assert 'id="file-warning"' in page
    assert "location.protocol === 'file:'" in page


def test_server_serves_the_atlas_folder_on_localhost(tmp_path):
    (tmp_path / "atlas.html").write_text("<p>atlas</p>")
    (tmp_path / "atlas-img").mkdir()
    (tmp_path / "atlas-img" / "a.jpg").write_bytes(b"jpg")
    server = serve_atlas.make_server(0, tmp_path)
    assert server.server_address[0] == "127.0.0.1"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        assert urllib.request.urlopen(f"{base}/atlas.html").read() == b"<p>atlas</p>"
        assert urllib.request.urlopen(f"{base}/atlas-img/a.jpg").read() == b"jpg"
    finally:
        server.shutdown()
        server.server_close()


def test_offline_page_never_adds_a_source_its_base_style_already_has():
    # The packaged style declares `world`, `europe`, `base0`... as basemap sources. A later
    # map.addSource with one of those names throws inside style.load, so the page never
    # becomes ready and no case opens (the globe dots reused the name on 29 Nov, fixed in 98e602e).
    import re

    page = PAGE.read_text(encoding="utf-8")
    declared = set(re.findall(r"^\s+(\w+): \{type: '(?:raster|image)'", page, re.MULTILINE))
    added = set(re.findall(r"addSource\('([\w-]+)'", page))
    assert "world" in declared
    assert not declared & added


def test_offline_page_carries_its_font_and_fetches_none():
    # The font came from Google Fonts, so with no network the page fell back to a system font.
    page = PAGE.read_text(encoding="utf-8")
    assert "fonts.googleapis.com" not in page
    assert page.count("url(data:font/woff2;base64,") == 2
