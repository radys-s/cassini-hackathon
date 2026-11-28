"""Serve the offline atlas on this computer and open it in the browser.

    uv run scripts/serve_atlas.py            # http://127.0.0.1:8000/atlas.html
    uv run scripts/serve_atlas.py --port 8100 --no-open

Opened straight from disk (file://), the browser blocks the atlas's own map pictures and
the map stays black. Served from 127.0.0.1 it needs no network: everything comes from
app/atlas-offline/. Stop it with Ctrl+C.
"""

import argparse
import functools
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ATLAS = Path(__file__).resolve().parent.parent / "app" / "atlas-offline"


def make_server(port: int, root: Path = ATLAS) -> ThreadingHTTPServer:
    if not (root / "atlas.html").is_file():
        raise SystemExit(f"{root / 'atlas.html'} is missing; run scripts/atlas_offline.py first")
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(root))
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-open", action="store_true", help="do not open a browser")
    args = parser.parse_args()
    server = make_server(args.port)
    url = f"http://127.0.0.1:{server.server_port}/atlas.html"
    print(f"Serving {ATLAS} at {url} (Ctrl+C stops)", flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
