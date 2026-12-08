import pandas as pd
import pytest
import json
from pathlib import Path

from src.api.phase9_contract import RETURN_MODEL_ALIAS, RISK_MODEL_ALIAS
from src.api.phase9_service import predict_market_panel
from src.model_training.phase9_prediction import predict_phase9


def test_service_preserves_frozen_predictions():
    frame = pd.read_csv(
        "data/processed/model_inputs/phase6_expanded_features_v1/market_features_and_labels.csv",
        usecols=["ticker", "session_date", "adjusted_close", "volume", "spy_return"],
    )
    date = "2024-05-30"
    sessions = sorted(frame.loc[frame.session_date.le(date), "session_date"].unique())[-61:]
    bars = frame.loc[frame.session_date.isin(sessions)].sort_values(["session_date", "ticker"])
    roster = set(frame.loc[frame.session_date.eq(date), "ticker"])
    expected = predict_phase9(bars, date, roster)
    first = predict_market_panel(bars, date, roster)
    assert first == predict_market_panel(bars, date, roster)
    assert first.pop("models") == {"return": RETURN_MODEL_ALIAS, "risk": RISK_MODEL_ALIAS}
    assert first == expected


def test_wrong_alias_fails_before_inference(monkeypatch):
    import src.api.phase9_service as service
    monkeypatch.setattr(service, "RETURN_MODEL_ALIAS", "unexpected-alias")
    with pytest.raises(ValueError, match="version or alias"):
        predict_market_panel(pd.DataFrame(), "2024-05-30", set())


@pytest.mark.parametrize("case", ["disabled", "missing_permission", "version", "request_version", "response_version", "metadata_hash", "missing_metadata", "feature_hash"])
def test_runtime_gates_fail_before_inference(monkeypatch, case):
    import src.api.phase9_service as service
    contract_path = Path("configs/phase9_serving_contract_v1.json")
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    if case == "disabled": contract["package_allowed"] = False
    elif case == "missing_permission": contract.pop("package_allowed")
    elif case == "version": contract["contract_version"] = "unsupported"
    elif case == "request_version": contract["http"]["request_contract_version"] = "unsupported"
    elif case == "response_version": contract["http"]["response_contract_version"] = "unsupported"
    elif case == "metadata_hash": contract["runtime"]["required_metadata"]["sha256"] = "0" * 64
    elif case == "feature_hash": contract["supersedes_for_runtime"]["sha256"] = "0" * 64
    original_read = Path.read_text

    def read(path, *args, **kwargs):
        if path == contract_path:
            return json.dumps(contract)
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    if case == "missing_metadata":
        original_hash = service.sha256
        def hash_file(path):
            if Path(path).name == "dataset_metadata.json":
                raise FileNotFoundError("Required metadata absent")
            return original_hash(path)
        monkeypatch.setattr(service, "sha256", hash_file)
    def forbidden(*args, **kwargs):
        pytest.fail("Inference must not run after a failed runtime gate")
    monkeypatch.setattr(service, "predict_phase9", forbidden)
    with pytest.raises((ValueError, FileNotFoundError)):
        predict_market_panel(pd.DataFrame(), "2024-05-30", set())
