import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.model_training.phase9_reused_period_evaluation import (
    DISCLOSURE,
    select_eligible_rows,
    write_evaluation_outputs,
)


def _frame():
    return pd.DataFrame([
        {"ticker": "AAA", "session_date": "2024-06-28", "target_window_end": "2024-07-29", "dataset_split": "purged"},
        {"ticker": "AAA", "session_date": "2024-07-01", "target_window_end": "2024-07-30", "dataset_split": "reused_test"},
        {"ticker": "AAA", "session_date": "2025-12-03", "target_window_end": None, "dataset_split": "reused_test"},
    ]).assign(
        return_eligible=[True, True, False], risk_eligible=[True, True, False],
        relative_return_class=[1, 2, np.nan], return_next_20d=[0.01, 0.02, np.nan],
        risk_volatility_next_20d=[0.2, 0.3, np.nan], momentum_20d=[0.1, 0.2, 0.3],
        return_feature=[1.0, 2.0, 3.0], risk_feature=[4.0, 5.0, 6.0],
    )


def test_only_complete_reused_rows_are_selected_after_final_fit():
    training = {task: {"last_session": "2024-05-30", "max_target_window_end": "2024-06-28"} for task in ("return", "risk")}
    selected = select_eligible_rows(_frame(), ["return_feature"], ["risk_feature"], training)
    assert selected[["ticker", "session_date"]].astype(str).values.tolist() == [["AAA", "2024-07-01"]]


def test_final_fit_overlap_fails_closed():
    training = {task: {"last_session": "2024-05-30", "max_target_window_end": "2024-07-01"} for task in ("return", "risk")}
    with pytest.raises(AssertionError, match="overlap evaluation"):
        select_eligible_rows(_frame(), ["return_feature"], ["risk_feature"], training)


def test_outputs_refuse_overwrite_and_keep_disclosure():
    output = Path("tests")  # Existing directory proves fail-closed overwrite behavior.
    report = {"title": DISCLOSURE}
    predictions = pd.DataFrame({"evaluation_disclosure": [DISCLOSURE]})
    with pytest.raises(FileExistsError):
        write_evaluation_outputs(report, predictions, output)
    assert report["title"] == DISCLOSURE
    assert predictions.loc[0, "evaluation_disclosure"] == DISCLOSURE


def test_notebook_is_unexecuted_portable_and_disclosed():
    notebook = json.loads(Path("notebooks/phase9_reused_period_evaluation.ipynb").read_text(encoding="utf-8"))
    source = "\n".join("".join(cell.get("source", [])) for cell in notebook["cells"])
    assert "/content/HalalifyAI" in source and "google.colab" in source
    assert "phase9_reused_period_inputs.zip" in source
    assert "required_members" in source
    assert "tar.exe -a -c -f" in source
    assert "Compress-Archive" in source
    assert "flattened or incomplete" in source
    assert "io.BytesIO(bundle_bytes)" in source
    assert "archive.testzip()" in source
    for setup_cell in ("Cell 1A", "Cell 1B", "Cell 1C", "Cell 1D", "Cell 1E"):
        assert setup_cell in source
    assert "preflight" in source and "evaluate_reused_period" in source and "write_evaluation_outputs" in source
    assert DISCLOSURE in source
    assert "deployment readiness" in source
    assert "D:\\" not in source
    assert all(cell.get("execution_count") is None for cell in notebook["cells"] if cell["cell_type"] == "code")
