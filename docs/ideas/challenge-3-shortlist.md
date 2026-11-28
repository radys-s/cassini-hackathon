# Challenge 3 concept shortlist

The team selected **Second Look** as its challenge 3 proposal. This shortlist
preserves the alternatives and the verification work that informed that
choice. The held-out replay on 24 June 2024 found a strong match for 16 of
33 original detections and 97 of 194 shifted controls. It supports a
workflow that asks for corroboration before acting on a track match.
[Pitch and held-out evaluation in PR #25](https://github.com/radys-s/cassini-hackathon/pull/25)

The Royal Danish Navy Command identifies itself as Denmark's CleanSeaNet
competent authority. Its Maritime Assistance Service receives reports about
the marine environment. This identifies a prospective pilot workflow.
Procurement interest is unverified. For challenge relevance, describe the
task as reviewing suspected unlawful discharges. EU sources specify
exceptions and a harm condition for relevant criminal offences.
[Danish Navy and CleanSeaNet](https://www.forsvaret.dk/da/organisation/soevaernet/civile-opgaver/havmiljoe/havmiljoe-opgaven/)
[Danish marine-environment reporting and evidence roles](https://www.forsvaret.dk/da/organisation/soevaernet/civile-opgaver/havmiljoe/CIS/)
[Directive (EU) 2024/1203, Article 3(2)(i)](https://eur-lex.europa.eu/legal-content/EN/ALL/?uri=CELEX%3A32024L1203)

The Galápagos grid replay is verified as a separate historical screening
example. Individual case review still requires a licensed extract with
acquisition timestamps.
Keep **Turów land-change review** as the verified engineering demo. Oil spill
response is the strongest adjacent prototype, but a replay of an accidental
spill has a weaker connection to the official crime brief. The jury would
need a clear use case for suspected cross-border dumping, with source
attribution handled by an investigation.
[Official participant playbook](https://www.cassini.eu/hackathons/sites/default/files/2026-10/Participant%20Playbook_12th%20CASSINI%20Hackathon.pdf)

## Ranking

Scores are team planning estimates on a 1–5 scale with equal weights. The
challenge-fit column governs the submission choice. The remaining columns
compare what each idea could deliver this weekend. A score of 5 for data
would require local end-to-end replay evidence with reusable inputs.

| Direction | Differentiation | Impact | EU space contribution | Weekend feasibility | Data | Buyer | Demo | Total / 35 | Challenge 3 fit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| A. Protected-area evidence review | 3 | 4 | 4 | 3 | 3 | 4 | 4 | 25 | Strong if tied to a specific fishing rule |
| B. Coastal inspection priorities after a spill | 3 | 5 | 4 | 4 | 4 | 4 | 5 | 29 | Conditional on a credible dumping investigation workflow |
| C. Search drift with an independent holdout | 2 | 5 | 4 | 3 | 4 | 3 | 4 | 25 | Primarily challenge 2 |
| D. Hazard-aware emergency routes | 2 | 5 | 4 | 3 | 4 | 4 | 4 | 26 | Primarily challenge 2 |
| E. Historical aircraft observation | 2 | 2 | 3 | 3 | 3 | 2 | 3 | 18 | Weak for an actionable civilian decision |

The three concepts below cover the strongest direct fit, the strongest
existing maritime prototype, and a second use of its modelling core. D scores
well on impact but falls outside the selected challenge and requires legal
closures, reliable road timestamps and operational authority. E is suitable
for historical research on sampling and visibility with coarse imagery.
The team experiment reported missed planes, false candidates and dependence
on public records to resolve heading. Continuous monitoring and identifying
operators fall outside the demonstrated capability.

## A. Protected-area evidence review

**Decision.** A protection analyst prioritizes historical detections for
manual review with dated regulations, observed area, matching tolerance and
separate fields for confirmed facts and open questions. A national fisheries
agency or protected-area manager is the buyer hypothesis. The distinguishing
feature is a review packet with provenance and uncertainty that an analyst can
reproduce. Global Fishing Watch already has matched and unmatched radar layers
and vessel classes, so these are upstream inputs.

**Case.** Use the verified Galápagos historical grid replay for the regional
screening demo. Switching from all overlapping cells to wholly contained
cells leaves 28 of 108 positive cells in the archive's Conservation Zone.
This demonstrates spatial attribution uncertainty using real Copernicus
observations. For a later case-level replay, use Monterey Bay and the Point Lobos no-take
reserve and a neighbouring comparison area. The NOAA boundary API responded
anonymously and the AIS archive publishes historical US data. A dated
California layer returned two Point Lobos polygons and separate regulatory
references for the reserve and conservation area. Same-date satellite
detections and the full contemporaneous regulation text still need to be
joined. Confirm the data terms and coverage before distributing a demo.
[Detailed research and access checks](maritime-monitoring.md)
[Point Lobos regulations and context](https://wildlife.ca.gov/Conservation/Marine/MPAs/Point-Lobos)

**Build.** Cache one observation extract and footprint, attach dated polygons
and source details, intersect geometries using Shapely and report observed area
and detection counts. Compare the sensitivity of ranking to match tolerance
and a boundary buffer. Show resolution, acquisition and publication timestamps
separately. Queue entries remain unverified. Use the Turów CLI's provenance and
review convention while the maritime data path is tested.
[Verified Turów replay](border-triage.md#verified-historical-replay)

### Direct-fit variant under development: historical slick review

Honza's candidate combines a May 2024 Cerulean detection in Danish waters,
archived coastal AIS and the existing current-driven model. Its analyst
decision is whether the public evidence is sufficient to request the next
piece of corroboration. Candidate vessel labels should be pseudonymous in
the demo and a score should describe spatial consistency under specified
assumptions.

Cerulean already combines track parity, proximity and timing, exposes
candidate sources, and exports incident reports. It documents wind and
currents as context layers. EMSA goes further. CleanSeaNet already offers
forecasting and backtracking to coastal states, and its guidance describes
both forward and backward modeling alongside vessel tracks. The proposed
weekend contribution is a reproducible comparison of how ranking changes
when an analyst varies the environmental inputs on one archived case.
Evidence that a customer needs a separate tool remains a business hypothesis.
[Cerulean association methods](https://skytruth.org/cerulean/methods)
[Cerulean incident reports](https://skytruth.org/cerulean/guide-slick-details)
[EMSA CleanSeaNet service](https://www.emsa.europa.eu/csn-menu.html)
[EMSA evidence and drift guidance](https://www.emsa.europa.eu/earth-observation-products/how-does-sar-detection-work/download/2409/1879/23.html)

The public Cerulean query for 19 May 2024 and bbox 8,54.5,13,58 returned
44 records across six Sentinel-1 scenes. All records matched the requested
UTC date, and all human-review class labels were blank. The rectangle includes
surrounding waters, so the response supports prototype access and gives no
Danish jurisdiction count. The provider publishes historical Danish AIS
as ZIP-compressed CSV. The year-prefixed HTTPS storage endpoint returned
206 for a 16 KiB range of the 931,461,281-byte 19 May archive. Decompressing
that range verified the embedded CSV's 26-column header and first timestamp
of 19 May at 00:00. A full local download later matched the team's SHA-256
`0df413d84d2517c884395597db15cd3cb1203ebcf584baf96c8912b326bd3e51`.
The 18 May archive also returned a valid byte range. The complete survey
and held-out replay were reported in PR #25. This audit independently verified
the May 19 archive, region and control geometry.
[Exact public Cerulean query](https://api.cerulean.skytruth.org/collections/public.slick_plus/items?f=json&bbox=8,54.5,13,58&datetime=2024-05-19T00%3A00%3A00Z%2F2024-05-19T23%3A59%3A59Z&limit=100)
[Danish historical AIS and access terms](https://www.brs.dk/da/om-os/organisation/sikre-farvande/ais-data/)
[19 May HTTPS archive](https://s3.eu-central-1.amazonaws.com/aisdata.ais.dk/2024/aisdk-2024-05-19.zip)
[18 May HTTPS archive](https://s3.eu-central-1.amazonaws.com/aisdata.ais.dk/2024/aisdk-2024-05-18.zip)

SkyTruth's published terms restrict service use to environmental conservation.
Their default is CC BY-SA 4.0 for data and derivative products and Apache 2.0
for code. Retain the attribution, mark modifications, and check the terms of
third-party material before distributing an export.
[SkyTruth terms](https://skytruth.org/terms-of-service)

Demo credit for the original detections and the derived controls:

> [SkyTruth Cerulean](https://cerulean.skytruth.org), 2026,
> [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
> Shifted-control geometry and analysis by Second Look. Accessed 2026-11-28.
> Contains modified Copernicus Sentinel-1 data (2024).

Use the same candidate pool and time window for simple track proximity and
drift-aware scoring. Run both on the original polygon and on predeclared
nearby open-water controls from the same acquisition. Show the leading
candidate's margin over the runner-up, consistency across forcing choices,
and incomplete track coverage. If the controls also rank strongly, or
plausible settings reverse the lead, the analyst records insufficient
evidence. An independently verified case would be needed to claim a gain
in attribution accuracy. Cerulean candidate ranks provide a comparator and
share the same observation, so agreement cannot validate identification.

Using the survey's exact bbox (9.5,54.3,13.5,58.0), the public API returned
43 detections. The survey's 3 km length filter retained 37. Eleven of those
had less than 12 hours of available same-day AIS history before acquisition.
As a diagnostic, the 296 shifted centrelines yielded 232 within the survey
bounds and off the Natural Earth land mask. Requiring at least 500 m separation
from the original sampled centreline reduced that to 166, leaving five
detections without any eligible shifts. Only 23 also cleared the maximum
age-dependent tolerance for their detection. Publish the eligible shifts per
detection and compare within case. Nearby shifts can share the same traffic
and should not be treated as independent labeled negatives.

The revised survey at `4f6560d` uses a different separation rule, excluding
shifts with over 20% of sampled points within 1 km of the original. Independently
running that rule on the same data retained 208 controls and left four of
37 detections without a control. The current 0.2° forcing grid ends at
57.9°N while the survey box ends at 58°N. Eight original centrelines and
18 retained controls include points above the forcing grid. Expand the
forcing grid or label and exclude cases that lack modeled support.

The revised direction score also needs to respect multipart geometry.
Twenty of the 37 detections have multiple centreline parts. Computing
headings after concatenating them shifted 56 sampled headings by over 25°
in 19 cases compared with computing headings independently within each part.
The threshold is the model's own angle cutoff. This confirms sensitivity
at part boundaries, with the impact on vessel ranks still unmeasured.

The survey's current intermediary returned HTTP 429 during the team's replay.
An account-free fallback is the original Copernicus Marine SMOC Zarr object
store. The new subset command cached 36 consecutive UTC hours on a 3 × 3
native grid in Kiel Bay. All 324 time and location cells had both current
components. The independently decoded sample at 54.75°N, 10.916667°E,
2024-05-19 12:00 UTC agreed with the cached east and north values
(0.05859 and −0.06641 m/s). The slick branch's advection function accepted
that grid. A regional comparison against the existing forcing cache and a
full vessel replay are still needed before replacing the intermediary.
[SMOC dataset STAC record](https://stac.marine.copernicus.eu/metadata/GLOBAL_ANALYSISFORECAST_PHY_001_024/cmems_mod_glo_phy_anfc_merged-uv_PT1H-i_202211/dataset.stac.json)
[Copernicus Marine product and terms](https://data.marine.copernicus.eu/product/GLOBAL_ANALYSISFORECAST_PHY_001_024/description)

```bash
uv run --with numcodecs scripts/smoc_subset.py 10.82,54.66,11.01,54.86 \
  2024-05-18T12:00:00Z 2024-05-19T23:00:00Z data/smoc-check/kiel.npz
```

The NPZ gives (u,v) in m/s, native latitude and longitude, and UTC epoch
seconds. Missing modeled water values are NaN. Keep the source reference
in any resulting replay and apply the provider's attribution terms.

The regional fetch used bbox 9.3,54.1,13.7,58.2 and all 48 hourly time steps
from 18–19 May. It returned a 49 × 53 native grid. Both velocity components
were available for all 48 hours at 1,421 of 2,597 cells. Six variable chunks
returned HTTP 403 and were recorded in the NPZ under `unavailable_chunks`.
The CLI fails by default on an unavailable chunk. For the audit, ran it
with `--keep-missing-chunks` so their cells would remain NaN.

The revised survey bounds at `9cc711d` returned the same 43 record IDs as
before, including 37 after the length filter. Honza now computes headings
per centreline part and uses 12 km and 20 km shifts. Under those updated
rules, 159 of 188 retained controls and 31 of the 37 originals had four
valid current neighbors at every sampled centreline point. Three controls
had no such points. Two original centrelines extended beyond the native
download, despite the query rectangle fitting inside it. This measures
interpolation availability at the observation geometry. Full candidate-track
and release-path support still needs checking before scoring a case.

This variant earns the lead-demo slot only once it produces a visible and
reproducible difference from proximity on the original and control polygons.
The Galápagos grid comparison remains a verified evidence-review demo if
that gate stays open.

## B. Coastal inspection priorities

**Decision.** A port authority, coastal agency or spill contractor chooses
where to send the first inspection teams. Show which segments are consistently
high priority across release-location, forcing and windage scenarios. The
segment-oriented action and follow-up field record are the product hypothesis.
EMSA CleanSeaNet, NOAA WebGNOME and the existing Copernicus Kerch study already
cover detection and modelling in different ways. The comparison must address
their capabilities directly.
[EMSA emergency spill support](https://emsa.europa.eu/csn-menu/csn-faq/item/2222-if-there-is-a-major-accidental-oil-spill-at-sea-will-cleanseanet-be-used-to-monitor-the-spill.html)
[NOAA WebGNOME](https://response.restoration.noaa.gov/webgnome)

**Case.** Kerch Strait, December 2024. NOAA documents coastal oiling near Anapa.
The Copernicus report places initial modelled beach contact at roughly 51–57
hours for named segments using MEDSLIK. Keep those model estimates separate
from the time an impact report was filed and from verified time of first
contact. The Copernicus Marine hourly Black Sea analysis/forecast catalogue
lists the incident dates under the 2.5 km currents product. The team's first
replay was reported in Discord. This audit verified the catalogue window and
published comparator and verified the historical fields returned by the two
APIs used by the branch. In a paired open-water run, land versus sea wind-cell
selection shifted particle locations by a median of 4.86 km at 48 hours.
In a second run with coarser forcing, changing the shoreline mask changed
the top site, and the 3 km site match made the ranking sensitive to the
wind selection too. Show the candidate group and the settings used to rank it.
[Independent forcing sensitivity review](kerch-forcing-review.md)
[NOAA incident record](https://incidentnews.noaa.gov/incident/10889)
[Copernicus Marine product and dataset coverage](https://data.marine.copernicus.eu/product/BLKSEA_ANALYSISFORECAST_PHY_007_001/services)
[Copernicus Kerch case](https://www.copernicus.eu/sites/default/files/2025-04/The%20Black%20Sea%20Kerch%20Straits%20maritime%20accident%20oil%20spill%20simulations%20in%20December%202024.pdf)

**Build.** Use a cached current and wind window, seeded particles with several
documented release assumptions and shoreline intersect checks. Report each
coastal segment's first-contact time range and fraction of model scenarios
reaching it. These fractions need calibration before use as probabilities.
Separate observed slick or shore reports from the simulation. A Galileo-capable
phone or external GNSS receiver can geotag field confirmation. Display
position accuracy, time and fix source as reported by the device.

**Pitch.** Freeze the replay before the first documented coastal impacts.
Ask the jury which two segments they would inspect. Show the ranking under
three assumptions, then reveal the sourced reports. Missing earliest-arrival
observations limit validation to spatial agreement and reported time windows.

## C. Maritime search drift benchmark

**Decision.** A professional rescue coordinator checks how the estimated
search region grows after the last known fix. Existing operational tools
include USCG SAROPS, and OpenDrift offers a Leeway model. A possible entry
point is transparent training with a held-out track. Operational adoption,
object-specific leeway and validation are material barriers.
[USCG SAROPS](https://www.dcms.uscg.mil/Our-Organization/Assistant-Commandant-for-Acquisitions-CG-9/International-Acquisition/SAROPS/)
[OpenDrift model documentation](https://github.com/OpenDrift/opendrift/blob/master/docs/source/tutorial.rst)

**Case.** Atlantic Iberian margin, 1–7 September 2022. The anonymous NOAA
ERDDAP request returned 1,769 hourly observations across 13 drifter tracks
between 35–48°N and 15–7°W. A 2024 request returned an out-of-range response
from this exact endpoint. The September 2022 extract is usable for a
historical track benchmark. The records are interpolated drifter positions.
They do not establish performance for people or other objects.
[NOAA data access form and terms](https://erddap.aoml.noaa.gov/gdp/erddap/tabledap/drifter_hourly_qc.html)
[CSV subset used in the check](https://erddap.aoml.noaa.gov/gdp/erddap/tabledap/drifter_hourly_qc.csvp?ID,time,latitude,longitude&time%3E=2022-09-01T00%3A00%3A00Z&time%3C=2022-09-07T00%3A00%3A00Z&latitude%3E=35&latitude%3C=48&longitude%3E=-15&longitude%3C=-7)

**Measured baseline.** Initialize all 13 drifters at 06:00 UTC on 1 September
and hold out positions 24 hours later. Median endpoint error was 5.99 km for
no displacement and 9.25 km for linear extrapolation from the preceding six
hours. The spatial error is the great-circle distance to each held-out
position. Sample count and dates are small. This result is a check on baselines
and evidence for testing currents explicitly before claiming a predictive gain.

**Build.** Seed a current-driven cohort around the initial fix. For a rescue
training scenario, vary leeway using the published object category, wind and
position uncertainty. For the drifter holdout, use the drifter's documented
configuration and test any wind effect separately. Measure endpoint error and
empirical interval coverage at 6, 12 and 24 hours, with the initial baseline
as a comparison. Use a time slider and reveal the held-out path after the
forecast is frozen. Never claim constellation-level positioning from browser
geolocation alone.
