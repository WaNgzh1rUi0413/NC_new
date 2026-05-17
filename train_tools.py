import os
import pandas as pd
from typing import Dict, Any, Tuple


def save_train_metrics(metrics_dict: Dict[str, Tuple[float, float, float, float]],
                       random_state: int,
                       kind: str,
                       feature_num: int,
                       output_filename: str) -> None:
    """保存训练集指标到 CSV"""
    if not os.path.exists("output"):
        os.makedirs("output", exist_ok=True)
    results_list = []
    for model_type, metrics in metrics_dict.items():
        r2, mse, rmse, mae = metrics
        results_list.append({
            'Kind': kind,
            'Random_State': random_state,
            'Model_Type': model_type,
            'R2': r2,
            'MSE': mse,
            'RMSE': rmse,
            'MAE': mae,
            'Is_Ensemble': model_type == 'ensemble'
        })
    results_df = pd.DataFrame(results_list)
    filename = output_filename
    if os.path.exists(filename):
        results_df.to_csv(filename, mode='a', header=False, index=False)
    else:
        results_df.to_csv(filename, index=False)


def save_evaluation_results(results: Dict[str, Tuple[float, float, float, float]],
                            random_state: int,
                            kind: str,
                            feature_num: int,
                            output_filename: str) -> None:
    """保存测试/评估指标到 CSV"""
    if not os.path.exists("output"):
        os.makedirs("output", exist_ok=True)
    results_list = []
    for model_type, metrics in results.items():
        r2, mse, rmse, mae = metrics
        results_list.append({
            'Kind': kind,
            'Random_State': random_state,
            'Model_Type': model_type,
            'R2': r2,
            'MSE': mse,
            'RMSE': rmse,
            'MAE': mae,
            'Is_Ensemble': model_type == 'ensemble'
        })
    results_df = pd.DataFrame(results_list)
    filename = output_filename
    if os.path.exists(filename):
        results_df.to_csv(filename, mode='a', header=False, index=False)
    else:
        results_df.to_csv(filename, index=False)


