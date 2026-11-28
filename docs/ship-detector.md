# AIS-labelled Sentinel-2 ship detector

**Origin.** Tomáš (28 Nov): use ML so the data gets better the longer the system runs, and
build a training/testing dataset from the imagery we use.

**Short answer.** AIS labels Sentinel-2 images for free, so every clear pass adds training
data. On held-out June, the learned detector and the hand-set brightness rule are close:
at a 1 % false-alarm rate on June water the learned model finds 73 % of ships and the rule
72 %. At the threshold fixed on May, both find 113 of 116 ships; the learned model has 30
false alarms on 305 no-AIS chips and the rule 24. On a second held-out region, the inner
Oslofjord, the learned model finds 31 of 34 ships against 27 for the rule, with 2 and 1
false alarms. This is a measured, retrainable detector, not a clear win over the simple
rule. Performance rises with the number of training images up to about 4, then levels off.
The remaining false alarms are cloud edges, so more data must mean more weather, not just
more images.

## Dataset (`scripts/ship_chips.py`, `src/cassini/chips.py`)

- Images: every Sentinel-2 L2A tile over Danish waters (8–13 E, 54.5–57.8 N) with under
  30 % cloud on the four days we hold dense Danish AIS: 18, 19 May and 23, 24 June 2024.
  32 tiles.
- A chip is 16 x 16 pixels (160 m) of blue, green, red and near-infrared at 10 m.
- **Ship:** an AIS fix within 60 s of the image, moved to the image time by dead
  reckoning (~5 m error at 1 minute, `docs/ais-nowcast.md`).
- **No AIS:** clear open water at least 1 km from every vessel AIS reports at the image
  time (fixes up to 10 minutes old count). Boats without AIS can still be there.
- A chip is kept only if the ring of scene-classification pixels around it is at least
  90 % water and free of cloud and shadow. The centre is not checked, because the
  classifier often calls a bright hull "cloud".
- Only the 1024-pixel image blocks containing a ship are read.
- Result: 6,104 chips, 2,141 ships, 3,963 no-AIS water. By day: 18 May 1,803 / 3,151,
  19 May 222 / 507, 23 June 116 / 305. The two 24 June tiles gave none: their ships lay
  outside the swath or under cloud.
- Vessel identity is not stored. Data: `data/ml/` (git-ignored).

## Test (`scripts/ship_model.py`)

Train on May (24 tiles, 2,025 ships, 3,658 no-AIS), test on June (116 ships, 305 no-AIS).
The threshold is fixed on May data so that 1 % of May no-AIS chips score above it. For
the trees, the May scores are out-of-fold, grouped by tile.

| Detector | ROC AUC | Ships found (June) | False alarms on June no-AIS water |
|---|---|---|---|
| Hand-set rule: peak near-infrared contrast | 0.979 | 113 of 116 (97.4 %) | 24 of 305 (7.9 %) |
| Learned: gradient-boosted trees, 4 bands | 0.981 | 113 of 116 (97.4 %) | 30 of 305 (9.8 %) |

At a stricter operating point, 1 % false alarms on the June water itself, the learned
detector finds 85 of 116 ships (73 %) and the rule 84 of 116 (72 %). That point is set on
the test data, so it is for comparison only.

By length (learned, May threshold): under 15 m 30 of 32, 15–50 m 46 of 47, 50 m and over
28 of 28, length unknown 9 of 9.

## Learning curve

Learned detector retrained on 1, 2, 4, 8, 16 and 24 May tiles (5 random draws each, except
all 24), always tested on the same June chips. Ships found at 1 % false alarms on June
water, mean (worst draw):

| Training tiles | 1 | 2 | 4 | 8 | 16 | 24 |
|---|---|---|---|---|---|---|
| Ships found | 36 % (0) | 28 % (0) | 69 % (53) | 59 % (50) | 75 % (67) | 73 % (73) |
| ROC AUC | 0.871 | 0.869 | 0.975 | 0.976 | 0.978 | 0.981 |

![learning curve](assets/ship-learning-curve.png)

Reading: one or two images are not enough (some draws fail entirely). From 4 images on,
AUC sits at 0.98 and the curve is flat within noise. With 116 test ships, one ship is
0.9 points, so the 59–75 % spread is not clearly different.

## Held-out second region: Oslofjord (`scripts/ship_oslo.py`)

The model and both thresholds are frozen from the Danish May data; nothing is refitted.
Chips come from the four Sentinel-2 scenes fixed before the port sweep read any image,
labelled by Norwegian open AIS (Kystdatahuset).

| Detector | Ships found | False alarms on no-AIS water |
|---|---|---|
| Learned trees | 31 of 34 | 2 of 61 |
| Hand-set rule | 27 of 34 | 1 of 61 |

The learned model is better on this small sample, but the sample is 34 ships and one
region. It is consistent with the June result: a modest gain, not a solved detector.

## What limits it

- **False alarms in June are clouds.** The rule's 24 false alarms, inspected by eye, are
  broken cumulus or haze edges that passed the clear-water ring. The learned detector has
  30. On May water the rule fires on 1 %, on June water on 7.9 %. May was nearly cloud-free,
  so neither detector saw cloud edges in training. Adding training passes from cloudier days
  is the direct fix; that is what "more data" has to mean here.
- One June day in the test, 116 ships: wide uncertainty. Oslo adds 34 ships.
- Danish and Norwegian waters only; different weeks and regions, not a global detector.
- "No AIS" chips can hold boats without AIS, so false alarms are an upper bound. The ones
  we looked at were clouds, not boats.

## How it helps the product

Honza's port sweep finds open-water objects with no AIS report (Aarhus 111, Oslo 193),
reviewed so far by eye. The detector gives each object a ship-likeness score with a
measured hit rate. The honest result is that it does not clearly beat the simple brightness
rule, so the score is a ranking aid, not a verdict. A cloud-edge filter is the next step.
Not yet wired into the sweep queue: that needs the sweep's object list and a joint test.

```bash
uv run scripts/ship_chips.py --ais-dir data/ais   # ~40 min, resumable per tile
uv run scripts/ship_model.py                      # ~15 min with the learning curve
uv run scripts/ship_oslo.py                       # frozen model on four Oslofjord scenes
```
