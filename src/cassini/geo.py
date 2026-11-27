"""Small geometry helpers that do not need heavy GIS libraries."""

# Named areas of interest (WGS84 lon/lat: west, south, east, north). Add yours here.
AOIS: dict[str, tuple[float, float, float, float]] = {
    "prague": (14.22, 49.94, 14.71, 50.18),
    "prague-vfn": (14.41, 50.07, 14.43, 50.08),  # General University Hospital (VFN), approx.
    "czechia": (12.09, 48.55, 18.86, 51.06),
}


def parse_bbox(text: str) -> tuple[float, float, float, float]:
    """Parse an AOI name from AOIS or 'west,south,east,north' in WGS84 degrees.

    Boxes crossing the 180° meridian are not supported (not needed for Europe).
    """
    if text in AOIS:
        return AOIS[text]
    parts = [p.strip() for p in text.split(",")]
    if len(parts) != 4:
        raise ValueError(f"bbox needs 4 numbers west,south,east,north or a name from {list(AOIS)}")
    west, south, east, north = (float(p) for p in parts)
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError(f"invalid bbox {text!r}: need west<east, south<north, valid degrees")
    return west, south, east, north
