from pathlib import Path
import pickle

import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
METRICS_DIR = ROOT_DIR / "output"
SCALER_DIR = ROOT_DIR / "scalers"

METRIC_FILE_PATTERN = "metrics_test_results_part_features_new_*_10_features_new_traffic_assignment.csv"
SCENARIOS = ["OD", "2OD", "3OD", "4OD", "5OD", "6OD", "7OD", "8OD", "9OD", "10OD"]
FEATURE_NUM = 10


def scenario_sort_key(path: Path) -> int:
    for idx, scenario in enumerate(SCENARIOS):
        if f"_{scenario}_{FEATURE_NUM}_features" in path.name:
            return idx
    return len(SCENARIOS)


def load_y_range(kind: str) -> float:
    scaler_path = SCALER_DIR / f"y_scaler_{kind}_{FEATURE_NUM}_features_new_traffic_assignment.pkl"
    if not scaler_path.exists():
        raise FileNotFoundError(f"Missing y scaler: {scaler_path}")

    with scaler_path.open("rb") as f:
        scaler = pickle.load(f)

    if not hasattr(scaler, "data_range_"):
        raise ValueError(f"{scaler_path} is not a fitted MinMaxScaler-like object")

    y_range = float(scaler.data_range_[0])
    if y_range == 0:
        raise ValueError(f"Target range is zero for {kind}")
    return y_range


def add_normalized_metrics(df: pd.DataFrame, kind: str) -> pd.DataFrame:
    required = {"MSE", "RMSE", "MAE"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing metric columns in {kind}: {sorted(missing)}")

    y_range = load_y_range(kind)
    df = df.copy()
    df["Target_Range"] = y_range
    df["MSE_Normalized"] = df["MSE"] / (y_range ** 2)
    df["RMSE_Normalized"] = df["RMSE"] / y_range
    df["MAE_Normalized"] = df["MAE"] / y_range
    return df


def main() -> None:
    files = sorted(METRICS_DIR.glob(METRIC_FILE_PATTERN), key=scenario_sort_key)
    if not files:
        raise FileNotFoundError(f"No metric files found in {METRICS_DIR}")

    normalized_frames = []
    for metrics_path in files:
        df = pd.read_csv(metrics_path)
        if "Kind" not in df.columns:
            raise ValueError(f"Missing Kind column in {metrics_path}")
        kinds = df["Kind"].dropna().unique()
        if len(kinds) != 1:
            raise ValueError(f"Expected one Kind in {metrics_path}, found {list(kinds)}")

        kind = str(kinds[0])
        normalized_df = add_normalized_metrics(df, kind)
        out_path = metrics_path.with_name(metrics_path.stem + "_normalized.csv")
        normalized_df.to_csv(out_path, index=False)
        normalized_frames.append(normalized_df)
        print(f"Saved: {out_path}")

    combined = pd.concat(normalized_frames, ignore_index=True)
    combined_path = METRICS_DIR / "metrics_test_results_part_features_new_all_10_features_new_traffic_assignment_normalized.csv"
    combined.to_csv(combined_path, index=False)
    print(f"Saved: {combined_path}")


if __name__ == "__main__":
    main()
