# AIS-labelled Sentinel-2 ship detector

**Origin.** Tomáš (28 Nov): use ML so the data gets better the longer the system runs, and
build a training/testing dataset from the imagery we use.

**Short answer.** AIS labels Sentinel-2 images for free, so every clear pass adds training
data. A learned detector trained on 24 May images finds 80 % of ships on held-out June
images at a 1 % false-alarm rate on open water. The hand-set brightness rule finds 72 % at
that rate. Performance rises with the number of training images up to about 4, then
levels off. The remaining false alarms are cloud edges, so more data must mean more
weather, not just more images.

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
- Result: 6,108 chips, 2,141 ships, 3,967 no-AIS water. By day: 18 May 1,803 / 3,155,
  19 May 222 / 507, 23 June 116 / 305. The two 24 June tiles gave none: their ships lay
  outside the swath or under cloud.
- Vessel identity is not stored. Data: `data/ml/` (git-ignored).

## Test (`scripts/ship_model.py`)

Train on May (24 tiles, 2,025 ships, 3,662 no-AIS), test on June (116 ships, 305 no-AIS).
The threshold is fixed on May data so that 1 % of May no-AIS chips score above it. For
the trees, the May scores are out-of-fold, grouped by tile.

| Detector | ROC AUC | Ships found (June) | False alarms on June no-AIS water |
|---|---|---|---|
| Hand-set rule: peak near-infrared contrast | 0.979 | 113 of 116 (97.4 %) | 24 of 305 (7.9 %) |
| Learned: gradient-boosted trees, 4 bands | 0.982 | 114 of 116 (98.3 %) | 26 of 305 (8.5 %) |

At a stricter operating point, 1 % false alarms on the June water itself, the learned
detector finds 80 % of ships and the rule 72 %. That point is set on the test data, so it
is for comparison only.

By length (learned, May threshold): under 15 m 31 of 32, 15–50 m 46 of 47, 50 m and over
28 of 28.

## Learning curve

Learned detector retrained on 1, 2, 4, 8, 16 and 24 May tiles (5 random draws each, except
all 24), always tested on the same June chips. Ships found at 1 % false alarms on June
water, mean (worst draw):

| Training tiles | 1 | 2 | 4 | 8 | 16 | 24 |
|---|---|---|---|---|---|---|
| Ships found | 32 % (0) | 28 % (0) | 77 % (71) | 63 % (50) | 81 % (77) | 80 % |
| ROC AUC | 0.87 | 0.87 | 0.977 | 0.978 | 0.979 | 0.982 |

![learning curve](assets/ship-learning-curve.png)

Reading: one or two images are not enough (some draws fail entirely). From 4 images on,
AUC sits at 0.98 and the curve is flat within noise. With 116 test ships, one ship is
0.9 points, so the 63 % at 8 tiles and the 77–81 % elsewhere are not clearly different.

## What limits it

- **False alarms in June are clouds.** All 24 of the rule's false alarms, inspected by eye,
  are broken cumulus or haze edges that passed the clear-water ring. On May water the same
  threshold fires on 1 %, on June water on 7.9 %. May was nearly cloud-free, so neither
  detector saw cloud edges in training. Adding training passes from cloudier days is the
  direct fix; that is what "more data" has to mean here.
- One June day in the test, 116 ships: wide uncertainty.
- Danish waters only; different weeks, same region.
- "No AIS" chips can hold boats without AIS, so false alarms are an upper bound. The ones
  we looked at were clouds, not boats.

## How it helps the product

Honza's port sweep finds open-water objects with no AIS report (Aarhus 111, Oslo 193),
reviewed so far by eye. The detector gives each object a ship-likeness score with a
measured hit rate. A cloud-edge filter is the next step before that score is trusted.
Not done: applying it to the Oslo objects, which needs the sweep's object list.

```bash
uv run scripts/ship_chips.py --ais-dir data/ais   # ~40 min, resumable per tile
uv run scripts/ship_model.py                      # ~15 min with the learning curve
```
