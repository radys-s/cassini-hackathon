# Nysa alert footprint and evidence timing

The rehearsal asks one question: can an operator catch a problem with a draft warning before approving it? The replay separates the intended alert area, the channel footprint, and the evidence available at the time.

## Historical baseline

On 18 September 2024, [Poland's RCB advisory](https://www.gov.pl/web/rcb/alert-rcb---woda-niezdatna-do-picia-w-gminie-nysa-1809) applied to the municipality of Nysa, while RCB says the SMS went to recipients in Nysa county. The municipal boundary is the stated geographic scope, and the county boundary is a proxy for channel reach. This advisory is separate from the [city evacuation rescission](https://bip.nysa.pl/?a=8562) of the same date. Flood pixels do not establish water quality, building access, or readiness to return.

Using the current official [Polish boundary register](https://www.geoportal.gov.pl/en/data/national-register-of-boundaries/), municipality TERC 1607053 is about 217 km² and county TERC 1607 is about 1,223 km² in the local distance-preserving projection used for the comparison. The county contains the municipality, with about 1,006 km² outside the intended area.

## Offline footprint comparison

All three ellipse candidates contain the complete municipal polygon in the geometric test. All have an area of about 507 km², including about 290 km² outside the municipality. They include different communities.

| Footprint | Area outside target (km²) | Estimated residents outside target, 2025 grid | Estimated residents outside county, 2025 grid |
|---|---:|---:|---:|
| County SMS proxy | 1,006 | 79,067 | 0 |
| First minimum-area ellipse | 290 | 22,035 | 107 |
| Lowest off-target resident estimate in the tested set | 290 | 16,618 | 639 |
| Lowest outside-county resident estimate in the tested set | 290 | 17,425 | 7 |

The first minimum-area ellipse reduced nominal outside-target area by about 71% and estimated residents outside the target by about 72% versus the county proxy. Repeating that comparison with the 2020 grid gives 78,900 versus 21,856 residents. These are modeled residential estimates based on cell centres. They are neither counts of actual recipients nor a census of people present during the emergency.

Method: read the two PRG WFS geometries with their declared axis order and transform them to a local azimuthal-equidistant projection. Search 70 CAMF-quantized centres near the municipal centroid, convex-hull centroid and minimum-rectangle centroid. Test all 64 coded orientations and the 32 standard semi-axis sizes, selecting the smallest feasible minor axis for each centre, angle and major axis. Check containment against the original polygon. For higher-area tradeoffs, keep candidates within 1.5 times the minimum tested area. Sum the [GHS-POP R2023A](https://human-settlement.emergency.copernicus.eu/ghs_pop2023.php) 100 m cells with centres in each relevant difference polygon. Tile R4_C20, 2020 and 2025 epochs, World Mollweide. Centre and axis quantization follow [CAMF v1.2 section 3.6](https://www.gsc-europa.eu/sites/default/files/sites/all/files/EWSS-CAMF_in_force.pdf). This is a local-projection experiment. It does not implement a bitstream, receiver geo-fencing, actual delivery or a global optimizer.

## Evidence freshness check

- The city published its evacuation rescission at 18:36 local time on 18 September. The Nysa AOI03 EMS update from that date was delivered on 19 September at 02:49 UTC. Replaying the update before the decision would introduce future evidence.
- In the [GFM STAC archive](https://stac.eodc.eu/api/v1/collections/GFM), the two morning 18 September acquisitions at 05:25–05:26 UTC had NoData throughout both tested Nysa windows: central (17.30, 50.45, 17.36, 50.50) and wider (17.14, 50.39, 17.42, 50.57), in longitude/latitude order.
- A usable 15 September scene had 1,713 flood-class pixels in the wider projected window and none in the central window. Its processing timestamp was 08:09 UTC. Original publication time remains unverified. Neither a zero flood-class count nor NoData supports an all-clear.
- The [national audit](https://www.nik.gov.pl/aktualnosci/zarzadzanie-kryzysowe-w-czasie-powodzi-do-poprawy.html) identified overly broad alerts during the flood. [Ambulance STARS](https://doi.org/10.3390/rs18173004) already studied the same flood with satellite-derived road barriers and ambulance routing. The [AWARE project](https://cordis.europa.eu/article/id/465194-a-multichannel-approach-to-emergency-alerts) has demonstrated live Galileo warning delivery. The proposed exercise is limited to reviewing evidence and coverage before sending a draft.

## Proposed demo test

Give an operator two versions of a historical exercise draft, one with a deliberate footprint gap. Measure whether they identify the gap and the missing or late evidence, and how long the review takes. The prototype exports test messages for inspection. The decisions to issue, update, or cancel a warning stay with the relevant authority.
