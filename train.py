import sys
import os
import pickle
import gc
import pandas as pd
import numpy as np
import warnings
from typing import List, Dict, Any, Tuple, Optional
from scipy.stats import randint, uniform
from sklearn.model_selection import train_test_split, RandomizedSearchCV, KFold, cross_val_score
from sklearn.preprocessing import MinMaxScaler, StandardScaler
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
from sklearn.ensemble import RandomForestRegressor, VotingRegressor
from sklearn.linear_model import Ridge, Lasso, ElasticNet
import matplotlib.pyplot as plt
import joblib
from sklearn.model_selection import LeaveOneOut
# Import existing models
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
from catboost import CatBoostRegressor
from model_trainer import ModelTrainer
from train_tools import save_train_metrics, save_evaluation_results
import logging
from datetime import datetime
import sys


class StreamToLogger:
    """Redirect writes to a logger instance."""
    def __init__(self, logger, log_level=logging.INFO):
        self.logger = logger
        self.log_level = log_level
        self.linebuf = ''

    def write(self, buf):
        for line in buf.rstrip().splitlines():
            self.logger.log(self.log_level, line.rstrip())

    def flush(self):
        pass

warnings.filterwarnings('ignore')


class ImprovedPipeline:
    """改进的完整机器学习流程"""

    def __init__(
        self,
        data_path: Optional[str] = None,
        sheet_name: Optional[str] = None,
        feature_columns: Optional[List[str]] = None,
        feature_num: Optional[int] = None,
        kinds: Optional[List[str]] = None,
        test_size: Optional[float] = None,
        random_states: Optional[List[int]] = None,
    ):
        # 使用更简单的模型组合
        self.models = ['random_forest', 'xgboost', 'lightgbm', 'catboost']
        self.trainer = ModelTrainer()
        self.results = {}

        # 配置（如果未提供则使用默认）
        self.DATA_PATH = data_path or "data/数据_0307.xlsx"
        self.SHEET_NAME = sheet_name or "Sheet1"

        # 特征列表（可由 main 传入，若未提供使用默认）
        self.FEATURE_COLUMNS = feature_columns or [
            'Average degree', 'Clustering coefficient', 'Pearson degree correlation',
            'Efficiency', 'Transitivity', 'Node Num','Density',
            'Characteristic path length', 'Average node strength',
        ]

        self.feature_num = feature_num or len(self.FEATURE_COLUMNS)
        self.KINDS = kinds or ["OD"]
        self.TEST_SIZE = test_size if test_size is not None else 0.1
        self.RANDOM_STATES = random_states or [650, 680, 16, 20, 24, 32, 35, 42, 46, 77, 121, 200, 211, 213, 225, 234, 245, 300, 312, 330, 350, 360, 380, 381, 800, 1900, 1901, 1902, 1903, 1904, 1905, 2000, 2002, 2003, 2200, 3000, 3001, 3002, 3003, 3004, 3005, 4000, 4001, 4002, 5000, 900, 901, 902, 903, 904]
        # 可选：外部指定输出文件名（完整路径），若为 None 则由工具模块使用默认命名
        self.output_filename = None
        # 单独的训练/评估输出文件名（可由 config.json 指定）
        self.train_output_filename = None
        self.eval_output_filename = None

    # 配置文件加载功能已移除；特征列表在 __init__ 中固定

    def load_and_preprocess_data(self, kind: str, feature_num:int) -> Tuple[pd.DataFrame, pd.DataFrame,
    MinMaxScaler, MinMaxScaler,
    np.ndarray, np.ndarray]:
        """加载和预处理数据"""
        print(f"\n加载 {kind} 数据...")

        df = pd.read_excel(self.DATA_PATH, sheet_name=self.SHEET_NAME)
        X = df[self.FEATURE_COLUMNS]
        y = df[[f'Normalized carbon emissions_{kind}']]

        X_scaler = MinMaxScaler()
        y_scaler = MinMaxScaler()

        X_scaled = pd.DataFrame(X_scaler.fit_transform(X), columns=X.columns)
        y_scaled = pd.DataFrame(y_scaler.fit_transform(y))

        # 保存scaler
        os.makedirs("scalers", exist_ok=True)
        with open(f"scalers/X_scaler_{kind}_{feature_num}_features_new_traffic_assignment.pkl", "wb") as f:
            pickle.dump(X_scaler, f)
        with open(f"scalers/y_scaler_{kind}_{feature_num}_features_new_traffic_assignment.pkl", "wb") as f:
            pickle.dump(y_scaler, f)

        print(f"数据加载完成: X{X_scaled.shape}, y{y_scaled.shape}")
        return X_scaled, y_scaled, X_scaler, y_scaler, X.values, y.values

    def train_all_models(self, X_train: np.ndarray, y_train: np.ndarray,
                         random_state: int, kind="OD",
                         feature_num = 10,
                         y_scaler=None, X_train_orig=None,
                         y_train_orig=None,
                         optimization_method: str = 'RandomizedSearchCV') -> Dict[str, Any]:
        """训练所有模型
        Args:
            optimization_method: 优化方法 ('RandomizedSearchCV', 'GridSearchCV', 'BayesianSkopt', 'BayesianOptuna')
        """
        print(f"\n{'=' * 60}")
        print(f"训练所有模型 (优化方法: {optimization_method})")
        print(f"{'=' * 60}")

        trained_models = {}
        train_metrics = {}

        for model_type in self.models:
            model, metrics = self.trainer.train_model(
                model_type, X_train, y_train, random_state,feature_num,
                optimize=True,
                optimization_method=optimization_method,
                y_scaler=y_scaler,
                X_train_orig=X_train_orig, y_train_orig=y_train_orig,
                kind=kind,

            )
            if model is not None:
                trained_models[model_type] = model
                train_metrics[model_type] = metrics

        # 生成保存文件名（工具不提供默认名，需在此处生成或由用户指定）
        train_output_filename = self.output_filename or f"output/metrics_train_results_part_features_new_{kind}_{feature_num}_features_new_traffic_assignment.csv"
        save_train_metrics(train_metrics, random_state, kind, feature_num, train_output_filename)
        print(f"\n成功训练 {len(trained_models)}/{len(self.models)} 个模型")
        return trained_models

    def create_ensemble(self, trained_models: Dict[str, Any],
                        X_train: np.ndarray, y_train: np.ndarray,
                        kind="OD", random_state=0,
                        feature_num=10,
                        y_scaler=None, y_train_orig=None) -> VotingRegressor:
        """创建集成模型 - 只使用表现最好的3个模型"""
        print(f"\n{'=' * 60}")
        print("创建集成模型")
        print(f"{'=' * 60}")

        if len(trained_models) < 2:
            print(f"⚠ 警告: 只有 {len(trained_models)} 个模型可用")
            return None
        # 评估每个模型的CV性能，选择最好的3个
        model_scores = {}
        # cv = KFold(n_splits=5, shuffle=True, random_state=random_state)
        cv = LeaveOneOut()
        for name, model in trained_models.items():
            scores = cross_val_score(model, X_train, y_train,
                                     cv=cv, scoring='neg_root_mean_squared_error')
            model_scores[name] = -scores.mean()

        # 选择最好的3个模型
        best_models = sorted(model_scores.items(), key=lambda x: x[1])[:3]
        best_model_names = [name for name, _ in best_models]

        print(f"选择表现最好的3个模型: {best_model_names}")

        # 创建集成
        estimators = [(name, trained_models[name]) for name in best_model_names]
        ensemble = VotingRegressor(estimators=estimators)
        ensemble.fit(X_train, y_train)

        # 计算训练指标
        y_pred = ensemble.predict(X_train)
        if (y_scaler is not None) and (y_train_orig is not None):
            y_pred_inv = y_scaler.inverse_transform(y_pred.reshape(-1, 1)).ravel()
            y_train_inv = y_train_orig.ravel()
            train_rmse = np.sqrt(mean_squared_error(y_train_inv, y_pred_inv))
            train_r2 = r2_score(y_train_inv, y_pred_inv)
            train_mse = mean_squared_error(y_train_inv, y_pred_inv)
            train_mae = mean_absolute_error(y_train_inv, y_pred_inv)
        else:
            train_rmse = np.sqrt(mean_squared_error(y_train, y_pred))
            train_r2 = r2_score(y_train, y_pred)
            train_mse = mean_squared_error(y_train, y_pred)
            train_mae = mean_absolute_error(y_train, y_pred)

        print(f"集成训练 RMSE: {train_rmse:.4f}, R²: {train_r2:.4f}")

        train_metrics = {'ensemble': (train_r2, train_mse, train_rmse, train_mae)}
        train_output_filename = self.output_filename or f"output/metrics_train_results_part_features_new_{kind}_{feature_num}_features_new_traffic_assignment.csv"
        save_train_metrics(train_metrics, random_state, kind, feature_num, train_output_filename)

        return ensemble

    def evaluate_all_models(self, trained_models: Dict[str, Any],
                            ensemble: VotingRegressor,
                            X_test: np.ndarray, y_test: np.ndarray,
                            y_scaler=None, y_test_orig=None) -> Dict[str, Tuple]:
        """评估所有模型"""
        print(f"\n{'=' * 60}")
        print("评估所有模型")
        print(f"{'=' * 60}")

        results = {}

        for model_type, model in trained_models.items():
            metrics = self.trainer.evaluate_model(
                model, model_type, X_test, y_test,
                y_scaler=y_scaler, y_test_orig=y_test_orig
            )
            results[model_type] = metrics

        if ensemble is not None:
            print("\n评估集成模型...")
            metrics = self.trainer.evaluate_model(
                ensemble, "ensemble", X_test, y_test,
                y_scaler=y_scaler, y_test_orig=y_test_orig
            )
            results['ensemble'] = metrics

        return results

    # 结果保存逻辑已迁移至 train_tools.save_evaluation_results（接收可选输出文件名）

    def cleanup_resources(self, trained_models: Dict[str, Any] = None,
                         ensemble: Any = None,
                         X_train: np.ndarray = None, X_test: np.ndarray = None,
                         y_train: np.ndarray = None, y_test: np.ndarray = None,
                         X_scaled: pd.DataFrame = None, y_scaled: pd.DataFrame = None,
                         X_scaler: Any = None, y_scaler: Any = None,
                         X_orig_all: np.ndarray = None, y_orig_all: np.ndarray = None,
                         results: Dict[str, Any] = None) -> None:
        """清理大对象，释放内存"""
        print("\n清理资源，释放内存...")

        # 清理模型对象 - 更彻底的清理
        if trained_models:
            for model_name, model in list(trained_models.items()):
                try:
                    # 清理各种模型的缓存和内部状态
                    if hasattr(model, 'cleanup'):
                        model.cleanup()
                    if hasattr(model, 'close'):
                        model.close()
                    # XGBoost/LightGBM特殊清理
                    if hasattr(model, '_Booster'):
                        delattr(model, '_Booster')
                    if hasattr(model, 'booster_'):
                        delattr(model, 'booster_')
                    # CatBoost清理
                    if hasattr(model, '_object'):
                        delattr(model, '_object')
                except Exception as e:
                    print(f"清理模型 {model_name} 时出现警告: {e}")
                finally:
                    del model
            trained_models.clear()

        # 清理集成模型
        if ensemble is not None:
            try:
                if hasattr(ensemble, 'cleanup'):
                    ensemble.cleanup()
                elif hasattr(ensemble, 'close'):
                    ensemble.close()
                # 清理集成模型中的各个子模型
                if hasattr(ensemble, 'estimators_'):
                    for est in ensemble.estimators_:
                        if hasattr(est, 'cleanup'):
                            est.cleanup()
                        del est
                    delattr(ensemble, 'estimators_')
            except Exception as e:
                print(f"清理集成模型时出现警告: {e}")
            finally:
                del ensemble

        # 清理数据数组 - 按优先级清理大对象
        data_vars = {
            'X_orig_all': X_orig_all, 'y_orig_all': y_orig_all,  # 最大的对象先清理
            'X_scaled': X_scaled, 'y_scaled': y_scaled,
            'X_train': X_train, 'X_test': X_test,
            'y_train': y_train, 'y_test': y_test
        }
        for var_name, var in data_vars.items():
            if var is not None:
                del var

        # 清理 scaler 对象
        scaler_vars = {'X_scaler': X_scaler, 'y_scaler': y_scaler}
        for var_name, var in scaler_vars.items():
            if var is not None:
                del var

        # 清理结果字典
        if results:
            results.clear()
            del results

        # 多轮垃圾回收，确保清理干净
        for _ in range(3):
            gc.collect()
            gc.collect(1)
            gc.collect(2)

        print("资源清理完成")

    def run_complete_experiment(self, optimization_method: str = 'RandomizedSearchCV') -> None:
        """运行完整实验
        Args:
            optimization_method: 优化方法 ('RandomizedSearchCV', 'GridSearchCV', 'BayesianSkopt', 'BayesianOptuna')
        """
        print("=" * 80)
        print("机器学习流程")
        print("模型: Random Forest, XGBoost, LightGBM, CatBoost")
        print(f"优化方法: {optimization_method}")
        print("=" * 80)

        for kind in self.KINDS:
            print(f"\n{'=' * 50}")
            print(f"处理 {kind}")
            print(f"{'=' * 50}")

            # 加载数据
            X_scaled, y_scaled, X_scaler, y_scaler, X_orig_all, y_orig_all = \
                self.load_and_preprocess_data(kind,self.feature_num)

            for random_state in self.RANDOM_STATES:
                print(f"\n{'=' * 40}")
                print(f"随机种子: {random_state}")
                print(f"{'=' * 40}")

                # 划分数据
                indices = np.arange(len(X_scaled))
                train_idx, test_idx = train_test_split(
                    indices, test_size=self.TEST_SIZE, random_state=random_state
                )

                X_train = X_scaled.iloc[train_idx]
                X_test = X_scaled.iloc[test_idx]
                y_train = y_scaled.values.ravel()[train_idx]
                y_test = y_scaled.values.ravel()[test_idx]
                X_train_orig = X_orig_all[train_idx]
                X_test_orig = X_orig_all[test_idx]
                y_train_orig = y_orig_all.ravel()[train_idx]
                y_test_orig = y_orig_all.ravel()[test_idx]

                print(f"训练集大小: {len(X_train)}, 测试集大小: {len(X_test)}")

                # 训练所有模型
                trained_models = self.train_all_models(
                    X_train, y_train, random_state, kind=kind,
                    feature_num=self.feature_num,
                    y_scaler=y_scaler, X_train_orig=X_train_orig,
                    y_train_orig=y_train_orig,
                    optimization_method=optimization_method
                )

                # 创建集成（只用最好的3个模型）
                ensemble = self.create_ensemble(
                    trained_models, X_train, y_train, kind=kind,
                    random_state=random_state, feature_num=self.feature_num,
                    y_scaler=y_scaler, y_train_orig=y_train_orig
                )

                # 评估
                results = self.evaluate_all_models(
                    trained_models, ensemble, X_test, y_test,
                    y_scaler=y_scaler, y_test_orig=y_test_orig
                )

                # 保存结果（委托给工具模块）。输出文件名由 pipeline.output_filename 或默认路径决定
                eval_output_filename = self.output_filename or f"output/metrics_test_results_part_features_new_{kind}_{self.feature_num}_features_new_traffic_assignment.csv"
                save_evaluation_results(results, random_state, kind, self.feature_num, eval_output_filename)

                # 清理当前 random_state 的资源
                self.cleanup_resources(
                    trained_models=trained_models,
                    ensemble=ensemble,
                    X_train=X_train, X_test=X_test,
                    y_train=y_train, y_test=y_test,
                    results=results
                )
                
                # 更彻底的内存清理
                try:
                    # 清理模型对象，确保释放GPU/CPU内存
                    if 'trained_models' in locals() and trained_models:
                        for model_name, model in list(trained_models.items()):
                            try:
                                if hasattr(model, 'cleanup'):
                                    model.cleanup()
                                # 清理XGBoost/LightGBM的缓存
                                if hasattr(model, '_Booster'):
                                    delattr(model, '_Booster')
                                if hasattr(model, 'booster_'):
                                    delattr(model, 'booster_')
                            except:
                                pass
                        # 清理模型字典
                        trained_models.clear()

                    if 'ensemble' in locals() and ensemble is not None:
                        try:
                            if hasattr(ensemble, 'cleanup'):
                                ensemble.cleanup()
                        except:
                            pass

                    if 'results' in locals() and results:
                        results.clear()

                    # 强制多代垃圾回收
                    import gc
                    gc.collect()
                    gc.collect(1)  # 清理第1代对象
                    gc.collect(2)  # 清理所有代的对象

                except Exception as e:
                    print(f"内存清理警告: {e}")
                    # 确保至少进行基本的清理
                    try:
                        import gc
                        gc.collect()
                    except:
                        pass

            # 清理当前 kind 的数据资源
            self.cleanup_resources(
                X_scaled=X_scaled, y_scaled=y_scaled,
                X_scaler=X_scaler, y_scaler=y_scaler,
                X_orig_all=X_orig_all, y_orig_all=y_orig_all
            )

            # 更彻底的清理当前 kind 的数据
            try:
                del X_scaled, y_scaled, X_scaler, y_scaler, X_orig_all, y_orig_all
                # 清理可能残留的引用
                import gc
                gc.collect()
                gc.collect(1)
                gc.collect(2)
            except Exception as e:
                print(f"清理 kind {kind} 数据时出现警告: {e}")
                gc.collect()

        print("\n" + "=" * 80)
        print("流程完成！")
        print("=" * 80)
        
        # 最终清理
        self.cleanup_resources()
        gc.collect()


def main():
    """主函数"""
    optimization_methods = ['RandomizedSearchCV', 'GridSearchCV', 'BayesianSkopt', 'BayesianOptuna']
    # 使用 JSON 配置文件控制参数（优先级：命令行 --config 指定路径 > 默认 config.json 若存在 > 使用内部默认）
    import json
    config_path = None
    # 查找命令行是否指定了配置文件路径（仅此一个短参数）
    if len(sys.argv) >= 3 and sys.argv[1] in ('--config', '-c'):
        config_path = sys.argv[2]
    elif os.path.exists('config.json'):
        config_path = 'config.json'

    # 默认参数
    selected_method = 'RandomizedSearchCV'
    data_path = None
    sheet_name = None
    features = None
    kinds = None
    test_size = None
    random_states = None
    output_filename = None

    if config_path:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            selected_method = cfg.get('method', selected_method)
            data_path = cfg.get('data_path', data_path)
            sheet_name = cfg.get('sheet_name', sheet_name)
            features = cfg.get('features', features)
            kinds = cfg.get('kinds', kinds)
            test_size = cfg.get('test_size', test_size)
            random_states = cfg.get('random_states', random_states)
            output_filename = cfg.get('output_filename', output_filename)
            train_output_filename = cfg.get('train_output_filename', None)
            eval_output_filename = cfg.get('eval_output_filename', None)
            log_filename = cfg.get('log_filename', None)
        except Exception as e:
            print(f"加载配置文件失败 ({config_path}): {e}，将使用默认参数")
    else:
        log_filename = None

    print("\n可用的优化方法:")
    for i, method in enumerate(optimization_methods, 1):
        print(f"{i}. {method}")

    print(f"\n使用优化方法: {selected_method}")
    pipeline = ImprovedPipeline(
        data_path=data_path,
        sheet_name=sheet_name,
        feature_columns=features,
        kinds=kinds,
        test_size=test_size,
        random_states=random_states
    )
    # 如果用户在 config.json 中指定了 train / eval 输出文件名，则传入 pipeline
    if 'train_output_filename' in locals() and train_output_filename:
        pipeline.train_output_filename = train_output_filename
    if 'eval_output_filename' in locals() and eval_output_filename:
        pipeline.eval_output_filename = eval_output_filename
    # 配置日志：如果 config 中提供 log_filename 则使用，否则按时间戳生成
    os.makedirs("logs", exist_ok=True)
    if log_filename:
        log_file_path = log_filename
    else:
        now = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file_path = os.path.join("logs", f"train_{now}.log")

    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    # File handler
    fh = logging.FileHandler(log_file_path, encoding='utf-8')
    fh.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', "%Y-%m-%d %H:%M:%S")
    fh.setFormatter(formatter)
    # Stream handler (console)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(formatter)
    # Avoid adding multiple handlers in repeated runs
    if not logger.handlers:
        logger.addHandler(fh)
        logger.addHandler(ch)
    else:
        # replace handlers with new ones
        logger.handlers = []
        logger.addHandler(fh)
        logger.addHandler(ch)

    # Redirect stdout/stderr to logger so print() output is captured
    sys.stdout = StreamToLogger(logger, logging.INFO)
    sys.stderr = StreamToLogger(logger, logging.ERROR)
    logging.info(f"Logging initialized. Log file: {log_file_path}")
    try:
        pipeline.run_complete_experiment(optimization_method=selected_method)
    finally:
        # 确保在程序结束前清理所有资源
        print("\n执行最终清理...")
        pipeline.cleanup_resources()
        del pipeline
        gc.collect()
        print("所有资源已释放")


if __name__ == "__main__":
    main()


