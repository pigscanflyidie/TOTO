"""Describe the archive and the model limits without scoring a new idea on the reserved draws.

The reserved stretch is the test already reported in model_report.json. Nothing
here chooses a depth, a weight, or a feature using those draws.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from research.diagnostics import (
    PAIR_COUNT,
    PAIR_P,
    TRIPLET_COUNT,
    TRIPLET_P,
    analytic_frequency_p,
    bh_adjust,
    doubled_tail,
    entropy_bits,
    fair_presence,
    frequency_chi_square,
    lag1,
    max_abs_lag1,
    odd_chi_square,
    odd_expected,
    upper_tail,
)
from research.ml_features import WARMUP, build_feature_cube
from research.train_models import (
    HYPER_VARIANCE,
    boost,
    flat,
    forest,
    load_draws,
    log_loss,
    top_matches,
)

ROOT = Path(__file__).resolve().parents[1]
MODEL_REPORT = ROOT / "src" / "data" / "model_report.json"
OUT = ROOT / "src" / "data" / "investigation.json"
SIMULATIONS = 500
TREES = 200


def monte_carlo(draws: int, generator: np.random.Generator) -> dict[str, np.ndarray]:
    expected_odds = odd_expected(draws)
    chi = []
    acf = []
    spectrum = []
    entropy = []
    sum_acf = []
    odd = []
    batch = 100
    for start in range(0, SIMULATIONS, batch):
        width = min(batch, SIMULATIONS - start)
        presence = fair_presence(generator, width, draws)
        chi.append(frequency_chi_square(presence))
        acf.append(max_abs_lag1(presence))
        centered = presence - presence.mean(axis=1, keepdims=True)
        spectrum_power = np.abs(np.fft.rfft(centered, axis=1)) ** 2
        spectrum_power[:, 0, :] = 0
        share = spectrum_power.max(axis=1) / np.maximum(spectrum_power.sum(axis=1), 1e-12)
        spectrum.append(share.max(axis=1))
        entropy.append(entropy_bits(presence))
        sums = presence @ np.arange(1, 50)
        sum_acf.append(np.abs(lag1(sums)))
        odd.append(odd_chi_square(presence, expected_odds))
        print(f"  monte carlo {start + width}/{SIMULATIONS}", flush=True)
    return {
        "chi": np.concatenate(chi),
        "acf": np.concatenate(acf),
        "spectrum": np.concatenate(spectrum),
        "entropy": np.concatenate(entropy),
        "sumAcf": np.concatenate(sum_acf),
        "odd": np.concatenate(odd),
    }


def pair_and_triplet(numbers: np.ndarray) -> dict:
    draws = len(numbers)
    presence = np.zeros((draws, 49), dtype=np.float64)
    for index, row in enumerate(numbers):
        presence[index, row - 1] = 1
    together = presence.T @ presence
    pair_counts = together[np.triu_indices(49, k=1)]
    pair_p = doubled_tail(pair_counts, draws, PAIR_P)
    pair_order = np.argsort(pair_p)[:5]
    coords = np.column_stack(np.triu_indices(49, k=1))
    highest_pairs = []
    for index in pair_order:
        left, right = coords[index]
        highest_pairs.append(
            {
                "numbers": [int(left + 1), int(right + 1)],
                "count": int(pair_counts[index]),
                "expected": draws * PAIR_P,
                "rawP": float(pair_p[index]),
                "bonferroniP": float(min(1, pair_p[index] * PAIR_COUNT)),
            }
        )
    triplet_counts: dict[tuple[int, int, int], int] = {}
    for row in numbers:
        ordered = tuple(sorted(int(number) for number in row))
        for a in range(6):
            for b in range(a + 1, 6):
                for c in range(b + 1, 6):
                    key = (ordered[a], ordered[b], ordered[c])
                    triplet_counts[key] = triplet_counts.get(key, 0) + 1
    ranked = sorted(triplet_counts.items(), key=lambda item: item[1], reverse=True)[:5]
    highest_triplets = []
    smallest_triplet_p = 1.0
    for key, count in ranked:
        raw = float(doubled_tail(np.array([count]), draws, TRIPLET_P)[0])
        corrected = float(min(1, raw * TRIPLET_COUNT))
        smallest_triplet_p = min(smallest_triplet_p, corrected)
        highest_triplets.append(
            {
                "numbers": list(key),
                "count": int(count),
                "expected": draws * TRIPLET_P,
                "rawP": raw,
                "bonferroniP": corrected,
            }
        )
    return {
        "pairExpected": draws * PAIR_P,
        "pairs": highest_pairs,
        "pairBonferroniP": highest_pairs[0]["bonferroniP"],
        "tripletExpected": draws * TRIPLET_P,
        "triplets": highest_triplets,
        "tripletBonferroniP": smallest_triplet_p,
    }


def score_split(model_name: str, depth: int, features: np.ndarray, target: np.ndarray, numbers: np.ndarray, train_idx: np.ndarray, valid_idx: np.ndarray) -> dict:
    train_x, train_y = flat(features, target, train_idx)
    if model_name == "randomForest":
        model = forest(depth, TREES)
        model.fit(train_x, train_y)
    else:
        model = boost(depth, TREES)
        model.fit(train_x, train_y, verbose=False)
    scored = model.predict_proba(features[valid_idx].reshape(-1, features.shape[-1]))[:, 1].reshape(len(valid_idx), 49)
    hits = top_matches(scored, numbers[valid_idx])
    return {
        "validationLogLoss": log_loss(target[valid_idx], scored),
        "validationMatches": float(hits.mean()),
        "probabilities": scored,
    }


def leakage_passed(numbers: np.ndarray) -> bool:
    original, _ = build_feature_cube(numbers)
    changed = numbers.copy()
    generator = np.random.default_rng(11)
    changed[-40:] = np.vstack([np.sort(generator.choice(np.arange(1, 50), size=6, replace=False)) for _ in range(40)])
    altered, _ = build_feature_cube(changed)
    boundary = len(numbers) - 40
    past_ok = np.allclose(original[boundary], altered[boundary])
    future_moves = not np.allclose(original[boundary + 10], altered[boundary + 10])
    return bool(past_ok and future_moves)


def main() -> None:
    published = json.loads(MODEL_REPORT.read_text(encoding="utf-8"))
    draw_ids, numbers, dates = load_draws()
    reserved_from = published["split"]["test"]["fromDraw"]
    reserved_index = int(np.where(draw_ids == reserved_from)[0][0])
    if reserved_index <= WARMUP:
        raise SystemExit("reserved stretch is not after the warmup")

    print("pattern tests", flush=True)
    archive = numbers
    presence = np.zeros((len(archive), 49), dtype=np.float64)
    for index, row in enumerate(archive):
        presence[index, row - 1] = 1
    observed_chi = float(frequency_chi_square(presence))
    observed_acf = float(max_abs_lag1(presence))
    centered = presence - presence.mean(axis=0, keepdims=True)
    spectrum = np.abs(np.fft.rfft(centered, axis=0)) ** 2
    spectrum[0] = 0
    share = spectrum.max(axis=0) / np.maximum(spectrum.sum(axis=0), 1e-12)
    strongest = int(np.argmax(share))
    strongest_bin = int(np.argmax(spectrum[:, strongest]))
    observed_spectrum = float(share[strongest])
    observed_entropy = float(entropy_bits(presence))
    sums = archive.sum(axis=1).astype(float)
    observed_sum_acf = float(abs(lag1(sums[None, :])[0]))
    expected_odds = odd_expected(len(archive))
    observed_odd = float(odd_chi_square(presence, expected_odds))
    combos = pair_and_triplet(archive)
    null = monte_carlo(len(archive), np.random.default_rng(19))
    raw = {
        "Number frequencies": upper_tail(observed_chi, null["chi"]),
        "Lag-1 autocorrelation": upper_tail(observed_acf, null["acf"]),
        "Strongest spectral peak": upper_tail(observed_spectrum, null["spectrum"]),
        "Most unusual pair": combos["pairBonferroniP"],
        "Most unusual triplet": combos["tripletBonferroniP"],
        "Frequency entropy": upper_tail(-observed_entropy, -null["entropy"]),
        "Sum lag-1 autocorrelation": upper_tail(observed_sum_acf, null["sumAcf"]),
        "Odd-count distribution": upper_tail(observed_odd, null["odd"]),
    }
    names = list(raw)
    adjusted = bh_adjust(np.array([raw[name] for name in names]))
    family = []
    for index, name in enumerate(names):
        family.append(
            {
                "name": name,
                "rawP": raw[name],
                "adjustedP": float(adjusted[index]),
                "survives": bool(adjusted[index] < 0.05),
            }
        )
    any_survives = any(item["survives"] for item in family)

    print("model diagnostics on draws before the reserved stretch", flush=True)
    features, target = build_feature_cube(numbers)
    train_from = int(np.where(draw_ids == published["split"]["train"]["fromDraw"])[0][0])
    valid_from = int(np.where(draw_ids == published["split"]["validation"]["fromDraw"])[0][0])
    train_idx = np.arange(train_from, valid_from)
    valid_idx = np.arange(valid_from, reserved_index)
    if int(train_idx.max()) >= int(valid_idx.min()) or int(valid_idx.max()) >= reserved_index:
        raise SystemExit("a diagnostic split reached the reserved draws")
    rf_depth = int(published["chosen"]["randomForestDepth"])
    xgb_depth = int(published["chosen"]["xgboostDepth"])
    constant = float(log_loss(target[valid_idx], np.full(target[valid_idx].shape, 6 / 49)))
    match_error = float(np.sqrt(HYPER_VARIANCE / len(valid_idx)))

    full = {}
    ablation = []
    for model_name, depth in (("randomForest", rf_depth), ("xgboost", xgb_depth)):
        print(f"  full {model_name}", flush=True)
        scored = score_split(model_name, depth, features, target, numbers, train_idx, valid_idx)
        full[model_name] = scored
        ablation.append(
            {
                "feature": "all features",
                "model": model_name,
                "validationLogLoss": scored["validationLogLoss"],
                "deltaLogLoss": 0.0,
                "validationMatches": scored["validationMatches"],
            }
        )
    for feature_index, feature_name in enumerate(published["features"]):
        kept = [index for index in range(features.shape[-1]) if index != feature_index]
        reduced = features[:, :, kept]
        for model_name, depth in (("randomForest", rf_depth), ("xgboost", xgb_depth)):
            print(f"  drop {feature_name} {model_name}", flush=True)
            scored = score_split(model_name, depth, reduced, target, numbers, train_idx, valid_idx)
            ablation.append(
                {
                    "feature": f"without {feature_name}",
                    "model": model_name,
                    "validationLogLoss": scored["validationLogLoss"],
                    "deltaLogLoss": scored["validationLogLoss"] - full[model_name]["validationLogLoss"],
                    "validationMatches": scored["validationMatches"],
                }
            )

    windows = []
    for width in (100, 200, 400, len(train_idx)):
        window_idx = train_idx[-width:]
        for model_name, depth in (("randomForest", rf_depth), ("xgboost", xgb_depth)):
            print(f"  window {width} {model_name}", flush=True)
            scored = score_split(model_name, depth, features, target, numbers, window_idx, valid_idx)
            windows.append(
                {
                    "trainingDraws": int(width),
                    "model": model_name,
                    "validationLogLoss": scored["validationLogLoss"],
                    "validationMatches": scored["validationMatches"],
                }
            )

    complexity = []
    for model_name, depths in (("randomForest", (2, 4, 8, 12)), ("xgboost", (1, 2, 4, 6))):
        for depth in depths:
            print(f"  depth {depth} {model_name}", flush=True)
            scored = score_split(model_name, depth, features, target, numbers, train_idx, valid_idx)
            complexity.append(
                {
                    "model": model_name,
                    "depth": int(depth),
                    "validationLogLoss": scored["validationLogLoss"],
                    "validationMatches": scored["validationMatches"],
                }
            )

    stability = []
    block = max(1, len(train_idx) // 4)
    for start in range(train_from + block, valid_from, block):
        prior = np.arange(train_from, start)
        block_idx = np.arange(start, min(start + block, valid_from))
        if len(block_idx) < 30:
            continue
        scored = score_split("randomForest", rf_depth, features, target, numbers, prior, block_idx)
        stability.append(
            {
                "fromDraw": int(draw_ids[block_idx[0]]),
                "toDraw": int(draw_ids[block_idx[-1]]),
                "fromDate": dates[block_idx[0]],
                "toDate": dates[block_idx[-1]],
                "draws": int(len(block_idx)),
                "meanMatches": scored["validationMatches"],
                "logLoss": scored["validationLogLoss"],
            }
        )

    valid_prob = full["randomForest"]["probabilities"]
    flat_prob = valid_prob.reshape(-1)
    flat_target = target[valid_idx].reshape(-1)
    edges = np.quantile(flat_prob, [0, 0.2, 0.4, 0.6, 0.8, 1])
    edges[0] -= 1e-9
    edges[-1] += 1e-9
    calibration = []
    for left, right in zip(edges[:-1], edges[1:]):
        mask = (flat_prob > left) & (flat_prob <= right)
        if not np.any(mask):
            continue
        calibration.append(
            {
                "meanScore": float(flat_prob[mask].mean()),
                "observedRate": float(flat_target[mask].mean()),
                "count": int(mask.sum()),
            }
        )

    advantage = bool(published["primary"]["beatsRandom"])
    if advantage:
        conclusion = "The locked test beat a uniform six, so that result still stands. This round did not retune on those draws."
    elif any_survives:
        survivors = ", ".join(item["name"] for item in family if item["survives"])
        conclusion = (
            f"After Benjamini-Hochberg correction, {survivors} exceeded a fair shuffle. "
            "That is a description of the archive, not a new ticket. No model was refit on the reserved draws, "
            "and the default remains a uniform six because the locked test did not beat chance."
        )
    else:
        conclusion = (
            "No pre-specified pattern exceeded a fair shuffle after Benjamini-Hochberg correction, "
            "and the locked test still does not beat a uniform six. Generate uses a uniform draw."
        )
    report = {
        "advantageFound": advantage,
        "defaultGenerator": "ensemble" if advantage else "uniform",
        "simulations": SIMULATIONS,
        "conclusion": conclusion,
        "reserved": {
            "fromDraw": int(published["split"]["test"]["fromDraw"]),
            "toDraw": int(published["split"]["test"]["toDraw"]),
            "fromDate": published["split"]["test"]["fromDate"],
            "toDate": published["split"]["test"]["toDate"],
            "draws": int(published["split"]["test"]["draws"]),
            "note": "These draws were scored once, when the models were first reported. This round does not fit, tune, or select anything on them.",
        },
        "patterns": {
            "draws": int(len(archive)),
            "family": family,
            "anySurvives": any_survives,
            "pairs": combos["pairs"],
            "pairExpected": combos["pairExpected"],
            "triplets": combos["triplets"],
            "tripletExpected": combos["tripletExpected"],
            "frequencyChiSquare": {"statistic": observed_chi, "analyticP": analytic_frequency_p(observed_chi), "monteCarloP": raw["Number frequencies"]},
            "entropyBits": observed_entropy,
            "uniformEntropyBits": float(np.log2(49)),
            "strongestSpectrum": {
                "number": strongest + 1,
                "periodDraws": float(len(archive) / strongest_bin) if strongest_bin else None,
                "share": observed_spectrum,
            },
            "sumLag1": observed_sum_acf,
            "note": "Pattern tests read the whole archive, including the reserved draws, and do not change the model. Pair and triplet p-values are Bonferroni-adjusted before they enter the family.",
        },
        "limitations": {
            "leakageCheckPassed": leakage_passed(numbers),
            "matchStandardError": match_error,
            "constantValidationLogLoss": constant,
            "trainMatches": published["holdout"]["train"]["ensemble"]["meanMatches"],
            "validationMatches": published["holdout"]["validation"]["ensemble"]["meanMatches"],
            "testMatches": published["holdout"]["test"]["ensemble"]["meanMatches"],
            "ablation": [{key: value for key, value in row.items()} for row in ablation],
            "windows": windows,
            "complexity": complexity,
            "stability": stability,
            "calibration": calibration,
            "note": "Ablation, windows, depth, calibration, and the stability blocks use only draws before the reserved test. Diagnostic refits use the same 200 trees as the published models and are compared with each other on validation. A match-rate gap smaller than the validation standard error is noise. None of these refits were scored on the reserved draws.",
        },
        "comparison": {
            "existingDefault": "The six highest ensemble scores.",
            "updatedDefault": "A uniform shuffle of six numbers." if not advantage else "The six highest ensemble scores.",
            "modelsRefitOnReservedDraws": False,
            "randomForestTest": published["holdout"]["test"]["randomForest"]["meanMatches"],
            "xgboostTest": published["holdout"]["test"]["xgboost"]["meanMatches"],
            "ensembleTest": published["holdout"]["test"]["ensemble"]["meanMatches"],
            "uniform": published["baseline"]["expectedMatches"],
            "walkForward": published["walkForward"]["meanMatches"],
            "synthetic": published["synthetic"]["testMeanMatches"],
        },
    }
    # Drop the probability matrices before writing.
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(conclusion, flush=True)
    print(f"wrote {OUT}", flush=True)


if __name__ == "__main__":
    main()
