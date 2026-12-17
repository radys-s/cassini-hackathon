"""Cache files must never execute code while they are read."""

from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
import pytest

from cassini.secure_cache import (
    CHECKSUM_SUFFIX,
    FORMAT,
    load_pickle,
    load_tracks,
    save_pickle,
    save_tracks,
)


def _write_marker(marker: Path) -> None:
    marker.write_text("executed")


class _Payload:
    """A pickle whose only effect is a file, so we can see if it was ever replayed."""

    def __init__(self, marker: Path):
        self.marker = marker

    def __reduce__(self):
        return (_write_marker, (self.marker,))


def _tracks() -> dict:
    return {
        "219000001": {
            "t": np.array([1.0, 2.0]),
            "lat": np.array([56.0, 56.1]),
            "lon": np.array([10.0, 10.1]),
            "sog": np.array([5.0, np.nan]),
            "length_m": 120.0,
            "ship_type": "Cargo",
        },
        "219000002": {
            "t": np.array([3.0]),
            "lat": np.array([57.0]),
            "lon": np.array([11.0]),
            "sog": np.array([0.0]),
            "length_m": None,
            "ship_type": "Tanker",
        },
    }


def test_track_cache_round_trips_arrays_strings_and_none(tmp_path):
    path = tmp_path / "ais-2024-05-19.npz"
    original = _tracks()
    save_tracks(path, original)
    got = load_tracks(path)
    assert list(got) == list(original)
    for mmsi, track in original.items():
        assert list(got[mmsi]) == list(track)
        for field, value in track.items():
            if isinstance(value, np.ndarray):
                np.testing.assert_array_equal(got[mmsi][field], value)
            elif isinstance(value, float) and np.isnan(value):
                assert np.isnan(got[mmsi][field])
            else:
                assert got[mmsi][field] == value


def test_track_cache_refuses_a_pickled_payload(tmp_path):
    marker = tmp_path / "executed"
    path = tmp_path / "ais-tampered.npz"
    # A valid-looking cache whose data field is an object array containing a pickled
    # payload. numpy must refuse it with allow_pickle=False, before it calls __reduce__.
    np.savez(
        path,
        format=np.asarray(FORMAT),
        fields=np.asarray(["payload"]),
        mmsis=np.asarray(["219000001"]),
        **{
            "0__payload__none": np.asarray(False),
            "0__payload": np.array([_Payload(marker)], dtype=object),
        },
    )
    with pytest.raises(ValueError):
        load_tracks(path)
    assert not marker.exists()


def test_model_pickle_round_trips_with_its_checksum(tmp_path):
    path = tmp_path / "ship-model.pkl"
    save_pickle(path, {"threshold": 0.42, "trained_on": ("2024-05-18",)})
    assert load_pickle(path) == {"threshold": 0.42, "trained_on": ("2024-05-18",)}
    assert (path.parent / (path.name + CHECKSUM_SUFFIX)).exists()


def test_model_pickle_rejects_a_tampered_file_before_unpickling(tmp_path):
    marker = tmp_path / "executed"
    path = tmp_path / "ship-model.pkl"
    save_pickle(path, {"threshold": 0.42})
    path.write_bytes(pickle.dumps(_Payload(marker)))  # checksum no longer matches
    with pytest.raises(ValueError, match="checksum mismatch"):
        load_pickle(path)
    assert not marker.exists()


def test_model_pickle_rejects_a_missing_checksum(tmp_path):
    path = tmp_path / "ship-model.pkl"
    save_pickle(path, {"threshold": 0.42})
    (path.parent / (path.name + CHECKSUM_SUFFIX)).unlink()
    with pytest.raises(ValueError, match="no checksum"):
        load_pickle(path)
