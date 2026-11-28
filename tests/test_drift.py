import numpy as np

from cassini import drift


def uniform_forcing(u_cur=0.0, v_cur=0.0, u_wind=0.0, v_wind=0.0, hours=48):
    times = np.arange(hours + 1) * 3600.0
    lats = np.array([44.0, 45.0, 46.0])
    lons = np.array([36.0, 37.0, 38.0])
    shape = (len(times), 3, 3)
    return drift.Forcing(
        times=times,
        lats=lats,
        lons=lons,
        u_cur=np.full(shape, u_cur),
        v_cur=np.full(shape, v_cur),
        u_wind=np.full(shape, u_wind),
        v_wind=np.full(shape, v_wind),
        source="test",
    )


STILL = drift.DriftParams("test", 0.03, 0.03, diffusion_m2s=0.0)


def test_current_alone_moves_particles_by_speed_times_time():
    f = uniform_forcing(u_cur=0.5)  # 0.5 m/s eastward
    r = drift.simulate(f, 45.0, 36.5, 0.0, hours=10, params=STILL, n=50, release_radius_m=0.0)
    moved = drift.distance_m(45.0, 36.5, r.lat[-1], r.lon[-1])
    assert np.allclose(moved, 0.5 * 36000, rtol=0.01)
    assert np.all(r.lon[-1] > 36.5)
    assert np.allclose(r.lat[-1], 45.0, atol=1e-6)


def test_wind_adds_its_windage_fraction():
    f = uniform_forcing(v_wind=10.0)  # 10 m/s towards north, 3 % windage
    r = drift.simulate(f, 45.0, 36.5, 0.0, hours=10, params=STILL, n=20, release_radius_m=0.0)
    moved = drift.distance_m(45.0, 36.5, r.lat[-1], r.lon[-1])
    assert np.allclose(moved, 0.03 * 10.0 * 36000, rtol=0.01)
    assert np.all(r.lat[-1] > 45.0)


def test_deflection_turns_drift_to_the_right_of_the_wind():
    f = uniform_forcing(v_wind=10.0)
    p = drift.DriftParams("test", 0.03, 0.03, deflection_deg=20.0, diffusion_m2s=0.0)
    r = drift.simulate(f, 45.0, 36.5, 0.0, hours=5, params=p, n=5, release_radius_m=0.0)
    assert np.all(r.lon[-1] > 36.5)  # wind blows north, drift bends east


def test_windage_range_spreads_the_cloud_along_the_wind():
    f = uniform_forcing(v_wind=10.0)
    p = drift.DriftParams("test", 0.01, 0.04, diffusion_m2s=0.0)
    r = drift.simulate(f, 45.0, 36.5, 0.0, hours=10, params=p, n=500, release_radius_m=0.0)
    moved = drift.distance_m(45.0, 36.5, r.lat[-1], r.lon[-1])
    assert moved.min() < 0.012 * 10 * 36000
    assert moved.max() > 0.038 * 10 * 36000


def test_diffusion_grows_like_sqrt_of_time():
    f = uniform_forcing()
    p = drift.DriftParams("test", 0.0, 0.0, diffusion_m2s=10.0)
    r = drift.simulate(f, 45.0, 36.5, 0.0, hours=10, params=p, n=4000, release_radius_m=0.0)
    north = np.radians(r.lat[-1] - 45.0) * drift.EARTH_RADIUS_M
    assert np.isclose(north.std(), np.sqrt(2 * 10.0 * 36000), rtol=0.1)


def test_particles_beach_and_stop_at_the_coast():
    f = uniform_forcing(u_cur=1.0)

    def land(lat, lon):
        return lon > 36.6

    r = drift.simulate(f, 45.0, 36.5, 0.0, hours=10, params=STILL, n=30, is_land=land)
    assert r.fraction(drift.BEACHED) == 1.0
    assert np.all(r.lon[-1] <= 36.6)
    assert np.all(r.beached_at < 4 * 3600)  # 0.1 deg of longitude is ~7.9 km, 1 m/s


def test_leaving_the_grid_is_reported_not_extrapolated():
    f = uniform_forcing(u_cur=5.0)
    r = drift.simulate(f, 45.0, 37.9, 0.0, hours=10, params=STILL, n=10, release_radius_m=0.0)
    assert r.fraction(drift.OUT_OF_DOMAIN) == 1.0
    assert np.all(r.lon[-1] <= 38.0)


def test_continuous_release_holds_particles_until_their_time():
    f = uniform_forcing(u_cur=0.5)
    r = drift.simulate(
        f, 45.0, 36.5, 0.0, hours=4, params=STILL, n=400, release_radius_m=0.0, release_hours=4.0
    )
    moved = drift.distance_m(45.0, 36.5, r.lat[-1], r.lon[-1])
    assert moved.max() <= 0.5 * 4 * 3600 * 1.01
    assert moved.min() < 0.5 * 600 * 3  # the last ones have barely started


def test_arrivals_reports_share_and_first_time():
    f = uniform_forcing(u_cur=1.0)

    def land(lat, lon):
        return lon > 36.6

    r = drift.simulate(f, 45.0, 36.5, 0.0, hours=10, params=STILL, n=50, is_land=land)
    a = drift.arrivals(r, {"east": (45.0, 36.6), "far": (44.2, 37.9)}, radius_m=3000)
    assert a["east"]["share"] == 1.0
    assert 0 < a["east"]["first"] <= a["east"]["median"]
    assert a["far"] == {"share": 0.0, "first": None, "onset": None, "median": None}


def test_search_area_contains_the_requested_share():
    f = uniform_forcing()
    p = drift.DriftParams("test", 0.0, 0.0, diffusion_m2s=50.0)
    r = drift.simulate(f, 45.0, 36.5, 0.0, hours=6, params=p, n=2000, release_radius_m=0.0)
    area = drift.search_area(r, step=-1, quantile=0.9)
    d = drift.distance_m(r.lat[-1], r.lon[-1], area["lat"], area["lon"])
    assert np.isclose(np.mean(d <= area["radius_m"]), 0.9, atol=0.01)


def test_result_is_labelled_as_a_prediction_with_its_source():
    r = drift.simulate(uniform_forcing(), 45.0, 36.5, 0.0, hours=1, params=STILL, n=5)
    assert r.kind == "predicted"
    assert r.forcing_source == "test"


def _onshore_then_offshore():
    f = uniform_forcing(v_wind=10.0, hours=48)
    v = f.v_wind.copy()
    v[12:] = -10.0  # after 12 h the wind turns and blows away from the coast
    return drift.Forcing(f.times, f.lats, f.lons, f.u_cur, f.v_cur, f.u_wind, v, "test")


def _north_coast(lat, lon):
    return lat > 45.05


def test_stranded_particles_stay_ashore_by_default():
    r = drift.simulate(
        _onshore_then_offshore(),
        45.0,
        36.5,
        0.0,
        hours=40,
        params=STILL,
        n=100,
        is_land=_north_coast,
    )
    assert r.fraction(drift.BEACHED) == 1.0
    assert r.strand_t.size == 100


def test_refloating_lets_them_leave_when_the_wind_turns_and_keeps_the_first_stranding():
    p = drift.DriftParams("test", 0.03, 0.03, diffusion_m2s=0.0, refloat_half_life_h=1.0)
    r = drift.simulate(
        _onshore_then_offshore(), 45.0, 36.5, 0.0, hours=40, params=p, n=100, is_land=_north_coast
    )
    assert r.fraction(drift.AFLOAT) > 0.95
    assert np.median(r.lat[-1]) < 44.9
    assert not np.isnan(r.beached_at).any()  # all of them did touch the coast first
    assert r.beached_at.max() < 12 * 3600
    hit = drift.arrivals(r, {"coast": (45.05, 36.5)}, radius_m=5000)["coast"]
    assert hit["share"] == 1.0 and hit["first"] < 12 * 3600


def test_state_history_tracks_release_and_stranding():
    r = drift.simulate(
        _onshore_then_offshore(),
        45.0,
        36.5,
        0.0,
        hours=30,
        params=STILL,
        n=200,
        release_hours=3,
        is_land=_north_coast,
    )
    assert r.state.shape == r.lat.shape
    assert (r.state[0] == drift.NOT_RELEASED).mean() > 0.9
    assert (r.state[-1] == drift.BEACHED).all()


def test_backward_run_returns_to_where_the_forward_run_started():
    f = uniform_forcing(u_cur=0.3, v_cur=-0.1, u_wind=6.0, v_wind=4.0)
    fwd = drift.simulate(f, 45.0, 36.5, 0.0, hours=12, params=STILL, n=10, release_radius_m=0.0)
    end_lat, end_lon = float(fwd.lat[-1][0]), float(fwd.lon[-1][0])
    back = drift.simulate(
        f,
        end_lat,
        end_lon,
        12 * 3600.0,
        hours=12,
        params=STILL,
        n=10,
        release_radius_m=0.0,
        backward=True,
    )
    assert back.times[-1] == 0.0
    assert drift.distance_m(45.0, 36.5, back.lat[-1], back.lon[-1]).max() < 50


def test_current_error_widens_the_cloud_linearly_in_time():
    f = uniform_forcing(u_cur=0.2)
    p = drift.DriftParams("test", 0.0, 0.0, diffusion_m2s=0.0, current_error_ms=0.1)
    r = drift.simulate(f, 45.0, 36.5, 0.0, hours=24, params=p, n=4000, release_radius_m=0.0)
    spread = [float(np.std((r.lat[k] - r.lat[k].mean()) * 111_195.0)) for k in (12, 24)]
    assert abs(spread[0] - 0.1 * 12 * 3600) / (0.1 * 12 * 3600) < 0.06
    assert abs(spread[1] / spread[0] - 2.0) < 0.05
    centre = drift.distance_m(45.0, 36.5, r.lat[-1].mean(), r.lon[-1].mean())
    assert abs(centre - 0.2 * 86400) < 600  # the centre still follows the current


def test_onset_needs_a_share_of_the_particles_not_a_single_one():
    r = drift.simulate(
        uniform_forcing(v_wind=10.0),
        45.0,
        36.5,
        0.0,
        hours=20,
        params=STILL,
        n=200,
        is_land=_north_coast,
    )
    r.strand_t = np.sort(r.strand_t)
    r.strand_t[0] = 60.0  # one stray particle far ahead of the rest
    a = drift.arrivals(r, {"coast": (45.05, 36.5)}, radius_m=8000, onset_share=0.05)["coast"]
    assert a["first"] == 60.0
    assert a["onset"] > 3600.0
    none = drift.arrivals(r, {"far": (44.2, 37.8)}, radius_m=2000)["far"]
    assert none["onset"] is None and none["share"] == 0.0
