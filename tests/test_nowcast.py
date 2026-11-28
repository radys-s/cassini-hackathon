import numpy as np

from cassini import nowcast as nc


def _track(seconds, east_north_m, sog, cog, lat0=56.0, lon0=11.0):
    r = 6_371_000.0
    en = np.asarray(east_north_m, dtype=float)
    lat = lat0 + np.degrees(en[:, 1] / r)
    lon = lon0 + np.degrees(en[:, 0] / (r * np.cos(np.radians(lat0))))
    n = len(seconds)
    return {
        "t": np.asarray(seconds, dtype=float),
        "lat": lat,
        "lon": lon,
        "sog": np.broadcast_to(np.asarray(sog, dtype=float), (n,)).copy(),
        "cog": np.broadcast_to(np.asarray(cog, dtype=float), (n,)).copy(),
    }


def test_dead_reckoning_is_exact_on_a_straight_line():
    t = np.arange(0, 3 * 3600, 10.0)
    v = 10 * nc.KNOT_MS  # 10 kn due east
    track = _track(t, np.stack([v * t, 0 * t], axis=1), 10.0, 90.0)
    res = nc.run(nc.intervals(track, 1200))
    assert len(res["dr"]) > 100
    assert np.max(res["dr"]) < 5  # metres; only the flat-earth approximation
    assert np.median(res["hold"]) > 1000  # holding still is far off


def test_constant_turn_beats_straight_line_on_a_circle():
    t = np.arange(0, 3 * 3600, 10.0)
    v, omega = 12 * nc.KNOT_MS, np.radians(0.02)  # 0.02 deg/s, gentle turn
    cog = (np.degrees(omega * t)) % 360
    east = v / omega * (1 - np.cos(omega * t))
    north = v / omega * np.sin(omega * t)
    track = _track(t, np.stack([east, north], axis=1), 12.0, cog)
    res = nc.run(nc.intervals(track, 1200))
    assert np.median(res["turn"]) < 20
    assert np.median(res["dr"]) > 3 * np.median(res["turn"])


def test_online_model_learns_a_speed_bias_only_from_reports():
    # AIS reports 10 kn but the ship really makes 9 kn: the learned c1 should drift to 0.9
    t = np.arange(0, 12 * 3600, 10.0)
    v = 9 * nc.KNOT_MS
    track = _track(t, np.stack([0 * t, v * t], axis=1), 10.0, 0.0)
    res = nc.run(nc.intervals(track, 1200), prior_weight=1.0)
    assert abs(res["coef"][0] - 0.9) < 0.02
    late = res["t"] > res["t"].max() - 3600
    early = res["t"] < res["t"].min() + 1800
    assert np.median(res["learned"][late]) < 0.3 * np.median(res["learned"][early])
    assert np.median(res["learned"][late]) < 0.3 * np.median(res["dr"][late])


def test_reports_follow_the_cadence_and_skip_missing_slots():
    t = np.concatenate([np.arange(0, 3600, 30.0), np.arange(5400, 7200, 30.0)])
    idx = nc.reports_from({"t": t}, 1200)
    assert [t[i] for i in idx] == [0, 1200, 2400, 6000]


def test_a_missing_report_drops_the_interval_instead_of_bridging_it():
    t = np.concatenate([np.arange(0, 3600, 10.0), np.arange(6000, 9600, 10.0)])
    track = _track(t, np.stack([0 * t, 5 * t], axis=1), 9.7, 0.0)
    items = nc.intervals(track, 1200)
    assert all(it["t1"] - it["t0"] <= 1800 for it in items)


def test_huber_update_resists_one_wild_report():
    a, b = np.array([0.0, 6000.0]), np.array([0.0, 0.0])
    clean, robust = nc.OnlineBlend(1.0), nc.OnlineBlend(1.0)
    for _ in range(50):
        for m, h in ((clean, None), (robust, 50.0)):
            m.update(a, b, a, h)
    for m, h in ((clean, None), (robust, 50.0)):
        m.update(a, b, np.array([0.0, 60_000.0]), h)  # one fix 54 km off (a GPS glitch)
    assert abs(robust.coef[0] - 1.0) < 0.01
    assert clean.coef[0] > 1.1


def test_course_jump_over_90_degrees_gives_no_turn_estimate():
    assert nc.turn_rate(10.0, 0.0, 30.0, 1200.0) > 0
    assert nc.turn_rate(10.0, 0.0, 190.0, 1200.0) == 0.0
