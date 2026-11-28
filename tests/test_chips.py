import zipfile

import numpy as np

from cassini import chips as ch

HEADER = (
    "# Timestamp,Type of mobile,MMSI,Latitude,Longitude,Navigational status,ROT,SOG,COG,"
    "Heading,IMO,Callsign,Name,Ship type,Cargo type,Width,Length,Type of position fixing "
    "device,Draught,Destination,ETA,Data source type,A,B,C,D\n"
)


def _row(clock, mmsi, lat, lon, sog="10.0", cog="0.0", kind="Class A", length="120"):
    return (
        f"{clock},{kind},{mmsi},{lat},{lon},Under way using engine,0.0,{sog},{cog},0,Unknown,"
        f"Unknown,,Cargo,,20,{length},GPS,,Unknown,,AIS,,,,\n"
    )


def test_read_ais_window_keeps_only_the_window_and_class_ab(tmp_path):
    rows = [
        _row("18/05/2024 10:00:00", "1", 56.0, 11.0),
        _row("18/05/2024 10:30:00", "1", 56.1, 11.0),
        _row("18/05/2024 10:30:10", "2", 56.2, 11.0, kind="Base Station"),
        _row("18/05/2024 11:30:00", "1", 56.3, 11.0),
    ]
    path = tmp_path / "aisdk.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("aisdk.csv", HEADER + "".join(rows))
    t0 = 1716026400.0  # 18 May 2024 10:00 UTC
    tracks = ch.read_ais_window(path, t0 + 1500, t0 + 2400)
    assert list(tracks) == ["1"]
    assert tracks["1"]["lat"].tolist() == [56.1]
    assert tracks["1"]["length_m"] == 120.0 and tracks["1"]["class"] == "A"


def test_position_at_moves_the_fix_to_the_image_time():
    track = {
        "t": np.array([0.0]),
        "lat": np.array([56.0]),
        "lon": np.array([11.0]),
        "sog": np.array([10.0]),
        "cog": np.array([0.0]),
    }
    lat, lon, gap = ch.position_at(track, 60.0)  # 10 kn north for 60 s = 308.7 m
    assert gap == 60.0 and lon == 11.0
    assert abs((lat - 56.0) * 111_195 - 308.7) < 1.0
    assert ch.position_at(track, 601.0) is None


def test_ring_rule_needs_clear_water_around_but_not_in_the_centre():
    scl = np.full((40, 40), ch.SCL_WATER, dtype=np.uint8)
    scl[18:22, 18:22] = 8  # a bright hull flagged as cloud in the middle of the chip
    assert ch.ring_ok(scl, 12, 12)
    scl[10, 12] = 9  # cloud on the ring
    assert not ch.ring_ok(scl, 12, 12)
    assert not ch.ring_ok(scl, 0, 0)  # ring would leave the array


def test_negative_spots_keep_away_from_reported_vessels():
    scl = np.full((400, 400), ch.SCL_WATER, dtype=np.uint8)
    occupied = np.array([[200, 200]])
    spots = ch.negative_spots(scl, occupied, 20, np.random.default_rng(0), clear_px=100)
    assert spots
    for r, c in spots:
        assert np.hypot(r + 8 - 200, c + 8 - 200) >= 100


def test_peak_contrast_sees_a_bright_centre():
    chip = np.full((4, 16, 16), 300, dtype=np.uint16)
    assert ch.peak_contrast(chip) == 0
    chip[3, 8, 8] = 2300
    assert ch.peak_contrast(chip) == 2000
    assert ch.features(chip[None]).shape[0] == 1


def test_read_ais_window_survives_a_stray_late_row_and_unknown_length(tmp_path):
    rows = [
        _row("18/05/2024 10:30:00", "1", 56.1, 11.0, length="0"),
        _row("18/05/2024 10:41:00", "9", 56.0, 11.0),  # stray row stamped after the window
        _row("18/05/2024 10:31:00", "2", 56.2, 11.0),
    ]
    path = tmp_path / "aisdk.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("aisdk.csv", HEADER + "".join(rows))
    t0 = 1716026400.0  # 18 May 2024 10:00 UTC
    tracks = ch.read_ais_window(path, t0 + 1500, t0 + 2400)
    assert sorted(tracks) == ["1", "2"]
    assert np.isnan(tracks["1"]["length_m"])  # AIS length 0 means unknown, not tiny
