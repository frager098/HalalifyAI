"""Evaluate frozen Phase 9 packages on the previously viewed 2024--2025 period.

This module never fits a model. Its outputs are development evidence only.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    recall_score,
)


DISCLOSURE = "reused-period evaluation; not an untouched test."
DATASET = Path("data/processed/model_inputs/phase6_expanded_features_v1/market_features_and_labels.csv")
RETURN_PACKAGE = Path("reports/model_evaluation/phase9_return_package_v1")
RISK_PACKAGE = Path("reports/model_evaluation/phase9_risk_package_v1")
OUTPUT = Path("reports/model_evaluation/phase9_reused_period_evaluation_v1")

EXPECTED_HASHES = {
    "dataset": "99957129c288d90f63539577f707f0e04d9ad1be3a847e929b9e54e51e2ba9b0",
    "return_manifest": "d5025df0007f6e81fd916b3ca9a058bd1c0f5b4c08251c0cf1857a610ac47e86",
    "risk_manifest": "61fd008dd378f410d81f9083ef60d9633e63b99577fe447f23afbebe5b3b268d",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def preflight(
    dataset_path: Path = DATASET,
    return_package: Path = RETURN_PACKAGE,
    risk_package: Path = RISK_PACKAGE,
) -> dict:
    """Verify frozen input identities before models or outcome rows are loaded."""
    paths = {
        "dataset": Path(dataset_path),
        "return_manifest": Path(return_package) / "manifest.json",
        "risk_manifest": Path(risk_package) / "manifest.json",
        "return_model": Path(return_package) / "return_model.joblib",
        "risk_model": Path(risk_package) / "risk_model.joblib",
    }
    missing = [str(path) for path in paths.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing Phase 9 evaluation input(s): " + ", ".join(missing))

    actual = {name: sha256(path) for name, path in paths.items()}
    for name, expected in EXPECTED_HASHES.items():
        if actual[name] != expected:
            raise ValueError(f"Frozen input hash mismatch for {name}")

    manifests = {
        "return": json.loads(paths["return_manifest"].read_text(encoding="utf-8")),
        "risk": json.loads(paths["risk_manifest"].read_text(encoding="utf-8")),
    }
    for task in ("return", "risk"):
        manifest = manifests[task]
        if actual[f"{task}_model"] != manifest["package_model_sha256"]:
            raise ValueError(f"Frozen {task} model hash mismatch")
        if manifest["evidence_status"] != "development_only":
            raise ValueError(f"Unexpected {task} evidence status")
    return {"paths": paths, "hashes": actual, "manifests": manifests}


def select_eligible_rows(
    frame: pd.DataFrame,
    return_features: list[str],
    risk_features: list[str],
    training: dict,
) -> pd.DataFrame:
    """Select the complete saved reused cohort and prove final-fit separation."""
    required = {
        "ticker", "session_date", "target_window_end", "dataset_split",
        "return_eligible", "risk_eligible", "relative_return_class",
        "return_next_20d", "risk_volatility_next_20d", "momentum_20d",
        *return_features, *risk_features,
    }
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"Dataset lacks required columns: {missing}")
    if frame.duplicated(["ticker", "session_date"]).any():
        raise ValueError("Duplicate ticker/session_date keys")

    dates = pd.to_datetime(frame["session_date"], errors="raise")
    target_ends = pd.to_datetime(frame["target_window_end"], errors="coerce")
    feature_columns = sorted(set(return_features + risk_features + ["momentum_20d"]))
    finite = np.isfinite(frame[feature_columns].to_numpy(dtype=float)).all(axis=1)
    eligible = (
        frame["dataset_split"].eq("reused_test")
        & frame["return_eligible"].eq(True)
        & frame["risk_eligible"].eq(True)
        & frame[["relative_return_class", "return_next_20d", "risk_volatility_next_20d"]].notna().all(axis=1)
        & target_ends.notna()
        & finite
    )
    selected = frame.loc[eligible].copy()
    selected["session_date"] = dates.loc[eligible]
    selected["target_window_end"] = target_ends.loc[eligible]
    if selected.empty:
        raise ValueError("No eligible reused-period rows")

    first = selected["session_date"].min()
    for task, details in training.items():
        if pd.Timestamp(details["max_target_window_end"]) >= first:
            raise AssertionError(f"{task} final-fit outcomes overlap evaluation")
        if pd.Timestamp(details["last_session"]) >= first:
            raise AssertionError(f"{task} final-fit feature rows overlap evaluation")
    if not (selected["session_date"] >= pd.Timestamp("2024-07-01")).all():
        raise AssertionError("Evaluation enters the final-fit period")
    return selected.sort_values(["session_date", "ticker"]).reset_index(drop=True)


def _brier(y_true: np.ndarray, probabilities: np.ndarray) -> float:
    one_hot = np.eye(3)[y_true]
    return float(np.mean(np.sum((probabilities - one_hot) ** 2, axis=1)))


def _classification_metrics(y_true: np.ndarray, y_pred: np.ndarray, probabilities: np.ndarray, names: list[str]) -> dict:
    report = classification_report(y_true, y_pred, labels=[0, 1, 2], target_names=names, output_dict=True, zero_division=0)
    return {
        "macro_f1": float(f1_score(y_true, y_pred, labels=[0, 1, 2], average="macro", zero_division=0)),
        "per_class": {name: {key: float(report[name][key]) for key in ("precision", "recall", "f1-score", "support")} for name in names},
        "ordinal_mae": float(np.mean(np.abs(y_pred - y_true))),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=[0, 1, 2]).tolist(),
        "log_loss": float(log_loss(y_true, probabilities, labels=[0, 1, 2])),
        "multiclass_brier": _brier(y_true, probabilities),
    }


def _mean_daily_spearman(frame: pd.DataFrame, score: str) -> float:
    values = []
    for _, block in frame.groupby("session_date", sort=True):
        statistic = spearmanr(block[score], block["return_next_20d"]).statistic
        if np.isfinite(statistic):
            values.append(float(statistic))
    if not values:
        raise ValueError(f"No defined daily Spearman values for {score}")
    return float(np.mean(values))


def evaluate_reused_period(
    dataset_path: Path = DATASET,
    return_package: Path = RETURN_PACKAGE,
    risk_package: Path = RISK_PACKAGE,
) -> tuple[dict, pd.DataFrame]:
    """Load frozen models, score eligible outcomes, and return report/predictions."""
    checked = preflight(dataset_path, return_package, risk_package)
    return_manifest = checked["manifests"]["return"]
    risk_manifest = checked["manifests"]["risk"]
    frame = pd.read_csv(dataset_path, low_memory=False)
    rows = select_eligible_rows(
        frame,
        return_manifest["feature_order"],
        risk_manifest["feature_order"],
        {"return": return_manifest["training"], "risk": risk_manifest["training"]},
    )

    return_model = joblib.load(Path(return_package) / "return_model.joblib")
    risk_model = joblib.load(Path(risk_package) / "risk_model.joblib")
    return_probability = return_model.predict_proba(rows[return_manifest["feature_order"]])
    risk_probability = risk_model.predict_proba(rows[risk_manifest["feature_order"]])
    if return_probability.shape != (len(rows), 3) or risk_probability.shape != (len(rows), 3):
        raise ValueError("Unexpected packaged-model probability shape")
    if not np.allclose(return_probability.sum(axis=1), 1) or not np.allclose(risk_probability.sum(axis=1), 1):
        raise ValueError("Invalid packaged-model probabilities")

    return_true = rows["relative_return_class"].astype(int).to_numpy()
    risk_values = rows["risk_volatility_next_20d"].to_numpy(dtype=float)
    risk_true = np.digitize(risk_values, risk_manifest["risk_boundaries"], right=True)
    return_pred = np.argmax(return_probability, axis=1)
    risk_pred = np.argmax(risk_probability, axis=1)

    predictions = rows[["ticker", "session_date", "target_window_end", "return_next_20d", "risk_volatility_next_20d", "momentum_20d"]].copy()
    predictions["return_true"] = return_true
    predictions["return_predicted"] = return_pred
    predictions["return_rank_score"] = return_probability[:, 2] - return_probability[:, 0]
    predictions["risk_true"] = risk_true
    predictions["risk_predicted"] = risk_pred
    for code, name in enumerate(return_manifest["class_order"]):
        predictions[f"return_probability_{name.lower()}"] = return_probability[:, code]
    for code, name in enumerate(risk_manifest["class_order"]):
        predictions[f"risk_probability_{name.lower()}"] = risk_probability[:, code]
    predictions["evaluation_disclosure"] = DISCLOSURE

    return_prior = np.asarray(return_manifest["training"]["class_counts"], dtype=float)
    return_prior /= return_prior.sum()
    risk_prior = np.asarray(risk_manifest["training"]["class_counts"], dtype=float)
    risk_prior /= risk_prior.sum()
    return_prior_probability = np.tile(return_prior, (len(rows), 1))
    risk_prior_probability = np.tile(risk_prior, (len(rows), 1))
    return_prior_pred = np.full(len(rows), int(np.argmax(return_prior)))
    risk_prior_pred = np.full(len(rows), int(np.argmax(risk_prior)))
    trailing_risk_pred = np.digitize(rows["volatility_20d"].to_numpy(float), risk_manifest["risk_boundaries"], right=True)
    trailing_risk_probability = np.eye(3)[trailing_risk_pred]

    return_metrics = _classification_metrics(return_true, return_pred, return_probability, return_manifest["class_order"])
    return_metrics["mean_daily_spearman"] = _mean_daily_spearman(predictions, "return_rank_score")
    return_metrics["baselines"] = {
        "momentum_20d": {"mean_daily_spearman": _mean_daily_spearman(predictions, "momentum_20d")},
        "training_class_prior": _classification_metrics(return_true, return_prior_pred, return_prior_probability, return_manifest["class_order"]),
    }
    risk_metrics = _classification_metrics(risk_true, risk_pred, risk_probability, risk_manifest["class_order"])
    risk_metrics.update({
        "high_recall": float(recall_score(risk_true, risk_pred, labels=[2], average="macro", zero_division=0)),
        "high_to_low_count": int(((risk_true == 2) & (risk_pred == 0)).sum()),
        "baselines": {
            "trailing_volatility_20d": _classification_metrics(risk_true, trailing_risk_pred, trailing_risk_probability, risk_manifest["class_order"]),
            "training_class_prior": _classification_metrics(risk_true, risk_prior_pred, risk_prior_probability, risk_manifest["class_order"]),
        },
    })

    report = {
        "schema_version": 1,
        "title": DISCLOSURE,
        "evidence_status": "development_only",
        "untouched_test_claim": False,
        "deployment_readiness_claim": False,
        "model_fitting_performed": False,
        "input_sha256": checked["hashes"],
        "packages": {"return": return_manifest["model_version"], "risk": risk_manifest["model_version"]},
        "cohort": {
            "rows": len(rows), "tickers": int(rows["ticker"].nunique()), "sessions": int(rows["session_date"].nunique()),
            "first_session": rows["session_date"].min().date().isoformat(),
            "last_session": rows["session_date"].max().date().isoformat(),
            "max_target_window_end": rows["target_window_end"].max().date().isoformat(),
        },
        "leakage_checks": {
            "return_final_fit_max_target_window_end": return_manifest["training"]["max_target_window_end"],
            "risk_final_fit_max_target_window_end": risk_manifest["training"]["max_target_window_end"],
            "evaluation_first_session": rows["session_date"].min().date().isoformat(),
            "strictly_separated": True,
        },
        "label_definitions": {
            "return": "recorded same-date relative_return_class",
            "risk": "recorded risk_volatility_next_20d classified with frozen package training-only boundaries",
            "risk_boundaries": risk_manifest["risk_boundaries"],
        },
        "return": return_metrics,
        "risk": risk_metrics,
        "limitations": [
            DISCLOSURE,
            "The period was previously viewed and cannot independently estimate final generalization.",
            "This evaluation alone does not establish deployment readiness.",
            "The fixed 50-stock universe retains survivorship and selection bias.",
            "Market-only results are not Shariah-screening, portfolio, or trading evidence.",
        ],
    }
    return report, predictions


def write_evaluation_outputs(report: dict, predictions: pd.DataFrame, output_dir: Path = OUTPUT) -> list[Path]:
    """Write new evidence only; never replace an existing report directory."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    report_path = output_dir / "report.json"
    predictions_path = output_dir / "predictions.csv"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    predictions.to_csv(predictions_path, index=False)
    return [report_path, predictions_path]
