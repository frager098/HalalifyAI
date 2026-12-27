"""Frozen Phase 5 challengers on the Phase 9 development cohorts."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.feature_engineering.build_feature_dataset import sha256
from src.model_training.baseline_models import _classification, _return_ranking, fold_roles
from src.model_training.chronological_evaluation_protocol import apply_risk_boundaries
from src.model_training.phase9_experiment import _labels, _model, _score
from src.model_training.phase9_sec_comparison import CUTOFF, SEC_FEATURES, load_development_inputs, preflight

OUTPUT = Path("reports/model_evaluation/model_evaluation_v2/comparison.json")
CLASSIFIERS = ("logistic_regression", "hist_gradient_boosting", "random_forest", "ordinal_logistic")


def classifier(name, include_sec):
    if name == "logistic_regression":
        model = _model("return", {})
    elif name == "hist_gradient_boosting":
        model = _model("risk", {})
    elif name == "random_forest":
        model = RandomForestClassifier(n_estimators=120, max_depth=10, min_samples_leaf=20,
                                       random_state=42, n_jobs=2)
    else:
        raise ValueError(f"Unsupported classifier: {name}")
    return make_pipeline(SimpleImputer(strategy="median"), model) if include_sec else model


def ordinal_probabilities(train, labels, validation, include_sec):
    """Fit two ordered class thresholds and return coherent class probabilities."""
    upper, highest = [
        classifier("logistic_regression", include_sec)
        .fit(train, labels > threshold).predict_proba(validation)[:, 1]
        for threshold in (0, 1)
    ]
    crossing = upper < highest
    upper[crossing] = highest[crossing] = (upper[crossing] + highest[crossing]) / 2
    return np.column_stack((1 - upper, upper - highest, highest))


def listwise_return_scores(train, labels, dates, validation):
    """Optimize a date-grouped ListNet loss. Scores are rankings only."""
    transform = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    order = np.argsort(dates, kind="stable")
    x = transform.fit_transform(train.iloc[order])
    days = np.asarray(dates)[order]
    starts = np.r_[0, np.flatnonzero(days[1:] != days[:-1]) + 1]
    sizes = np.diff(np.r_[starts, len(days)])

    def log_softmax(scores):
        centered = scores - np.repeat(np.maximum.reduceat(scores, starts), sizes)
        return centered - np.repeat(np.log(np.add.reduceat(np.exp(centered), starts)), sizes)

    target = np.exp(log_softmax(labels[order]))
    penalty = 0.01

    def objective(weights):
        log_p = log_softmax(x @ weights)
        loss = -np.dot(target, log_p) / len(starts) + penalty * np.dot(weights, weights) / 2
        gradient = x.T @ (np.exp(log_p) - target) / len(starts) + penalty * weights
        return loss, gradient

    fit = minimize(objective, np.zeros(x.shape[1]), method="L-BFGS-B", jac=True,
                   options={"maxiter": 300})
    if not fit.success:
        raise RuntimeError(f"Listwise fit did not converge: {fit.message}")
    return transform.transform(validation) @ fit.x


def run_comparison():
    """Fit four fixed classifiers and the return ranker on matched development rows."""
    hashes = preflight()
    if OUTPUT.exists():
        raise FileExistsError(f"Results already exist at {OUTPUT}")
    frame, protocol, feature_sets = load_development_inputs()
    results = []
    for fold in protocol["folds"]:
        for task, market_columns in feature_sets.items():
            train, validation = fold_roles(frame, fold, task)
            if not (train.target_window_end.max() < validation.session_date.min()
                    and validation.target_window_end.max() < CUTOFF):
                raise ValueError("A label window crosses its evaluation boundary.")
            for role in (train, validation):
                if not np.isfinite(role[market_columns].to_numpy()).all():
                    raise ValueError("Invalid market feature in a frozen fold.")
                if not role[SEC_FEATURES].notna().any().all():
                    raise ValueError("No verified SEC coverage in a frozen fold.")
            train_y, truth, boundaries = _labels(task, train, validation)
            if set(train_y) != {0, 1, 2}:
                raise ValueError("A frozen training fold is missing a target class.")
            common = {
                "fold": fold["fold"], "task": task, "train_rows": len(train),
                "validation_rows": len(validation), "train_target_end": train.target_window_end.max(),
                "validation_start": validation.session_date.min(),
                "validation_target_end": validation.target_window_end.max(),
                "validation_sec_rows": int(validation[SEC_FEATURES[0]].notna().sum()),
                "risk_boundaries": boundaries,
            }
            prior = np.bincount(train_y, minlength=3) / len(train_y)
            results.append({**common, "model": "training_class_prior", "inputs": "benchmark",
                            **_score(task, validation, truth, np.tile(prior, (len(truth), 1)))})
            if task == "return":
                momentum = _return_ranking(validation, validation.momentum_20d)["mean_daily_spearman"]
                results.append({**common, "model": "momentum_20d", "inputs": "benchmark",
                                "mean_daily_spearman": momentum})
            else:
                trailing = apply_risk_boundaries(validation.volatility_20d, boundaries)
                results.append({**common, "model": "trailing_volatility_20d", "inputs": "benchmark",
                                **_classification(truth, trailing),
                                "high_recall": float(recall_score(truth, trailing, labels=[2],
                                                                 average="macro", zero_division=0)),
                                "high_to_low": int(((truth == 2) & (trailing == 0)).sum())})
            for inputs, columns in (
                ("market", market_columns), ("market_plus_sec", market_columns + SEC_FEATURES),
            ):
                include_sec = inputs == "market_plus_sec"
                train_x, validation_x = train[columns], validation[columns]
                for model_name in CLASSIFIERS:
                    if model_name == "ordinal_logistic":
                        probabilities = ordinal_probabilities(train_x, train_y, validation_x, include_sec)
                    else:
                        model = classifier(model_name, include_sec).fit(train_x, train_y)
                        probabilities = model.predict_proba(validation_x)
                    results.append({**common, "model": model_name, "inputs": inputs,
                                    **_classification(truth, probabilities.argmax(axis=1)),
                                    **_score(task, validation, truth, probabilities)})
                if task == "return":
                    scores = listwise_return_scores(train_x, train_y, train.session_date, validation_x)
                    rank = _return_ranking(validation, scores)["mean_daily_spearman"]
                    results.append({**common, "model": "listwise_ranker", "inputs": inputs,
                                    "mean_daily_spearman": rank})

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("x", encoding="utf-8") as file:
        json.dump({"evidence": "reused development only", "development_cutoff": CUTOFF,
                   "input_sha256": hashes, "runner_sha256": sha256(Path(__file__)),
                   "fold_results": results}, file, indent=2, allow_nan=False)
    return pd.DataFrame(results)
