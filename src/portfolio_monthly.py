"""Compare monthly Phase 9 weights, equal weights, and SPY on dated SPUS holdings."""

import argparse
import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from .data.reconciliation import save_json, sha256
from .portfolio_demo import STARTING_VALUE, build_paths, performance
from .portfolio_prediction_demo import tilt_weights

INPUTS = Path("reports/portfolio_spus_monthly/inputs.json")


def latest_snapshot(snapshots, signal):
    """Only earlier publication dates can feed an after-close signal."""
    available = [row for row in snapshots if pd.Timestamp(row["accepted_at_et"]).date() < signal.date()]
    if not available:
        raise ValueError(f"No published fund holdings for {signal.date()}")
    return max(available, key=lambda row: row["holdings_as_of"])


def one_way_turnover(previous, target):
    old, new = previous.align(target, fill_value=0)
    return float((old - new).abs().sum() / 2)


def monthly_schedule(source):
    start, end = pd.Timestamp(source["begin"]), pd.Timestamp(source["end"])
    calendar = xc.get_calendar("XNYS", start=start - pd.Timedelta(days=10), end=end)
    sessions = calendar.sessions_in_range(start, end)
    boundaries = sessions.to_series().groupby(sessions.to_period("M")).first().tolist()
    return calendar, sessions, boundaries


def backtest(prices, source, universe):
    calendar, sessions, boundaries = monthly_schedule(source)
    batches = source["rebalances"]
    if [row["rebalance_date"] for row in batches] != [day.date().isoformat() for day in boundaries]:
        raise ValueError("Expected a rebalance at every first trading-day close")
    training_end = max(pd.Timestamp(item["training"]["max_target_window_end"]) for item in source["models"].values())

    allocations = []
    for day, batch in zip(boundaries, batches):
        signal = calendar.previous_session(day)
        if pd.Timestamp(batch["signal_date"]) != signal or signal <= training_end:
            raise ValueError(f"Invalid prediction date for {day.date()}")
        snapshot = latest_snapshot(source["snapshots"], signal)
        tickers = snapshot["stock_tickers"]
        if (batch["sec_accession"] != snapshot["accession"] or not set(tickers) <= universe
                or set(tickers) != {row["ticker"] for row in batch["predictions"]}):
            raise ValueError(f"Holdings and predictions disagree for {day.date()}")

        target = {
            "prediction_weighted": tilt_weights(batch["predictions"], tickers),
            "equal_weight": pd.Series(1 / len(tickers), index=tickers),
        }
        allocations.append((target, {
            "rebalance_date": batch["rebalance_date"], "signal_date": batch["signal_date"],
            "holdings_as_of": snapshot["holdings_as_of"], "sec_accession": snapshot["accession"],
            "stock_count": len(tickers),
            "prediction_weights_pct": {t: round(float(w * 100), 6) for t, w in target["prediction_weighted"].items()},
            "equal_weight_pct": round(100 / len(tickers), 6),
        }))
    return simulate_monthly(prices, sessions, boundaries, allocations)


def simulate_monthly(prices, sessions, boundaries, allocations):
    strategies = (*allocations[0][0], "spy")
    current = dict.fromkeys(strategies, STARTING_VALUE)
    old_weights = {}
    daily_segments, trades = [], []
    for i, (day, (target, metadata)) in enumerate(zip(boundaries, allocations, strict=True)):
        tickers = list(target["equal_weight"].index)
        turnover = {name: one_way_turnover(old_weights[name], weights) if name in old_weights else None
                    for name, weights in target.items()}
        last_day = boundaries[i + 1] if i + 1 < len(boundaries) else sessions[-1]
        window = sessions[(sessions >= day) & (sessions <= last_day)]
        stock_paths, _, benchmark = build_paths(prices, tickers, window)
        stock_growth = stock_paths.div(stock_paths.iloc[0])
        segment = pd.DataFrame(index=window)
        for name, weights in target.items():
            sleeves = stock_growth.mul(weights * current[name])
            segment[name] = sleeves.sum(axis=1)
            old_weights[name] = sleeves.iloc[-1] / segment[name].iloc[-1]
        segment["spy"] = benchmark * (current["spy"] / benchmark.iloc[0])
        current = segment.iloc[-1].to_dict()
        # The old and new allocations share the same value at a rebalance close.
        # Keep that closing valuation once, in the new segment.
        daily_segments.append(segment.iloc[:-1] if i + 1 < len(boundaries) else segment)
        trades.append({
            **metadata,
            "one_way_turnover_pct": {name: None if value is None else round(value * 100, 6)
                                     for name, value in turnover.items()},
        })

    daily = pd.concat(daily_segments)
    if not daily.index.equals(sessions):
        raise ValueError("Backtest did not produce one valuation per exchange session")
    metrics = {}
    for name in strategies:
        values = daily[name]
        daily_returns = values.pct_change(fill_method=None).dropna()
        turnover_series = [trade["one_way_turnover_pct"][name] for trade in trades[1:]] if name != "spy" else []
        metrics[name] = {
            **performance(values),
            "annualized_realized_volatility_pct": (
                round(float(daily_returns.std() * np.sqrt(252) * 100), 6) if len(daily_returns) > 1 else None
            ),
            "average_monthly_one_way_turnover_pct": round(float(np.mean(turnover_series)), 6) if turnover_series else None,
        }
    return {
        "start_session": sessions[0].date().isoformat(), "end_session": sessions[-1].date().isoformat(),
        "starting_value_usd": STARTING_VALUE, "closing_valuations": len(daily),
        "monthly_allocations": len(trades), "performance": metrics, "rebalances": trades,
        "daily_values": [{"date": day.date().isoformat(), **{name: round(float(value), 2) for name, value in row.items()}}
                         for day, row in daily.iterrows()],
    }


def run(repo, prices_path, input_path, out):
    if out.exists():
        raise FileExistsError(f"Choose a new output directory: {out}")
    pipeline = json.loads((repo / "configs/data_pipeline.json").read_text(encoding="utf-8"))
    universe_path = repo / "configs/screening_universe.json"
    universe = set(json.loads(universe_path.read_text(encoding="utf-8"))["company_tickers"])
    source = json.loads(input_path.read_text(encoding="utf-8"))
    price_path = prices_path or repo / pipeline["input_path"]
    hashes = source["input_sha256"]
    if (sha256(price_path) != hashes["audited_prices"] or hashes["audited_prices"] != pipeline["input_sha256"]
            or sha256(universe_path) != hashes["research_universe"]):
        raise ValueError("Expected the registered audited prices and 50-stock universe")
    results = backtest(pd.read_csv(price_path), source, universe)
    results["backtest_inputs_sha256"] = sha256(input_path)
    results["price_input_sha256"] = hashes["audited_prices"]
    out.mkdir(parents=True, exist_ok=False)
    save_json(out / "results.json", results)
    print(json.dumps(results["performance"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, help="Path to the registered audited prices")
    parser.add_argument("--inputs", type=Path, default=INPUTS)
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    run(Path.cwd(), args.prices, args.inputs, args.out)
