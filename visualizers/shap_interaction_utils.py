from __future__ import annotations

import glob
import pickle
import re
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
OUTPUT_DIR = PROJECT_ROOT / "figures" / "shap_interactions"
METRICS_DIR = PROJECT_ROOT / "output"

FEATURE_COLUMNS = [
    "Average degree",
    "Clustering coefficient",
    "Pearson degree correlation",
    "Efficiency",
    "Transitivity",
    "Density",
    "Characteristic path length",
    "Average node strength",
    "Average speed limit",
    "Average capacity",
]

DISPLAY_NAMES = {
    "Average degree": "Average degree",
    "Clustering coefficient": "Clustering coefficient",
    "Pearson degree correlation": "Degree assortativity",
    "Efficiency": "Efficiency",
    "Transitivity": "Transitivity",
    "Density": "Density",
    "Characteristic path length": "Path length",
    "Average node strength": "Node strength",
    "Average speed limit": "Speed limit",
    "Average capacity": "Road capacity",
}


def target_column(od_kind: str) -> str:
    return f"Normalized carbon emissions_{od_kind}"


def load_raw_data(od_kind: str) -> pd.DataFrame:
    df = pd.read_excel(DATA_FILE, sheet_name="Sheet3")
    required = {"NO", "City", target_column(od_kind), *FEATURE_COLUMNS}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {DATA_FILE}: {sorted(missing)}")
    cols = ["NO", "City"]
    for optional in ["Country", "kind", "cluster"]:
        if optional in df.columns:
            cols.append(optional)
    cols.extend(FEATURE_COLUMNS)
    cols.append(target_column(od_kind))
    out = df[cols].copy()
    for col in FEATURE_COLUMNS + [target_column(od_kind)]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out.dropna(subset=FEATURE_COLUMNS + [target_column(od_kind)]).copy()


def load_scaler(path: Path):
    with path.open("rb") as f:
        return pickle.load(f)


def contribution_scale(y_scaler) -> float:
    name = y_scaler.__class__.__name__
    if name == "MinMaxScaler":
        return float(1.0 / y_scaler.scale_[0])
    if hasattr(y_scaler, "scale_"):
        return float(y_scaler.scale_[0])
    return 1.0


def model_seed(path: str) -> int:
    hit = re.search(r"_model_(\d+)_", Path(path).name)
    return int(hit.group(1)) if hit else 10**9


def model_files(model_type: str, od_kind: str, max_models: int | None = 5) -> list[Path]:
    pattern = PROJECT_ROOT / "all_models" / f"{model_type}_model_*_{od_kind}_10_features_*traffic_assignment.pkl"
    files = sorted(glob.glob(str(pattern)), key=model_seed)
    if not files:
        raise FileNotFoundError(f"No model files found for pattern: {pattern}")
    if max_models is not None:
        files = files[:max_models]
    return [Path(path) for path in files]


def best_model_type(od_kind: str = "10OD", candidates: tuple[str, ...] = ("random_forest", "xgboost")) -> str:
    metrics_path = METRICS_DIR / f"metrics_test_results_part_features_new_{od_kind}_10_features_new_traffic_assignment.csv"
    if not metrics_path.exists():
        return candidates[0]
    metrics = pd.read_csv(metrics_path)
    metrics = metrics[metrics["Model_Type"].isin(candidates)].copy()
    if metrics.empty:
        return candidates[0]
    summary = (
        metrics.groupby("Model_Type", as_index=False)
        .agg(mean_r2=("R2", "mean"), mean_rmse=("RMSE", "mean"))
        .sort_values(["mean_r2", "mean_rmse"], ascending=[False, True])
    )
    return str(summary.iloc[0]["Model_Type"])


def load_model_bundle(model_type: str = "random_forest", od_kind: str = "10OD", max_models: int | None = 5):
    if model_type == "best":
        model_type = best_model_type(od_kind)
    raw_df = load_raw_data(od_kind)
    x_scaler = load_scaler(PROJECT_ROOT / "scalers" / f"X_scaler_{od_kind}_10_features_new_traffic_assignment.pkl")
    y_scaler = load_scaler(PROJECT_ROOT / "scalers" / f"y_scaler_{od_kind}_10_features_new_traffic_assignment.pkl")
    x_scaled = pd.DataFrame(x_scaler.transform(raw_df[FEATURE_COLUMNS]), columns=FEATURE_COLUMNS, index=raw_df.index)
    models = [joblib.load(path) for path in model_files(model_type, od_kind, max_models)]
    return {
        "raw_df": raw_df,
        "x_scaled": x_scaled,
        "x_scaler": x_scaler,
        "y_scaler": y_scaler,
        "models": models,
        "model_paths": model_files(model_type, od_kind, max_models),
        "model_type": model_type,
        "target": target_column(od_kind),
        "contribution_scale": contribution_scale(y_scaler),
    }


def shap_interaction_values(bundle: dict) -> np.ndarray:
    import shap

    all_values = []
    for model in bundle["models"]:
        explainer = shap.TreeExplainer(model)
        values = explainer.shap_interaction_values(bundle["x_scaled"])
        if isinstance(values, list):
            values = values[0]
        all_values.append(np.asarray(values, dtype=float))
    return np.mean(np.stack(all_values, axis=0), axis=0) * bundle["contribution_scale"]


def shap_values(bundle: dict) -> np.ndarray:
    import shap

    all_values = []
    for model in bundle["models"]:
        explainer = shap.TreeExplainer(model)
        values = explainer.shap_values(bundle["x_scaled"])
        if isinstance(values, list):
            values = values[0]
        all_values.append(np.asarray(values, dtype=float))
    return np.mean(np.stack(all_values, axis=0), axis=0) * bundle["contribution_scale"]


def global_interaction_matrix(interactions: np.ndarray) -> pd.DataFrame:
    matrix = np.mean(np.abs(interactions), axis=0)
    np.fill_diagonal(matrix, 0.0)
    return pd.DataFrame(matrix, index=FEATURE_COLUMNS, columns=FEATURE_COLUMNS)


def top_interaction_pairs(matrix: pd.DataFrame, n: int = 8) -> pd.DataFrame:
    rows = []
    for i, left in enumerate(matrix.index):
        for j, right in enumerate(matrix.columns):
            if j <= i:
                continue
            rows.append({"feature_i": left, "feature_j": right, "interaction_strength": float(matrix.iloc[i, j])})
    return pd.DataFrame(rows).sort_values("interaction_strength", ascending=False).head(n).reset_index(drop=True)


def predict_original_units(bundle: dict, x_raw: pd.DataFrame) -> np.ndarray:
    x_scaled = pd.DataFrame(bundle["x_scaler"].transform(x_raw[FEATURE_COLUMNS]), columns=FEATURE_COLUMNS)
    preds = np.column_stack([model.predict(x_scaled) for model in bundle["models"]]).mean(axis=1)
    return bundle["y_scaler"].inverse_transform(preds.reshape(-1, 1)).ravel()


def ensure_output_dir() -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR
