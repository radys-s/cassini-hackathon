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

### Verified Galápagos aggregate replay

Downloaded and checked the published MD5 hashes for the study's 10.58 MB
activity grid and 1.14 MB Galápagos boundary archive. Both are distributed
with the version 4 analysis package under CC BY 4.0. The grid contains 139,189
cells globally and summarizes Sentinel-1 observations from 2017–2021. Its 0.2°
cells are derived analysis units. The archive's boundary labels are the study's
references, and jurisdiction decisions require a regulation and boundary in
force at the observation time.
[Analysis archive and licence](https://doi.org/10.6084/m9.figshare.24309475.v4)
[Grid file](https://ndownloader.figshare.com/files/42699010)
[Galápagos boundary file](https://ndownloader.figshare.com/files/44031636)

Save the files as `raster_5th_degree.feather` and `galapagos_mpa_boundaries.csv.zip`
in one directory. Run `uv run --with pyarrow scripts/mpa_grid_review.py data/gfw-study`.
On the tested Windows environment, `uv --system-certs` was needed to install
PyArrow. Both inputs can be cached for offline replay.

| Archive zone | Grid cells intersecting the zone with overpasses | Positive cells entirely inside | Positive cells crossing the boundary |
|---|---:|---:|---:|
| Sustainable Use Zone | 191 | 61 | 108 |
| Galápagos | 109 | 27 | 78 |
| Conservation Zone | 114 | 28 | 80 |

Positive means that the study's AIS-unmatched, model-weighted fishing metric
is above zero. The cells are cumulative over the study window. Do not sum
zones. The two no-take archive records share 97 positive cells. Their union
has 116 positive cells. In the Conservation Zone,
80 of 108 positive intersecting cells cross the boundary. A cell with a
positive metric can contain activity on either side. A positive cell inside
the zone still leaves fishing behaviour, vessel identity and authorization
unresolved. The demo can switch between all intersecting cells and wholly
contained cells to show exactly which evidence would be retained for review.
Raw detections with acquisition times are required for an incident-level
case. The 710,989-byte archive named
`no_take_mpas_dark_detections_top15.csv.zip` contains 15 boundary records.
The full record-level study ZIP is 1.73 GB and was not downloaded.

Clipping the archived Conservation Zone at 0.70°N leaves 45 positive
intersecting cells, including 21 wholly inside and 24 crossing the clipped
boundary. This sensitivity cut uses the latitude in the original 2016
Agreement No. 026-A. The subsequent Agreement No. 093 replaces that
sanctuary delimitation with a boundary defined by eastern and western
coordinates and excludes Bajo Norte de la isla Pinta. The archive's
`no_take` field is a study classification. An event-level legal review
needs the official boundary, applicable rule and relevant permit records
for the event date.
[Original Agreement No. 026-A, Articles 1–3](https://faolex.fao.org/docs/pdf/ecu166180.pdf)
[Amending Agreement No. 093, Articles 1–2](https://www.galapagos.gob.ec/wp-content/uploads/downloads/2016/10/Acuerdo_Ministerial_N093_Reforma_Santuario_Marino.pdf)

![The same radar grid evaluated under two spatial rules. The count drops from 108 positive overlapping cells to 28 wholly inside the archived zone.](../assets/galapagos-boundary-review.png)

Demo caption: 108 positive 0.2° cells overlap the archived Conservation Zone.
Eighty cross its boundary and 28 lie wholly inside. Positive means a
model-weighted AIS-unmatched fishing score above zero over 2017–2021.
This supports area screening. Vessel identification and fishing activity
require finer and independently corroborated observations.
[Adapted from Paolo et al., analysis archive v4, CC BY 4.0](https://doi.org/10.6084/m9.figshare.24309475.v4)

For a 30-second demo, ask the audience whether to request the source scenes
for all 108 cells. Reveal the 80 crossing the boundary. Keep those open for
spatial verification and request timestamped observations for the 28 wholly
inside. The decision an analyst makes on screen is which evidence needs a
better location before any case review.

Add `--figure docs/assets/galapagos-boundary-review.png` to regenerate the
two-panel comparison offline from the same files.

### Southwest Rockall authorisation case

Ireland's Sea-Fisheries Protection Authority reports a guilty plea for fishing
without authorisation in the southwest Rockall zone between 14 and 19 May
2020. Article 5 of Regulation (EU) No 1236/2010 describes the authorised-vessel
lists for the NEAFC Regulatory Area. The February 2020 version of Implementing
Regulation (EU) No 433/2012 sets out how Member States report authorisations
and changes. The NEAFC map shows the broader Regulatory Area. The public case
summary does not specify a smaller case polygon or a precise incident track.
[SFPA case outcome](https://www.sfpa.ie/Who-We-Are/News/Details/master-of-fishing-vessel-fined-for-illegal-fishing-activity)
[Regulation (EU) No 1236/2010](https://eur-lex.europa.eu/eli/reg/2010/1236/oj)
[Implementing Regulation (EU) No 433/2012, February 2020 text](https://eur-lex.europa.eu/eli/reg_impl/2012/433/2020-02-11/eng)
[NEAFC Regulatory Areas map](https://neafc.org/managing_fisheries/measures/ra_map)

The team's Global Fishing Watch query returned ten apparent-fishing events for
the case vessel in May 2020. All ten fell between 15 May 00:33 UTC and 18 May
15:16 UTC. GFW reported high seas and NEAFC region tags for each event, with
no corresponding public authorisation. Its vessel profile lists a NEAFC
authorisation beginning on 22 May 2020. Event positions summarise inferred
fishing activity. The authority's case outcome independently establishes the
offence. Count the ten events as one case when evaluating the workflow.
[Global Fishing Watch Events API](https://api-doc.globalfishingwatch.org/our-apis/documentation/docs/v3/events)

### Dogger Bank scallop closure case

The UK Marine Management Organisation published a confirmed case from July
2020. Its surveillance flight photographed scallop dredging, vessel monitoring
system records placed the dredger in the closed area on two occasions, and the
master admitted dredging. The public case summary gives the month. Exact event
times, track points and the surveillance image still need to be recovered for
an independent replay. The two occurrences share a case and vessel, so they
should stay together in any evaluation split.
[MMO court case](https://www.gov.uk/government/news/court-action-for-illegal-scallop-fishing)

The initial king scallop closure ran from 12 July to 8 August 2020 and
covered ICES rectangles 39F1, 39F2, 39F3, 38F1, 38F2, 38F3, 37F1 and 37F2.
The spatial layer gives the union as 1–3°E at 54–54.5°N and 1–4°E at
54.5–55.5°N. Rectangle 37F3 falls outside the union. Use the eight-cell
closure and the applicable licence condition for the historical check.
[MMO closure notice](https://www.gov.uk/government/news/suspension-of-scallop-fishing-in-parts-of-the-north-sea)
[ICES rectangle layer](https://services.arcgis.com/JJzESW51TqeY9uat/ArcGIS/rest/services/Offshore_Wind_and_Byelaws__Stage_3__WFL1/FeatureServer/1)

The team's Global Fishing Watch search resolved six historical identities for
the same MMSI. Querying those identities for June–August 2020 returned seven
apparent-fishing events, all in the English Channel. It returned zero in the
Dogger Bank closure cells. The public event feed therefore missed the known
case in this comparison. This check does not distinguish missing AIS fixes
from an event-classifier miss or gaps in the available data product.
[Global Fishing Watch Events API](https://api-doc.globalfishingwatch.org/our-apis/documentation/docs/v3/events)

The evidence card should show the closure and its effective date, a
timestamped location or track if available, and the evidence for the type of
activity. Compare the confirmed case against a transit or boundary-ambiguous
example. Measure whether the review distinguishes a lead worth corroborating
from presence alone. The court case supplies the outcome for the positive
example. One positive illustrates the workflow, while estimating accuracy
requires a larger set of independently resolved cases.

### Point Lobos candidate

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
