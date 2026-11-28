import zipfile

import numpy as np

from cassini import drift, slick

HEADER = (
    "# Timestamp,Type of mobile,MMSI,Latitude,Longitude,Navigational status,ROT,SOG,COG,"
    "Heading,IMO,Callsign,Name,Ship type,Cargo type,Width,Length,Type of position fixing "
    "device,Draught,Destination,ETA,Data source type,A,B,C,D\n"
)


def _row(clock, mmsi, lat, lon, kind="Class A", ship_type="Cargo", length="120"):
    return (
        f"19/05/2024 {clock},{kind},{mmsi},{lat},{lon},Under way using engine,0.0,12.0,90.0,90,"
        f"Unknown,Unknown,,{ship_type},,,{length},GPS,,Unknown,,AIS,,,,\n"
    )


def test_read_ais_filters_by_area_time_and_type_and_thins_fixes(tmp_path):
    rows = [
        _row("00:00:00", "111", 54.6, 10.7),
        _row("00:00:10", "111", 54.6, 10.701),  # too soon after the previous fix
        _row("00:02:00", "111", 54.6, 10.71),
        _row("00:03:00", "222", 60.0, 10.7),  # outside the box
        _row("00:04:00", "333", 54.6, 10.7, kind="Base Station"),
        _row("09:00:00", "111", 54.6, 10.9),  # after the end time
    ]
    path = tmp_path / "ais.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("ais.csv", HEADER + "".join(rows))
    day = 1716076800.0  # 2024-05-19 00:00 UTC
    tracks = slick.read_ais(path, (10.0, 54.0, 11.0, 55.0), day, day + 6 * 3600)
    assert list(tracks) == ["111"]
    assert tracks["111"]["t"].tolist() == [day, day + 120]
    assert tracks["111"]["ship_type"] == "Cargo" and tracks["111"]["length_m"] == 120.0


def test_densify_fills_short_gaps_but_not_long_ones():
    track = {
        "t": np.array([0.0, 600.0, 4000.0]),
        "lat": np.array([54.6, 54.6, 54.6]),
        "lon": np.array([10.70, 10.75, 10.90]),
    }
    dense = slick.densify(track, max_gap_m=300, max_gap_s=900)
    assert dense["t"].size > 10
    assert (dense["lon"] > 10.7501).sum() == 1  # nothing invented across the long gap
    assert np.all(np.diff(dense["t"]) > 0)


def test_line_points_are_evenly_spaced():
    lat, lon, axis = slick.line_points([[[10.70, 54.60], [10.70, 54.69]]], spacing_m=250)
    assert np.allclose(axis, 0.0)  # a north-south line
    step = drift.distance_m(lat[:-1], lon[:-1], lat[1:], lon[1:])
    assert 38 < lat.size < 44
    assert step.max() < 260


def _forcing(u_cur):
    times = np.arange(13) * 3600.0
    lats, lons = np.array([54.0, 55.0]), np.array([10.0, 11.0, 12.0])
    full = np.full((13, 2, 3), u_cur)
    zero = np.zeros((13, 2, 3))
    return drift.Forcing(times, lats, lons, full, zero, zero, zero, "test")


def test_advect_points_moves_each_point_for_its_own_time():
    f = _forcing(0.5)
    lat, lon = drift.advect_points(
        f, np.array([54.5, 54.5]), np.array([10.5, 10.5]), np.array([0.0, 5400.0]), 7200.0
    )
    moved = drift.distance_m(54.5, 10.5, lat, lon)
    assert abs(moved[0] - 0.5 * 7200) < 20 and abs(moved[1] - 0.5 * 1800) < 20


def test_the_ship_that_laid_the_slick_ranks_first_only_with_drift():
    """A ship sails north; the water carries its trail 3.6 km east in two hours.
    A second ship sailed where the slick is now, but 3.5 hours before the image: a trail
    from it would have drifted well past."""
    f = _forcing(0.5)
    t_image = 4 * 3600.0
    t = np.arange(0, 1800, 60.0) + 2 * 3600.0 - 900  # passes two hours before the image
    lat = 54.40 + (t - t[0]) * 6.0 / 111_195.0  # 6 m/s northward
    polluter = {
        "t": t,
        "lat": lat,
        "lon": np.full(t.size, 10.50),
        "ship_type": "Tanker",
        "length_m": 180.0,
    }
    other = {
        "t": t - 5400,
        "lat": lat,
        "lon": np.full(t.size, 10.50 + 3600 / 64_400),
        "ship_type": "Cargo",
        "length_m": 100.0,
    }
    s_lat, s_lon = drift.advect_points(f, polluter["lat"], polluter["lon"], polluter["t"], t_image)
    leads = slick.rank_vessels({"111": polluter, "222": other}, s_lat, s_lon, f, t_image)
    assert leads[0]["mmsi"] == "111" and leads[0]["coverage"] > 0.95
    assert leads[0]["coverage_without_drift"] < 0.2
    assert leads[1]["coverage"] < 0.2  # the innocent ship no longer sits on the slick
    assert leads[1]["coverage_without_drift"] > 0.8  # but it would without the drift model
    assert leads[0]["vessel"].startswith("V-") and "111" not in leads[0]["vessel"]


def test_a_ship_that_only_crosses_the_slick_does_not_explain_it():
    f = _forcing(0.0)
    s_lat, s_lon, _ = slick.line_points([[[10.50, 54.40], [10.50, 54.50]]])  # north-south
    t = np.arange(0, 1800, 60.0)
    crossing = {
        "t": t,
        "lat": np.full(t.size, 54.45),
        "lon": 10.42 + (t / 1800) * 0.16,  # west to east, straight through the slick
    }
    along = {"t": t, "lat": 54.40 + (t / 1800) * 0.10, "lon": np.full(t.size, 10.503)}
    leads = slick.rank_vessels({"cross": crossing, "along": along}, s_lat, s_lon, f, 3600.0)
    by = {v["mmsi"]: v["coverage"] for v in leads}
    assert by["along"] > 0.95
    assert by["cross"] == 0.0


def test_slick_direction_is_not_taken_across_the_gap_between_two_lines():
    north = [[10.50, 54.40], [10.50, 54.45]]
    far_north = [[10.60, 54.46], [10.60, 54.50]]  # a second piece, offset to the east
    _, _, axis = slick.line_points([north, far_north])
    assert np.allclose(axis, 0.0)  # both pieces run north-south at every point


def test_track_points_after_the_image_never_explain_a_slick():
    s_lat, s_lon, _ = slick.line_points([[[10.50, 54.40], [10.50, 54.45]]])
    lat = np.linspace(54.40, 54.45, 30)
    lon = np.full(30, 10.50)
    late = slick.score(s_lat, s_lon, lat, lon, age_s=np.full(30, -4000.0))
    assert late["coverage"] == 0.0
    on_time = slick.score(s_lat, s_lon, lat, lon, age_s=np.full(30, 600.0))
    assert on_time["coverage"] > 0.95


def test_likelihood_prefers_a_recent_close_pass_over_an_old_one_within_tolerance():
    slick_lat = np.linspace(55.00, 55.05, 20)
    slick_lon = np.full(20, 10.0)
    track_lat = np.linspace(54.95, 55.10, 60)
    background = 1.0 / (60_000.0 * 90_000.0)

    def run(offset_m, age_h):
        lon = np.full(60, 10.0 + offset_m / (111_320.0 * np.cos(np.radians(55.0))))
        return slick.likelihood(
            slick_lat, slick_lon, track_lat, lon, np.full(60, age_h * 3600.0), background
        )

    recent_close = run(300.0, 1.0)
    old_far = run(4000.0, 11.0)  # inside the coverage score's tolerance at that age
    old_close = run(300.0, 11.0)
    assert recent_close > old_close > old_far > 0
    # the coverage score cannot tell the first two apart
    assert (
        slick.score(slick_lat, slick_lon, track_lat, np.full(60, 10.0), np.full(60, 3600.0))[
            "coverage"
        ]
        == slick.score(slick_lat, slick_lon, track_lat, np.full(60, 10.0), np.full(60, 39600.0))[
            "coverage"
        ]
    )


def test_likelihood_ignores_crossing_tracks_and_future_points():
    slick_lat = np.linspace(55.00, 55.05, 20)
    slick_lon = np.full(20, 10.0)
    background = 1.0 / (60_000.0 * 90_000.0)
    crossing = slick.likelihood(
        slick_lat, slick_lon, np.full(60, 55.025), np.linspace(9.9, 10.1, 60),
        np.full(60, 3600.0), background,
    )  # fmt: skip
    future = slick.likelihood(
        slick_lat, slick_lon, np.linspace(54.95, 55.10, 60), np.full(60, 10.0),
        np.full(60, -600.0), background,
    )  # fmt: skip
    assert crossing == 0.0 and future == 0.0
