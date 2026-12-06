"""Compare three matched feature sets on the project's four development folds."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from threadpoolctl import threadpool_limits

from src.model_training.baseline_models import fold_roles
from src.model_training.chronological_evaluation_protocol import _hash_keys
from src.model_training.phase9_experiment import _features, _labels, _model, _score, verify_inputs


CONFIG = Path("configs/sentiment_model_comparison_v1.json")
KEYS = ["ticker", "session_date"]
SOURCES = ("sec_8k", "gdelt")
TASKS = ("return", "risk")
VARIANTS = {"market": (), "market_sec": ("sec_8k",), "market_sec_gdelt": SOURCES}
METRICS = {"return": "mean_daily_spearman", "risk": "macro_f1"}
PRIOR = {
    "return": Path("reports/model_evaluation/phase7_candidate_tuning_v1/return/logistic_regression/candidate_report.json"),
    "risk": Path("reports/model_evaluation/phase7_candidate_tuning_v1/risk/hist_gradient_boosting/candidate_report.json"),
}
MARKET_FEATURES = Path("reports/model_evaluation/phase7_candidate_tuning_v1/experiment_contract.json")
SENTIMENT = Path("data/processed/event_sentiment/gkg_backfill_v1/daily_event_sentiment.csv")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_comparison_inputs(config: dict) -> None:
    for filename, expected in config["inputs"].items():
        path = Path(filename)
        if not path.is_file():
            raise FileNotFoundError(f"Put this frozen input at {path}")
        with path.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != expected:
                raise ValueError(f"Checksum mismatch for {path}")


def add_sentiment_features(market: pd.DataFrame, sentiment: pd.DataFrame) -> pd.DataFrame:
    """Join already eligible same-session values without dropping market rows."""
    additions = sentiment[KEYS].copy()
    for source in SOURCES:
        score = sentiment[f"{source}_sentiment"]
        count = sentiment[f"{source}_document_count"]
        if (count.isna().any() or count.lt(0).any() or count.mod(1).ne(0).any()
                or not score.isna().eq(count.eq(0)).all() or not score.dropna().between(-1, 1).all()):
            raise ValueError(f"Inconsistent scores or counts for {source}")
        additions[f"{source}_sentiment"] = score.fillna(0)
        additions[f"{source}_log_document_count"] = np.log1p(count)
    return market.merge(additions, on=KEYS, how="left", validate="one_to_one")


def compare_versions(frame: pd.DataFrame, protocol: dict, features: dict, parameters: dict, start: str) -> list[dict]:
    results = []
    for fold in protocol["folds"]:
        if fold["outer_last"] >= protocol["test_start"]:
            raise ValueError("Development evaluation enters the excluded period")
        for task in TASKS:
            train, evaluation = fold_roles(frame, fold, task)
            train = train.loc[train.session_date.ge(start)]
            if train.empty or train.target_window_end.max() >= evaluation.session_date.min():
                raise ValueError("Training history is empty or overlaps the evaluation labels")
            train_y, eval_y, boundaries = _labels(task, train, evaluation)
            params = parameters[task][fold["fold"]]
            row = {
                "fold": fold["fold"], "task": task, "parameters": params, "risk_boundaries": boundaries,
                "training_dates": [str(train.session_date.min()), str(train.session_date.max())],
                "evaluation_dates": [str(evaluation.session_date.min()), str(evaluation.session_date.max())],
                "training_max_target_end": str(train.target_window_end.max()),
                "training_rows": len(train), "evaluation_rows": len(evaluation),
                "training_keys_sha256": _hash_keys(train), "evaluation_keys_sha256": _hash_keys(evaluation),
                "evaluation_rows_with_sentiment": {
                    source: int(evaluation[f"{source}_log_document_count"].gt(0).sum()) for source in SOURCES
                },
                "versions": {},
            }
            for variant, sources in VARIANTS.items():
                columns = features[task] + [
                    f"{source}_{field}" for source in sources for field in ("sentiment", "log_document_count")
                ]
                model = _model(task, params)
                model.fit(_features(task, "baseline", columns, train), train_y)
                probabilities = model.predict_proba(_features(task, "baseline", columns, evaluation))
                if (not np.array_equal(model.classes_, [0, 1, 2]) or not np.isfinite(probabilities).all()
                        or not np.allclose(probabilities.sum(axis=1), 1)):
                    raise ValueError(f"Invalid class order or probabilities for {task}, {variant}")
                row["versions"][variant] = _score(task, evaluation, eval_y, probabilities)
            results.append(row)
            print(f"Fold {fold['fold']} {task}: scored all three versions on {len(evaluation):,} rows", flush=True)
    return results


def summarize(results: list[dict]) -> dict:
    summary = {}
    for task, primary in METRICS.items():
        folds = [row["versions"] for row in results if row["task"] == task]
        averages = {
            variant: {
                metric: (sum if metric == "high_to_low" else np.mean)([fold[variant][metric] for fold in folds])
                for metric in folds[0][variant]
            } for variant in VARIANTS
        }
        comparisons = {}
        for label, before, after in (
            ("add_sec", "market", "market_sec"),
            ("add_gdelt", "market_sec", "market_sec_gdelt"),
            ("add_both", "market", "market_sec_gdelt"),
        ):
            deltas = [fold[after][primary] - fold[before][primary] for fold in folds]
            safety = task != "risk" or (
                averages[after]["high_recall"] >= averages[before]["high_recall"]
                and averages[after]["high_to_low"] <= averages[before]["high_to_low"]
            )
            wins = sum(delta > 0 for delta in deltas)
            comparisons[label] = {
                "fold_deltas": deltas, "mean_delta": float(np.mean(deltas)), "folds_improved": wins,
                "meets_development_rule": bool(wins >= 3 and np.mean(deltas) > 0 and safety),
            }
        summary[task] = {"primary_metric": primary, "averages": averages, "comparisons": comparisons}
    return summary


def run(config_path: Path = CONFIG) -> dict:
    config = load_json(config_path)
    output = Path(config["output"])
    if output.exists():
        raise FileExistsError(f"Choose a new output path to preserve {output}")
    verify_comparison_inputs(config)
    _, market, protocol = verify_inputs(Path(config["phase9_protocol"]))
    frame = add_sentiment_features(market, pd.read_csv(SENTIMENT))
    specification = load_json(MARKET_FEATURES)["tasks"]
    features = {task: specification[task]["candidate_features"] for task in TASKS}
    parameters = {
        task: {fold["fold"]: fold["selected_parameters"] for fold in load_json(path)["folds"]}
        for task, path in PRIOR.items()
    }
    with threadpool_limits(limits=4):
        results = compare_versions(frame, protocol, features, parameters, config["training_start"])
    report = {
        "evidence": "reused chronological development folds",
        "inputs_sha256": config["inputs"],
        "versions": {key: list(value) for key, value in VARIANTS.items()},
        "dependencies": {"pandas": pd.__version__, "numpy": np.__version__, "scikit_learn": sklearn.__version__},
        "summary": summarize(results), "folds": results,
    }
    output.mkdir(parents=True)
    (output / "comparison.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report
