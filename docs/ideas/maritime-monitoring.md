# Historical maritime monitoring

The decision is where a marine protection analyst should spend their next review
hour. Compare protected areas using historical radar detections, known satellite
coverage and the protection rules in force on each acquisition date. The review
should explain how much evidence exists behind each apparent hotspot.

## Existing capability

Global Fishing Watch already publishes Sentinel-1 vessel detections with AIS
matching and an inferred fishing class. Its map can filter to unmatched detections.
Paolo et al. describe the detection, matching and classification methods and the
2017–2021 study coverage. The combination of radar detections and missing AIS
records is therefore an input. Potential differentiation is an export for a
specific protected-area review that includes applicable rules, inference limits,
survey coverage and a sensitivity analysis across matching assumptions.
[Global Fishing Watch product](https://globalfishingwatch.org/platform-update/2024-may-data-download-portal-new-dataset-released-featuring-vessel-detections-from-sentinel-1-sar/)
[Paolo et al., Nature](https://doi.org/10.1038/s41586-023-06825-8)

## Data access and a candidate replay

Monterey Bay is a candidate because the NOAA boundary inventory returned a
successful anonymous ArcGIS REST response and NOAA publishes a historical 2019
AIS archive. The inventory service-level count response reported 20 features.
That check does not establish which layer contains the target polygon. A
separate California Department of Fish and Wildlife layer dated January 1,
2019 returned a GeoJSON feature for the state marine reserve (1,424.76 ha,
Section 632(b)(81)) and a second for the conservation area (2,192.91 ha,
Section 632(b)(82)). These areas are the provider's polygon attributes. The
full contemporaneous regulations, in-scene AIS and radar detection records
still need to be retrieved before selecting a replay date. An AIS licence and
redistribution check is required before packaging a fixture. The corresponding
Global Fishing Watch record-level extract was not tested in this session.
[NOAA boundary service](https://services3.arcgis.com/5aaQCuq3e4GRvkFG/ArcGIS/rest/services/Marine_Protected_Areas_National/FeatureServer)
[California January 2019 layer](https://services.arcgis.com/DCPX1PuggGH4Tici/ArcGIS/rest/services/CA_oil_spills_and_protected_areas_web_map_WW_WFL1/FeatureServer/420)
[Exact Point Lobos GeoJSON query](https://services.arcgis.com/DCPX1PuggGH4Tici/ArcGIS/rest/services/CA_oil_spills_and_protected_areas_web_map_WW_WFL1/FeatureServer/420/query?where=NAME%20LIKE%20%27%25Lobos%25%27&outFields=NAME,FULLNAME,Type,CCR,Hectares&returnGeometry=true&outSR=4326&f=geojson)
[NOAA 2019 AIS metadata and download](https://www.fisheries.noaa.gov/inport/item/62733)

For a first replay use preprocessed detections, dated boundaries and acquisition
footprints. Report area observed, counts and matching status at the acquisition
time. A coverage-adjusted density needs an observed area denominator for each
scene. Review how counts change with boundary buffers and matching tolerances.
One snapshot says little about fishing behaviour. Missing AIS could reflect
reception, a vessel without a carriage obligation, matching uncertainty or
non-transmission.

## Weekend recommendation

Keep this below the oil-spill replay until a small, redistributable radar records
extract and an independent case reference are in hand. The challenge fit is strong
and the proposed user is identifiable. The buyer and willingness to pay are
hypotheses. An inspection or field-sample location from a compatible GNSS receiver
could support the review later. Browser geolocation cannot attribute a fix to
Galileo, and public AIS records usually cannot do that either.
