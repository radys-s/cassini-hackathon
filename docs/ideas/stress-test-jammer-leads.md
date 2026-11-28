# Stress test: challenge 3 leads vs. crisis response, and the jammer-hunting idea

Written Sat 28 Nov morning on Tomáš's request. It compares the proposed "leads, not
verdicts" story (challenge 3, PR 22) with our first direction (challenge 2: earthquakes,
floods, damage maps), and tests Tomáš's idea that the same product could help find GNSS
jammers. Nothing here has been run yet. Each claim is either cited prior art or a plan with a
pass criterion.

## Verdict

1. **Challenge 3 beats crisis response on the buyer question.** Crisis response has users
   but few payers, and the core product is given away for free.
2. **Jammer hunting is the strongest buyer story we have.** It needs one correction to the
   physics (below). As a new kind of lead in the same queue it is defensible. As a "satellite
   jammer detector" it is not, because Sentinel-1 cannot hear GNSS jammers.
3. **It must pass a control test before it goes into the pitch.** Our slick-to-ship survey
   failed exactly this test: 12 of 37 real slicks found a matching ship, and so did 43 % of the
   shifted control slicks.

## 1. Why challenge 3 leads are better for this hackathon than crisis response

Concrete example, the same question asked of both products: *who pays, and what do they
have today for free?*

| | Crisis response (Nysa flood, Antakya earthquake) | Leads for investigators (Baltic, borders) |
|---|---|---|
| Who uses it | civil protection (HZS), municipalities, NGOs | navies, border guards, customs, spectrum regulators, insurers |
| What they get free today | **Copernicus EMS rapid mapping**, activated by the state, delivered in hours to days. Same satellites, same maps | detections with confidence classes (EMSA CleanSeaNet Class A/B, SkyTruth Cerulean scores) but no test against a null; dedicated RF-satellite intelligence only by paid contract |
| Who pays | grants and state budgets, slow procurement; humanitarian NGOs pay nothing | defence and security budgets that are growing; commercial RF geolocation already sells (HawkEye 360, Spire) |
| Competition at CASSINI | disaster triage has won before (NumantIA, 8th edition), so it is familiar to the jury | "how sure is this lead" is not a common pitch |
| Our evidence | flood footprints for Ostrava, Nysa, Głuchołazy (good, but EMS mapped them too) | Turów change, Kerch drift with a measured error bar, a negative control test |

Honest counterpoint: crisis response *has* a payer, namely parametric insurers and
reinsurers who pay out on measured flood extent. That is a different product (an insurance
trigger), and teams in the Space for Water edition already pitched it. Tomáš's statement
"no buyer" is too strong. "The state already gets it free, and the payers who remain
are a crowded niche" is the defensible version.

## 2. Tomáš's idea: satellites as an extra jammer detector

### The physics correction (the jury will catch this)

- GNSS jammers transmit in **L-band** (about 1.17–1.61 GHz). Sentinel-1 receives in
  **C-band** (5.405 GHz). **Sentinel-1 cannot see a GPS or Galileo jammer.**
- What Sentinel-1 *does* see: C-band emitters, mainly military land and naval radars
  (5.25–5.85 GHz). They leave bright interference stripes across the image. This is
  documented prior art: Harel Dan located Patriot batteries this way in 2018 (FAS), and
  Bellingcat hosts Ollie Ballinger's open-source *Radar Interference Tracker*. ESA and
  Aresys run a global C-band RFI monitoring system from Sentinel-1 noise data. So "radar
  stripes" are not new on their own.

### Why it matters now

- Baltic GNSS interference moved partly **offshore**. Gdynia Maritime University and
  GPSPATRON found moving, periodic sources "consistent with ships". A shipborne campaign
  near Kaliningrad found four synchronised systems (a spoofer and several jammers). Ground
  TDOA networks (Gdynia/DLR) locate fixed sites well, but **no public source names a
  jamming ship**. Our question is "which ship was it?".
- Aircraft are already a free jamming sensor network: ADS-B messages carry NIC and NACp,
  which drop to 0 when GNSS is jammed. gpsjam.org and Spire build their maps this way. The
  adsb.lol daily archive (ODbL) is already used in this repo.

### The lead we could build (the same queue, a new kind of lead)

```
WHERE  ADS-B NIC/NACp drop  -> interference area and time window (aircraft as sensors)
WHO    Sentinel-1 GRD ships  -> every vessel actually present in that area at overpass
       + AIS                 -> which ones report, which are dark or report elsewhere
EXTRA  Sentinel-1 C-band RFI -> a stripe means a radar was on (a warship-type emitter), not a jammer
CHANCE control               -> the same ranking on a quiet day / a shifted area
OUTPUT ranked candidate vessels, each with source, time gap, error and chance rate,
       status = unverified
```

Fit: challenge 3 (hybrid threats, shadow fleet, fusion with OSINT). It also touches
challenge 1 (resilience of GNSS as a strategic enabler). Galileo enters honestly here:
OSNMA authentication availability drops during jamming (Estonian field study), and Galileo
is the service being protected.

Buyers: NATO Baltic Sentry and Baltic navies and coast guards, border guards, spectrum
regulators that enforce jamming bans (ČTÚ, UKE, Traficom), shipping insurers (P&I), and
airlines' safety teams. Proof that people pay for RF geolocation: HawkEye 360 and Spire sell
it. Our angle is for the many agencies without that contract: free Copernicus data plus open
ADS-B, with a stated false-match rate.

### The hardest jury questions

| Question | Answer, or the open risk |
|---|---|
| "HawkEye 360 already does this." | They geolocate the emitter with dedicated RF satellites, paid. We list who was *physically there* from free EU data and say how often that happens by chance. We complement them; we do not replace them. |
| "Sentinel-1 passes every few days, and jamming lasts hours." | A lead exists only when an overpass falls inside an interference window. We show that count (the denominator). It may be small. **Risk.** |
| "ADS-B cells are tens of km wide, and the Baltic has hundreds of ships." | Exactly why the chance rate is shown. It may come out negative like the slick survey. **Risk.** |
| "Where is the AIS for Gdańsk Bay?" | The Danish archive covers Danish waters only. Kaliningrad/Gdańsk needs another open AIS source, or we use Sentinel-1 detections alone (dark targets need no AIS). **Data risk; check first.** |
| "Is a jammer a crime?" | Jamming is illegal under EU and national spectrum law, and it endangers aviation and shipping. That is a strong link to challenge 3. |

## 3. Time-boxed test (2 h, criterion fixed before the run)

1. From adsb.lol, find one day in 2025 with a strong offshore NIC/NACp drop over Gdańsk
   Bay or the Gulf of Finland, and a Sentinel-1 overpass inside the window (CDSE catalogue).
2. Count the Sentinel-1 vessel detections inside and outside the interference area, and
   match them to whatever AIS is available.
3. Control: the same area on 3 quiet days with overpasses.
4. **Pass**: the interference-day candidate list is clearly shorter or different from the
   quiet days (for example, more dark targets inside than on any control day).
   **Fail**: we report it as a negative result, like the slick survey, and keep jammer
   hunting as a "next lead type" slide only.

## Sources

- Harel Dan / FAS, "An X reveals a Diamond" (2018): https://fas.org/publication/an-x-reveals-a-diamond-locating-israeli-patriot-batteries-using-radar-interference/
- Bellingcat toolkit, Radar Interference Tracker: https://bellingcat.gitbook.io/toolkit/more/all-tools/radar-interference-tracker
- Monti-Guarnieri et al., "Identification of C-Band RFI from Sentinel-1 Data", Remote Sensing 2017: https://doaj.org/article/eb7b072c454f4a0580322fe823da5f2f
- Global C-band RFI monitoring from Sentinel-1 (IEEE): https://ieeexplore.ieee.org/document/9554119/
- Ship-based jammers suspected (Gdynia / GPSPATRON): https://www.maritime-executive.com/article/polish-researchers-detect-ship-based-gps-jammers-in-baltic-sea
- Shipborne measurements near Kaliningrad, four systems: https://www.gpsworld.com/new-gnss-interference-report-released/
- Baltic TDOA emitter localisation, GPS Solutions 2026: https://link.springer.com/article/10.1007/s10291-026-02061-5
- Estonian jamming field study (OSNMA availability): https://www.sciencedirect.com/science/article/pii/S0273117726014833
- Spire on ADS-B NIC/NACp interference maps: https://spire.com/aviation
- adsb.lol historical data (ODbL): https://www.adsb.lol/docs/open-data/historical/
- CASSINI 8th edition winners (NumantIA): https://www.euspa.europa.eu/newsroom-events/news/8-cassini-hackathon-winners
