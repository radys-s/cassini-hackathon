"""Safe on-disk caches for AIS tracks and the frozen ship model.

The old cache files were pickles. A pickle executes code while it is read, so a file
that reaches ``data/`` from anywhere other than the program that wrote it could run
arbitrary code. This module keeps the two kinds of stored data separate:

* AIS tracks are plain data (numpy arrays, strings, numbers, None). They are stored in
  a ``.npz`` archive and read with ``allow_pickle=False``, so no object is ever
  reconstructed from a byte stream. Old ``.pkl`` tracks are ignored and regenerated.
* The frozen ship model really is a Python/sklearn object and needs pickle. It is only
  loaded from a fixed local path that this repo's training script wrote, and only after
  its SHA-256 matches a sidecar file written next to it. A missing or mismatched sidecar
  is an error, never a reason to unpickle.

A sidecar only proves the pickle has not changed since the local training script wrote
it. Someone who can replace both files already controls this machine; the check is
against a modified or unsafe model file arriving on its own.
"""

from __future__ import annotations

import hashlib
import hmac
import pickle
from pathlib import Path
from typing import Any

import numpy as np

FORMAT = "cassini-tracks-1"
CHECKSUM_SUFFIX = ".sha256"


def save_tracks(path: Path, tracks: dict[str, dict[str, Any]]) -> None:
    """Write {mmsi: {field: value}} as a pickle-free ``.npz`` cache.

    ``value`` may be a numpy array, a string, a number or None. Field names may differ
    between vessels (the Oslo and Danish AIS sources do not carry the same metadata).
    """
    arrays: dict[str, np.ndarray] = {"format": np.asarray(FORMAT), "fields": np.asarray([])}
    mmsis = list(tracks)
    # First-seen order, so a reloaded track keeps the key order it had in memory.
    fields = list(dict.fromkeys(field for track in tracks.values() for field in track))
    arrays["mmsis"] = np.asarray(mmsis)
    arrays["fields"] = np.asarray(fields)
    for i, mmsi in enumerate(mmsis):
        for field in fields:
            track = tracks[mmsi]
            if field not in track:
                continue
            key = f"{i}__{field}"
            value = track[field]
            arrays[f"{key}__none"] = np.asarray(value is None)
            if value is not None:
                arrays[key] = np.asarray(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, **arrays)


def load_tracks(path: Path) -> dict[str, dict[str, Any]]:
    """Read a cache written by :func:`save_tracks`. Reject anything else.

    ``allow_pickle=False`` is the point: a tampered archive cannot make numpy import a
    module or call a constructor, it just fails to load.
    """
    with np.load(path, allow_pickle=False) as archive:
        if "format" not in archive or str(archive["format"]) != FORMAT:
            raise ValueError(f"unrecognised AIS cache {path}; regenerate it")
        mmsis = [str(v) for v in archive["mmsis"]]
        fields = [str(v) for v in archive["fields"]]
        tracks: dict[str, dict[str, Any]] = {}
        for i, mmsi in enumerate(mmsis):
            track: dict[str, Any] = {}
            for field in fields:
                key = f"{i}__{field}"
                marker = f"{key}__none"
                if marker in archive and bool(archive[marker]):
                    track[field] = None
                elif key in archive:
                    value = archive[key]
                    # 0-d arrays hold scalars (strings, lengths); arrays hold AIS fixes.
                    track[field] = value.item() if value.ndim == 0 else value
            tracks[mmsi] = track
    return tracks


def save_pickle(path: Path, obj: Any) -> None:
    """Pickle an object this program built and store its SHA-256 next to it."""
    data = pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.with_name(path.name + CHECKSUM_SUFFIX).write_text(
        hashlib.sha256(data).hexdigest() + "\n", encoding="ascii"
    )


def load_pickle(path: Path) -> Any:
    """Unpickle ``path`` only if its sidecar checksum still matches its bytes.

    Call this with a fixed local path your own program wrote, never with a path from a
    download, an archive or a user.
    """
    checksum = path.with_name(path.name + CHECKSUM_SUFFIX)
    if not checksum.exists():
        raise ValueError(f"no checksum for {path}; regenerate it with the training script")
    expected = checksum.read_text(encoding="ascii").strip()
    data = path.read_bytes()
    if not hmac.compare_digest(hashlib.sha256(data).hexdigest(), expected):
        raise ValueError(f"checksum mismatch for {path}; refusing to unpickle")
    return pickle.loads(data)
