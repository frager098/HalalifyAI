"""Run the fixed v2 challengers on the matched development-only dataset."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import recall_score

from src.feature_engineering.build_feature_dataset import sha256
from src.model_training.baseline_models import _classification, _return_ranking
from src.model_training.chronological_evaluation_protocol import _hash_keys, apply_risk_boundaries
from src.model_training.model_evaluation_v2 import (
    CLASSIFIERS, classifier, listwise_return_scores, ordinal_probabilities,
)
from src.model_training.phase9_experiment import _labels, _score
from src.model_training.phase9_sec_comparison import CUTOFF, FOLDS

INPUT = Path("data/processed/model_inputs/phase2_four_way_development_v1")
OUTPUT = Path("reports/model_evaluation/model_evaluation_v2/four_way_comparison_v1.json")
VARIANTS = ("market", "market_plus_sec", "market_plus_sentiment", "market_plus_both")


def run_comparison():
    """Evaluate all four inputs on identical stock sessions within each task and fold."""
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    manifest_path = INPUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    spec = manifest["dataset"]
    dataset = INPUT / "development_dataset.csv"
    fold_hash = manifest["source_sha256"].get(str(FOLDS), manifest["source_sha256"].get(
        str(FOLDS).replace("/", "\\")))
    if sha256(dataset) != spec["sha256"] or sha256(FOLDS) != fold_hash:
        raise ValueError("Four-way dataset or frozen fold checksum changed")
    if manifest["cutoff_exclusive"] != CUTOFF or manifest["final_test_accessed"]:
        raise ValueError("Expected the frozen development-only dataset")
    protocol = json.loads(FOLDS.read_text(encoding="utf-8"))
    frame = pd.read_csv(dataset)
    if (len(frame) != spec["rows"] or frame.duplicated(["ticker", "session_date"]).any()
            or not (frame.session_date.lt(CUTOFF) & frame.target_window_end.lt(CUTOFF)).all()):
        raise ValueError("Invalid development rows or cutoff")
    roles = {(r["fold"], r["task"], r["role"]): r for r in manifest["fold_roles"]}
    if len(roles) != 16 or len(protocol["folds"]) != 4:
        raise ValueError("Unexpected number of frozen roles")

    results = []
    for fold in protocol["folds"]:
        for task in ("return", "risk"):
            train, validation = [
                frame.loc[frame[task + "_eligible"]
                          & frame.session_date.between(role["first_session"], role["last_session"])
                          & frame.target_window_end.le(role["last_target_end"])].copy()
                for role in (roles[(fold["fold"], task, "train")],
                             roles[(fold["fold"], task, "validation")])
            ]
            for role_name, rows in (("train", train), ("validation", validation)):
                role = roles[(fold["fold"], task, role_name)]
                if len(rows) != role["rows"] or _hash_keys(rows) != role["keys_sha256"]:
                    raise ValueError(f"Frozen keys changed for fold {fold['fold']} {task} {role_name}")
            if train.target_window_end.max() >= validation.session_date.min():
                raise ValueError("Training window overlaps validation")
            train_y, truth, boundaries = _labels(task, train, validation)
            if set(train_y) != {0, 1, 2}:
                raise ValueError("Training fold lacks a target class")
            common = {"fold": fold["fold"], "task": task, "train_rows": len(train),
                      "validation_rows": len(validation), "risk_boundaries": boundaries,
                      "train_target_end": train.target_window_end.max(),
                      "validation_start": validation.session_date.min(),
                      "validation_target_end": validation.target_window_end.max()}
            if task == "return":
                results.append({**common, "model": "momentum_20d", "inputs": "benchmark",
                                "mean_daily_spearman": _return_ranking(
                                    validation, validation.momentum_20d)["mean_daily_spearman"]})
            else:
                trailing = apply_risk_boundaries(validation.volatility_20d, boundaries)
                results.append({**common, "model": "trailing_volatility_20d", "inputs": "benchmark",
                                **_classification(truth, trailing),
                                "high_recall": float(recall_score(truth, trailing, labels=[2],
                                                                 average="macro", zero_division=0)),
                                "high_to_low": int(((truth == 2) & (trailing == 0)).sum())})
            features = manifest["variants"][task]
            market_columns = features["market"]
            for inputs in VARIANTS:
                columns = features[inputs]
                train_x, validation_x = train[columns], validation[columns]
                if not train_x.notna().any().all() or not validation_x.notna().any().all():
                    raise ValueError(f"Missing feature coverage in fold {fold['fold']} {task} {inputs}")
                if not all(np.isfinite(block[market_columns].to_numpy()).all()
                           for block in (train_x, validation_x)):
                    raise ValueError("Invalid market feature")
                impute = inputs != "market"
                for name in CLASSIFIERS:
                    if name == "ordinal_logistic":
                        probabilities = ordinal_probabilities(train_x, train_y, validation_x, impute)
                    else:
                        model = classifier(name, impute).fit(train_x, train_y)
                        probabilities = model.predict_proba(validation_x)
                    results.append({**common, "model": name, "inputs": inputs,
                                    **_classification(truth, probabilities.argmax(axis=1)),
                                    **_score(task, validation, truth, probabilities)})
                if task == "return":
                    scores = listwise_return_scores(train_x, train_y, train.session_date, validation_x)
                    results.append({**common, "model": "listwise_ranker", "inputs": inputs,
                                    "mean_daily_spearman": _return_ranking(
                                        validation, scores)["mean_daily_spearman"]})
            print(f"Completed fold {fold['fold']} {task} across all four inputs.", flush=True)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("x", encoding="utf-8") as file:
        json.dump({"evidence": "reused development only", "final_test_accessed": False,
                   "development_cutoff": CUTOFF, "dataset_sha256": spec["sha256"],
                   "manifest_sha256": sha256(manifest_path),
                   "runner_sha256": sha256(Path(__file__)), "fold_results": results},
                  file, indent=2, allow_nan=False)
    return pd.DataFrame(results)
