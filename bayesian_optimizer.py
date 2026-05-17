#!/usr/bin/env python3
"""
Bayesian Hyperparameter Optimizer
Supports multiple Bayesian optimization libraries: scikit-optimize, optuna
Supports K-Fold and Leave-One-Out Cross-Validation
Only saves LOOCV models from the best trial
"""
import numpy as np
import warnings
import os
from typing import Dict, Any, Tuple, List, Optional, Callable
from sklearn.model_selection import cross_val_score, KFold, LeaveOneOut
from sklearn.metrics import make_scorer, mean_squared_error, r2_score
from sklearn.base import BaseEstimator, clone
import joblib

warnings.filterwarnings('ignore')

# Try imports for scikit-optimize & optuna
try:
    from skopt import gp_minimize
    from skopt.space import Real, Integer, Categorical
    from skopt.utils import use_named_args
    SKOPT_AVAILABLE = True
except ImportError:
    SKOPT_AVAILABLE = False
    print("Warning: scikit-optimize not available. Install with: pip install scikit-optimize")

try:
    import optuna
    from optuna.samplers import TPESampler
    OPTUNA_AVAILABLE = True
except ImportError:
    OPTUNA_AVAILABLE = False
    print("Warning: optuna not available. Install with: pip install optuna")


class BayesianOptimizer:
    """
    Bayesian Hyperparameter Optimizer
    Supports multiple Bayesian optimization libraries.
    Supports K-Fold and Leave-One-Out Cross-Validation.
    Only saves LOOCV models from the best trial.
    """

    def __init__(
        self,
        method: str = 'skopt',
        model_type: str = 'xgboost',
        n_trials: int = 100,
        cv_type: str = 'kfold',
        cv_folds: int = 5,
        random_state: Optional[int] = None,
        n_jobs: int = -1,
        verbose: bool = False,
        save_cv_models: bool = False,
        cv_models_dir: str = 'val_models',
        kind: str = 'OD'
    ):
        """
        Initialize Bayesian Optimizer

        Args:
            method: Optimization method ('skopt', 'optuna')
            model_type: Model type ('xgboost', 'lightgbm', 'random_forest', 'catboost', 'ngboost', 'bart')
            n_trials: Number of optimization iterations
            cv_type: Cross-validation type ('kfold' or 'loocv')
            cv_folds: Number of cross-validation folds (only for kfold)
            random_state: Random seed
            n_jobs: Number of parallel jobs
            verbose: Whether to print detailed info
            save_cv_models: Whether to save CV models (only for LOOCV best trial)
            cv_models_dir: Directory to save CV models
        """
        self.method = method
        self.model_type = model_type
        self.n_trials = n_trials
        self.cv_type = cv_type.lower()
        self.cv_folds = cv_folds
        self.random_state = random_state
        self.n_jobs = n_jobs
        self.verbose = verbose
        self.save_cv_models = save_cv_models
        self.cv_models_dir = cv_models_dir
        self.kind = kind

        # Validate cv_type
        if self.cv_type not in ['kfold', 'loocv']:
            raise ValueError("cv_type must be 'kfold' or 'loocv'")

        # Check availability
        if method == 'skopt' and not SKOPT_AVAILABLE:
            raise ImportError("scikit-optimize not available. Use method='optuna' or install scikit-optimize")
        if method == 'optuna' and not OPTUNA_AVAILABLE:
            raise ImportError("optuna not available. Use method='skopt' or install optuna")

        # Create directory for saving models if needed
        if self.save_cv_models and self.cv_type == 'loocv':
            os.makedirs(self.cv_models_dir, exist_ok=True)
            if self.verbose:
                print(f"CV models will be saved to: {self.cv_models_dir}")

    def _get_cv_splitter(self):
        """Get the appropriate cross-validation splitter"""
        if self.cv_type == 'loocv':
            return LeaveOneOut()
        else:
            return KFold(n_splits=self.cv_folds, shuffle=True, random_state=self.random_state)

    def _save_loocv_models(
        self,
        estimator: BaseEstimator,
        X: np.ndarray,
        y: np.ndarray,
        params: Dict[str, Any]
    ):
        """
        Train and save LOOCV models with the best parameters.
        
        Args:
            estimator: The estimator to use
            X: Training features
            y: Training targets
            params: Best parameters
        """
        print(f"\nSaving LOOCV models with best parameters...")
        cv = LeaveOneOut()
        fold_num = 0
        
        for train_idx, val_idx in cv.split(X):
            X_train_fold, X_val_fold = X[train_idx], X[val_idx]
            y_train_fold, y_val_fold = y[train_idx], y[val_idx]
            
            # Clone and train model
            model = clone(estimator)
            model.set_params(**params)
            model.fit(X_train_fold, y_train_fold)
            # (saving disabled) trained fold model is not persisted per user request
            if self.verbose and fold_num % 10 == 0:
                print(f"  Trained LOOCV model {fold_num+1}/{len(X)} (not saved)")
            
            fold_num += 1
        
        if self.verbose:
            print(f"Successfully trained {fold_num} LOOCV models (not saved)")

    def _cross_validate_simple(
        self,
        estimator: BaseEstimator,
        X: np.ndarray,
        y: np.ndarray,
        cv,
        params: Dict[str, Any]
    ) -> float:
        """
        Perform cross-validation without saving models.
        
        Args:
            estimator: The estimator to validate
            X: Training features
            y: Training targets
            cv: Cross-validation splitter
            params: Current parameters
            
        Returns:
            Mean negative MSE score
        """
        scores = []
        
        for train_idx, val_idx in cv.split(X):
            X_train_fold, X_val_fold = X[train_idx], X[val_idx]
            y_train_fold, y_val_fold = y[train_idx], y[val_idx]
            
            # Clone and train model
            model = clone(estimator)
            model.set_params(**params)
            model.fit(X_train_fold, y_train_fold)
            
            # Predict and score
            y_pred = model.predict(X_val_fold)
            mse = mean_squared_error(y_val_fold, y_pred)
            scores.append(-mse)  # Negative MSE for maximization
        
        return np.mean(scores)

    def _convert_param_dist_to_skopt_space(self, param_dist: Dict[str, Any]) -> List:
        """
        Convert the parameter dict to skopt space.
        """
        space = []
        self.param_names = []
        for param_name, param_distribution in param_dist.items():
            self.param_names.append(param_name)
            if hasattr(param_distribution, 'dist'):
                # Handle scipy.stats distributions
                if hasattr(param_distribution, 'ppf'):
                    if hasattr(param_distribution, 'args') and len(param_distribution.args) >= 2:
                        low, high = param_distribution.args[:2]
                        if param_distribution.dist.name == 'randint':
                            space.append(Integer(int(low), int(high - 1), name=param_name))
                        else:
                            # For uniform distribution: args are (loc, scale), so range is [loc, loc+scale]
                            if param_distribution.dist.name == 'uniform':
                                actual_low = float(low)
                                actual_high = float(low + high)
                                space.append(Real(actual_low, actual_high, name=param_name))
                            else:
                                space.append(Real(float(low), float(high), name=param_name))
                    else:
                        space.append(Real(0.0, 1.0, name=param_name))
                else:
                    space.append(Real(0.0, 1.0, name=param_name))
            elif isinstance(param_distribution, list):
                # Handle categorical params
                space.append(Categorical(param_distribution, name=param_name))
            else:
                space.append(Real(0.0, 1.0, name=param_name))
        return space

    def _convert_param_dist_to_optuna_params(self, param_dist: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert the parameter dict to optuna-style parameter definitions.
        """
        optuna_params = {}
        for param_name, param_distribution in param_dist.items():
            if hasattr(param_distribution, 'dist'):
                # Handle scipy.stats distributions
                if hasattr(param_distribution, 'ppf'):
                    if hasattr(param_distribution, 'args') and len(param_distribution.args) >= 2:
                        low, high = param_distribution.args[:2]
                        if param_distribution.dist.name == 'randint':
                            optuna_params[param_name] = ('int', int(low), int(high-1))
                        elif param_distribution.dist.name == 'uniform':
                            # For uniform distribution: args are (loc, scale), so range is [loc, loc+scale]
                            actual_low = float(low)
                            actual_high = float(low + high)
                            optuna_params[param_name] = ('float', actual_low, actual_high)
                        else:
                            optuna_params[param_name] = ('float', float(low), float(high))
                    else:
                        optuna_params[param_name] = ('float', 0.0, 1.0)
                else:
                    optuna_params[param_name] = ('float', 0.0, 1.0)
            elif isinstance(param_distribution, list):
                optuna_params[param_name] = ('categorical', param_distribution)
            elif hasattr(param_distribution, '__iter__') and not isinstance(param_distribution, str):
                # Numpy-like array
                if hasattr(param_distribution, "dtype") and param_distribution.dtype.kind in ['i']:
                    optuna_params[param_name] = ('int', int(param_distribution.min()), int(param_distribution.max()))
                else:
                    optuna_params[param_name] = ('float', float(param_distribution.min()), float(param_distribution.max()))
            else:
                optuna_params[param_name] = ('float', 0.0, 1.0)
        return optuna_params

    def optimize_with_skopt(
        self,
        estimator: BaseEstimator,
        param_dist: Dict[str, Any],
        X: np.ndarray,
        y: np.ndarray
    ) -> Tuple[Dict[str, Any], float]:
        """
        Use scikit-optimize for Bayesian hyperparameter optimization.
        """
        space = self._convert_param_dist_to_skopt_space(param_dist)
        cv = self._get_cv_splitter()
        
        trial_counter = [0]  # Use list to allow modification in nested function

        @use_named_args(space)
        def objective(**params):
            try:
                trial_counter[0] += 1
                if self.verbose:
                    print(f"\nTrial {trial_counter[0]}/{self.n_trials}: {params}")
                
                # Always use simple CV during optimization
                score = self._cross_validate_simple(estimator, X, y, cv, params)
                
                return -score  # gp_minimize minimizes, we have negative MSE
            except Exception as e:
                if self.verbose:
                    print(f"Error in objective: {e}")
                return 1e10

        result = gp_minimize(
            objective, space, n_calls=self.n_trials,
            random_state=self.random_state, verbose=self.verbose
        )
        best_params = dict(zip(self.param_names, result.x))
        best_score = -result.fun
        
        # Save LOOCV models with best parameters if requested
        if self.save_cv_models and self.cv_type == 'loocv':
            self._save_loocv_models(estimator, X, y, best_params)
        
        return best_params, best_score

    def optimize_with_optuna(
        self,
        estimator: BaseEstimator,
        param_dist: Dict[str, Any],
        X: np.ndarray,
        y: np.ndarray
    ) -> Tuple[Dict[str, Any], float]:
        """
        Use Optuna for Bayesian hyperparameter optimization.
        """
        optuna_params = self._convert_param_dist_to_optuna_params(param_dist)
        cv = self._get_cv_splitter()
        
        trial_counter = [0]

        def objective(trial):
            trial_counter[0] += 1
            params = {}
            for param_name, param_info in optuna_params.items():
                if param_info[0] == 'int':
                    _, low, high = param_info
                    params[param_name] = trial.suggest_int(param_name, low, high)
                elif param_info[0] == 'float':
                    _, low, high = param_info
                    params[param_name] = trial.suggest_float(param_name, low, high)
                elif param_info[0] == 'categorical':
                    _, choices = param_info
                    params[param_name] = trial.suggest_categorical(param_name, choices)
            
            try:
                if self.verbose:
                    print(f"\nTrial {trial_counter[0]}/{self.n_trials}: {params}")
                
                # Always use simple CV during optimization
                score = self._cross_validate_simple(estimator, X, y, cv, params)
                return -score  # Return positive value for minimization
            except Exception as e:
                if self.verbose:
                    print(f"Error in objective: {e}")
                return 1e10

        sampler = TPESampler(seed=self.random_state)
        study = optuna.create_study(direction='minimize', sampler=sampler)
        study.optimize(objective, n_trials=self.n_trials, show_progress_bar=self.verbose)
        
        # Save LOOCV models with best parameters if requested
        if self.save_cv_models and self.cv_type == 'loocv':
            self._save_loocv_models(estimator, X, y, study.best_params)
        
        return study.best_params, -study.best_value

    def optimize(
        self,
        estimator: BaseEstimator,
        param_dist: Dict[str, Any],
        X: np.ndarray,
        y: np.ndarray
    ) -> Tuple[Dict[str, Any], float]:
        """
        Run Bayesian hyperparameter optimization using the configured method.

        Args:
            estimator: Estimator to optimize
            param_dist: Parameter search space
            X: Training features
            y: Training targets

        Returns:
            best_params: Best hyperparameters
            best_score: Best score
        """
        cv_info = f"LOOCV (n={len(X)})" if self.cv_type == 'loocv' else f"K-Fold (k={self.cv_folds})"
        print(f"Starting Bayesian optimization ({self.method}) with {cv_info} for {self.n_trials} trials...")
        
        if self.method == 'skopt':
            return self.optimize_with_skopt(estimator, param_dist, X, y)
        elif self.method == 'optuna':
            return self.optimize_with_optuna(estimator, param_dist, X, y)
        else:
            raise ValueError(f"Unsupported optimization method: {self.method}")


# Note: the BayesianModelTrainer wrapper was removed to keep this module as a pure optimizer.
# Use `create_bayesian_optimizer(...).optimize(estimator, param_dist, X, y)`
# in training scripts to obtain `best_params, best_score`, then fit the final model there.


def create_bayesian_optimizer(
    method: str = 'skopt',
    model_type: str = 'xgboost',
    n_trials: int = 100,
    cv_type: str = 'kfold',
    cv_folds: int = 5,
    random_state: Optional[int] = None,
    verbose: bool = False,
    save_cv_models: bool = False,
    cv_models_dir: str = 'val_models',
    kind: str = 'OD'

) -> BayesianOptimizer:
    """
    Convenience function to create a BayesianOptimizer.

    Args:
        method: Optimization method ('skopt', 'optuna')
        n_trials: Number of optimization trials
        cv_type: Cross-validation type ('kfold' or 'loocv')
        cv_folds: Number of CV folds (only for kfold)
        random_state: Random seed
        verbose: Detailed info
        save_cv_models: Whether to save CV models (only for LOOCV best trial)
        cv_models_dir: Directory to save CV models

    Returns:
        Instance of BayesianOptimizer
    """
    return BayesianOptimizer(
        method=method,
        model_type=model_type,
        n_trials=n_trials,
        cv_type=cv_type,
        cv_folds=cv_folds,
        random_state=random_state,
        verbose=verbose,
        save_cv_models=save_cv_models,
        cv_models_dir=cv_models_dir,
        kind=kind
    )
 