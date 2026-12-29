"""Phase 5 market/sentiment probability blends on the frozen development folds."""

import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import torch
from torch import nn
from xgboost import XGBClassifier, __version__ as xgboost_version

from src.feature_engineering.build_feature_dataset import sha256
from src.model_training.chronological_evaluation_protocol import _hash_keys
from src.model_training.four_way_comparison_v1 import INPUT
from src.model_training.model_evaluation_v2 import classifier
from src.model_training.phase9_experiment import _labels, _score
from src.model_training.phase9_sec_comparison import CUTOFF

OUTPUT = Path("reports/model_evaluation/model_evaluation_v2/phase5_weighted_v1.json")
WEIGHTS = dict(V1=1.0, V2=0.0, V3=0.5, V4=0.7, V5=0.3, V6=0.8, V7=0.2)
MODELS = ("logistic_regression", "random_forest", "xgboost", "lstm", "gru", "hybrid")
LOOKBACK = 10


def load_inputs():
    manifest_path = INPUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    dataset = INPUT / "development_dataset.csv"
    if (sha256(dataset) != manifest["dataset"]["sha256"] or manifest["cutoff_exclusive"] != CUTOFF
            or manifest["final_test_accessed"] is not False):
        raise ValueError("Invalid shared development dataset")
    frame = pd.read_csv(dataset).sort_values(["ticker", "session_date"]).reset_index(drop=True)
    if (len(frame) != manifest["dataset"]["rows"] or frame.duplicated(["ticker", "session_date"]).any()
            or not (frame.session_date.lt(CUTOFF) & frame.target_window_end.lt(CUTOFF)).all()):
        raise ValueError("Invalid development keys or test cutoff")
    return frame, manifest, sha256(manifest_path)


def select_role(frame, role):
    rows = frame.loc[frame[role["task"] + "_eligible"]
                     & frame.session_date.between(role["first_session"], role["last_session"])
                     & frame.target_window_end.le(role["last_target_end"])]
    if len(rows) != role["rows"] or _hash_keys(rows) != role["keys_sha256"]:
        raise ValueError(f"Frozen keys differ for {role['task']} fold {role['fold']} {role['role']}")
    return rows


def inner_roles(train):
    dates = sorted(train.session_date.unique())
    boundary = dates[int(len(dates) * 0.8)]
    fit = train.loc[train.session_date.lt(boundary) & train.target_window_end.lt(boundary)]
    tune = train.loc[train.session_date.ge(boundary)]
    if fit.empty or tune.empty or fit.target_window_end.max() >= tune.session_date.min():
        raise ValueError("Inner training outcomes overlap tuning or a role is empty")
    return fit, tune


def sequence_indices(frame):
    """Map each row to its own ticker's preceding sessions, with explicit left padding."""
    sessions = sorted(frame.session_date.unique())
    codes = pd.Index(sessions).get_indexer(frame.session_date)
    index = np.full((len(frame), LOOKBACK), -1, dtype=np.int32)
    for positions in frame.groupby("ticker", sort=False).indices.values():
        lookup = np.full(len(sessions) + LOOKBACK - 1, -1, dtype=np.int32)
        lookup[codes[positions] + LOOKBACK - 1] = positions
        index[positions] = lookup[codes[positions, None] + np.arange(LOOKBACK)]
    return index


class SequenceClassifier(nn.Module):
    def __init__(self, recurrent, features):
        super().__init__()
        self.recurrent = {"lstm": nn.LSTM, "gru": nn.GRU}[recurrent](
            features, 12, batch_first=True)
        self.output = nn.Linear(12, 3)

    def forward(self, x):
        steps, _ = self.recurrent(x)
        return self.output(steps[:, -1])


def recurrent_probabilities(kind, x, index, train_rows, y, validation_rows):
    # Pad with zeros plus an explicit availability channel. No look-ahead or cross-ticker history.
    def tensor(rows):
        keys = index[rows]
        valid = keys >= 0
        values = np.where(valid[..., None], x[np.maximum(keys, 0)], 0)
        return torch.from_numpy(np.concatenate((values, valid[..., None]), axis=-1).astype(np.float32))

    torch.manual_seed(42)
    train = tensor(train_rows)
    valid = tensor(validation_rows)
    target = torch.from_numpy(np.asarray(y, dtype=np.int64))
    model = SequenceClassifier(kind, train.shape[-1])
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003)
    loss = nn.CrossEntropyLoss()
    sampler = torch.Generator().manual_seed(42)
    for _ in range(5):
        for batch in torch.randperm(len(train), generator=sampler).split(512):
            optimizer.zero_grad()
            loss(model(train[batch]), target[batch]).backward()
            optimizer.step()
    model.eval()
    with torch.no_grad():
        return torch.cat([model(batch).softmax(dim=1) for batch in valid.split(512)]).numpy()


def fit_sources(frame, train, y, validation, columns, index):
    if set(y) != {0, 1, 2}:
        raise ValueError("Missing training class")
    predictions = {}
    train_positions, valid_positions = train.index.to_numpy(), validation.index.to_numpy()
    for source, features in columns.items():
        # Transformations only learn from the applicable inner or outer training rows.
        transform = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
        history = frame.loc[:max(valid_positions.max(), train_positions.max()), features]
        x = transform.fit(train[features]).transform(history)
        train_x, validation_x = x[train_positions], x[valid_positions]
        scores = {}
        for name in ("logistic_regression", "random_forest", "xgboost"):
            model = (XGBClassifier(n_estimators=80, max_depth=4, learning_rate=0.08, tree_method="hist",
                                   random_state=42, n_jobs=4)
                     if name == "xgboost" else classifier(name, False))
            scores[name] = model.fit(train_x, y).predict_proba(validation_x)
        for name in ("lstm", "gru"):
            scores[name] = recurrent_probabilities(name, x, index, train_positions, y, valid_positions)
        predictions[source] = scores
    market, sentiment = predictions["market"], predictions["sentiment"]
    return {name: (market[name], sentiment[name]) for name in MODELS[:-1]} | {
        "hybrid": (market["xgboost"], sentiment["gru"])}


def blend(pair, market_weight):
    return market_weight * pair[0] + (1 - market_weight) * pair[1]


def choose_weight(task, rows, truth, pair):
    metric = "mean_daily_spearman" if task == "return" else "macro_f1"
    trials = []
    for i in range(10, -1, -1):
        weight = i / 10
        value = _score(task, rows, truth, blend(pair, weight))[metric]
        trials.append((weight, value))
    # Exact ties retain the larger market weight. Undefined ranking is ineligible.
    candidates = [(w, value) for w, value in trials if value is not None]
    if not candidates:
        raise ValueError("No defined inner tuning metrics")
    return max(candidates, key=lambda row: row[1])[0], dict(trials)


def run_comparison():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    frame, manifest, manifest_hash = load_inputs()
    roles = {(r["fold"], r["task"], r["role"]): r for r in manifest["fold_roles"]}
    if len(roles) != 16:
        raise ValueError("Expected four folds per task")
    torch.set_num_threads(2)
    index = sequence_indices(frame)
    results, fold_log = [], []
    for fold in range(1, 5):
        for task in ("return", "risk"):
            train, valid = [select_role(frame, roles[(fold, task, role)])
                            for role in ("train", "validation")]
            if train.target_window_end.max() >= valid.session_date.min():
                raise ValueError("Outer training outcomes overlap validation")
            fit, tune = inner_roles(train)
            fit_y, tune_y, inner_cutoffs = _labels(task, fit, tune)
            train_y, truth, cutoffs = _labels(task, train, valid)
            market = manifest["variants"][task]["market"]
            sentiment = [field for field in manifest["variants"][task]["market_plus_sentiment"]
                         if field not in market]
            columns = {"market": market, "sentiment": sentiment}
            inner = fit_sources(frame, fit, fit_y, tune, columns, index)
            weights = {name: choose_weight(task, tune, tune_y, inner[name]) for name in MODELS}
            outer = fit_sources(frame, train, train_y, valid, columns, index)
            fold_log.append({"task": task, "fold": fold, "inner_fit_rows": len(fit), "inner_tune_rows": len(tune),
                             "inner_fit_last_target": fit.target_window_end.max(),
                             "inner_tune_first_session": tune.session_date.min(),
                             "outer_train_last_target": train.target_window_end.max(),
                             "outer_first_session": valid.session_date.min(),
                             "outer_last_target": valid.target_window_end.max(),
                             "outer_validation_key_hash": _hash_keys(valid), "inner_risk_cutoffs": inner_cutoffs,
                             "outer_risk_cutoffs": cutoffs,
                             "v8_trials": {name: values[1] for name, values in weights.items()}})
            for name, pair in outer.items():
                for variant, weight in {**WEIGHTS, "V8": weights[name][0]}.items():
                    results.append({"fold": fold, "task": task, "model": name, "variant": variant,
                                    "market_weight": weight, "sentiment_weight": round(1 - weight, 1),
                                    "validation_rows": len(valid),
                                    **_score(task, valid, truth, blend(pair, weight))})
            print(f"Finished fold {fold} {task} ({len(valid):,} matched validation rows).", flush=True)
    report = {"evidence": "walk-forward development only", "final_test_accessed": False,
              "source_sha256": manifest["dataset"]["sha256"], "manifest_sha256": manifest_hash,
              "runner_sha256": sha256(Path(__file__)), "hard_cutoff_exclusive": CUTOFF,
              "dependencies": {"torch": version("torch"), "xgboost": xgboost_version,
                               "scikit-learn": version("scikit-learn")},
              "folds": fold_log, "results": results}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, allow_nan=False)
    return pd.DataFrame(results)
