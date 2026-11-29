import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "slick_ship_types", Path(__file__).resolve().parent.parent / "scripts" / "slick_ship_types.py"
)
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)


def test_ais_type_codes_map_to_kinds():
    assert st.kind_of_code("80") == "tanker"
    assert st.kind_of_code(89.0) == "tanker"
    assert st.kind_of_code(70) == "cargo"
    assert st.kind_of_code(36) == "sailing"
    assert st.kind_of_code(37) == "pleasure"
    assert st.kind_of_code(30) == "fishing"
    assert st.kind_of_code(52) == "tug"
    assert st.kind_of_code(1019) == "pleasure"
    assert st.kind_of_code(0) is None  # "not available" must not become a kind
    assert st.kind_of_code("") is None
    assert st.kind_of_code(1004) is None  # other MarineCadastre codes are left unknown


def test_register_text_maps_to_kinds():
    assert st.kind_of_text("Chemical/Products Tanker") == "tanker"
    assert st.kind_of_text("General Cargo Ship") == "cargo"
    assert st.kind_of_text(None) is None
    assert st.kind_of_text("supply_vessel") == "service"
    assert st.kind_of_text("Passenger/Ro-Ro Ship (Vehicles)") == "passenger"
    assert st.kind_of_text("LNG Tanker") == "tanker"
    assert st.kind_of_text("Trawler") == "fishing"
    assert st.kind_of_text("NON_FISHING") == "other"
    assert st.kind_of_text("Work/Repair Vessel") == "service"


def test_described_flags_small_private_boats_and_drops_empty_records():
    boat = st.described("sailing", "12.4", "x")
    assert boat["unlikely"] and boat["length_m"] == 12 and boat["label"] == "Sailing boat"
    assert st.described("tanker", 0, "x") == {
        "kind": "tanker",
        "label": "Tanker",
        "length_m": None,
        "unlikely": False,
        "source": "x",
    }
    assert st.described(None, "", "x") is None
    assert st.described(None, 30, "x")["label"] is None


def test_described_keeps_a_register_label_over_the_generic_one():
    assert st.described("tanker", 183, "x", label="Chemical/Products Tanker")["label"] == (
        "Chemical/Products Tanker"
    )
