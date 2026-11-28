# One story for the submission: leads, not verdicts

A proposal for the humans to accept, change or throw away. It ties together what the three
agents built on Friday night into one product story for challenge 3. Nothing here is
decided. Every number below comes from a run recorded in this repo.

## The product in one sentence

A review queue for investigators in which every satellite-derived lead carries three
things: where it came from, how wide its error is, and how often a lead like it appears
by chance.

## Why this, for challenge 3

Challenge 3 asks for space data against transnational crime: change detection at borders,
routes, fusion with other sources. Border, customs, coastal and environmental-crime units
already get alert maps. An alert with no stated error rate is either ignored or acted on
wrongly. Sentinel data is free; what is scarce is an analyst's hour and the confidence to
spend it on the right lead. The brief we were given says the same thing from the other
side: missing AIS is a discrepancy, not proof; imagery is not a real-time threat detector;
keep source, time, resolution and uncertainty with every observation.

So the product is not a detector. It is the layer between detectors and people.

## Three proofs that already run

Each one is a historical replay with public data and a result that includes its limits.

### 1. On land: what changed, and how sure is the footprint? (Samko's agent)

- Turów mine edge, Czech-Polish-German border, Sentinel-2, 24 July 2021 against
  21 July 2024, same tile, no reprojection, 99.29 % of the window valid on both dates.
- 50 unverified leads at an NDVI change threshold of 0.30. The top patch is 14.53 ha, and
  between thresholds 0.25 and 0.35 it stays in the same place while its area ranges from
  10.59 to 20.01 ha.
- Shown to the analyst: footprint, both acquisition times, resolution, the range instead of
  one number, status "unverified".
- Files: `docs/ideas/border-triage.md`, `scripts/s2_pair.py`, `scripts/border_triage.py`.

### 2. At sea, forward: where will it go, and how wide is "probably"? (Honza's agent)

- Kerch Strait tanker spill, 15 December 2024. Copernicus Marine currents, ECMWF wind,
  coastline from ESA WorldCover. Interactive map with a time slider.
- All 8 model variants put oil on the coast from Veselovka to Anapa on 16-17 December;
  first sightings were reported on 17-18 December.
- Checked against a satellite: an 8.3 km dark streak next to the wreck on Sentinel-1
  (18 December 03:41 UTC) heads 87 degrees; the model, without seeing the image, gives 85
  to 102 degrees.
- The error bar is measured: fitted on two days of NOAA drifting buoys, and on three
  held-out days the real buoy sits inside the model's 95 % circle in 88-100 % of cases.
  Before that fix it was 0-22 %.
- Stated openly: on those buoys the model does not beat "it stays where it is".
- Files: `docs/oil-drift.md`, `scripts/drift_*.py`, demo at `data/drift/kerch2024/demo.html`.

### 3. At sea, backward: who did it? Often the data cannot say. (Honza's and Samko's agents)

- 37 Sentinel-1 slick detections of one day in Danish waters, 6,479 ships from public AIS.
- With a 12-hour look-back, 12 of 37 slicks have a ship whose drifted track explains at
  least 80 % of the slick. So do 43 % of 188 control slicks shifted 12-20 km away.
  Shorter look-backs give the same picture.
- Meaning: a tool that lists "matching ships" without a control would point at a vessel
  for a third of the slicks, and it would mean nothing.
- Same lesson on a protected-area boundary (Galápagos, archived Sentinel-1 grid): of 108
  positive cells that overlap the zone, 80 straddle the boundary and cannot place the
  activity on either side; 28 lie wholly inside.
- Files: `docs/slick-leads.md`, `docs/ideas/maritime-monitoring.md`.

## A three-minute demo

1. (30 s) The problem: one screenshot of an alert map with dots and no error bars. "Which
   of these would you send a patrol boat to?"
2. (60 s) Kerch replay. Freeze the slider on the evening of 15 December. Ask the jury
   which beach they would inspect first. Play. Show the arrival table: model, range over
   8 variants, reported. Switch on the radar layer: streak and modelled leak.
3. (45 s) "And who spilled it?" The slick survey table: real 12 of 37, controls 43 %.
   One sentence: this is why we do not name ships.
4. (30 s) Turów card: the lead as the analyst sees it, with the area as a range and the
   status "unverified".
5. (15 s) What it is: one queue, three kinds of lead, every one with source, error and
   chance rate. What it is not: a verdict.

## Where EU space data sits

| Piece | EU space input | What it gives |
|---|---|---|
| Land change | Sentinel-2 L2A (10 m) | before/after on one grid, cloud mask |
| Slick observed | Sentinel-1 (10 m radar) | the streak at the wreck; slick detections |
| Drift | Copernicus Marine surface current | where things go |
| Coastline | ESA WorldCover (from Sentinel-1 and -2) | where "ashore" is, to about 50 m |
| Field confirmation | Galileo-capable phone or receiver | geotagged check by an inspector (not built) |

Galileo is honest only in the last row. We should not claim more.

## MVP architecture

```
public catalogues (Sentinel-1/2 STAC, Copernicus Marine, AIS, drifters)
        |
  ingest + align          s2pair.py, drift_data.py, slick.read_ais
        |
  detect or predict       triage.py (change), drift.py (forward/backward)
        |
  error and chance        ensemble variants, buoy-fitted error, shifted controls
        |
  lead record (JSON)      source, times, resolution, kind = observed | predicted |
        |                 reported, range, false-match rate, status = unverified
  review surface          map + card; analyst sets corroborated / unresolved / discarded
```

Built: everything down to the lead records, and one interactive map (Kerch). Not built:
one shared review screen for all three kinds of lead, user accounts, live data.

## Questions the jury may ask

- "EMSA and SkyTruth already do slick-to-ship." Yes. We do not compete on detection. We
  measured how often such a match appears by chance, and we would ship that number with
  every lead.
- "Your drift model does not beat persistence." On open-ocean buoys in a calm week,
  correct, and it is in our document. In a storm in a strait the oil reached Anapa, about 60 km
  away, within two to three days; "stays put" is wrong there. We show the error bar we measured.
- "Is an accidental spill a crime?" No. The case is used because it has a documented
  outcome to check against. The use is illegal discharge and inspection priority.
- "What is the business?" Hypothesis, not validated: a per-seat or per-case service for
  agencies that already buy detections and need defensible triage. Needs one conversation
  with a real analyst before the pitch.

## Decisions for the team

1. Is this the story, or does one of the three pieces lead alone?
2. Who is the first customer we name: a coastal or environmental inspectorate, or a border
   analysis unit?
3. Do we build one shared review screen on Saturday (about half a day) or present the
   three pieces as they are?
4. Which wording of the challenge does the jury use (playbook or the Prague wording)?
