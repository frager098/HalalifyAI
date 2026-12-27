"""Compare frozen Phase 9 models on development folds with reviewed SEC facts."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

from src.feature_engineering.build_feature_dataset import sha256
from src.model_training.baseline_models import fold_roles
from src.model_training.phase9_experiment import _labels, _model, _score

CUTOFF = "2024-07-01"
KEYS = ["ticker", "session_date"]
SEC_FEATURES = ["sec_log_assets", "sec_cash_to_assets"]
MARKET = Path("data/processed/model_inputs/phase6_expanded_features_v1/market_features_and_labels.csv")
FOLDS = Path("reports/model_evaluation/phase6_market_feature_expansion_v1/chronological_evaluation_protocol.json")
SPEC = Path("configs/phase9_inference_contract_v1.json")
SEC = Path("reports/validation/point_in_time_fundamentals_20261127T212207Z/fundamental_panel.csv")
REVIEW = Path("data/interim/screening_evidence/phase9_sec_filing_review_v1.csv")
OUTPUT = Path("reports/model_evaluation/phase9_sec_fundamentals_v1/comparison.json")
INPUT_HASHES = {
    MARKET: "99957129c288d90f63539577f707f0e04d9ad1be3a847e929b9e54e51e2ba9b0",
    FOLDS: "cc949ed87cda07a22693e4f1844475d2588078895cef6cd79f8dbaf103995060",
    SPEC: "ab34578bc52baabea820d8536bdae3c43bf637c14ed7ddaaac879d77bba170e7",
    SEC: "74caa9bceb309d95e4005c1d3dce92979bfcedb28e1197cc961db49e11c3c341",
}
FILING_KEYS = ["ticker", "accession", "period_end", "filing_date"]
REVIEW_COLUMNS = FILING_KEYS + ["assets_usd", "cash_usd", "sec_filing_url", "reviewed_by"]
PANEL_COLUMNS = KEYS + [
    f"{field}_{suffix}"
    for field in ("assets", "cash")
    for suffix in ("usd", "period_end", "filing_date", "available_date", "accession")
]


def preflight():
    """Check identities before loading research inputs."""
    missing = [str(path) for path in (*INPUT_HASHES, REVIEW) if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing input(s): " + ", ".join(missing))
    for path, expected in INPUT_HASHES.items():
        if sha256(path) != expected:
            raise ValueError(f"Frozen input changed: {path}")
    return {**{str(path): value for path, value in INPUT_HASHES.items()}, str(REVIEW): sha256(REVIEW)}


def verified_sec_features(panel, review):
    """Permit values only when a separate review confirms the original filing."""
    if review.empty or review[REVIEW_COLUMNS].isna().any().any():
        raise ValueError("The SEC review needs complete, signed-off filing rows.")
    if review.duplicated(FILING_KEYS).any():
        raise ValueError("Duplicate SEC filing review")
    for row in review.itertuples(index=False):
        source = f"https://www.sec.gov/Archives/edgar/data/"
        accession = row.accession.replace("-", "")
        if (not row.reviewed_by.strip() or not row.sec_filing_url.startswith(source)
                or f"/{accession}/" not in row.sec_filing_url):
            raise ValueError(f"Missing reviewer or matching original SEC archive link for {row.accession}")
    for name in ["period_end", "filing_date"]:
        review[name] = pd.to_datetime(review[name], format="%Y-%m-%d", errors="raise").dt.strftime("%Y-%m-%d")
    if (review.period_end.gt(review.filing_date) | review.filing_date.ge(CUTOFF)).any():
        raise ValueError("SEC review contains an invalid date or a filing outside development.")
    amounts = review[["assets_usd", "cash_usd"]].to_numpy(dtype=float)
    if (not np.isfinite(amounts).all() or (amounts[:, 0] <= 0).any()
            or (amounts[:, 1] < 0).any() or (amounts[:, 1] > amounts[:, 0]).any()):
        raise ValueError("Invalid SEC review amounts")

    if panel.duplicated(KEYS).any():
        raise ValueError("Duplicate SEC ticker/session")
    paired = panel.loc[
        panel.assets_accession.notna() & panel.assets_accession.eq(panel.cash_accession)
        & panel.assets_period_end.eq(panel.cash_period_end)
        & panel.assets_filing_date.eq(panel.cash_filing_date)
        & panel.assets_available_date.eq(panel.cash_available_date)
    ].rename(columns={f"assets_{key}": key for key in FILING_KEYS[1:]})
    matched = paired.merge(review, on=FILING_KEYS, suffixes=("", "_reviewed"), validate="many_to_one")
    if matched.empty:
        raise ValueError("No reviewed original filings match the SEC development panel")
    for field in ("assets_usd", "cash_usd"):
        if not matched[field].eq(matched[f"{field}_reviewed"]).all():
            raise ValueError(f"SEC panel and reviewed filing disagree on {field}")
    if not (matched.period_end.le(matched.filing_date)
            & matched.filing_date.lt(matched.assets_available_date)
            & matched.assets_available_date.le(matched.session_date)
            & matched.session_date.lt(CUTOFF)).all():
        raise ValueError("SEC fact becomes available after its prediction session")
    matched["sec_log_assets"] = np.log(matched.assets_usd)
    matched["sec_cash_to_assets"] = matched.cash_usd / matched.assets_usd
    return matched[KEYS + SEC_FEATURES]


def load_development_inputs():
    """Load the reviewed SEC panel and the frozen development cohort."""
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    protocol = json.loads(FOLDS.read_text(encoding="utf-8"))
    if protocol["test_start"] != CUTOFF or len(protocol["folds"]) != 4:
        raise ValueError("Unexpected development fold protocol")
    base = {task: spec[task]["feature_order"] for task in ("return", "risk")}
    columns = set(KEYS + base["return"] + base["risk"] + [
        "target_window_end", "return_eligible", "risk_eligible",
        "relative_return_class", "return_next_20d", "risk_volatility_next_20d",
    ])
    frame = pd.read_csv(MARKET, usecols=lambda name: name in columns)
    frame = frame.loc[frame.session_date.lt(CUTOFF) & frame.target_window_end.lt(CUTOFF)].copy()
    if frame.duplicated(KEYS).any():
        raise ValueError("Duplicate market ticker/session")
    panel = pd.read_csv(SEC, usecols=PANEL_COLUMNS)
    panel = panel.loc[panel.session_date.lt(CUTOFF)]
    reviewed = pd.read_csv(REVIEW, dtype={"accession": str})
    features = verified_sec_features(panel, reviewed)
    frame = frame.merge(features, on=KEYS, how="left", validate="one_to_one")
    return frame, protocol, base


def run_comparison():
    """Fit and score development folds only. No final-test input is accepted."""
    hashes = preflight()
    if OUTPUT.exists():
        raise FileExistsError(f"Results already exist at {OUTPUT}")
    frame, protocol, base = load_development_inputs()

    results = []
    for fold in protocol["folds"]:
        for task, market_columns in base.items():
            train, validation = fold_roles(frame, fold, task)
            if not (train.target_window_end.max() < validation.session_date.min()
                    and validation.target_window_end.max() < CUTOFF):
                raise ValueError("Outcome window crosses a validation or development boundary")
            coverage = {
                "train_verified_rows": int(train[SEC_FEATURES[0]].notna().sum()),
                "validation_verified_rows": int(validation[SEC_FEATURES[0]].notna().sum()),
            }
            if not all(coverage.values()):
                raise ValueError(f"No verified SEC coverage in a role of fold {fold['fold']} ({task}).")
            for role in (train, validation):
                if not np.isfinite(role[market_columns].to_numpy()).all():
                    raise ValueError("Invalid market features in frozen matched cohort.")
            train_y, validation_y, boundaries = _labels(task, train, validation)
            if set(train_y) != {0, 1, 2}:
                raise ValueError(f"Missing training class for fold {fold['fold']} ({task}).")
            for variant, predictors in (
                ("market", market_columns), ("market_plus_sec", market_columns + SEC_FEATURES),
            ):
                model = _model(task, {})
                if variant == "market_plus_sec":
                    # Identical peer rows in both variants. The median is learned inside the fold.
                    model = make_pipeline(SimpleImputer(strategy="median"), model)
                model.fit(train[predictors], train_y)
                probabilities = model.predict_proba(validation[predictors])
                results.append({
                    "fold": fold["fold"], "task": task, "variant": variant,
                    "train_rows": len(train), "validation_rows": len(validation),
                    "train_last_target_end": train.target_window_end.max(),
                    "validation_first_session": validation.session_date.min(),
                    "validation_last_target_end": validation.target_window_end.max(),
                    **coverage, "risk_boundaries": boundaries,
                    **_score(task, validation, validation_y, probabilities),
                })

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("x", encoding="utf-8") as handle:
        json.dump({"evidence": "reused development only", "development_cutoff": CUTOFF,
                   "input_sha256": hashes, "fold_results": results}, handle, indent=2, allow_nan=False)
    return pd.DataFrame(results)
