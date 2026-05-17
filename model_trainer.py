import os
import joblib
import gc
import pickle
from typing import Any, Dict, Optional, Tuple
import numpy as np
import pandas as pd
import warnings
from sklearn.model_selection import LeaveOneOut, RandomizedSearchCV, KFold, GridSearchCV
from sklearn.model_selection import cross_val_score
from sklearn.base import clone
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
from sklearn.ensemble import RandomForestRegressor, VotingRegressor
from sklearn.linear_model import Ridge, Lasso, ElasticNet
from scipy.stats import randint, uniform
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
from catboost import CatBoostRegressor

warnings.filterwarnings('ignore')


class ModelTrainer:

    def __init__(self, output_dir: str = "all_models", fig_dir: str = "figures"):
        self.output_dir = output_dir
        self.fig_dir = fig_dir
        os.makedirs(output_dir, exist_ok=True)
        os.makedirs(fig_dir, exist_ok=True)

    def get_model(self, model_type: str, random_state: int = None):
        if model_type == 'xgboost':
            return XGBRegressor(
                n_estimators=50,
                max_depth=3,
                learning_rate=0.05,
                min_child_weight=3,
                subsample=0.7,
                colsample_bytree=0.7,
                reg_alpha=0.1,
                reg_lambda=1.0,
                random_state=random_state
            )
        elif model_type == 'lightgbm':
            return LGBMRegressor(
                n_estimators=50,
                max_depth=3,
                learning_rate=0.05,
                num_leaves=15,
                min_child_samples=10,
                subsample=0.7,
                colsample_bytree=0.7,
                reg_alpha=0.1,
                reg_lambda=1.0,
                verbosity=-1,
                random_state=random_state
            )
        elif model_type == 'random_forest':
            return RandomForestRegressor(
                n_estimators=50,
                max_depth=4,
                min_samples_split=10,
                min_samples_leaf=5,
                max_features=0.6,
                random_state=random_state
            )
        elif model_type == 'catboost':
            return CatBoostRegressor(
                iterations=50,
                depth=3,
                learning_rate=0.05,
                l2_leaf_reg=3.0,
                subsample=0.7,
                verbose=False,
                random_state=random_state
            )
        elif model_type == 'ridge':
            return Ridge(alpha=1.0, random_state=random_state)
        elif model_type == 'lasso':
            return Lasso(alpha=0.1, random_state=random_state, max_iter=5000)
        elif model_type == 'elasticnet':
            return ElasticNet(alpha=0.1, l1_ratio=0.5, random_state=random_state, max_iter=5000)
        else:
            raise ValueError(f"不支持的模型类型: {model_type}")

    def get_param_dist(self, model_type: str):
        param_dists = {
            'xgboost': {
                'n_estimators': randint(20, 80),
                'learning_rate': uniform(0.01, 0.09),
                'max_depth': randint(2, 4),
                'min_child_weight': randint(3, 10),
                'subsample': uniform(0.6, 0.3),
                'colsample_bytree': uniform(0.6, 0.3),
                'reg_alpha': uniform(0.01, 0.5),
                'reg_lambda': uniform(0.5, 2.0),
            },
            'lightgbm': {
                'n_estimators': randint(20, 80),
                'learning_rate': uniform(0.01, 0.09),
                'max_depth': randint(2, 4),
                'num_leaves': randint(10, 25),
                'min_child_samples': randint(8, 20),
                'subsample': uniform(0.6, 0.3),
                'colsample_bytree': uniform(0.6, 0.3),
                'reg_alpha': uniform(0.01, 0.5),
                'reg_lambda': uniform(0.5, 2.0),
            },
            'random_forest': {
                'n_estimators': randint(20, 80),
                'max_depth': randint(3, 6),
                'min_samples_split': randint(8, 20),
                'min_samples_leaf': randint(4, 10),
                'max_features': uniform(0.5, 0.4),
            },
            'catboost': {
                'iterations': randint(20, 80),
                'learning_rate': uniform(0.01, 0.09),
                'depth': randint(2, 4),
                'l2_leaf_reg': uniform(2.0, 5.0),
                'subsample': uniform(0.6, 0.3),
            },
            'ridge': {
                'alpha': uniform(0.1, 10.0),
            },
            'lasso': {
                'alpha': uniform(0.01, 1.0),
            },
            'elasticnet': {
                'alpha': uniform(0.01, 1.0),
                'l1_ratio': uniform(0.1, 0.8),
            }
        }
        return param_dists.get(model_type, {})

    def train_model(self, model_type: str, X_train: np.ndarray, y_train: np.ndarray,
                    random_state: int, feture_num: int,
                    optimize: bool = True,
                    optimization_method: str = 'RandomizedSearchCV',
                    y_scaler: Optional[MinMaxScaler] = None,
                    X_train_orig: Optional[np.ndarray] = None,
                    y_train_orig: Optional[np.ndarray] = None,
                    kind: str = 'OD') -> Tuple[Any, Tuple[float, float, float, float]]:
        print(f"\n训练 {model_type.upper()} (使用 {optimization_method})...")

        try:
            base_model = self.get_model(model_type, random_state)

            if optimize:
                param_dist = self.get_param_dist(model_type)
                if param_dist:
                    # 使用5折交叉验证（对于90样本，每折约18个样本）
                    # cv = KFold(n_splits=5, shuffle=True, random_state=random_state)
                    cv = LeaveOneOut()
                    if optimization_method in ('BayesianSkopt', 'BayesianOptuna'):
                        from bayesian_optimizer import create_bayesian_optimizer
                        method = 'skopt' if optimization_method == 'BayesianSkopt' else 'optuna'
                        optimizer = create_bayesian_optimizer(
                            method=method,
                            model_type=model_type,
                            n_trials=30,
                            cv_type='loocv',
                            cv_folds=5,
                            random_state=random_state,
                            verbose=False,
                            save_cv_models=True,
                            cv_models_dir='val_models',
                            kind=kind
                        )
                        best_params, best_score = optimizer.optimize(base_model, param_dist, X_train, y_train)
                        # Final fit with best params
                        model = clone(base_model)
                        model.set_params(**best_params)
                        # If X_train is a DataFrame, preserve feature names in the fitted model
                        model.fit(X_train, y_train)
                        try:
                            if hasattr(model, 'feature_names_in_'):
                                # scikit-learn / lightgbm may set this automatically; ensure consistency
                                pass
                            else:
                                if hasattr(X_train, 'columns'):
                                    model.feature_names_in_ = np.array(X_train.columns)
                        except Exception:
                            pass
                        print(f"  最佳参数: {best_params}")
                        print(f"  CV RMSE: {np.sqrt(-best_score):.4f}")

                    elif optimization_method == 'RandomizedSearchCV':
                        from sklearn.model_selection import RandomizedSearchCV
                        search = RandomizedSearchCV(
                            base_model,
                            param_dist,
                            n_iter=30,
                            cv=cv,
                            scoring='neg_root_mean_squared_error',
                            random_state=random_state,
                            n_jobs=-1,
                            verbose=0
                        )
                        search.fit(X_train, y_train)
                        model = search.best_estimator_
                        try:
                            if not hasattr(model, 'feature_names_in_') and hasattr(X_train, 'columns'):
                                model.feature_names_in_ = np.array(X_train.columns)
                        except Exception:
                            pass
                        print(f"  最佳参数: {search.best_params_}")
                        print(f"  CV RMSE: {-search.best_score_:.4f}")

                    elif optimization_method == 'GridSearchCV':
                        from sklearn.model_selection import GridSearchCV
                        search = GridSearchCV(
                            base_model,
                            param_dist,
                            cv=cv,
                            scoring='neg_root_mean_squared_error',
                            n_jobs=-1,
                            verbose=0
                        )
                        search.fit(X_train, y_train)
                        model = search.best_estimator_
                        try:
                            if not hasattr(model, 'feature_names_in_') and hasattr(X_train, 'columns'):
                                model.feature_names_in_ = np.array(X_train.columns)
                        except Exception:
                            pass
                        print(f"  最佳参数: {search.best_params_}")
                        print(f"  CV RMSE: {-search.best_score_:.4f}")
                    else:
                        raise ValueError(f"不支持的优化方法: {optimization_method}")

                    cv_scores = cross_val_score(model, X_train, y_train,
                                                cv=cv, scoring='neg_root_mean_squared_error')
                    cv_rmse = -cv_scores.mean()
                    cv_std = cv_scores.std()
                    print(f"  最终 CV RMSE: {cv_rmse:.4f} (+/- {cv_std:.4f})")
                else:
                    model = base_model
                    model.fit(X_train, y_train)
            else:
                model = base_model
                model.fit(X_train, y_train)

            # 计算训练集指标
            # Ensure predictions receive same feature names if model expects them
            X_train_for_pred = X_train
            try:
                if hasattr(model, 'feature_names_in_') and not isinstance(X_train, pd.DataFrame):
                    X_train_for_pred = pd.DataFrame(X_train, columns=model.feature_names_in_)
            except Exception:
                X_train_for_pred = X_train
            y_pred = model.predict(X_train_for_pred)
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

            print(f"  训练 RMSE: {train_rmse:.4f}, R²: {train_r2:.4f}")

            # 保存模型（包含优化方法名称）
            model_path_with_method = os.path.join(
                self.output_dir,
                f"{model_type}_model_{random_state}_{kind}_{feture_num}_features_{optimization_method}_traffic_assignment.pkl"
            )
            joblib.dump(model, model_path_with_method)
            print(f"  ✓ {model_type.upper()} 训练完成: {model_path_with_method}")

            return model, (train_r2, train_mse, train_rmse, train_mae)

        except Exception as e:
            print(f"  ✗ 训练 {model_type.upper()} 时出错: {str(e)}")
            return None, (0.0, 0.0, 0.0, 0.0)

    def evaluate_model(self, model, model_type: str, X_test: np.ndarray, y_test: np.ndarray,
                       y_scaler: Optional[MinMaxScaler] = None,
                       y_test_orig: Optional[np.ndarray] = None) -> Tuple[float, float, float, float]:
        """评估模型"""
        try:
            # If model was trained with feature names, ensure X_test is a DataFrame with same names
            X_test_for_pred = X_test
            try:
                if hasattr(model, 'feature_names_in_') and not isinstance(X_test, pd.DataFrame):
                    X_test_for_pred = pd.DataFrame(X_test, columns=model.feature_names_in_)
            except Exception:
                X_test_for_pred = X_test
            y_pred = model.predict(X_test_for_pred)
            if (y_scaler is not None) and (y_test_orig is not None):
                y_pred_inv = y_scaler.inverse_transform(y_pred.reshape(-1, 1)).ravel()
                y_test_inv = y_test_orig.ravel()
                test_mse = mean_squared_error(y_test_inv, y_pred_inv)
                test_rmse = np.sqrt(test_mse)
                test_mae = mean_absolute_error(y_test_inv, y_pred_inv)
                test_r2 = r2_score(y_test_inv, y_pred_inv)
            else:
                test_mse = mean_squared_error(y_test, y_pred)
                test_rmse = np.sqrt(test_mse)
                test_mae = mean_absolute_error(y_test, y_pred)
                test_r2 = r2_score(y_test, y_pred)

            print(f"  {model_type.upper()} 测试结果: R²={test_r2:.4f}, RMSE={test_rmse:.4f}, MAE={test_mae:.4f}")
            return test_r2, test_mse, test_rmse, test_mae

        except Exception as e:
            print(f"  ✗ 评估 {model_type.upper()} 时出错: {str(e)}")
            return 0.0, 0.0, 0.0, 0.0


