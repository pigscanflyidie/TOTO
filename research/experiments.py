"""Screen extra predictors on draws before the reserved test.

The reserved draws stay locked. No draw after the archive exists, so a screening
win is not an independent result and does not change Generate.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
from scipy.stats import chi2, chi2_contingency
from sklearn.linear_model import LogisticRegression

from research.diagnostics import bh_adjust
from research.ml_features import FEATURE_NAMES, build_feature_cube
from research.train_models import (
    EXPECTED_MATCHES,
    HYPER_VARIANCE,
    load_draws,
    log_loss,
    match_summary,
    top_matches,
)

ROOT = Path(__file__).resolve().parents[1]
MODEL_REPORT = ROOT / "src" / "data" / "model_report.json"
OUT = ROOT / "src" / "data" / "leaderboard.json"
ALPHA = 6.0
BETA = 43.0


def presence_of(numbers: np.ndarray) -> np.ndarray:
    presence = np.zeros((len(numbers), 49), dtype=np.float64)
    for index, row in enumerate(numbers):
        presence[index, row - 1] = 1.0
    return presence


def bayes_probs(presence: np.ndarray, alpha: float = ALPHA, beta: float = BETA) -> np.ndarray:
    totals = np.zeros(presence.shape[1], dtype=np.float64)
    out = np.zeros_like(presence)
    for index in range(len(presence)):
        out[index] = (alpha + totals) / (alpha + beta + index)
        totals += presence[index]
    return out


def markov_probs(presence: np.ndarray) -> np.ndarray:
    hit_given_hit = np.full(presence.shape[1], ALPHA)
    from_hit = np.full(presence.shape[1], ALPHA + BETA)
    hit_given_miss = np.full(presence.shape[1], ALPHA)
    from_miss = np.full(presence.shape[1], ALPHA + BETA)
    out = np.zeros_like(presence)
    out[0] = ALPHA / (ALPHA + BETA)
    for index in range(1, len(presence)):
        previous = presence[index - 1]
        hit = hit_given_hit / from_hit
        miss = hit_given_miss / from_miss
        out[index] = np.where(previous > 0, hit, miss)
        hit_given_hit += previous * presence[index]
        from_hit += previous
        hit_given_miss += (1 - previous) * presence[index]
        from_miss += 1 - previous
    return out


def conditional_probs(presence: np.ndarray) -> np.ndarray:
    counts = np.zeros((49, 49), dtype=np.float64)
    seen = np.zeros(49, dtype=np.float64)
    out = np.full_like(presence, ALPHA / (ALPHA + BETA))
    for index in range(1, len(presence)):
        previous = np.flatnonzero(presence[index - 1] > 0)
        rates = (counts[previous] + ALPHA) / (seen[previous] + ALPHA + BETA)[:, None]
        out[index] = rates.mean(axis=0)
        counts[previous] += presence[index]
        seen[previous] += 1
    return out


def fit_hmm(series: np.ndarray, iterations: int = 8) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Two-state Bernoulli HMM, one copy for each number. series is (time, 49)."""
    length, width = series.shape
    emit = np.repeat(np.array([[0.08, 0.22]]), width, axis=0)
    transition = np.zeros((width, 2, 2))
    transition[:, 0, 0] = 0.9
    transition[:, 0, 1] = 0.1
    transition[:, 1, 0] = 0.2
    transition[:, 1, 1] = 0.8
    start = np.full((width, 2), 0.5)
    for _ in range(iterations):
        alpha = np.zeros((length, width, 2))
        scale = np.zeros((length, width))
        first = np.where(series[0][:, None] > 0, emit, 1 - emit)
        alpha[0] = start * first
        scale[0] = alpha[0].sum(axis=1)
        alpha[0] /= np.maximum(scale[0][:, None], 1e-12)
        for time in range(1, length):
            step = np.einsum("ki,kij->kj", alpha[time - 1], transition)
            likelihood = np.where(series[time][:, None] > 0, emit, 1 - emit)
            alpha[time] = step * likelihood
            scale[time] = alpha[time].sum(axis=1)
            alpha[time] /= np.maximum(scale[time][:, None], 1e-12)
        beta = np.ones((length, width, 2))
        for time in range(length - 2, -1, -1):
            likelihood = np.where(series[time + 1][:, None] > 0, emit, 1 - emit)
            beta[time] = np.einsum("kij,kj->ki", transition, likelihood * beta[time + 1])
            beta[time] /= np.maximum(scale[time + 1][:, None], 1e-12)
        gamma = alpha * beta
        gamma /= np.maximum(gamma.sum(axis=2, keepdims=True), 1e-12)
        xi = np.zeros((width, 2, 2))
        for time in range(length - 1):
            likelihood = np.where(series[time + 1][:, None] > 0, emit, 1 - emit)
            numer = alpha[time][:, :, None] * transition * likelihood[:, None, :] * beta[time + 1][:, None, :]
            numer /= np.maximum(numer.sum(axis=(1, 2), keepdims=True), 1e-12)
            xi += numer
        start = gamma[0]
        transition = xi / np.maximum(xi.sum(axis=2, keepdims=True), 1e-12)
        emit = (gamma * series[:, :, None]).sum(axis=0) / np.maximum(gamma.sum(axis=0), 1e-12)
        emit = np.clip(emit, 0.02, 0.6)
    return start, transition, emit


def filter_hmm(series: np.ndarray, start: np.ndarray, transition: np.ndarray, emit: np.ndarray) -> np.ndarray:
    out = np.zeros_like(series)
    belief = start.copy()
    for time in range(len(series)):
        out[time] = np.einsum("ki,ki->k", belief, emit)
        likelihood = np.where(series[time][:, None] > 0, emit, 1 - emit)
        posterior = belief * likelihood
        posterior /= np.maximum(posterior.sum(axis=1, keepdims=True), 1e-12)
        belief = np.einsum("ki,kij->kj", posterior, transition)
    return out


def mutual_information_probs(presence: np.ndarray, fit_end: int) -> tuple[np.ndarray, int]:
    left = presence[: fit_end - 1]
    right = presence[1:fit_end]
    draws = len(left)
    raw = []
    lifts = []
    base = right.mean(axis=0)
    for source in range(49):
        source_on = left[:, source] > 0
        source_count = int(source_on.sum())
        if source_count < 20 or source_count > draws - 20:
            raw.extend([1.0] * 49)
            lifts.extend([0.0] * 49)
            continue
        followed = right[source_on].sum(axis=0)
        absent = right[~source_on].sum(axis=0)
        for target in range(49):
            table = np.array(
                [
                    [draws - source_count - absent[target], absent[target]],
                    [source_count - followed[target], followed[target]],
                ]
            )
            if np.any(table < 0) or table.sum() != draws:
                raw.append(1.0)
                lifts.append(0.0)
                continue
            try:
                _, p_value, _, _ = chi2_contingency(table, correction=False)
            except ValueError:
                p_value = 1.0
            raw.append(float(p_value))
            conditional = (followed[target] + ALPHA) / (source_count + ALPHA + BETA)
            lifts.append(float(conditional - base[target]))
    adjusted = bh_adjust(np.array(raw))
    kept = np.flatnonzero(adjusted < 0.05)
    out = np.full_like(presence, EXPECTED_MATCHES / 6)
    for index in range(1, len(presence)):
        score = np.full(49, EXPECTED_MATCHES / 6)
        previous = np.flatnonzero(presence[index - 1] > 0)
        for source in previous:
            for target in range(49):
                slot = source * 49 + target
                if adjusted[slot] < 0.05:
                    score[target] += lifts[slot]
        out[index] = np.clip(score, 1e-4, 1 - 1e-4)
    return out, int(len(kept))


def change_point_probs(presence: np.ndarray, fit_end: int) -> tuple[np.ndarray, float]:
    midpoint = fit_end // 2
    first = presence[:midpoint]
    second = presence[midpoint:fit_end]
    expected = first.mean(axis=0) * len(second)
    observed = second.sum(axis=0)
    statistic = float(np.sum((observed - expected) ** 2 / np.maximum(expected, 1e-6)))
    p_value = float(chi2.sf(statistic, 48))
    rates = second.mean(axis=0) if p_value < 0.05 else presence[:fit_end].mean(axis=0)
    return np.repeat(rates[None, :], len(presence), axis=0), p_value


def lag_matrix(presence: np.ndarray, lag: int) -> np.ndarray:
    out = np.zeros_like(presence)
    out[lag:] = presence[:-lag]
    return out


def past_gap_and_rate(presence: np.ndarray, window: int = 20) -> tuple[np.ndarray, np.ndarray]:
    cumulative = np.vstack([np.zeros((1, 49)), np.cumsum(presence, axis=0)])
    gap = np.zeros_like(presence)
    rate = np.zeros_like(presence)
    last = np.full(49, -1.0)
    for index in range(len(presence)):
        unseen = last < 0
        gap[index] = np.where(unseen, index + 1, index - last)
        start = max(0, index - window)
        width = index - start
        rate[index] = (cumulative[index] - cumulative[start]) / width if width else EXPECTED_MATCHES / 6
        last = np.where(presence[index] > 0, index, last)
    return gap, rate


def temporal_design(presence: np.ndarray) -> np.ndarray:
    gap, rate = past_gap_and_rate(presence)
    parts = [lag_matrix(presence, lag)[:, :, None] for lag in (1, 2, 3, 5, 10)]
    parts.append(np.minimum(gap / 50.0, 4.0)[:, :, None])
    parts.append(rate[:, :, None])
    return np.concatenate(parts, axis=2)


def logistic_probabilities(design: np.ndarray, target: np.ndarray, train_idx: np.ndarray, score_idx: np.ndarray, penalty: str, inverse_strength: float) -> np.ndarray:
    model = LogisticRegression(
        C=inverse_strength,
        penalty=penalty,
        solver="saga" if penalty == "l1" else "lbfgs",
        max_iter=400,
        random_state=7,
    )
    model.fit(design[train_idx].reshape(-1, design.shape[-1]), target[train_idx].reshape(-1))
    scored = model.predict_proba(design[score_idx].reshape(-1, design.shape[-1]))[:, 1]
    return scored.reshape(len(score_idx), 49), model


def choose_strength(design: np.ndarray, target: np.ndarray, train_idx: np.ndarray) -> float:
    cut = train_idx[int(len(train_idx) * 0.8)]
    inner_train = train_idx[train_idx < cut]
    inner_valid = train_idx[train_idx >= cut]
    best_strength = 1.0
    best_loss = float("inf")
    for strength in (0.01, 0.1, 1.0, 10.0):
        probs, _ = logistic_probabilities(design, target, inner_train, inner_valid, "l2", strength)
        loss = log_loss(target[inner_valid], probs)
        if loss < best_loss:
            best_loss = loss
            best_strength = strength
    return best_strength


def discovered_design(presence: np.ndarray, dates: list[str], base: np.ndarray) -> tuple[np.ndarray, list[str]]:
    weekday = np.array([float(date.fromisoformat(value).weekday() == 0) for value in dates])
    previous_sum = np.zeros(len(presence))
    previous_sum[1:] = presence[:-1].sum(axis=1) / 6
    monday = np.repeat(weekday[:, None, None], 49, axis=1)
    lagged_sum = np.repeat(previous_sum[:, None, None], 49, axis=1)
    design = np.concatenate(
        [base, lag_matrix(presence, 1)[:, :, None], lag_matrix(presence, 2)[:, :, None], monday, lagged_sum],
        axis=2,
    )
    names = list(FEATURE_NAMES) + ["lag_1", "lag_2", "monday", "previous_sum"]
    return design, names


def blend_weights(parts: list[np.ndarray], target: np.ndarray) -> np.ndarray:
    from scipy.optimize import minimize

    stacked = np.stack(parts, axis=0)

    def loss(weights: np.ndarray) -> float:
        total = np.clip(weights, 0, None)
        total = total / max(total.sum(), 1e-12)
        mixed = np.tensordot(total, stacked, axes=(0, 0))
        return log_loss(target, mixed)

    start = np.full(len(parts), 1 / len(parts))
    result = minimize(loss, start, method="SLSQP", bounds=[(0, 1)] * len(parts), constraints={"type": "eq", "fun": lambda weights: np.sum(weights) - 1})
    weights = np.clip(result.x, 0, None)
    return weights / max(weights.sum(), 1e-12)


def evaluate(name: str, hypothesis: str, numbers: np.ndarray, presence: np.ndarray, probs: np.ndarray, earlier_idx: np.ndarray, screen_idx: np.ndarray, optimistic: bool, detail: str) -> dict:
    screen_hits = top_matches(probs[screen_idx], numbers[screen_idx])
    earlier_hits = top_matches(probs[earlier_idx], numbers[earlier_idx])
    summary = match_summary(screen_hits)
    return {
        "name": name,
        "role": "experiment",
        "hypothesis": hypothesis,
        "detail": detail,
        "screeningMatches": summary["meanMatches"],
        "screeningLogLoss": log_loss(presence[screen_idx], probs[screen_idx]),
        "earlierMatches": float(earlier_hits.mean()),
        "optimisticFit": optimistic,
        "ci95": summary["ci95"],
        "rawP": summary["pBetterThanRandom"],
        "adjustedP": None,
        "survives": False,
        "lockedTest": None,
        "lockedP": None,
    }


def main() -> None:
    published = json.loads(MODEL_REPORT.read_text(encoding="utf-8"))
    draw_ids, numbers, dates = load_draws()
    screen_from = int(np.where(draw_ids == published["split"]["validation"]["fromDraw"])[0][0])
    reserved_from = int(np.where(draw_ids == published["split"]["test"]["fromDraw"])[0][0])
    train_from = int(np.where(draw_ids == published["split"]["train"]["fromDraw"])[0][0])
    # The reserved draws are not read. Every matrix below stops at the first of them.
    numbers = numbers[:reserved_from]
    dates = dates[:reserved_from]
    presence = presence_of(numbers)
    train_idx = np.arange(train_from, screen_from)
    screen_idx = np.arange(screen_from, reserved_from)
    if int(screen_idx.max()) >= reserved_from:
        raise SystemExit("the screening window reached the reserved draws")

    print("sequential models", flush=True)
    bayes = bayes_probs(presence)
    markov = markov_probs(presence)
    conditional = conditional_probs(presence)
    print("hidden Markov model", flush=True)
    start, transition, emit = fit_hmm(presence[:screen_from])
    hidden = filter_hmm(presence, start, transition, emit)
    print("mutual information and change point", flush=True)
    mutual, kept_pairs = mutual_information_probs(presence, screen_from)
    shifted, change_p = change_point_probs(presence, screen_from)

    features, _ = build_feature_cube(numbers)
    base = features[:-1]
    temporal = temporal_design(presence)
    print("temporal logistic", flush=True)
    temporal_screen, temporal_model = logistic_probabilities(temporal, presence, train_idx, screen_idx, "l2", 1.0)
    inner_cut = train_idx[int(len(train_idx) * 0.8)]
    pre_inner = train_idx[train_idx < inner_cut]
    inner_idx = train_idx[train_idx >= inner_cut]
    temporal_inner, _ = logistic_probabilities(temporal, presence, pre_inner, inner_idx, "l2", 1.0)
    temporal_map = np.full_like(presence, EXPECTED_MATCHES / 6)
    temporal_map[screen_idx] = temporal_screen
    temporal_map[inner_idx] = temporal_inner

    print("regularised logistic", flush=True)
    strength = choose_strength(base, presence, train_idx)
    regularised_screen, _ = logistic_probabilities(base, presence, train_idx, screen_idx, "l2", strength)
    regularised_inner, _ = logistic_probabilities(base, presence, pre_inner, inner_idx, "l2", strength)
    regularised_map = np.full_like(presence, EXPECTED_MATCHES / 6)
    regularised_map[screen_idx] = regularised_screen
    regularised_map[inner_idx] = regularised_inner

    print("feature discovery", flush=True)
    extended, extended_names = discovered_design(presence, dates, base)
    selector, selector_model = logistic_probabilities(extended, presence, pre_inner, inner_idx, "l1", 0.2)
    chosen = np.flatnonzero(np.abs(selector_model.coef_[0]) > 1e-5)
    if len(chosen) == 0:
        chosen = np.arange(len(FEATURE_NAMES))
        discovery_note = "The L1 fit dropped every candidate, so the original eight features were kept."
    else:
        discovery_note = "Kept " + ", ".join(extended_names[index] for index in chosen) + "."
    reduced = extended[:, :, chosen]
    discovery_screen, _ = logistic_probabilities(reduced, presence, train_idx, screen_idx, "l2", 1.0)
    discovery_inner, _ = logistic_probabilities(reduced, presence, pre_inner, inner_idx, "l2", 1.0)
    discovery_map = np.full_like(presence, EXPECTED_MATCHES / 6)
    discovery_map[screen_idx] = discovery_screen
    discovery_map[inner_idx] = discovery_inner

    print("ensemble weights", flush=True)
    members = [
        ("Bayesian", bayes),
        ("Markov chain", markov),
        ("Hidden Markov", hidden),
        ("Mutual information", mutual),
        ("Conditional", conditional),
        ("Change point", shifted),
        ("Temporal logistic", temporal_map),
        ("Regularised logistic", regularised_map),
        ("Discovered features", discovery_map),
    ]
    weights = blend_weights([part[inner_idx] for _, part in members], presence[inner_idx])
    mixed = sum(weight * part for weight, (_, part) in zip(weights, members))
    weight_note = ", ".join(f"{name} {weight:.2f}" for weight, (name, _) in zip(weights, members))

    rows = [
        evaluate(
            "Bayesian",
            "Each number's hit count is a Beta-Binomial draw with prior mean 6/49. A number enters the six only if its posterior mean rises above the others.",
            numbers,
            presence,
            bayes,
            train_idx,
            screen_idx,
            False,
            "Prior Beta(6, 43), updated with every earlier draw.",
        ),
        evaluate(
            "Markov chain",
            "The chance a number is drawn depends on whether it appeared in the draw before. The two rates are counted from earlier transitions only.",
            numbers,
            presence,
            markov,
            train_idx,
            screen_idx,
            False,
            "Separate shrunk rates after a hit and after a miss.",
        ),
        evaluate(
            "Hidden Markov",
            "Each number moves between a cold hidden state and a hot one. The states are fit before the screening window, then the filter predicts the next draw from the past only.",
            numbers,
            presence,
            hidden,
            train_idx,
            screen_idx,
            True,
            "Two-state Bernoulli HMM, eight EM passes on draws before the screening window.",
        ),
        evaluate(
            "Mutual information",
            "A number in the previous draw may carry information about a number in the next one. A pair is used only if that link survives correction across all 2,401 pairs on the fit window.",
            numbers,
            presence,
            mutual,
            train_idx,
            screen_idx,
            False,
            f"{kept_pairs} lagged pairs survived correction on the fit window. With none kept, every screening draw is scored as numbers 1 through 6, so the screening figure is that fixed ticket.",
        ),
        evaluate(
            "Conditional",
            "The next probability is the average of the past rates that followed the six numbers just drawn, each shrunk toward 6/49.",
            numbers,
            presence,
            conditional,
            train_idx,
            screen_idx,
            False,
            "One shrunk rate for every ordered pair of numbers.",
        ),
        evaluate(
            "Change point",
            "If the later half of the record has a different frequency profile from the earlier half, later draws are predicted from the later half only.",
            numbers,
            presence,
            shifted,
            train_idx,
            screen_idx,
            True,
            f"Chi-square p-value for a midpoint shift is {change_p:.3f}. {'The later half was used.' if change_p < 0.05 else 'No shift was used.'}",
        ),
        evaluate(
            "Temporal logistic",
            "A number's next appearance depends on its own lags 1, 2, 3, 5 and 10, its gap, and its rate over the previous 20 draws. The penalty is fixed in advance.",
            numbers,
            presence,
            temporal_map,
            inner_idx,
            screen_idx,
            True,
            "L2 logistic with C = 1. The earlier column is a slice held out from that fit.",
        ),
        evaluate(
            "Regularised logistic",
            "The forest's past-only features go into an L2 logistic regression. The penalty is chosen on an earlier slice of training, then the model is scored once.",
            numbers,
            presence,
            regularised_map,
            inner_idx,
            screen_idx,
            True,
            f"Chosen C = {strength:g} on the inner training slice.",
        ),
        evaluate(
            "Discovered features",
            "Lag indicators, a Monday flag, and the previous draw's count of hits are added to the existing features. An L1 fit on the earlier slice drops unused ones.",
            numbers,
            presence,
            discovery_map,
            inner_idx,
            screen_idx,
            True,
            discovery_note,
        ),
        evaluate(
            "Ensemble",
            "Non-negative weights over the experimental probabilities minimise log loss on an earlier training slice, then stay frozen for the screening window.",
            numbers,
            presence,
            mixed,
            inner_idx,
            screen_idx,
            True,
            weight_note,
        ),
    ]
    # Silence the unused in-sample temporal fit; the map above is the scored object.
    del temporal_model, selector
    adjusted = bh_adjust(np.array([row["rawP"] for row in rows]))
    for row, p_value in zip(rows, adjusted):
        row["adjustedP"] = float(p_value)
        row["survives"] = bool(p_value < 0.05 and row["screeningMatches"] > EXPECTED_MATCHES)
    survivors = [row["name"] for row in rows if row["survives"]]

    def benchmark(name: str, key: str) -> dict:
        validation = published["holdout"]["validation"][key]
        test = published["holdout"]["test"][key]
        return {
            "name": name,
            "role": "benchmark",
            "hypothesis": "Initial benchmark. Fit before the reserved draws and already scored there once.",
            "detail": "Not part of this round's multiple-testing family.",
            "screeningMatches": validation["meanMatches"],
            "screeningLogLoss": validation["logLoss"],
            "earlierMatches": published["holdout"]["train"][key]["meanMatches"],
            "optimisticFit": True,
            "ci95": validation["ci95"],
            "rawP": None,
            "adjustedP": None,
            "survives": False,
            "lockedTest": test["meanMatches"],
            "lockedP": test["pBetterThanRandom"],
        }

    leaderboard = [
        benchmark("Random Forest", "randomForest"),
        benchmark("XGBoost", "xgboost"),
        benchmark("Ensemble benchmark", "ensemble"),
        *rows,
    ]
    closest = sorted(rows, key=lambda row: row["screeningMatches"], reverse=True)[:2]
    closest_text = (
        f" The highest screening scores were {closest[0]['name']} at {closest[0]['screeningMatches']:.3f} "
        f"(adjusted p {closest[0]['adjustedP']:.3f}) and {closest[1]['name']} at {closest[1]['screeningMatches']:.3f} "
        f"(adjusted p {closest[1]['adjustedP']:.3f})."
    )
    if survivors:
        conclusion = (
            f"On the screening window, {', '.join(survivors)} cleared the corrected bar. "
            "That window was already used to choose the forest, and no draw after "
            f"{int(draw_ids[-1])} is in the archive, so Generate stays a uniform shuffle."
        )
    else:
        conclusion = (
            "None of the ten experimental models beat a uniform six on the screening window after Benjamini-Hochberg correction. "
            f"Draws {int(published['split']['test']['fromDraw'])}–{int(published['split']['test']['toDraw'])} stay locked, "
            f"and no draw after {int(draw_ids[-1])} is available, so Generate stays a uniform shuffle."
            + closest_text
        )
    report = {
        "baseline": EXPECTED_MATCHES,
        "standardError": float(np.sqrt(HYPER_VARIANCE / len(screen_idx))),
        "conclusion": conclusion,
        "defaultGenerator": "uniform",
        "anySurvives": bool(survivors),
        "screening": {
            "fromDraw": int(published["split"]["validation"]["fromDraw"]),
            "toDraw": int(published["split"]["validation"]["toDraw"]),
            "draws": int(len(screen_idx)),
            "note": "These draws were already used to choose the forest depth and the blend weight. They are a screen for the new models, not an independent test.",
        },
        "reserved": {
            "fromDraw": int(published["split"]["test"]["fromDraw"]),
            "toDraw": int(published["split"]["test"]["toDraw"]),
            "note": "No new model was scored on these draws. A draw after this range would be the first independent check.",
        },
        "rows": leaderboard,
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(conclusion, flush=True)
    for row in rows:
        print(
            f"  {row['name']:24} screen {row['screeningMatches']:.3f}  earlier {row['earlierMatches']:.3f}  "
            f"loss {row['screeningLogLoss']:.4f}  raw {row['rawP']:.3f}  adj {row['adjustedP']:.3f}",
            flush=True,
        )


if __name__ == "__main__":
    main()
