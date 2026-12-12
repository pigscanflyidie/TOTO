"""Sixes from the trained Hidden Markov, change-point, and ensemble models.

Parameters stay as they were chosen before the reserved draws. Later draws can
update a filter's belief, and they are not a score. Nothing here falls back to
a shuffle.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from research.experiments import (
    bayes_probs,
    blend_weights,
    change_point_probs,
    choose_strength,
    conditional_probs,
    discovered_design,
    filter_hmm,
    fit_hmm,
    logistic_probabilities,
    markov_probs,
    mutual_information_probs,
    presence_of,
    temporal_design,
)
from research.ml_features import FEATURE_NAMES, build_feature_cube
from research.optimize import change_rates, fit_hmm_configured, next_distribution, prepare, project_sum_to_six, top_six
from research.train_models import EXPECTED_MATCHES, load_draws

ROOT = Path(__file__).resolve().parents[1]
MODEL_REPORT = ROOT / "src" / "data" / "model_report.json"
LEADERBOARD = ROOT / "src" / "data" / "leaderboard.json"
OPTIMISATION = ROOT / "src" / "data" / "optimisation.json"
OUT = ROOT / "src" / "data" / "generators.json"


def next_from_series(probabilities: np.ndarray) -> np.ndarray:
    """The last row of a causal probability series is the step after a dummy draw."""
    return probabilities[-1]


def with_dummy(presence: np.ndarray) -> np.ndarray:
    return np.vstack([presence, np.zeros((1, 49))])


def main() -> None:
    published = json.loads(MODEL_REPORT.read_text(encoding="utf-8"))
    leaderboard = json.loads(LEADERBOARD.read_text(encoding="utf-8"))
    optimisation = json.loads(OPTIMISATION.read_text(encoding="utf-8"))
    draw_ids, numbers, dates = load_draws()
    screen_from = int(np.where(draw_ids == published["split"]["validation"]["fromDraw"])[0][0])
    reserved_from = int(np.where(draw_ids == published["split"]["test"]["fromDraw"])[0][0])
    train_from = int(np.where(draw_ids == published["split"]["train"]["fromDraw"])[0][0])
    if screen_from >= reserved_from:
        raise SystemExit("the generator fit reached the reserved draws")
    presence = presence_of(numbers)
    train_idx = np.arange(train_from, screen_from)
    inner_cut = train_idx[int(len(train_idx) * 0.8)]
    pre_inner = train_idx[train_idx < inner_cut]
    inner_idx = train_idx[train_idx >= inner_cut]

    print("original members", flush=True)
    bayes = bayes_probs(presence)
    markov = markov_probs(presence)
    conditional = conditional_probs(presence)
    start, transition, emit = fit_hmm(presence[:screen_from])
    hidden = np.zeros_like(presence)
    hidden[:screen_from] = filter_hmm(presence[:screen_from], start, transition, emit)
    # Belief after the fit window uses the frozen parameters and later observations.
    hidden_next = next_distribution(presence, start, transition, emit)
    mutual, _kept = mutual_information_probs(with_dummy(presence), screen_from)
    change, _p_value = change_point_probs(presence[:screen_from], screen_from)
    change_vector = change[0]

    features, _target = build_feature_cube(numbers)
    base = features[:-1]
    temporal = temporal_design(presence)
    print("original ensemble weights", flush=True)
    temporal_inner, _model = logistic_probabilities(temporal, presence, pre_inner, inner_idx, "l2", 1.0)
    strength = choose_strength(base, presence, train_idx)
    regularised_inner, regularised_model = logistic_probabilities(base, presence, pre_inner, inner_idx, "l2", strength)
    extended, extended_names = discovered_design(presence, dates, base)
    _selector, selector_model = logistic_probabilities(extended, presence, pre_inner, inner_idx, "l1", 0.2)
    chosen_columns = np.flatnonzero(np.abs(selector_model.coef_[0]) > 1e-5)
    if len(chosen_columns) == 0:
        chosen_columns = np.arange(len(FEATURE_NAMES))
    reduced = extended[:, :, chosen_columns]
    discovery_inner, discovery_model = logistic_probabilities(reduced, presence, pre_inner, inner_idx, "l2", 1.0)
    # Inner-slice maps for the weight fit. Sequential members are already causal.
    temporal_map = np.full_like(presence, EXPECTED_MATCHES / 6)
    regularised_map = np.full_like(presence, EXPECTED_MATCHES / 6)
    discovery_map = np.full_like(presence, EXPECTED_MATCHES / 6)
    temporal_map[inner_idx] = temporal_inner
    regularised_map[inner_idx] = regularised_inner
    discovery_map[inner_idx] = discovery_inner
    # Hidden Markov inner rows come from the frozen filter on the fit window.
    hidden_for_weights = np.full_like(presence, EXPECTED_MATCHES / 6)
    hidden_for_weights[:screen_from] = hidden[:screen_from]
    change_for_weights = np.repeat(change_vector[None, :], len(presence), axis=0)
    members = [
        bayes,
        markov,
        hidden_for_weights,
        mutual[:-1],
        conditional,
        change_for_weights,
        temporal_map,
        regularised_map,
        discovery_map,
    ]
    weights = blend_weights([part[inner_idx] for part in members], presence[inner_idx])

    # Next-step member distributions. Logistic coefficients stay on the pre-screen fit.
    next_base = features[-1]
    next_temporal = temporal_design(with_dummy(presence))[-1]
    next_dates = dates + [dates[-1]]
    next_extended, _names = discovered_design(with_dummy(presence), next_dates, np.vstack([base, next_base[None, :, :]]))
    _ignored, temporal_model = logistic_probabilities(temporal, presence, pre_inner, inner_idx[:1], "l2", 1.0)
    next_members = [
        next_from_series(bayes_probs(with_dummy(presence))),
        next_from_series(markov_probs(with_dummy(presence))),
        hidden_next,
        mutual[-1],
        next_from_series(conditional_probs(with_dummy(presence))),
        change_vector,
        temporal_model.predict_proba(next_temporal.reshape(49, -1))[:, 1],
        regularised_model.predict_proba(next_base.reshape(49, -1))[:, 1],
        discovery_model.predict_proba(next_extended[-1][:, chosen_columns])[:, 1],
    ]
    del next_extended, next_dates, _names, _ignored
    original_ensemble = project_sum_to_six(sum(weight * project_sum_to_six(part) for weight, part in zip(weights, next_members)))

    print("optimised versions", flush=True)
    by_name = {model["name"]: model for model in optimisation["models"]}
    hmm_config = by_name["Hidden Markov"]["parameters"]
    change_config = by_name["Change point"]["parameters"]
    ensemble_config = by_name["Ensemble"]["parameters"]
    window = int(hmm_config["window"])
    fit_start = max(0, screen_from - window)
    opt_start, opt_transition, opt_emit = fit_hmm_configured(
        presence[fit_start:screen_from],
        int(hmm_config["states"]),
        float(hmm_config["shrink"]),
        float(hmm_config["sticky"]),
    )
    optimised_hmm = project_sum_to_six(next_distribution(presence[fit_start:], opt_start, opt_transition, opt_emit))
    optimised_rates, _opt_p, _opt_cut = change_rates(presence[:screen_from], screen_from, change_config)
    optimised_change = project_sum_to_six(optimised_rates)
    opt_weights = np.array(ensemble_config["weights"], dtype=float)
    opt_parts = [
        prepare(optimised_hmm, float(ensemble_config["shrink"])),
        prepare(optimised_change, float(ensemble_config["shrink"])),
        prepare(np.full(49, EXPECTED_MATCHES / 6), float(ensemble_config["shrink"])),
    ]
    optimised_ensemble = prepare(sum(weight * part for weight, part in zip(opt_weights, opt_parts)), 0.0)

    def published_row(name: str) -> dict:
        return next(row for row in leaderboard["rows"] if row["name"] == name)

    hmm_row = published_row("Hidden Markov")
    change_row = published_row("Change point")
    ensemble_row = published_row("Ensemble")
    screened = [hmm_row, change_row, ensemble_row]
    highest = max(screened, key=lambda row: row["screeningMatches"])["name"]

    def option(identifier: str, name: str, version: str, kind: str, distribution: np.ndarray | None, screening: dict | None, status: str, source: str) -> dict:
        numbers_out = None if distribution is None else top_six(distribution)
        if numbers_out is not None and len(set(numbers_out)) != 6:
            raise SystemExit(f"{identifier} did not produce six unique numbers")
        return {
            "id": identifier,
            "name": name,
            "version": version,
            "kind": kind,
            "deterministic": distribution is not None,
            "numbers": numbers_out,
            "source": source,
            "screeningMatches": None if screening is None else screening["screeningMatches"],
            "logLoss": None if screening is None else screening.get("screeningLogLoss"),
            "adjustedP": None if screening is None else screening.get("adjustedP"),
            "highestScreeningMatch": bool(screening is not None and screening["name"] == highest and version == "original"),
            "status": status,
        }

    flat_status = (
        "The trained weights sit on the flat 6/49 rate, so this six is that flat distribution's stable tie-break, "
        "numbers 1 through 6. It is the model's output, not a shuffle, and it is not a validated improvement."
    )
    options = [
        option(
            "uniform",
            "Uniform random",
            "baseline",
            "validated",
            None,
            None,
            "Validated baseline. Each click shuffles six numbers from 1 to 49. A uniform six averages 0.735 matches. This is not a claim of a better chance.",
            "shuffle",
        ),
        option(
            "hmm-original",
            "Hidden Markov",
            "original",
            "experimental",
            project_sum_to_six(hidden_next),
            hmm_row,
            "Experimental. Highest screening match rate among the models that were scored, at "
            f"{hmm_row['screeningMatches']:.3f}. The corrected p-value is {hmm_row['adjustedP']:.3f}, so this is not a proven advantage and not a better winning chance. "
            "Parameters were fit before draw 3783. Later draws update only the hidden-state belief.",
            "trained-model",
        ),
        option(
            "change-original",
            "Change point",
            "original",
            "experimental",
            project_sum_to_six(change_vector),
            change_row,
            "Experimental. Screening match rate "
            f"{change_row['screeningMatches']:.3f}, corrected p-value {change_row['adjustedP']:.3f}. Not a proven advantage. "
            "The frequency profile was fit before draw 3783 and was not refit on the reserved draws.",
            "trained-model",
        ),
        option(
            "ensemble-original",
            "Ensemble",
            "original",
            "experimental",
            original_ensemble,
            ensemble_row,
            "Experimental. Screening match rate "
            f"{ensemble_row['screeningMatches']:.3f}, corrected p-value {ensemble_row['adjustedP']:.3f}. Not a proven advantage. "
            "Weights were frozen on an earlier training slice. Member parameters were not refit on the reserved draws.",
            "trained-model",
        ),
        option(
            "hmm-optimised",
            "Hidden Markov",
            "optimised",
            "experimental",
            optimised_hmm,
            None,
            "Experimental, optimised version, kept separate from the original. Rejected on walk-forward log loss "
            f"({by_name['Hidden Markov']['walkForwardLogLoss']:.5f} against {by_name['Hidden Markov']['flatLogLoss']:.5f} for a flat 6/49). "
            "No screening match rate was measured. Not a proven advantage. Parameters were fit on the 400 draws before 3783.",
            "trained-model",
        ),
        option(
            "change-optimised",
            "Change point",
            "optimised",
            "experimental",
            optimised_change,
            None,
            "Experimental, optimised version, kept separate from the original. Rejected on walk-forward log loss "
            f"({by_name['Change point']['walkForwardLogLoss']:.5f} against {by_name['Change point']['flatLogLoss']:.5f} for a flat 6/49). "
            "No screening match rate was measured. The split was fit before draw 3783.",
            "trained-model",
        ),
        option(
            "ensemble-optimised",
            "Ensemble",
            "optimised",
            "experimental",
            optimised_ensemble,
            None,
            flat_status
            + " Rejected on walk-forward log loss because it did not beat that flat rate. No screening match rate was measured.",
            "trained-model",
        ),
    ]
    options[0]["screeningMatches"] = EXPECTED_MATCHES
    options[0]["highestScreeningMatch"] = False
    report = {
        "trainedThroughDraw": int(draw_ids[-1]),
        "trainedThroughDate": dates[-1],
        "reserved": {"fromDraw": int(published["split"]["test"]["fromDraw"]), "toDraw": int(published["split"]["test"]["toDraw"]), "scored": False},
        "note": "Experimental sixes come from the trained models. Uniform random stays the validated baseline and is a fresh shuffle. Draws 4013–4242 were not used to choose settings and are not a score.",
        "originalEnsembleWeights": [float(weight) for weight in weights],
        "optimisedEnsembleWeights": [float(weight) for weight in opt_weights],
        "options": options,
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for item in options:
        print(item["id"], item["numbers"], "highest" if item["highestScreeningMatch"] else "", flush=True)


if __name__ == "__main__":
    main()
