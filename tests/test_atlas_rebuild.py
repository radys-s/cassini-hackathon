import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "atlas_rebuild", ROOT / "scripts" / "atlas_rebuild.py"
)
atlas_rebuild = importlib.util.module_from_spec(spec)
spec.loader.exec_module(atlas_rebuild)


def test_swaps_placeholder_for_page_data():
    page = '<p>old</p>\nconst D = {"a": 1};\n'
    template = "<p>new</p>\nconst D = /*DATA*/null;\n"
    assert atlas_rebuild.rebuild(page, template) == '<p>new</p>\nconst D = {"a": 1};\n'


def test_committed_page_matches_template():
    page = atlas_rebuild.PAGE.read_text(encoding="utf-8")
    assert atlas_rebuild.rebuild(page, atlas_rebuild.TEMPLATE.read_text(encoding="utf-8")) == page


def test_missing_placeholder_or_data_fails():
    with pytest.raises(SystemExit):
        atlas_rebuild.rebuild("const D = {};", "no placeholder")
    with pytest.raises(SystemExit):
        atlas_rebuild.rebuild("no data", "const D = /*DATA*/null;")
