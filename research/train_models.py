"""Train Random Forest and XGBoost on past TOTO draws and write the measured report.

The test draws are not used to choose a tree depth or an ensemble weight.
A uniform six-number ticket is the baseline. Nothing in this file invents a match rate.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import sklearn
import xgboost
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier

from research.ml_features import FEATURE_NAMES, WARMUP, build_feature_cube

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "data" / "toto.json"
REPORT_PATH = ROOT / "src" / "data" / "model_report.json"
EXPECTED_MATCHES = 36 / 49
HYPER_VARIANCE = 6 * (6 / 49) * (43 / 49) * (43 / 48)


def load_draws() -> tuple[np.ndarray, np.ndarray, list[str]]:
    rows = json.loads(SOURCE.read_text(encoding="utf-8"))
    draw_ids = np.array([int(row[0]) for row in rows], dtype=np.int32)
    dates = [str(row[1]) for row in rows]
    numbers = np.array([row[2] for row in rows], dtype=np.int32)
    return draw_ids, numbers, dates


def log_loss(y: np.ndarray, prob: np.ndarray) -> float:
    clipped = np.clip(prob, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(clipped) + (1 - y) * np.log(1 - clipped)))


def normal_upper_tail(z: float) -> float:
    return 0.5 * math.erfc(z / math.sqrt(2))


def match_summary(hits: np.ndarray) -> dict:
    mean = float(hits.mean()) if len(hits) else 0.0
    error = math.sqrt(HYPER_VARIANCE / len(hits)) if len(hits) else 0.0
    z = (mean - EXPECTED_MATCHES) / error if error else 0.0
    p_better = normal_upper_tail(z)
    histogram = [int(np.sum(hits == value)) for value in range(7)]
    return {
        "draws": int(len(hits)),
        "meanMatches": mean,
        "ci95": [mean - 1.96 * error, mean + 1.96 * error],
        "standardError": error,
        "pBetterThanRandom": p_better,
        "beatsRandom": bool(mean > EXPECTED_MATCHES and p_better < 0.05),
        "histogram": histogram,
    }


def top_matches(prob: np.ndarray, actual: np.ndarray) -> np.ndarray:
    order = np.argsort(-prob, axis=1, kind="stable")
    picks = order[:, :6]
    hits = []
    for pick, row in zip(picks, actual):
        hits.append(int(np.isin(pick, row - 1).sum()))
    return np.array(hits, dtype=np.int32)


def picks_from(prob: np.ndarray) -> np.ndarray:
    order = np.argsort(-prob, axis=1, kind="stable")
    return order[:, :6] + 1


def forest(depth: int, trees: int) -> RandomForestClassifier:
    return RandomForestClassifier(
        n_estimators=trees,
        max_depth=depth,
        min_samples_leaf=40,
        max_features="sqrt",
        n_jobs=4,
        random_state=7,
    )


def boost(depth: int, trees: int) -> XGBClassifier:
    return XGBClassifier(
        n_estimators=trees,
        max_depth=depth,
        learning_rate=0.08,
        min_child_weight=8,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_lambda=2.0,
        objective="binary:logistic",
        eval_metric="logloss",
        tree_method="hist",
        n_jobs=4,
        random_state=7,
    )


def flat(features: np.ndarray, target: np.ndarray, indexes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return features[indexes].reshape(-1, features.shape[-1]), target[indexes].reshape(-1)


def probabilities(model, features: np.ndarray, indexes: np.ndarray) -> np.ndarray:
    if len(indexes) == 0:
        return np.zeros((0, 49))
    scored = model.predict_proba(features[indexes].reshape(-1, features.shape[-1]))[:, 1]
    return scored.reshape(len(indexes), 49)


def best_weight(rf_prob: np.ndarray, xgb_prob: np.ndarray, target: np.ndarray) -> tuple[float, float]:
    chosen = 0.5
    best = math.inf
    for step in range(21):
        weight = step / 20
        loss = log_loss(target, weight * rf_prob + (1 - weight) * xgb_prob)
        if loss < best:
            best = loss
            chosen = weight
    return chosen, best


def importances(model, names: tuple[str, ...]) -> list[dict]:
    values = np.asarray(model.feature_importances_, dtype=float)
    total = float(values.sum()) or 1.0
    rows = [{"feature": name, "share": float(value / total)} for name, value in zip(names, values)]
    rows.sort(key=lambda item: item["share"], reverse=True)
    return rows


def calibration(prob: np.ndarray, target: np.ndarray) -> list[dict]:
    flat_prob = prob.reshape(-1)
    flat_target = target.reshape(-1)
    edges = np.quantile(flat_prob, [0, 0.2, 0.4, 0.6, 0.8, 1])
    edges[0] = min(edges[0], flat_prob.min()) - 1e-9
    edges[-1] = max(edges[-1], flat_prob.max()) + 1e-9
    rows = []
    for start, end in zip(edges[:-1], edges[1:]):
        mask = (flat_prob > start) & (flat_prob <= end)
        if not np.any(mask):
            continue
        rows.append(
            {
                "meanScore": float(flat_prob[mask].mean()),
                "observedRate": float(flat_target[mask].mean()),
                "count": int(mask.sum()),
            }
        )
    return rows


def theoretical_histogram() -> list[float]:
    from math import comb

    total = comb(49, 6)
    return [comb(6, hits) * comb(43, 6 - hits) / total for hits in range(7)]


def evaluate_split(
    features: np.ndarray,
    target: np.ndarray,
    numbers: np.ndarray,
    train_idx: np.ndarray,
    valid_idx: np.ndarray,
    test_idx: np.ndarray,
    rf_depth: int,
    xgb_depth: int,
    trees: int,
    record_curve: bool,
) -> dict:
    rf = forest(rf_depth, trees)
    xgb = boost(xgb_depth, trees)
    x_train, y_train = flat(features, target, train_idx)
    x_valid, y_valid = flat(features, target, valid_idx)
    rf.fit(x_train, y_train)
    curve = None
    if record_curve:
        xgb.fit(x_train, y_train, eval_set=[(x_train, y_train), (x_valid, y_valid)], verbose=False)
        history = xgb.evals_result()
        train_key, valid_key = list(history.keys())[:2]
        curve = {
            "train": history[train_key]["logloss"],
            "validation": history[valid_key]["logloss"],
        }
    else:
        xgb.fit(x_train, y_train, verbose=False)
    rf_valid = probabilities(rf, features, valid_idx)
    xgb_valid = probabilities(xgb, features, valid_idx)
    weight, valid_loss = best_weight(rf_valid, xgb_valid, target[valid_idx])
    scored = {}
    for name, indexes in (("train", train_idx), ("validation", valid_idx), ("test", test_idx)):
        if len(indexes) == 0:
            continue
        rf_prob = probabilities(rf, features, indexes)
        xgb_prob = probabilities(xgb, features, indexes)
        blend = weight * rf_prob + (1 - weight) * xgb_prob
        actual = numbers[indexes]
        scored[name] = {
            "randomForest": {**match_summary(top_matches(rf_prob, actual)), "logLoss": log_loss(target[indexes], rf_prob)},
            "xgboost": {**match_summary(top_matches(xgb_prob, actual)), "logLoss": log_loss(target[indexes], xgb_prob)},
            "ensemble": {**match_summary(top_matches(blend, actual)), "logLoss": log_loss(target[indexes], blend)},
            "blend": blend,
            "randomForestProb": rf_prob,
            "xgboostProb": xgb_prob,
        }
    return {
        "models": (rf, xgb),
        "weight": weight,
        "validationBlendLoss": valid_loss,
        "scored": scored,
        "curve": curve,
        "importance": {
            "randomForest": importances(rf, FEATURE_NAMES),
            "xgboost": importances(xgb, FEATURE_NAMES),
        },
    }


def span(draw_ids: np.ndarray, dates: list[str], indexes: np.ndarray) -> dict:
    return {
        "fromIndex": int(indexes[0]),
        "toIndex": int(indexes[-1]),
        "fromDraw": int(draw_ids[indexes[0]]),
        "toDraw": int(draw_ids[indexes[-1]]),
        "fromDate": dates[indexes[0]],
        "toDate": dates[indexes[-1]],
        "draws": int(len(indexes)),
    }


def main() -> None:
    draw_ids, numbers, dates = load_draws()
    features, target = build_feature_cube(numbers)
    count = len(numbers)
    usable = np.arange(WARMUP, count)
    train_cut = WARMUP + int(len(usable) * 0.60)
    valid_cut = WARMUP + int(len(usable) * 0.80)
    train_idx = np.arange(WARMUP, train_cut)
    valid_idx = np.arange(train_cut, valid_cut)
    test_idx = np.arange(valid_cut, count)

    search = []
    chosen = None
    for rf_depth in (4, 8):
        for xgb_depth in (2, 4):
            print(f"fitting forest depth {rf_depth}, xgboost depth {xgb_depth}", flush=True)
            result = evaluate_split(features, target, numbers, train_idx, valid_idx, test_idx, rf_depth, xgb_depth, 200, False)
            search.append(
                {
                    "randomForestDepth": rf_depth,
                    "xgboostDepth": xgb_depth,
                    "validationLogLoss": result["scored"]["validation"]["ensemble"]["logLoss"],
                    "weightOnRandomForest": result["weight"],
                }
            )
            if chosen is None or result["scored"]["validation"]["ensemble"]["logLoss"] < chosen["scored"]["validation"]["ensemble"]["logLoss"]:
                chosen = result
                chosen["rfDepth"] = rf_depth
                chosen["xgbDepth"] = xgb_depth
    assert chosen is not None
    print("refitting the chosen depths with the validation curve", flush=True)
    final = evaluate_split(
        features,
        target,
        numbers,
        train_idx,
        valid_idx,
        test_idx,
        chosen["rfDepth"],
        chosen["xgbDepth"],
        200,
        True,
    )
    weight = final["weight"]
    test_blend = final["scored"]["test"]["blend"]
    test_hits = top_matches(test_blend, numbers[test_idx])
    test_picks = picks_from(test_blend)
    records = []
    for offset, index in enumerate(test_idx):
        records.append(
            {
                "draw": int(draw_ids[index]),
                "date": dates[index],
                "picks": [int(number) for number in test_picks[offset]],
                "actual": [int(number) for number in numbers[index]],
                "matches": int(test_hits[offset]),
            }
        )

    print("walk-forward refits on the test stretch", flush=True)
    blocks = []
    block_hits = []
    for start in range(int(test_idx[0]), count, 80):
        stop = min(start + 80, count)
        prior = np.arange(WARMUP, start)
        cut = WARMUP + int(len(prior) * 0.80)
        block_train = np.arange(WARMUP, cut)
        block_valid = np.arange(cut, start)
        block_test = np.arange(start, stop)
        walked = evaluate_split(
            features,
            target,
            numbers,
            block_train,
            block_valid,
            block_test,
            final["models"][0].max_depth if hasattr(final["models"][0], "max_depth") else chosen["rfDepth"],
            chosen["xgbDepth"],
            200,
            False,
        )
        # evaluate_split stored the forest depth on the estimator.
        hits = top_matches(walked["scored"]["test"]["blend"], numbers[block_test])
        block_hits.append(hits)
        blocks.append(
            {
                **span(draw_ids, dates, block_test),
                "meanMatches": float(hits.mean()),
                "randomForestWeight": walked["weight"],
            }
        )
    walked_hits = np.concatenate(block_hits)

    print("production fit on every past draw", flush=True)
    rf = forest(chosen["rfDepth"], 200)
    xgb = boost(chosen["xgbDepth"], 200)
    rf.fit(*flat(features, target, np.arange(WARMUP, count)))
    xgb.fit(*flat(features, target, np.arange(WARMUP, count)), verbose=False)
    rf_next = rf.predict_proba(features[count])[:, 1]
    xgb_next = xgb.predict_proba(features[count])[:, 1]
    blend_next = weight * rf_next + (1 - weight) * xgb_next
    next_order = np.argsort(-blend_next, kind="stable")
    next_numbers = [int(index + 1) for index in next_order[:6]]
    score_rows = [
        {
            "number": int(index + 1),
            "randomForest": float(rf_next[index]),
            "xgboost": float(xgb_next[index]),
            "ensemble": float(blend_next[index]),
        }
        for index in range(49)
    ]

    print("synthetic control", flush=True)
    generator = np.random.default_rng(7)
    pool = np.arange(1, 50)
    synthetic = np.vstack([generator.choice(pool, size=6, replace=False) for _ in range(count)])
    synthetic.sort(axis=1)
    synthetic_features, synthetic_target = build_feature_cube(synthetic)
    synthetic_run = evaluate_split(
        synthetic_features,
        synthetic_target,
        synthetic,
        train_idx,
        valid_idx,
        test_idx,
        chosen["rfDepth"],
        chosen["xgbDepth"],
        200,
        False,
    )

    primary = final["scored"]["test"]["ensemble"]
    sentence = (
        f"On {primary['draws']} held-out draws the ensemble averaged {primary['meanMatches']:.3f} matches. "
        f"A uniform random six averages {EXPECTED_MATCHES:.3f}. "
        f"The one-sided p-value is {primary['pBetterThanRandom']:.3f}. "
    )
    if primary["beatsRandom"]:
        sentence += "This held-out test beat random guessing at the 5% line."
    else:
        sentence += "The model does not beat random guessing."

    def pack(metrics: dict) -> dict:
        return {key: value for key, value in metrics.items() if key not in {"blend", "randomForestProb", "xgboostProb"}}

    report = {
        "generatedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "libraries": {"scikitLearn": sklearn.__version__, "xgboost": xgboost.__version__},
        "draws": count,
        "fromDraw": int(draw_ids[0]),
        "toDraw": int(draw_ids[-1]),
        "warmupDraws": WARMUP,
        "features": list(FEATURE_NAMES),
        "split": {
            "train": span(draw_ids, dates, train_idx),
            "validation": span(draw_ids, dates, valid_idx),
            "test": span(draw_ids, dates, test_idx),
        },
        "search": search,
        "chosen": {
            "randomForestDepth": chosen["rfDepth"],
            "xgboostDepth": chosen["xgbDepth"],
            "trees": 200,
            "randomForestWeight": weight,
            "xgboostWeight": 1 - weight,
            "selection": "Lowest ensemble log loss on the validation draws. The test draws were not part of this choice.",
        },
        "baseline": {
            "expectedMatches": EXPECTED_MATCHES,
            "logLoss": log_loss(target[test_idx], np.full(target[test_idx].shape, 6 / 49)),
            "histogram": theoretical_histogram(),
            "note": "Any six distinct numbers from 1 to 49 have this expected match count when the draw is a uniform shuffle.",
        },
        "holdout": {
            "train": {name: pack(final["scored"]["train"][name]) for name in ("randomForest", "xgboost", "ensemble")},
            "validation": {name: pack(final["scored"]["validation"][name]) for name in ("randomForest", "xgboost", "ensemble")},
            "test": {name: pack(final["scored"]["test"][name]) for name in ("randomForest", "xgboost", "ensemble")},
        },
        "primary": {
            "model": "ensemble",
            **{key: primary[key] for key in ("draws", "meanMatches", "ci95", "standardError", "pBetterThanRandom", "beatsRandom", "histogram")},
            "logLoss": primary["logLoss"],
            "sentence": sentence,
        },
        "importance": final["importance"],
        "calibration": calibration(test_blend, target[test_idx]),
        "xgboostLoss": final["curve"],
        "walkForward": {
            "blocks": blocks,
            **match_summary(walked_hits),
            "note": "Each block was fit only on draws before that block. The blend weight for a block was chosen on the latest part of that past, not on the block itself.",
        },
        "synthetic": {
            "testMeanMatches": synthetic_run["scored"]["test"]["ensemble"]["meanMatches"],
            "pBetterThanRandom": synthetic_run["scored"]["test"]["ensemble"]["pBetterThanRandom"],
            "note": "The same training procedure on uniformly random synthetic draws. A similar score there means the real score is what this procedure produces on noise.",
        },
        "records": records,
        "next": {
            "trainedThroughDraw": int(draw_ids[-1]),
            "trainedThroughDate": dates[-1],
            "numbers": next_numbers,
            "scores": score_rows,
            "scoreSpread": float(blend_next.max() - blend_next.min()),
            "randomForestWeight": weight,
            "xgboostWeight": 1 - weight,
            "note": "These six are the highest ensemble scores after a fit on every past draw. The accuracy figure above is from the earlier model, which never saw the test draws. The blend weight was not refit on those test draws.",
        },
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(sentence, flush=True)
    print(f"wrote {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
