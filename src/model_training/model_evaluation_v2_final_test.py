"""One-time evaluation of the locked FYP return and volatility procedures."""

import json
from importlib.metadata import version
from pathlib import Path

import exchange_calendars as xc
import joblib
import numpy as np
import pandas as pd

from src.model_training.baseline_models import _return_ranking
from src.model_training.chronological_evaluation_protocol import _hash_keys, apply_risk_boundaries
from src.model_training.phase8.runner import risk_benchmark_metrics
from src.model_training.phase9_feature_inference import reconstruct_phase9_features
from src.model_training.phase9_prediction import _checked_probabilities
from src.model_training.phase9_reused_period_evaluation import _classification_metrics, sha256
from src.target_engineering.build_modeling_dataset import outcomes, relative_classes

LOCK = Path("configs/model_evaluation_v2_final_test_v1.json")
LOCK_HASH = "427c0967382307a13c5c5c69fffa1b4e12e68d004da244975e2d0e3737b8ea8d"
SERVING = Path("configs/phase9_serving_contract_v1.json")
DATA = Path("data/processed/model_inputs/model_evaluation_v2_final_test_v1")
BARS, AUDIT = DATA / "audited_market_bars.csv", DATA / "audit.json"
MODEL = Path("reports/generated/portfolio_demo_phase9_source/return_model.joblib")
OUTPUT = Path("reports/model_evaluation/model_evaluation_v2/final_test_v1")
KEYS = ["ticker", "session_date"]
BAR_COLUMNS = [*KEYS, "adjusted_close", "volume"]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_hash(path, expected):
    if sha256(path) != expected:
        raise ValueError(f"Checksum mismatch: {path}")


def calendar_window(lock):
    spec = lock["test"]
    start = pd.Timestamp(spec["first_prediction_date_inclusive"])
    end = pd.Timestamp(spec["last_prediction_date_inclusive"])
    calendar = xc.get_calendar(lock["exchange_calendar"], start=start - pd.Timedelta(days=160),
                               end=end + pd.Timedelta(days=90))
    dates = calendar.sessions_in_range(start, end)
    first = calendar.session_offset(dates[0], -61)
    last = calendar.session_offset(dates[-1], lock["horizon_trading_sessions"])
    return calendar, dates, calendar.sessions_in_range(first, last)


def preflight():
    """Check the frozen setup and calendar without reading the reserved bars or audit."""
    verify_hash(LOCK, LOCK_HASH)
    lock = read_json(LOCK)
    serving = read_json(SERVING)
    metadata = serving["runtime"]["required_metadata"]
    for path, expected in (
        (Path(lock["return"]["feature_specification"]), lock["return"]["feature_specification_sha256"]),
        (Path(lock["risk"]["threshold_source"]), lock["risk"]["threshold_source_sha256"]),
        (Path(metadata["path"]), metadata["sha256"]),
        (MODEL, lock["return"]["artifact_sha256"]),
    ):
        verify_hash(path, expected)
    calendar, dates, required = calendar_window(lock)
    return lock, serving, calendar, dates, required


def load_audited_bars(required, universe):
    audit = read_json(AUDIT)
    if (audit["status"] != "passed" or audit["provider"] != "Alpaca" or audit["feed"] != "sip"
            or not audit["adjustment"].strip() or not audit["audit_reference"].strip()):
        raise ValueError("The input needs an approved Alpaca SIP price audit and its provenance.")
    verify_hash(BARS, audit["csv_sha256"])
    bars = pd.read_csv(BARS, dtype={"ticker": str, "session_date": str})
    if set(bars.columns) != set(BAR_COLUMNS) or bars.isna().any().any():
        raise ValueError("Expected ticker, session_date, adjusted_close, and volume with no blanks.")
    dates = pd.to_datetime(bars.session_date, format="%Y-%m-%d", errors="raise")
    if (not bars.session_date.eq(dates.dt.strftime("%Y-%m-%d")).all()
            or not dates.isin(required).all() or bars.duplicated(KEYS).any()
            or set(bars.ticker) - (universe | {"SPY"})
            or not np.isfinite(bars[["adjusted_close", "volume"]].to_numpy(dtype=float)).all()
            or bars.adjusted_close.le(0).any() or bars.volume.lt(0).any()):
        raise ValueError("Invalid, duplicated, or out-of-window market bars.")
    spy = bars.loc[bars.ticker.eq("SPY")].sort_values("session_date").set_index("session_date")
    if list(spy.index) != list(required.strftime("%Y-%m-%d")):
        raise ValueError("SPY must cover every required session, including warm-up and outcome sessions.")
    return bars.loc[bars.ticker.ne("SPY")].copy(), spy.adjusted_close.pct_change(fill_method=None)


def predict_sessions(bars, spy, dates, universe, metadata_path, model, feature_spec):
    """Pass only the 61 sessions ending on the decision date to the frozen model."""
    feature_order = read_json(feature_spec)["return"]["feature_order"]
    predictions, skipped = [], []
    for day in dates.strftime("%Y-%m-%d"):
        history_dates = spy.index[spy.index <= day][-61:]
        history = bars.loc[bars.session_date.isin(history_dates)].copy()
        history["spy_return"] = history.session_date.map(spy)
        try:
            features = reconstruct_phase9_features(history.sort_values(KEYS[::-1]), day, universe,
                                                   contract_path=feature_spec, metadata_path=metadata_path)
        except ValueError as error:
            skipped.append({"session_date": day, "reason": str(error)})
            continue
        probabilities = _checked_probabilities(model, features, feature_order, "return")
        result = features[[*KEYS, "momentum_20d", "volatility_20d"]].copy()
        result[["p_lower", "p_middle", "p_higher"]] = probabilities
        result["return_rank_score"] = probabilities[:, 2] - probabilities[:, 0]
        predictions.append(result)
    if not predictions:
        raise ValueError("No prediction sessions passed the frozen eligibility checks.")
    return pd.concat(predictions, ignore_index=True), skipped


def score_predictions(predictions, bars, cutoffs):
    """Construct forward labels only after predictions have been produced."""
    target = outcomes(bars[BAR_COLUMNS].reset_index(drop=True))
    target["active_peer_count"] = target.session_date.map(
        target.loc[target.volume.gt(0)].groupby("session_date").ticker.nunique()).fillna(0)
    target = relative_classes(target)
    matched = predictions.merge(target[[*KEYS, "relative_return_class", "return_next_20d",
                                        "risk_volatility_next_20d"]], on=KEYS, validate="one_to_one")
    ret = matched.dropna(subset=["relative_return_class"]).copy()
    risk = matched.dropna(subset=["risk_volatility_next_20d"]).copy()
    if ret.empty or risk.empty:
        raise ValueError("No complete outcomes for at least one task.")
    probabilities = ret[["p_lower", "p_middle", "p_higher"]].to_numpy()
    risk["risk_class"] = apply_risk_boundaries(risk.risk_volatility_next_20d, cutoffs)
    return {
        "return": {
            "rows": len(ret), "keys_sha256": _hash_keys(ret),
            "logistic_regression": _return_ranking(ret, ret.return_rank_score),
            "momentum_benchmark": _return_ranking(ret, ret.momentum_20d),
            **_classification_metrics(ret.relative_return_class.to_numpy(dtype=int),
                                     probabilities.argmax(axis=1), probabilities, ["Lower", "Middle", "Higher"]),
        },
        "risk": {"rows": len(risk), "keys_sha256": _hash_keys(risk), **risk_benchmark_metrics(risk, cutoffs)},
    }


def evaluate_once(confirmation):
    if confirmation != "RUN RESERVED TEST ONCE":
        raise ValueError("Explicit one-time test confirmation is required.")
    if OUTPUT.exists():
        raise FileExistsError(f"A final-test attempt is already recorded at {OUTPUT}")
    lock, serving, calendar, dates, required = preflight()
    if pd.Timestamp.now(tz="UTC") <= calendar.session_close(required[-1]):
        raise ValueError(f"Wait until the close of {required[-1].date()} for complete outcomes.")
    runtime = serving["runtime"]
    for dependency in ("scikit-learn", "joblib", "numpy", "pandas", "scipy", "exchange-calendars"):
        expected = runtime["required_dependencies"][dependency]
        if version(dependency) != expected:
            raise ValueError(f"Use the frozen package environment: {dependency}=={expected}")
    metadata_path = Path(runtime["required_metadata"]["path"])
    universe = set(read_json(metadata_path)["reference_universe"])
    if len(universe) != 50:
        raise ValueError("Expected the frozen 50-stock universe.")
    model = joblib.load(MODEL)
    if not np.array_equal(model.classes_, [0, 1, 2]):
        raise ValueError("Unexpected class order in the frozen return artifact.")
    bars, spy = load_audited_bars(required, universe)
    predictions, skipped = predict_sessions(
        bars, spy, dates, universe, metadata_path, model, Path(lock["return"]["feature_specification"]))
    cutoff_spec = lock["risk"]
    cutoffs = [cutoff_spec["low_upper_inclusive"], cutoff_spec["medium_upper_inclusive"]]
    # Atomically claim the one scoring attempt, including a failed attempt after labels are used.
    OUTPUT.mkdir(parents=True, exist_ok=False)
    identity = {"lock_sha256": LOCK_HASH, "price_sha256": read_json(AUDIT)["csv_sha256"],
                "audit_sha256": sha256(AUDIT), "runner_sha256": sha256(Path(__file__)),
                "return_model_sha256": lock["return"]["artifact_sha256"]}
    (OUTPUT / "attempt.json").write_text(json.dumps(identity, indent=2), encoding="utf-8")
    report = {**identity, "evidence": "prospective final test", "risk_cutoffs": cutoffs,
              "scheduled_sessions": len(dates), "prediction_rows": len(predictions),
              "prediction_keys_sha256": _hash_keys(predictions), "skipped_sessions": skipped,
              **score_predictions(predictions, bars, cutoffs)}
    payload = json.dumps(report, indent=2, allow_nan=False)
    (OUTPUT / "final_results.json").write_text(payload, encoding="utf-8")
    return report
