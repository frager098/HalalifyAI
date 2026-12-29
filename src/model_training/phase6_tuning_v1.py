"""Tune Phase 5 finalists on development data with purged inner validation."""

import json
from pathlib import Path

import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import torch
from torch import nn

from src.model_training.phase5_weighted_comparison_v1 import (
    OUTPUT as PHASE5_REPORT, SequenceClassifier, blend, inner_roles, load_inputs,
    select_role, sequence_indices,
)
from src.model_training.phase9_experiment import _labels, _model, _score
from src.feature_engineering.build_feature_dataset import sha256


REPORTS = {
    PHASE5_REPORT: "3c35be2cb57dd17e340642060029115a27e60d21d557b66c64ba9966149ef0fe",
    PHASE5_REPORT.with_name("four_way_comparison_v1.json"):
        "962dc29dad6f6456b9c432f60b5bfd7d3ec4bf093466eacb9dc620338d4f8738",
}
OUTPUT = PHASE5_REPORT.with_name("phase6_tuning_v1.json")
METRICS = {"return": "mean_daily_spearman", "risk": "macro_f1"}
CHECKPOINTS = (3, 5, 10)
REGULARIZATION = ((0.15, 0.001), (0.0, 0.0))
STRENGTHS = (0.01, 0.1, 1.0)


def preflight():
    frame, manifest, manifest_hash = load_inputs()
    previous = []
    for path, expected_hash in REPORTS.items():
        if sha256(path) != expected_hash:
            raise ValueError(f"Phase 6 needs the original matched report at {path}")
        report = json.loads(path.read_text(encoding="utf-8"))
        if report["manifest_sha256"] != manifest_hash or report["final_test_accessed"] is not False:
            raise ValueError(f"Wrong development cohort in {path}")
        previous.append(report)
    return frame, manifest, manifest_hash, previous


def select_trial(rows, primary):
    """Select using only the purged inner tuning scores, in declared grid order on ties."""
    eligible = [row for row in rows if row["tune"][primary] is not None]
    if not eligible:
        raise ValueError(f"No defined inner scores for {primary}")
    return max(eligible, key=lambda row: row["tune"][primary])


def scaled(frame, fit, positions, features):
    history = frame.loc[:positions.max(), features]
    pipeline = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    return pipeline.fit(fit[features]).transform(history)


def gru_checkpoints(x, sequence, fit_positions, y, positions, dropout, decay, checkpoints):
    keys = sequence[positions]
    available = keys >= 0
    values = np.where(available[..., None], x[np.maximum(keys, 0)], 0)
    samples = torch.from_numpy(np.concatenate((values, available[..., None]), axis=-1).astype(np.float32))
    train = samples[:len(fit_positions)]
    target = torch.from_numpy(np.array(y, dtype=np.int64, copy=True))
    torch.manual_seed(42)
    model = SequenceClassifier("gru", train.shape[-1])
    model.output = nn.Sequential(nn.Dropout(dropout), model.output)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003, weight_decay=decay)
    loss = nn.CrossEntropyLoss()
    sampler = torch.Generator().manual_seed(42)
    predictions = {}
    for epoch in range(1, max(checkpoints) + 1):
        model.train()
        for batch in torch.randperm(len(train), generator=sampler).split(512):
            optimizer.zero_grad()
            loss(model(train[batch]), target[batch]).backward()
            optimizer.step()
        if epoch in checkpoints:
            model.eval()
            with torch.no_grad():
                predictions[epoch] = torch.cat(
                    [model(batch).softmax(dim=1) for batch in samples.split(512)]
                ).numpy()
    return predictions


def assess(task, fit, check, y, truth, predictions, settings):
    split = len(fit)
    return {
        "settings": settings,
        "fit": _score(task, fit, y, predictions[:split]),
        "tune": _score(task, check, truth, predictions[split:]),
    }


def logistic_trials(frame, columns, task, fit, check, y, truth, settings=None):
    fit_positions = fit.index.to_numpy()
    positions = np.concatenate((fit_positions, check.index.to_numpy()))
    strengths = STRENGTHS if settings is None else (settings["C"],)
    weights = ((1.0,) if task == "return" else (1.0, 0.8)) if settings is None else (settings["market_weight"],)
    # _model owns scaling. Only learn missing-value replacements from the fitting role.
    sources = {}
    for name in ("market", "sentiment") if min(weights) < 1 else ("market",):
        features = columns[name]
        imputer = SimpleImputer(strategy="median").fit(fit[features])
        sources[name] = (imputer.transform(fit[features]), imputer.transform(frame.loc[positions, features]))
    for c in strengths:
        market = _model("return", {"C": c}).fit(sources["market"][0], y).predict_proba(sources["market"][1])
        sentiment = None
        if "sentiment" in sources:
            fit_x, score_x = sources["sentiment"]
            sentiment = _model("return", {"C": c}).fit(fit_x, y).predict_proba(score_x)
        for weight in weights:
            predictions = market if weight == 1 else blend((market, sentiment), weight)
            yield assess(task, fit, check, y, truth, predictions, {"C": c, "market_weight": weight})


def gru_trials(frame, columns, sequence, fit, check, y, truth, settings=None):
    fit_positions = fit.index.to_numpy()
    positions = np.concatenate((fit_positions, check.index.to_numpy()))
    checkpoints = CHECKPOINTS if settings is None else (settings["epochs"],)
    reg = REGULARIZATION if settings is None else ((settings["dropout"], settings["weight_decay"]),)
    sources = {name: scaled(frame, fit, positions, features) for name, features in columns.items()}
    for dropout, decay in reg:
        market, sentiment = [
            gru_checkpoints(sources[name], sequence, fit_positions, y, positions, dropout, decay, checkpoints)
            for name in ("market", "sentiment")
        ]
        for epoch in checkpoints:
            yield assess("return", fit, check, y, truth, blend((market[epoch], sentiment[epoch]), 0.3),
                         {"epochs": epoch, "dropout": dropout, "weight_decay": decay, "market_weight": 0.3})


def run_tuning():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    frame, manifest, manifest_hash, (phase5, four_way) = preflight()
    roles = {(r["fold"], r["task"], r["role"]): r for r in manifest["fold_roles"]}
    phase5_results = {(r["fold"], r["task"], r["model"], r["variant"]): r for r in phase5["results"]}
    references = {(r["fold"], r["task"]): r for r in four_way["fold_results"] if r["inputs"] == "benchmark"}
    sequence = sequence_indices(frame)
    torch.set_num_threads(2)
    results = []
    for fold in range(1, 5):
        for task, metric in METRICS.items():
            train, valid = [select_role(frame, roles[(fold, task, role)]) for role in ("train", "validation")]
            if train.target_window_end.max() >= valid.session_date.min():
                raise ValueError("Training outcomes overlap outer validation")
            fit, tune = inner_roles(train)
            fit_y, tune_y, inner_cutoffs = _labels(task, fit, tune)
            train_y, truth, outer_cutoffs = _labels(task, train, valid)
            if set(fit_y) != {0, 1, 2} or set(train_y) != {0, 1, 2}:
                raise ValueError("Missing training class")

            features = manifest["variants"][task]
            columns = {"market": features["market"], "sentiment": [
                name for name in features["market_plus_sentiment"] if name not in features["market"]
            ]}
            candidates = [("logistic_regression", "V1", logistic_trials, (frame, columns, task))]
            if task == "return":
                candidates.append(("gru", "V5", gru_trials, (frame, columns, sequence)))
            for name, phase5_version, model_trials, args in candidates:
                trials = list(model_trials(*args, fit, tune, fit_y, tune_y))
                selected = select_trial(trials, metric)
                scored = next(model_trials(*args, train, valid, train_y, truth, selected["settings"]))
                original = phase5_results[(fold, task, name, phase5_version)]
                reference = references[(fold, task)]
                results.append({
                    "task": task, "fold": fold, "candidate": name, "primary_metric": metric,
                    "validation_rows": len(valid),
                    "validation_keys_sha256": roles[(fold, task, "validation")]["keys_sha256"],
                    "inner_fit_last_target": fit.target_window_end.max(),
                    "inner_tune_first_session": tune.session_date.min(),
                    "outer_train_last_target": train.target_window_end.max(),
                    "outer_validation_first_session": valid.session_date.min(),
                    "inner_risk_cutoffs": inner_cutoffs, "outer_risk_cutoffs": outer_cutoffs,
                    "trials": trials, "selected": selected,
                    "outer_fit": scored["fit"], "outer_validation": scored["tune"],
                    "phase5": original, "benchmark": reference,
                })
            print(f"Finished fold {fold} {task} ({len(valid):,} matched validation rows).", flush=True)

    report = {
        "evidence": "reused walk-forward development only",
        "final_test_accessed": False, "source_sha256": manifest["dataset"]["sha256"],
        "manifest_sha256": manifest_hash, "runner_sha256": sha256(Path(__file__)),
        "reference_sha256": {path.as_posix(): digest for path, digest in REPORTS.items()},
        "results": results,
    }
    serialized = json.dumps(report, indent=2, allow_nan=False)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("x", encoding="utf-8") as file:
        file.write(serialized + "\n")
    return report
