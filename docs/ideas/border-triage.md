# BorderLens change triage

## Product decision

BorderLens is an analyst queue for historical border and critical-infrastructure
changes. It compares aligned Sentinel-1 or Sentinel-2 scenes, groups spatially
coherent changes, and gives an analyst a provenance card to corroborate with AIS,
OSM, or a second sensor. A lead is an observation for review. It is not a finding
of smuggling, hostile intent, or a crime.

The first customer is a national border or customs analysis unit. A secondary
customer is an operator of linear infrastructure or a wind-farm fleet that needs
historical incident review. The buyer pays for reduced manual screening and an
auditable evidence trail, not for an opaque alert score.

## Why this scope

Global Fishing Watch, Copernicus Browser and maritime surveillance services already
provide strong maps and vessel products. A new map would be weak differentiation.
The prototype instead joins three pieces in one review record: a change footprint,
the exact acquisition metadata, and an explicit corroboration state. The narrow
weekend MVP is feasible with public Sentinel catalogue metadata and local COGs.

The system must show the sensor's limits. Sentinel-2 has cloud and daylight gaps.
Sentinel-1 works through cloud and at night but has speckle, geometry and layover.
Neither provides continuous tracking. Missing AIS is a discrepancy, not proof of
illegal activity.

## MVP pipeline

1. Search the Copernicus Data Space STAC catalogue for two dates over a named AOI.
2. Load two aligned single-band rasters and validate shape and georeferencing.
3. Compute absolute change, remove invalid pixels, and group 8-connected regions.
4. Rank regions by pixel count, breaking ties by mean change.
5. Emit a JSON review queue containing pixel footprint, dates, source, resolution,
   area, measured change and unverified status.
6. Let the analyst attach corroboration from a second sensor, OSM, AIS or an
   authoritative report. A future map can convert the pixel footprint using the
   raster transform.

## Scientifically credible model

The baseline is a thresholded absolute difference for optical reflectance or a
log-ratio in dB for calibrated SAR backscatter. The queue ranks connected regions,
not individual pixels. For a production model, thresholds should be estimated from
stable neighbouring pixels or a seasonal baseline, and cloud, incidence-angle,
orbit and acquisition quality masks must be retained. The demo reports no accuracy
number until a labelled case is available.

## Case-study candidates

- A large new clearing, road or structure on a European border, where Sentinel-2
  can show a change larger than its 10 m pixel scale. Verify against OSM and a
  second date before presenting it.
- A historical ship or port-area change with Sentinel-1, where the product is an
  environmental or infrastructure lead. Do not describe an AIS gap as illegal
  activity.

The case study is selected only after the two scenes and their licences are
downloaded and visually checked. A catalogue hit alone is not a result.

## Demo narrative

The analyst selects an AOI and two dates. A before/after view highlights one
coherent region. The evidence card shows the dates, sensor, resolution, pixel
footprint and measured change, then marks the lead unverified. The analyst adds a
second-sensor or public-data check and records either corroborated, unresolved or
discarded. The final screen makes the uncertainty visible.
