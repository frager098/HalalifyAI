"""Route-independent service for the frozen Phase 9 predictors."""

import json
from pathlib import Path

import pandas as pd

from src.api.phase9_contract import (
    CONTRACT_VERSION, RETURN_MODEL_ALIAS, RETURN_PACKAGE_VERSION, RISK_MODEL_ALIAS, RISK_PACKAGE_VERSION,
)
from src.model_training.phase9_prediction import predict_phase9
from src.model_training.phase9_return_package import sha256


def predict_market_panel(
    bars: pd.DataFrame,
    decision_date: str,
    expected_tickers: set[str],
    contract_path: Path = Path("configs/phase9_serving_contract_v1.json"),
) -> dict:
    """Check trusted package identities before delegating inference unchanged."""
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    feature_spec = contract["supersedes_for_runtime"]
    feature_path = Path("configs/phase9_inference_contract_v1.json")
    if (Path(feature_spec["path"]) != feature_path
            or sha256(feature_path) != feature_spec["sha256"]):
        raise ValueError("Frozen feature specification verification failed")
    if contract.get("package_allowed") is not True:
        raise ValueError("Runtime contract does not authorize package inference")
    if any(version != CONTRACT_VERSION for version in (
        contract.get("contract_version"),
        contract.get("http", {}).get("request_contract_version"),
        contract.get("http", {}).get("response_contract_version"),
    )):
        raise ValueError("Unsupported runtime contract version")
    metadata = contract["runtime"]["required_metadata"]
    # Reconstruction currently reads this fixed repository-relative location.
    metadata_path = Path("data/processed/model_inputs/phase6_expanded_features_v1/dataset_metadata.json")
    if Path(metadata["path"]) != metadata_path:
        raise ValueError("Unsupported runtime metadata location")
    if sha256(metadata_path) != metadata["sha256"]:
        raise ValueError("Runtime metadata verification failed")
    roots = {}
    for task, identity, alias in (
        ("return", RETURN_PACKAGE_VERSION, RETURN_MODEL_ALIAS),
        ("risk", RISK_PACKAGE_VERSION, RISK_MODEL_ALIAS),
    ):
        spec = contract["packages"][task]
        root = Path(spec["directory"])
        manifest_path = root / "manifest.json"
        model_path = root / f"{task}_model.joblib"
        if (sha256(manifest_path) != spec["manifest"]["sha256"]
                or sha256(model_path) != spec["artifact"]["sha256"]):
            raise ValueError("Model package identity verification failed")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["feature_order"] != spec["feature_order"]:
            raise ValueError("Serving feature order differs from the frozen package")
        if (manifest["model_version"] != identity
                or spec["internal_model_version"] != identity
                or spec["product_alias"] != alias):
            raise ValueError("Unexpected model package version or alias")
        roots[task] = root
    result = predict_phase9(
        bars, decision_date, expected_tickers,
        return_package=roots["return"], risk_package=roots["risk"],
    )
    if (result["return_model_version"] != RETURN_PACKAGE_VERSION
            or result["risk_model_version"] != RISK_PACKAGE_VERSION):
        raise ValueError("Unexpected inferred package identities")
    return {**result, "models": {"return": RETURN_MODEL_ALIAS, "risk": RISK_MODEL_ALIAS}}
