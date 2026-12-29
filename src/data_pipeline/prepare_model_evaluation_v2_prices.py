"""Collect and audit the prospective test's Alpaca bars without computing labels."""

from pathlib import Path
import re
from tempfile import mkdtemp

import pandas as pd

from src.data_pipeline.clean_phase8_market_data import verify_raw_snapshot
from src.data_pipeline.clean_source_data import PRICE_KEYS, price_pass, reconcile_raw
from src.data_pipeline.download_phase8_market_data import ENDPOINT, collect, sha256, write_json
from src.model_training.model_evaluation_v2_final_test import (
    AUDIT, BAR_COLUMNS, BARS, DATA, LOCK, LOCK_HASH, OUTPUT, SERVING, calendar_window,
    read_json, verify_hash,
)

RAW = Path("data/raw/model_evaluation_v2_final_test_v1")
CONFIRMATION = "DOWNLOAD RESERVED PRICES"


def collection_plan():
    """Derive market requests from the locked window without touching market files."""
    verify_hash(LOCK, LOCK_HASH)
    lock = read_json(LOCK)
    metadata = read_json(SERVING)["runtime"]["required_metadata"]
    metadata_path = Path(metadata["path"])
    verify_hash(metadata_path, metadata["sha256"])
    universe = read_json(metadata_path)["reference_universe"]
    if len(set(universe)) != 50 or "SPY" in universe:
        raise ValueError("Expected the frozen 50-stock universe.")
    _, decisions, required = calendar_window(lock)
    config = {
        "provider": "alpaca", "feed": "sip", "timeframe": "1Day", "currency": "USD",
        "adjustments": ["split", "all"], "symbols": [*universe, "SPY"],
        "minimum_active_companies": 45, "output_root": RAW.as_posix(),
        "evaluation_period": {"start": str(decisions[0].date()), "end": str(decisions[-1].date())},
        "collection_period": {"start": str(required[0].date()), "end": str(required[-1].date())},
    }
    # The reused collector sends an end time of 23:59:59 UTC. Historical SIP on
    # the free plan requires that request timestamp to be at least 15 minutes old.
    ready_at = pd.Timestamp(config["collection_period"]["end"], tz="UTC") + pd.Timedelta(
        hours=24, minutes=14, seconds=59)
    return config, decisions, required, ready_at


def require_collection_ready(confirmation, ready_at):
    if confirmation != CONFIRMATION:
        raise ValueError("Enter the price download confirmation when the window has matured.")
    if pd.Timestamp.now(tz="UTC") < ready_at:
        raise ValueError(f"Price download is locked until {ready_at.isoformat()}.")


def download_prices(confirmation):
    config, _, _, ready_at = collection_plan()
    require_collection_ready(confirmation, ready_at)
    if DATA.exists() or OUTPUT.exists():
        raise FileExistsError("The final-test input or evaluation directory already exists.")
    # Keep the request config with the immutable raw data. Each attempt has a
    # separate file so a provider error can be retried without overwriting it.
    RAW.mkdir(parents=True, exist_ok=True)
    request_dir = Path(mkdtemp(prefix="request-", dir=RAW))
    request = request_dir / "collection_config.json"
    write_json(request, config)
    return collect(request.resolve(), Path.cwd())


def check_price_coverage(prices, config, decisions, required):
    """Check sessions and potential row eligibility using bar presence only."""
    dates = required.strftime("%Y-%m-%d")
    if set(prices.ticker) != set(config["symbols"]) or not prices.session_date.isin(dates).all():
        raise ValueError("Unexpected stock universe or exchange dates in the snapshot.")
    symbols = [name for name in config["symbols"] if name != "SPY"]
    present = prices.assign(present=True).pivot(index="session_date", columns="ticker", values="present")
    present = present.reindex(index=dates, columns=config["symbols"]).eq(True)
    if not present["SPY"].all():
        raise ValueError("SPY is missing one or more required trading sessions.")
    volume = prices.pivot(index="session_date", columns="ticker", values="volume")
    active = volume.reindex(index=dates, columns=symbols).gt(0)
    stocks = present[symbols]
    warm = stocks.rolling(61, min_periods=61).sum().eq(61)
    outcome_present = stocks.rolling(21, min_periods=21).sum().shift(-20).eq(21)
    decision_dates = decisions.strftime("%Y-%m-%d")
    eligible = []
    skipped = []
    for day in decision_dates:
        peers = active.loc[day]
        if (not stocks.loc[day].all() or peers.sum() < config["minimum_active_companies"]
                or not warm.loc[day, peers].all()
                or (peers & outcome_present.loc[day]).sum() < config["minimum_active_companies"]):
            skipped.append(day)
        else:
            eligible.append(day)
    if not eligible:
        raise ValueError("No scheduled sessions have sufficient roster, history and outcome-bar coverage.")
    return {
        "required_sessions": len(dates), "scheduled_prediction_sessions": len(decision_dates),
        "sessions_with_enough_bars": len(eligible), "sessions_with_coverage_gaps": skipped,
        "missing_bars_by_symbol": {symbol: int(count) for symbol, count in (~present).sum().items()},
    }


def audit_prices(snapshot, confirmation):
    config, decisions, required, ready_at = collection_plan()
    require_collection_ready(confirmation, ready_at)
    if DATA.exists() or OUTPUT.exists():
        raise FileExistsError("The final-test input or evaluation directory already exists.")
    snapshot = Path(snapshot).resolve()
    if snapshot.parent != RAW.resolve():
        raise ValueError("Choose a raw snapshot under the reserved Alpaca collection folder.")
    metadata_path = snapshot / "metadata.json"
    metadata = read_json(metadata_path)
    source = metadata["source_requests"]
    expected = {k: config[k] for k in ("feed", "timeframe", "collection_period", "adjustments", "symbols")}
    if source != {"endpoint": ENDPOINT, **expected} or metadata["normalized_csv"] != "daily_prices.csv":
        raise ValueError("Raw request does not match the locked SIP plan.")
    pages = metadata["pages"]
    if (set(page["adjustment"] for page in pages) != {"split", "all"}
            or len({page["file"] for page in pages}) != len(pages)
            or any(not re.fullmatch(page["adjustment"] + r"_\d{4}\.json", page["file"]) for page in pages)):
        raise ValueError("Missing, repeated, or misnamed raw response pages.")
    verify_raw_snapshot(snapshot, {"input_normalized_sha256": metadata["normalized_sha256"]})
    prices = pd.read_csv(snapshot / "daily_prices.csv", dtype={"ticker": str, "session_date": str},
                         float_precision="round_trip")
    reconcile_raw(prices, snapshot, metadata)
    period = config["collection_period"]
    clean, rejected = price_pass(prices, period["start"], period["end"])
    if not rejected.empty:
        reasons = rejected["rejection_reason"].value_counts().to_dict()
        raise ValueError(f"Malformed or duplicate raw prices. Audit stopped: {reasons}")
    coverage = check_price_coverage(clean, config, decisions, required)
    sorted_bars = clean.sort_values(PRICE_KEYS)[BAR_COLUMNS]
    DATA.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(mkdtemp(prefix=f".{DATA.name}-", dir=DATA.parent))
    try:
        staged_bars = stage / BARS.name
        sorted_bars.to_csv(staged_bars, index=False)
        write_json(stage / AUDIT.name, {
            "status": "passed", "provider": "Alpaca", "feed": "sip",
            "adjustment": "all-adjusted close and split-adjusted volume",
            "audit_reference": metadata_path.relative_to(Path.cwd().resolve()).as_posix(),
            "raw_manifest_sha256": sha256(metadata_path), "lock_sha256": LOCK_HASH,
            "csv_sha256": sha256(staged_bars), "rows": len(sorted_bars),
            "coverage": coverage, "labels_created": False, "evaluation_run": False,
            "limitations": [
                "The audit verifies Alpaca response bytes, price validity and coverage. Corporate-action amounts and historical issuer identities have not been independently verified.",
                "Adjusted prices reflect the provider's collection vintage. Raw response checks do not certify a point-in-time adjustment history.",
            ],
        })
        stage.rename(DATA)
    except Exception:
        for candidate in (stage / BARS.name, stage / AUDIT.name):
            candidate.unlink(missing_ok=True)
        stage.rmdir()
        raise
    return AUDIT
