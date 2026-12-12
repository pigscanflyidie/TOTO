"""Tune the hidden Markov model, the change-point model, and their ensemble.

Log loss is the only selection metric. It is fixed here, before any configuration
is scored. Match counts and Brier scores are reported and never choose a model.

Settings are chosen on draws before the screening window. A configuration that
does not beat a flat 6/49 there, or whose fit is much better than its
walk-forward score, is rejected and is not scored on the screening window.
Draws 4013–4242 are not used for selection or for a score.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.stats import chi2
from sklearn.linear_model import LogisticRegression

from research.experiments import change_point_probs, filter_hmm, fit_hmm, presence_of
from research.train_models import (
    EXPECTED_MATCHES,
    load_draws,
    log_loss,
    match_summary,
    top_matches,
)

# Declared before the search. Do not switch this after seeing a score.
PRIMARY_METRIC = "log_loss"
MIN_LOGLOSS_GAIN = 0.0005
MAX_OVERFIT_GAP = 0.005
BASE_RATE = EXPECTED_MATCHES / 6

ROOT = Path(__file__).resolve().parents[1]
LEADERBOARD = ROOT / "src" / "data" / "leaderboard.json"
MODEL_REPORT = ROOT / "src" / "data" / "model_report.json"
OUT = ROOT / "src" / "data" / "optimisation.json"

HMM_GRID = (
    {"states": 2, "shrink": 0, "sticky": 0, "window": "expanding"},
    {"states": 2, "shrink": 40, "sticky": 20, "window": "expanding"},
    {"states": 2, "shrink": 40, "sticky": 20, "window": 400},
    {"states": 3, "shrink": 40, "sticky": 20, "window": "expanding"},
    {"states": 3, "shrink": 80, "sticky": 40, "window": 400},
)
CHANGE_GRID = tuple(
    {"fraction": fraction, "shrink": shrink, "window": window}
    for fraction in (0.4, 0.5, 0.6)
    for shrink in (0.0, 0.5, 1.0)
    for window in ("expanding", 400, 800)
)
ENSEMBLE_GRID = (
    {"shrink": 0.0, "weightPenalty": 0.0},
    {"shrink": 0.25, "weightPenalty": 0.1},
    {"shrink": 0.5, "weightPenalty": 0.1},
    {"shrink": 1.0, "weightPenalty": 1.0},
)


def brier(target: np.ndarray, prob: np.ndarray) -> float:
    return float(np.mean((prob - target) ** 2))


def project_sum_to_six(prob: np.ndarray) -> np.ndarray:
    out = np.clip(np.asarray(prob, dtype=float), 1e-6, 1 - 1e-6)
    for _ in range(12):
        out = np.clip(out * (6 / np.maximum(out.sum(axis=-1, keepdims=True), 1e-12)), 1e-6, 1 - 1e-6)
    return out


def shrink_toward_base(prob: np.ndarray, strength: float) -> np.ndarray:
    return (1 - strength) * prob + strength * BASE_RATE


def prepare(prob: np.ndarray, strength: float) -> np.ndarray:
    return project_sum_to_six(shrink_toward_base(prob, strength))


def sum_error(prob: np.ndarray) -> float:
    return float(np.mean(np.abs(prob.sum(axis=-1) - 6)))


def score_block(prob: np.ndarray, target: np.ndarray, numbers: np.ndarray) -> dict:
    hits = top_matches(prob, numbers)
    summary = match_summary(hits)
    return {
        "matches": summary["meanMatches"],
        "ci95": summary["ci95"],
        "logLoss": log_loss(target, prob),
        "brier": brier(target, prob),
        "draws": int(len(numbers)),
    }


def fit_hmm_configured(series: np.ndarray, states: int, shrink: float, sticky: float, iterations: int = 5):
    length, width = series.shape
    rates = np.linspace(0.05, 0.22, states)
    emit = np.repeat(rates[None, :], width, axis=0)
    transition = np.full((width, states, states), 0.2 / states)
    for state in range(states):
        transition[:, state, state] += 0.8
    transition /= transition.sum(axis=2, keepdims=True)
    start = np.full((width, states), 1 / states)
    prior = np.full((states, states), 0.5)
    np.fill_diagonal(prior, 0.5 + sticky)
    for _ in range(iterations):
        alpha = np.zeros((length, width, states))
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
        beta = np.ones((length, width, states))
        for time in range(length - 2, -1, -1):
            likelihood = np.where(series[time + 1][:, None] > 0, emit, 1 - emit)
            beta[time] = np.einsum("kij,kj->ki", transition, likelihood * beta[time + 1])
            beta[time] /= np.maximum(scale[time + 1][:, None], 1e-12)
        gamma = alpha * beta
        gamma /= np.maximum(gamma.sum(axis=2, keepdims=True), 1e-12)
        xi = np.zeros((width, states, states))
        for time in range(length - 1):
            likelihood = np.where(series[time + 1][:, None] > 0, emit, 1 - emit)
            numer = alpha[time][:, :, None] * transition * likelihood[:, None, :] * beta[time + 1][:, None, :]
            numer /= np.maximum(numer.sum(axis=(1, 2), keepdims=True), 1e-12)
            xi += numer
        start = gamma[0]
        transition = xi + prior
        transition /= np.maximum(transition.sum(axis=2, keepdims=True), 1e-12)
        weighted = (gamma * series[:, :, None]).sum(axis=0)
        emit = (weighted + shrink * BASE_RATE) / (gamma.sum(axis=0) + shrink)
        emit = np.clip(emit, 0.02, 0.6)
    return start, transition, emit


def window_start(end: int, window: str | int) -> int:
    if window == "expanding":
        return 0
    return max(0, end - int(window))


def hmm_on_block(presence: np.ndarray, fit_end: int, test_end: int, config: dict) -> np.ndarray:
    start_at = window_start(fit_end, config["window"])
    history = presence[start_at:fit_end]
    start, transition, emit = fit_hmm_configured(history, config["states"], config["shrink"], config["sticky"])
    block = presence[start_at:test_end]
    filtered = filter_hmm(block, start, transition, emit)
    return filtered[fit_end - start_at :]


def change_rates(presence: np.ndarray, fit_end: int, config: dict) -> tuple[np.ndarray, float, int]:
    start_at = window_start(fit_end, config["window"])
    series = presence[start_at:fit_end]
    cut = int(len(series) * config["fraction"])
    cut = min(max(cut, 30), len(series) - 30)
    first = series[:cut]
    second = series[cut:]
    expected = first.mean(axis=0) * len(second)
    statistic = float(np.sum((second.sum(axis=0) - expected) ** 2 / np.maximum(expected, 1e-6)))
    p_value = float(chi2.sf(statistic, 48))
    rates = second.mean(axis=0) if p_value < 0.05 else series.mean(axis=0)
    return rates, p_value, cut


def constant_loss(target: np.ndarray) -> float:
    return log_loss(target, np.full_like(target, BASE_RATE))


def rejection(walk_loss: float, in_sample_loss: float, flat_loss: float) -> str | None:
    if walk_loss > flat_loss - MIN_LOGLOSS_GAIN:
        return "Walk-forward log loss did not beat a flat 6/49 by the pre-set margin."
    if walk_loss - in_sample_loss > MAX_OVERFIT_GAP:
        return "The fit-window log loss was better than the walk-forward log loss by more than the pre-set gap."
    return None


def fit_weights(parts: list[np.ndarray], target: np.ndarray, penalty: float) -> np.ndarray:
    stacked = np.stack(parts, axis=0)
    prior = np.array([0.0, 0.0, 1.0])

    def loss(weights: np.ndarray) -> float:
        total = np.clip(weights, 0, None)
        total = total / max(float(total.sum()), 1e-12)
        mixed = np.tensordot(total, stacked, axes=(0, 0))
        return log_loss(target, mixed) + penalty * float(np.sum((total - prior) ** 2))

    result = minimize(
        loss,
        np.array([0.2, 0.2, 0.6]),
        method="SLSQP",
        bounds=[(0, 1)] * 3,
        constraints={"type": "eq", "fun": lambda weights: float(np.sum(np.clip(weights, 0, None)) - 1)},
    )
    weights = np.clip(result.x, 0, None)
    return weights / max(float(weights.sum()), 1e-12)


def logit(prob: np.ndarray) -> np.ndarray:
    clipped = np.clip(prob, 1e-4, 1 - 1e-4)
    return np.log(clipped / (1 - clipped))


def next_distribution(series: np.ndarray, start: np.ndarray, transition: np.ndarray, emit: np.ndarray) -> np.ndarray:
    belief = start.copy()
    for time in range(len(series)):
        likelihood = np.where(series[time][:, None] > 0, emit, 1 - emit)
        posterior = belief * likelihood
        posterior /= np.maximum(posterior.sum(axis=1, keepdims=True), 1e-12)
        belief = np.einsum("ki,kij->kj", posterior, transition)
    return np.einsum("ki,ki->k", belief, emit)


def top_six(prob: np.ndarray) -> list[int]:
    order = np.argsort(-prob, kind="stable")
    return [int(index + 1) for index in order[:6]]


def main() -> None:
    if PRIMARY_METRIC != "log_loss":
        raise SystemExit("the primary metric was changed after it was declared")
    published = json.loads(MODEL_REPORT.read_text(encoding="utf-8"))
    leaderboard = json.loads(LEADERBOARD.read_text(encoding="utf-8"))
    draw_ids, numbers, _dates = load_draws()
    screen_from = int(np.where(draw_ids == published["split"]["validation"]["fromDraw"])[0][0])
    reserved_from = int(np.where(draw_ids == published["split"]["test"]["fromDraw"])[0][0])
    development = numbers[:screen_from]
    presence = presence_of(development)
    full_presence = presence_of(numbers)
    edges = [250, 430, 610, screen_from]
    if edges[-1] != screen_from or screen_from >= reserved_from:
        raise SystemExit("the selection folds are not inside the pre-screening draws")
    folds = [(edges[index], edges[index + 1]) for index in range(3)]

    def fold_target(start: int, end: int) -> tuple[np.ndarray, np.ndarray]:
        return presence[start:end], development[start:end]

    print("hidden Markov grid", flush=True)
    hmm_rows = []
    for config in HMM_GRID:
        losses = []
        for start, end in folds[:2]:
            if start > screen_from:
                raise SystemExit("a selection fold crossed the screening window")
            prob = prepare(hmm_on_block(presence, start, end, config), 0.0)
            target, _ = fold_target(start, end)
            losses.append(log_loss(target, prob))
        history = presence[: folds[1][1]]
        fitted = prepare(filter_hmm(history[window_start(len(history), config["window"]) :], *fit_hmm_configured(
            history[window_start(len(history), config["window"]) :],
            config["states"],
            config["shrink"],
            config["sticky"],
        )), 0.0)
        flat = constant_loss(presence[folds[0][0] : folds[1][1]])
        walk = float(np.mean(losses))
        reason = rejection(walk, log_loss(history[window_start(len(history), config["window"]) :], fitted), flat)
        hmm_rows.append({"config": config, "walkForwardLogLoss": walk, "inSampleLogLoss": log_loss(history[window_start(len(history), config["window"]) :], fitted), "rejected": reason is not None, "reason": reason, "flatLogLoss": flat})
        print(f"  states {config['states']} shrink {config['shrink']} window {config['window']}: {walk:.5f}", flush=True)

    print("change-point grid", flush=True)
    change_rows = []
    for config in CHANGE_GRID:
        losses = []
        in_losses = []
        for start, end in folds[:2]:
            rates, _p_value, _cut = change_rates(presence, start, config)
            target, _numbers = fold_target(start, end)
            prob = prepare(np.repeat(rates[None, :], end - start, axis=0), 0.0)
            losses.append(log_loss(target, prob))
        rates, _p_value, _cut = change_rates(presence, folds[1][1], config)
        fitted_target = presence[: folds[1][1]]
        fitted_prob = prepare(np.repeat(rates[None, :], len(fitted_target), axis=0), 0.0)
        flat = constant_loss(presence[folds[0][0] : folds[1][1]])
        walk = float(np.mean(losses))
        in_loss = log_loss(fitted_target, fitted_prob)
        reason = rejection(walk, in_loss, flat)
        change_rows.append({"config": config, "walkForwardLogLoss": walk, "inSampleLogLoss": in_loss, "rejected": reason is not None, "reason": reason, "flatLogLoss": flat})
        del in_losses
    eligible_hmm = [row for row in hmm_rows if not row["rejected"]]
    eligible_change = [row for row in change_rows if not row["rejected"]]
    chosen_hmm = min(eligible_hmm, key=lambda row: row["walkForwardLogLoss"]) if eligible_hmm else min(hmm_rows, key=lambda row: row["walkForwardLogLoss"])
    chosen_change = min(eligible_change, key=lambda row: row["walkForwardLogLoss"]) if eligible_change else min(change_rows, key=lambda row: row["walkForwardLogLoss"])

    print("ensemble grid on the inner fold", flush=True)
    inner_start, inner_end = folds[2]
    member_fit_end = folds[1][1]
    hmm_inner = prepare(hmm_on_block(presence, member_fit_end, inner_end, chosen_hmm["config"]), 0.0)
    rates, _p_value, _cut = change_rates(presence, member_fit_end, chosen_change["config"])
    change_inner = prepare(np.repeat(rates[None, :], inner_end - member_fit_end, axis=0), 0.0)[inner_start - member_fit_end :]
    hmm_inner = hmm_inner[inner_start - member_fit_end :]
    uniform_inner = np.full_like(hmm_inner, BASE_RATE)
    inner_target = presence[inner_start:inner_end]
    ensemble_rows = []
    for config in ENSEMBLE_GRID:
        parts = [prepare(part, config["shrink"]) for part in (hmm_inner, change_inner, uniform_inner)]
        # Weights are fit on the first half of this inner fold and scored on the second half.
        midpoint = len(inner_target) // 2
        weights = fit_weights([part[:midpoint] for part in parts], inner_target[:midpoint], config["weightPenalty"])
        mixed = prepare(sum(weight * part[midpoint:] for weight, part in zip(weights, parts)), 0.0)
        walk = log_loss(inner_target[midpoint:], mixed)
        in_loss = log_loss(inner_target[:midpoint], prepare(sum(weight * part[:midpoint] for weight, part in zip(weights, parts)), 0.0))
        flat = constant_loss(inner_target[midpoint:])
        reason = rejection(walk, in_loss, flat)
        ensemble_rows.append({"config": {**config, "weights": [float(weight) for weight in weights]}, "walkForwardLogLoss": walk, "inSampleLogLoss": in_loss, "rejected": reason is not None, "reason": reason, "flatLogLoss": flat})
        print(f"  shrink {config['shrink']} penalty {config['weightPenalty']}: {walk:.5f}", flush=True)
    eligible_ensemble = [row for row in ensemble_rows if not row["rejected"]]
    chosen_ensemble = min(eligible_ensemble, key=lambda row: row["walkForwardLogLoss"]) if eligible_ensemble else min(ensemble_rows, key=lambda row: row["walkForwardLogLoss"])

    def stability_for_hmm(config: dict) -> list[dict]:
        blocks = []
        for start, end in folds:
            prob = prepare(hmm_on_block(presence, start, end, config), 0.0)
            target, draw_numbers = fold_target(start, end)
            blocks.append({"fromDraw": int(draw_ids[start]), "toDraw": int(draw_ids[end - 1]), **score_block(prob, target, draw_numbers), "usedForSelection": end <= folds[1][1]})
        return blocks

    def sensitivity() -> list[dict]:
        rows = []
        for fraction in (0.4, 0.5, 0.6):
            _rates, p_value, cut = change_rates(presence, screen_from, {"fraction": fraction, "shrink": 0.0, "window": "expanding"})
            rows.append({"fraction": fraction, "pValue": p_value, "cutAt": int(cut), "shiftUsed": bool(p_value < 0.05)})
        return rows

    screen_numbers = numbers[screen_from:reserved_from]
    screen_target = full_presence[screen_from:reserved_from]
    screen_calls = 0

    def confirmatory(prob: np.ndarray) -> dict:
        nonlocal screen_calls
        screen_calls += 1
        if prob.shape[0] != len(screen_numbers):
            raise SystemExit("the confirmatory block is the wrong length")
        return score_block(prob, screen_target, screen_numbers)

    def hmm_screen(config: dict) -> np.ndarray:
        return prepare(hmm_on_block(full_presence, screen_from, reserved_from, config), 0.0)

    def change_screen(config: dict) -> np.ndarray:
        rates, p_value, _cut = change_rates(full_presence, screen_from, config)
        return prepare(np.repeat(rates[None, :], reserved_from - screen_from, axis=0), 0.0), p_value

    models = []
    frozen: dict[str, dict] = {}
    for name, chosen, family in (
        ("Hidden Markov", chosen_hmm, "hmm"),
        ("Change point", chosen_change, "change"),
        ("Ensemble", chosen_ensemble, "ensemble"),
    ):
        accepted = not chosen["rejected"]
        screen = None
        if accepted and family == "hmm":
            screen = confirmatory(hmm_screen(chosen["config"]))
        elif accepted and family == "change":
            projected, _p_value = change_screen(chosen["config"])
            screen = confirmatory(projected)
        elif accepted and family == "ensemble":
            hmm_prob = hmm_screen(chosen_hmm["config"])
            change_prob, _p_value = change_screen(chosen_change["config"])
            uniform = np.full_like(hmm_prob, BASE_RATE)
            parts = [prepare(part, chosen["config"]["shrink"]) for part in (hmm_prob, change_prob, uniform)]
            weights = np.array(chosen["config"]["weights"])
            screen = confirmatory(prepare(sum(weight * part for weight, part in zip(weights, parts)), 0.0))
        entry = {
            "name": name,
            "status": "accepted" if accepted else "rejected",
            "parameters": chosen["config"],
            "walkForwardLogLoss": chosen["walkForwardLogLoss"],
            "inSampleLogLoss": chosen["inSampleLogLoss"],
            "gap": chosen["walkForwardLogLoss"] - chosen["inSampleLogLoss"],
            "flatLogLoss": chosen["flatLogLoss"],
            "reason": chosen["reason"],
            "screen": screen,
        }
        models.append(entry)
        frozen[family] = entry
        if screen_calls > 3:
            raise SystemExit("the screening window was scored more than once per model")

    benchmark_names = {"Hidden Markov": "Hidden Markov", "Change point": "Change point", "Ensemble": "Ensemble"}
    benchmarks = []
    original_hmm = prepare(filter_hmm(full_presence[:reserved_from], *fit_hmm(full_presence[:screen_from]))[screen_from:], 0.0)
    original_change, original_p = change_point_probs(full_presence[:reserved_from], screen_from)
    original_change = prepare(original_change[screen_from:], 0.0)
    for name, prob in (("Hidden Markov", original_hmm), ("Change point", original_change)):
        measured = score_block(prob, screen_target, screen_numbers)
        published_row = next(row for row in leaderboard["rows"] if row["name"] == benchmark_names[name])
        benchmarks.append({"name": name, "publishedMatches": published_row["screeningMatches"], "publishedLogLoss": published_row["screeningLogLoss"], "recomputed": measured, "sumErrorBeforeProjection": None})
    ensemble_published = next(row for row in leaderboard["rows"] if row["name"] == "Ensemble")
    benchmarks.append({"name": "Ensemble", "publishedMatches": ensemble_published["screeningMatches"], "publishedLogLoss": ensemble_published["screeningLogLoss"], "recomputed": None, "note": "The published ensemble score is the benchmark. Its weights are not refit."})

    raw_hmm = filter_hmm(full_presence[:reserved_from], *fit_hmm(full_presence[:screen_from]))[screen_from:]
    sum_before = sum_error(raw_hmm)
    sum_after = sum_error(project_sum_to_six(raw_hmm))

    # Calibration is fit on the inner fold of the frozen HMM, and kept only if that
    # later inner slice improves. It is not fit on the screening window.
    calibration = {"applied": False, "note": "Not fit, because the hidden Markov model was rejected."}
    if frozen["hmm"]["status"] == "accepted":
        past_end = folds[1][1]
        cal_prob = prepare(hmm_on_block(presence, folds[0][1], past_end, chosen_hmm["config"]), 0.0)
        cal_target = presence[folds[0][1] : past_end]
        mapper = LogisticRegression(C=1.0, max_iter=200)
        mapper.fit(logit(cal_prob).reshape(-1, 1), cal_target.reshape(-1))
        check_prob = prepare(hmm_on_block(presence, past_end, screen_from, chosen_hmm["config"]), 0.0)
        check_target = presence[past_end:screen_from]
        mapped = mapper.predict_proba(logit(check_prob).reshape(-1, 1))[:, 1].reshape(check_prob.shape)
        mapped = project_sum_to_six(mapped)
        raw_loss = log_loss(check_target, check_prob)
        mapped_loss = log_loss(check_target, mapped)
        calibration = {
            "applied": mapped_loss + MIN_LOGLOSS_GAIN < raw_loss,
            "innerLogLoss": raw_loss,
            "calibratedInnerLogLoss": mapped_loss,
            "note": "The map was fit on an earlier inner slice. It is kept only if the following inner slice improved by the pre-set margin.",
        }

    stability = stability_for_hmm(chosen_hmm["config"])
    change_sensitivity = sensitivity()

    def forecast_original_hmm() -> list[int]:
        start, transition, emit = fit_hmm(full_presence)
        return top_six(project_sum_to_six(next_distribution(full_presence, start, transition, emit)))

    def forecast_original_change() -> list[int]:
        rates, _p_value = change_point_probs(full_presence, len(full_presence))
        return top_six(project_sum_to_six(rates[-1]))

    forecasts = [
        {"name": "Hidden Markov benchmark", "status": "recorded", "numbers": forecast_original_hmm(), "note": "Original two-state model, refit on every draw so far. Not a measured score."},
        {"name": "Change point benchmark", "status": "recorded", "numbers": forecast_original_change(), "note": "Original midpoint rule, refit on every draw so far. Not a measured score."},
    ]
    for family, label in (("hmm", "Hidden Markov optimised"), ("change", "Change point optimised"), ("ensemble", "Ensemble optimised")):
        if frozen[family]["status"] != "accepted":
            forecasts.append({"name": label, "status": "rejected", "numbers": None, "note": "Rejected before the screening window, so no six was frozen."})
            continue
        if family == "hmm":
            start, transition, emit = fit_hmm_configured(full_presence, frozen[family]["parameters"]["states"], frozen[family]["parameters"]["shrink"], frozen[family]["parameters"]["sticky"])
            distribution = project_sum_to_six(next_distribution(full_presence, start, transition, emit))
        elif family == "change":
            rates, _p_value, _cut = change_rates(full_presence, len(full_presence), frozen[family]["parameters"])
            distribution = project_sum_to_six(rates)
        else:
            start, transition, emit = fit_hmm_configured(full_presence, chosen_hmm["config"]["states"], chosen_hmm["config"]["shrink"], chosen_hmm["config"]["sticky"])
            hmm_next = project_sum_to_six(next_distribution(full_presence, start, transition, emit))
            rates, _p_value, _cut = change_rates(full_presence, len(full_presence), chosen_change["config"])
            parts = [prepare(part, frozen[family]["parameters"]["shrink"]) for part in (hmm_next, project_sum_to_six(rates), np.full(49, BASE_RATE))]
            weights = np.array(frozen[family]["parameters"]["weights"])
            distribution = prepare(sum(weight * part for weight, part in zip(weights, parts)), 0.0)
        forecasts.append({"name": label, "status": "recorded", "numbers": top_six(distribution), "probabilitySum": float(distribution.sum()), "note": "Frozen settings, refit on every draw so far. The next draw has not happened, so this is not a score."})

    accepted = [model["name"] for model in models if model["status"] == "accepted"]
    if accepted:
        conclusion = (
            f"{', '.join(accepted)} passed the pre-set walk-forward rule and received one score on draws "
            f"{int(published['split']['validation']['fromDraw'])}–{int(published['split']['validation']['toDraw'])}. "
            "That window was already used before, so the score is not an independent test. "
            f"Draws {int(published['split']['test']['fromDraw'])}–{int(published['split']['test']['toDraw'])} stay locked. Generate stays a uniform shuffle."
        )
    else:
        conclusion = (
            "Every hidden Markov, change-point, and ensemble configuration was rejected on walk-forward log loss before the screening window was touched. "
            "None beat a flat 6/49 by the pre-set margin without an overfit gap. "
            f"Draws {int(published['split']['test']['fromDraw'])}–{int(published['split']['test']['toDraw'])} stay locked, and Generate stays a uniform shuffle."
        )
    report = {
        "primaryMetric": PRIMARY_METRIC,
        "primaryMetricNote": "Log loss was declared before the search. Average matches and Brier score were recorded and were not used to choose or reject a configuration.",
        "rules": {"minimumLogLossGain": MIN_LOGLOSS_GAIN, "maximumOverfitGap": MAX_OVERFIT_GAP},
        "conclusion": conclusion,
        "defaultGenerator": "uniform",
        "independentAdvantage": False,
        "screening": {
            "fromDraw": int(published["split"]["validation"]["fromDraw"]),
            "toDraw": int(published["split"]["validation"]["toDraw"]),
            "note": "Scored only for a configuration that already passed the walk-forward rule. Not used to choose settings.",
        },
        "reserved": {
            "fromDraw": int(published["split"]["test"]["fromDraw"]),
            "toDraw": int(published["split"]["test"]["toDraw"]),
            "note": "Not used to choose settings and not scored.",
        },
        "sumToSix": {"meanAbsoluteErrorBefore": sum_before, "meanAbsoluteErrorAfter": sum_after},
        "calibration": calibration,
        "benchmarks": benchmarks,
        "models": models,
        "stability": stability,
        "changePointSensitivity": change_sensitivity,
        "originalChangePointP": original_p,
        "searchCounts": {"hiddenMarkov": len(hmm_rows), "changePoint": len(change_rows), "ensemble": len(ensemble_rows)},
        "forecast": {
            "recordedAfterDraw": int(draw_ids[-1]),
            "note": "Written before the next draw exists. These sixes are not the Generate button, and they have no accuracy yet.",
            "rows": forecasts,
        },
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(conclusion, flush=True)
    print(f"screening scores computed: {screen_calls}", flush=True)


if __name__ == "__main__":
    main()
