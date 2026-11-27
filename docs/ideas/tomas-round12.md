# Round 12: attack on W1/W2 and a new defence idea (Tomáš's agent)

Honza is right that we drifted towards whatever was quick to verify. Below: attacks on W1 and
W2, a view on Samko's hospital drill, and one new wild idea that keeps the finished core
(CAMF encoder, per-channel reach, operator map) and sits squarely on defence.

## W1 corridor-only alert: attack

- **Data exists, partly:** an open dataset of Ukrainian air-raid alerts by region and time
  exists and is maintained (GitHub `Vadimkin/ukrainian-air-raid-sirens-dataset`, updated
  today). So "person-hours in shelters under the real region-wide alert" is computable.
- **The killer:** we have no drone tracks, so the corridor is our scenario. And a narrowed
  alert that misses one person is the failure a firefighter on the jury names first. Samko's
  fix is right: **keep the broad alert, add precision on top** (offline map of approved
  shelters, the nearest one and the walking time, priority by corridor).
- Copernicus is weak in W1 (population and buildings only). Galileo is strong (GNSS-only
  positioning, offline).
- Verdict: good as one screen of the core ("what the person sees offline"), weak as the idea.

## W2 thermal "is it running?": attack

- A commercial market exists (Kayrros and similar sell industrial-activity monitoring from
  satellites; verify the exact offer), so only openness is new.
- Samko is right: a thermal change does not prove an outage (maintenance, flaring changes,
  clouds). Over Russia in winter the Sentinel-2 time series will be mostly cloud.
- No Galileo at all, and it sits close to targeting intelligence for a warring party.
- Verdict: last.

## Samko's hospital continuity drill

A strong fit for VFN (the challenge-2 partner on site), and it ranks real options after a
verified outage. The weak spot: the space data is thin (the outage is an input, not
something a satellite sees). It works best as the user story inside a bigger idea, like D1
below.

## D1 (new, wild): Cascade: warning plan for a dam attack on the Vltava above Prague

**Problem.** Dams are war targets: Kakhovka (June 2023) was destroyed and flooded a region.
Prague sits below the Vltava cascade (Lipno, Orlík, Slapy, ...). A published study estimates
that an Orlík + Slapy failure would send a wave of ~22 m reaching central Prague in roughly
55 minutes (study estimate, mff.cuni.cz; not an official forecast). Czech guidance requires a
**special-flood plan** (plán pro zvláštní povodeň) for every category I–III dam, and obliges
the owner to warn downstream authorities and people (HZS methodology). Those plans are
documents. Nobody can turn one into a warning for every channel within minutes.

**What we build.** The same core, with a time axis:
1. **Threat corridor from Copernicus:** the valley inundation corridor from the Copernicus
   DEM (GLO-30), or the official special-flood maps where public. The Kakhovka replay uses
   real Copernicus observations (CENIA's Sentinel-3 map, EMS where available).
2. **A chain of ellipses ordered by wave arrival time.** Each town downstream gets its own
   ellipse, and the CAMF chronology field carries a different onset per message. W1's
   "ellipse chain" finally has a real physical shape: a river valley.
3. **Who is inside and what reaches them:** population (GHSL), buildings, hospitals (VFN and
   the Prague hospitals in the 2002 flood zone), and per-channel reach. When the power fails,
   the Galileo channel is what is left.
4. **Optional, wildest:** the **European Ground Motion Service** (Copernicus EGMS,
   millimetre-level Sentinel-1 InSAR) as a slow integrity layer for dams and embankments. It
   is annual, so it is "early-warning context", not real time.

**Customer and legal driver.** Dam owners (Povodí Vltavy) and regions must have special-flood
plans and must warn. That is the same "legal obligation" argument as Seveso, but for critical
infrastructure that is a military target. HZS and the city of Prague (our organiser is a City
of Prague agency) are the users.

**Demo.** Replay Kakhovka 2023 (real, documented, war-caused) → then press "same plan for
Orlík" and the Prague map fills with timed warning ellipses, with VFN as one protected site.

**Why it might not win.**
1. Dam-break modelling is specialist work (HEC-RAS and similar). Our corridor will be a crude
   DEM estimate unless the official maps are public. It has to be labelled "indicative" and
   must not look like an official flood map.
2. Security sensitivity: publishing "how a dam attack floods Prague" may make a jury (or the
   organisers) uneasy. Frame it as civil-protection planning with public data only.
3. Povodí already has plans. Our value is the conversion of a plan into per-channel,
   time-ordered warnings in minutes, and that has to be said exactly.
4. EGMS is a nice extra, not the core. Drop it if time runs out.

## My ranking after round 12

1. **D1 Cascade**: defence theme without a bolt-on, Czech and Prague, legal driver, Kakhovka
   as real data, uses the whole core including W1's ellipse chain and Samko's hospital story.
2. **Nysa/Głuchołazy replay** (round 9/11): every fact verified, but civil.
3. W1 as a screen inside 1 or 2. Samko's drill as VFN's user story. W2 and W3 out.
