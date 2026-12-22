"""Rebuild app/atlas.html from scripts/atlas_template.html, keeping the page's data line.

build_desk.py needs the slick inputs in data/ (git-ignored, not on every machine). A
change to the template alone needs none of them: the page already holds the data.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "app" / "atlas.html"
TEMPLATE = ROOT / "scripts" / "atlas_template.html"
PLACEHOLDER = "const D = /*DATA*/null;"


def rebuild(page: str, template: str) -> str:
    """The template with its data placeholder swapped for the page's `const D = ` line."""
    if template.count(PLACEHOLDER) != 1:
        raise SystemExit(f"template needs exactly one {PLACEHOLDER!r}")
    data = [line for line in page.split("\n") if line.startswith("const D = ")]
    if len(data) != 1:
        raise SystemExit("page needs exactly one line starting with 'const D = '")
    return template.replace(PLACEHOLDER, data[0])


def main() -> None:
    PAGE.write_text(
        rebuild(PAGE.read_text(encoding="utf-8"), TEMPLATE.read_text(encoding="utf-8")),
        encoding="utf-8",
    )
    print(f"rebuilt {PAGE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
