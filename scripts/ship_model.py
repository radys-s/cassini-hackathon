"""Train and test a Sentinel-2 ship detector on the AIS-labelled chips, held out by date.

    uv run scripts/ship_model.py

Train on the May days, test on the June days (different weeks, different weather, mostly
different ships). Two scorers:
- baseline: one hand-set number, peak near-infrared contrast at the chip centre
  (the kind of rule the port sweep uses);
- learned: gradient-boosted trees on all four bands relative to the chip median.

The operating threshold of each scorer is fixed on the TRAINING data so that 1 % of
training "no AIS" chips score above it (for the trees: out-of-fold training scores), and
only then applied to the test days. Reports ROC AUC, recall
by vessel length, and the false-alarm rate on "no AIS" water. "No AIS" chips can hold
boats without AIS, so a false alarm here is an upper bound. Writes data/ml/ship-model.json.

Learning curve: the trees retrained on 1, 2, 4, 8, ... training tiles (5 random draws each),
always scored on the same test days. Each new image with AIS labels itself, so this shows
whether the detector improves as more passes come in. For the curve the operating point
is set on the test "no AIS" chips (recall at 1 % false alarms), which is fine for comparing
sizes but is not a deployable threshold. Figure: docs/assets/ship-learning-curve.png.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, cross_val_predict

from cassini import chips as ch
from cassini.secure_cache import save_pickle

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
TRAIN_DAYS = ("2024-05-18", "2024-05-19")
TEST_DAYS = ("2024-06-23", "2024-06-24")
TARGET_FPR = 0.01
LENGTH_BINS = (("under 15 m", 0, 15), ("15-50 m", 15, 50), ("50 m and over", 50, 1e9))


def evaluate(train_score, test_score, y_train, y_test, length_test) -> dict:
    thr = float(np.quantile(train_score[y_train == 0], 1 - TARGET_FPR))
    hit = test_score > thr
    pos, neg = y_test == 1, y_test == 0
    by_len = {}
    for name, lo, hi in LENGTH_BINS:
        sel = pos & (length_test >= lo) & (length_test < hi)
        by_len[name] = {"ships": int(sel.sum()), "found": int(hit[sel].sum())}
    unknown = pos & ~np.isfinite(length_test)
    by_len["length unknown"] = {"ships": int(unknown.sum()), "found": int(hit[unknown].sum())}
    return {
        "auc": round(float(roc_auc_score(y_test, test_score)), 4),
        "threshold_from_train": round(thr, 4),
        "recall": round(float(hit[pos].mean()), 4),
        "false_alarm_rate_no_ais": round(float(hit[neg].mean()), 4),
        "false_alarms": int(hit[neg].sum()),
        "no_ais_chips": int(neg.sum()),
        "recall_by_length": by_len,
    }


def recall_at_fpr(score: np.ndarray, y: np.ndarray, fpr: float = TARGET_FPR) -> float:
    thr = np.quantile(score[y == 0], 1 - fpr)
    return float(np.mean(score[y == 1] > thr))


def learning_curve(feats, y, tiles, tr, te, draws: int = 5) -> list[dict]:
    train_tiles = np.unique(tiles[tr])
    sizes = [n for n in (1, 2, 4, 8, 16, 32) if n < len(train_tiles)] + [len(train_tiles)]
    rng = np.random.default_rng(1)
    rows = []
    for n in sizes:
        aucs, recalls, ships = [], [], []
        for _ in range(1 if n == len(train_tiles) else draws):
            pick = rng.choice(train_tiles, n, replace=False)
            sel = tr & np.isin(tiles, pick)
            if len(np.unique(y[sel])) < 2:
                continue
            m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, random_state=1)
            m.fit(feats[sel], y[sel])
            score = m.predict_proba(feats[te])[:, 1]
            aucs.append(roc_auc_score(y[te], score))
            recalls.append(recall_at_fpr(score, y[te]))
            ships.append(int(y[sel].sum()))
        if not aucs:  # every draw had one class only
            rows.append({"train_tiles": n, "draws": 0})
            continue
        rows.append(
            {
                "train_tiles": n,
                "draws": len(aucs),
                "train_ships_mean": round(float(np.mean(ships)), 1),
                "auc_mean": round(float(np.mean(aucs)), 4),
                "auc_min": round(float(np.min(aucs)), 4),
                "recall_at_1pct_mean": round(float(np.mean(recalls)), 4),
                "recall_at_1pct_min": round(float(np.min(recalls)), 4),
            }
        )
    return rows


def figure(curve: list[dict], baseline_recall: float, path: Path) -> None:
    curve = [r for r in curve if r["draws"]]
    n = [r["train_tiles"] for r in curve]
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=150)
    ax.plot(
        n,
        [100 * r["recall_at_1pct_mean"] for r in curve],
        marker="o",
        color="#1f5f99",
        label="learned detector (mean of draws)",
    )
    ax.fill_between(
        n,
        [100 * r["recall_at_1pct_min"] for r in curve],
        [100 * r["recall_at_1pct_mean"] for r in curve],
        color="#1f5f99",
        alpha=0.15,
        label="worst draw",
    )
    ax.axhline(100 * baseline_recall, color="#888", ls="--", label="hand-set brightness rule")
    ax.set_xscale("log", base=2)
    ax.set_xticks(n, [str(v) for v in n])
    ax.set_xlabel("Sentinel-2 images used for training (May 2024)")
    ax.set_ylabel("ships found on June images (%)")
    ax.set_title("Ships found at 1 % false alarms on open water, held-out June days", fontsize=9)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(path)


def main() -> None:
    d = np.load(ROOT / "data" / "ml" / "ship-chips.npz", allow_pickle=False)
    x, y, day, length = d["x"], d["y"].astype(int), d["day"], d["length_m"]
    tr, te = np.isin(day, TRAIN_DAYS), np.isin(day, TEST_DAYS)
    if len(np.unique(d["tile"][tr])) < 2:
        raise SystemExit("need at least 2 training tiles for out-of-fold thresholds")

    base = np.array([ch.peak_contrast(c) for c in x])
    feats = ch.features(x)
    model = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, random_state=1)
    # Training scores out of fold (5 folds grouped by tile), so the threshold is not set on
    # chips the model has memorised.
    learned_train = cross_val_predict(
        model,
        feats[tr],
        y[tr],
        groups=d["tile"][tr],
        cv=GroupKFold(min(5, len(np.unique(d["tile"][tr])))),
        method="predict_proba",
    )[:, 1]
    model.fit(feats[tr], y[tr])
    learned_test = model.predict_proba(feats[te])[:, 1]

    out = {
        "train": {"days": TRAIN_DAYS, "ship": int(y[tr].sum()), "no_ais": int((y[tr] == 0).sum())},
        "test": {"days": TEST_DAYS, "ship": int(y[te].sum()), "no_ais": int((y[te] == 0).sum())},
        "target_false_alarm_on_train": TARGET_FPR,
        "baseline_peak_contrast": evaluate(base[tr], base[te], y[tr], y[te], length[te]),
        "learned_trees": evaluate(learned_train, learned_test, y[tr], y[te], length[te]),
    }
    frozen = {
        "model": model,
        "threshold_learned": out["learned_trees"]["threshold_from_train"],
        "threshold_baseline": out["baseline_peak_contrast"]["threshold_from_train"],
        "trained_on": TRAIN_DAYS,
    }
    save_pickle(ROOT / "data" / "ml" / "ship-model.pkl", frozen)
    out["learning_curve"] = learning_curve(feats, y, d["tile"], tr, te)
    out["baseline_recall_at_1pct_on_test"] = round(recall_at_fpr(base[te], y[te]), 4)
    figure(
        out["learning_curve"],
        out["baseline_recall_at_1pct_on_test"],
        ROOT / "docs" / "assets" / "ship-learning-curve.png",
    )
    (ROOT / "data" / "ml" / "ship-model.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
