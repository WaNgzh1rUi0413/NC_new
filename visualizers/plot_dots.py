# 8FB4DC蓝 #FFC839黄 #F5867F红  # 70CDBE绿  C2B1D7紫  F58E87红色

import numpy as np
from scipy import stats
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from scipy.optimize import curve_fit
from scipy.interpolate import UnivariateSpline
import matplotlib.gridspec as gridspec
from pathlib import Path

# Bootstrap 配置
BOOTSTRAP_ITERS = 200
BOOTSTRAP_ALPHA = 0.05
BOOTSTRAP_RANDOM_STATE = 42
# 残差加噪 bootstrap 配置
USE_SMOOTHED_RESIDUAL_BOOTSTRAP = True  # 是否使用残差加噪方法
KDE_BANDWIDTH = None  # None 表示使用 Silverman 规则自动计算，也可手动指定数值

# 字体设置
matplotlib.rcParams['font.family'] = 'Calibri'
matplotlib.rcParams['font.serif'] = 'Calibri'
plt.rcParams['axes.labelweight'] = 'bold'
plt.rcParams['axes.titleweight'] = 'bold'

# 数据加载
DATA_FILE = next(Path("./data").glob("*0307.xlsx"))
DF = pd.read_excel(DATA_FILE, sheet_name='Sheet3')
kind = '10OD'
# 可选：auto / linear / exp / exp_saturation / reciprocal / power / poly2 / poly3 / spline / kernel / pysr
fit_kind = 'reciprocal'

# Extra fit_kind choices for long-tailed data:
# log_ols: OLS on log(y + offset_y) ~ log(x + offset_x), then back-transform.
# robust_huber / robust_tukey: robust linear regression with IRLS M-estimators.
# log_robust_*: robust regression in log-log space; usually most useful for long tails.

# auto 会逐个尝试这些候选，并用 K 折交叉验证 RMSE 选择每个特征自己的最佳曲线。
# spline 和 kernel 是无参数/非参数平滑方法，不需要预先指定函数形式。
AUTO_FIT_CANDIDATES = [
    'log_ols',
    'density_balanced_log_ols',
    'quantile_binned_log_ols',
    'log_robust_huber',
    'log_robust_tukey',
    'robust_huber',
    'robust_tukey',
    'linear',
    'poly2',
    'poly3',
    'exp',
    'exp_saturation',
    'reciprocal',
    'power',
    'spline_smooth',
    'spline_flexible',
    'kernel_smooth',
    'kernel_flexible',
]
AUTO_CV_FOLDS = 5

# Variable transformation + OLS. "auto" shifts non-positive data just above zero.
LOG_X_OFFSET = 'auto'
LOG_Y_OFFSET = 'auto'
LOG_EPS = 1e-9

# Density-balanced / quantile-binned fitting.
# These methods reduce the leverage of sparse long-tail x regions.
BINNED_N_BINS = 12
BINNED_STAT = 'median'  # median / mean
BINNED_MIN_COUNT = 3
SHOW_BINNED_POINTS = True

# Quantile regression estimates a conditional quantile instead of the mean.
# Try 0.25 for a lower trend, 0.5 for median trend, 0.75 for an upper trend.
QUANTILE_TAU = 0.5

# Kernel smoother bandwidth multipliers. Larger values make smoother curves.
KERNEL_SMOOTH_BW_FACTOR = 2.0
KERNEL_FLEXIBLE_BW_FACTOR = 1.0

# Robust regression via IRLS M-estimators.
ROBUST_MAX_ITER = 100
ROBUST_TOL = 1e-8
HUBER_T = 1.345
TUKEY_C = 4.685

# SHAP排序文件
SHAP_ORDER_CSV = './output/shap_values_10OD.csv'

shap_order = pd.read_csv(SHAP_ORDER_CSV)
FEATURES = [
    'Average capacity',
    'Average speed limit',
    'Density',
    'Average degree',
]

DISPLAY_NAMES = {
    'Average capacity': 'Road capacity',
    'Average speed limit': 'Speed limit',
}


def display_name(feature):
    return DISPLAY_NAMES.get(feature, feature)

# 配色
PALETTE = ['#8FB4DC', '#FFC839', '#F5867F', '#70CDBE', '#C2B1D7', '#F58E87']


def compute_metrics(y_true, y_pred):
    mae = np.mean(np.abs(y_true - y_pred))
    rmse = np.sqrt(np.mean((y_true - y_pred) ** 2))
    mape = np.mean(np.abs((y_true - y_pred) / y_true))
    ss_res = np.sum((y_true - y_pred) ** 2)
    ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
    r2 = 1 - ss_res / ss_tot
    r_value = np.sqrt(r2) if r2 >= 0 else -np.sqrt(-r2)
    return r2, r_value, mae, rmse, mape


def smoothed_residual_bootstrap(x, residuals, predict_func, n_samples=None, random_state=None):
    """
    残差加噪 bootstrap：对残差加连续噪声（使用核密度估计）生成伪样本
    
    参数:
        x: 原始 x 数据
        residuals: 残差数组
        predict_func: 预测函数，接受 x 数据，返回预测值（可以是函数或模型对象）
        n_samples: 每个 bootstrap 样本的大小（默认与原始数据相同）
        random_state: 随机种子
    
    返回:
        x_boot, y_boot: bootstrap 样本
    """
    from scipy.stats import gaussian_kde
    
    if n_samples is None:
        n_samples = len(x)
    
    rng = np.random.default_rng(random_state)
    
    # 计算核带宽（Silverman 规则或使用指定值）
    if KDE_BANDWIDTH is None:
        # Silverman 规则: h = 0.9 * min(std, IQR/1.34) * n^(-1/5)
        std_res = np.std(residuals, ddof=1)
        iqr_res = np.percentile(residuals, 75) - np.percentile(residuals, 25)
        h_silverman = 0.9 * min(std_res, iqr_res / 1.34) * (len(residuals) ** (-1/5))
        bandwidth = h_silverman
    else:
        bandwidth = KDE_BANDWIDTH
    
    # 使用核密度估计拟合残差分布
    try:
        kde = gaussian_kde(residuals, bw_method=bandwidth)
        # 从 KDE 中采样生成加噪的残差
        smoothed_residuals = kde.resample(n_samples, seed=random_state).flatten()
    except Exception:
        # 如果 KDE 失败，回退到正态分布加噪
        std_res = np.std(residuals, ddof=1)
        smoothed_residuals = rng.normal(0, std_res, n_samples)
    
    # 对 x 进行重采样
    idx = rng.integers(0, len(x), n_samples)
    x_boot = x[idx]
    
    # 计算对应的拟合值
    if callable(predict_func):
        y_fit_boot = predict_func(x_boot)
    else:
        # 如果是模型对象，尝试调用 predict 方法
        y_fit_boot = predict_func.predict(x_boot.reshape(-1, 1) if len(x_boot.shape) == 1 else x_boot)
    
    # 生成 bootstrap 样本：y_boot = y_fit + smoothed_residuals
    y_boot = y_fit_boot + smoothed_residuals
    
    return x_boot, y_boot


def fit_linear(x, y):
    slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
    fit_line = slope * x + intercept
    x_sorted = np.sort(x)
    y_fit_sorted = slope * x_sorted + intercept
    n = len(x)
    tval = stats.t.ppf(1 - 0.05 / 2, n - 2)
    s_err = np.sqrt(np.sum((y - fit_line) ** 2) / (n - 2))
    x_mean = np.mean(x)
    conf = tval * s_err * np.sqrt(1 / n + (x_sorted - x_mean) ** 2 / np.sum((x - x_mean) ** 2))
    y_lower = y_fit_sorted - conf
    y_upper = y_fit_sorted + conf
    r2, _, mae, rmse, mape = compute_metrics(y, fit_line)
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, f'y={slope:.6f}x+{intercept:.8f}'


def fit_exp(x, y):
    x_mean = np.mean(x)
    x_centered = x - x_mean

    def safe_exp_func(x_in, a, b):
        bx = np.clip(b * x_in, -50, 50)
        return a * np.exp(bx)

    popt, pcov = curve_fit(
        safe_exp_func, x_centered, y,
        p0=[1, 0.001],
        bounds=([0, -1], [np.inf, 1])
    )
    fit_line = safe_exp_func(x_centered, *popt)
    residuals = y - fit_line
    dof = len(x) - len(popt)
    tval = stats.t.ppf(1.0 - 0.05 / 2., dof)

    def conf_interval(x_vals, func, params, cov, t):
        x_shifted = x_vals - x_mean
        y_fit = func(x_shifted, *params)
        bx = np.clip(params[1] * x_shifted, -50, 50)
        grad_a = np.exp(bx)
        grad_b = params[0] * x_shifted * np.exp(bx)
        gradient = np.vstack((grad_a, grad_b)).T
        sigma = np.sqrt(np.sum(gradient @ cov * gradient, axis=1))
        y_lower_local = y_fit - t * sigma
        y_upper_local = y_fit + t * sigma
        return y_lower_local, y_upper_local

    x_sorted = np.sort(x)
    y_fit_sorted = safe_exp_func(x_sorted - x_mean, *popt)
    y_lower, y_upper = conf_interval(x_sorted, safe_exp_func, popt, pcov, tval)
    r2, r_value, mae, rmse, mape = compute_metrics(y, fit_line)
    label = r'$y = {:.6f} \cdot e^{{ {:.6f} (x - {:.2f}) }}$'.format(popt[0], popt[1], x_mean)
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def fit_exp_saturation(x, y):
    # y = a * (1 - exp(-b * (x - x0))) + c, with x0 as shift (optional)
    x0_init = np.min(x)
    y0 = np.min(y)
    ymax = np.max(y)
    p0 = [ymax - y0, 0.01, x0_init, y0]
    bounds = ([0, 0, np.min(x) - abs(np.min(x)), -np.inf],
              [np.inf, np.inf, np.max(x) + abs(np.max(x)), np.inf])

    def exp_sat_func(x_in, a, b, x0, c):
        bx = np.clip(b * (x_in - x0), -60, 60)
        return a * (1 - np.exp(-bx)) + c

    popt, pcov = curve_fit(exp_sat_func, x, y, p0=p0, bounds=bounds, maxfev=20000)
    fit_line = exp_sat_func(x, *popt)
    residuals = y - fit_line
    dof = len(x) - len(popt)
    tval = stats.t.ppf(1.0 - BOOTSTRAP_ALPHA / 2., dof)

    def conf_interval(x_vals, func, params, cov, t):
        """基于协方差矩阵的平滑置信区间（与线性拟合方法一致）"""
        bx = np.clip(params[1] * (x_vals - params[2]), -60, 60)
        exp_term = np.exp(-bx)
        grad_a = 1 - exp_term
        grad_b = params[0] * (x_vals - params[2]) * exp_term
        # d/dx0 [a * (1 - exp(-b*(x - x0)))] = -a * b * exp(-b*(x - x0))
        grad_x0 = -params[0] * params[1] * exp_term
        grad_c = np.ones_like(x_vals)
        gradient = np.vstack((grad_a, grad_b, grad_x0, grad_c)).T
        sigma = np.sqrt(np.sum(gradient @ cov * gradient, axis=1))
        y_fit = func(x_vals, *params)
        y_lower_local = y_fit - t * sigma
        y_upper_local = y_fit + t * sigma
        return y_lower_local, y_upper_local

    x_sorted = np.sort(x)
    y_fit_sorted = exp_sat_func(x_sorted, *popt)

    # Bootstrap 区间（重新拟合，开销较大，可调整 BOOTSTRAP_ITERS）
    y_lower, y_upper = None, None
    if BOOTSTRAP_ITERS > 0:
        rng = np.random.default_rng(BOOTSTRAP_RANDOM_STATE)
        boot_preds = []
        for i in range(BOOTSTRAP_ITERS):
            if USE_SMOOTHED_RESIDUAL_BOOTSTRAP:
                # 残差加噪 bootstrap：使用核密度估计生成连续噪声
                xb, yb = smoothed_residual_bootstrap(
                    x, residuals, 
                    lambda x_vals: exp_sat_func(x_vals, *popt),
                    n_samples=len(x), random_state=BOOTSTRAP_RANDOM_STATE + i
                )
            else:
                # 传统 bootstrap：直接重采样
                idx = rng.integers(0, len(x), len(x))
                xb, yb = x[idx], y[idx]
            
            # 针对每个重采样批次重新设置初值与边界
            xb_min, xb_max = np.min(xb), np.max(xb)
            yb_min, yb_max = np.min(yb), np.max(yb)
            p0_boot = [yb_max - yb_min, 0.01, xb_min, yb_min]
            bounds_boot = ([0, 0, xb_min - abs(xb_min), -np.inf],
                           [np.inf, np.inf, xb_max + abs(xb_max), np.inf])
            try:
                popt_b, _ = curve_fit(exp_sat_func, xb, yb, p0=p0_boot, bounds=bounds_boot, maxfev=20000)
                boot_preds.append(exp_sat_func(x_sorted, *popt_b))
            except Exception:
                continue
        if boot_preds:
            boot_preds = np.vstack(boot_preds)
            lower_q = 100 * BOOTSTRAP_ALPHA / 2
            upper_q = 100 * (1 - BOOTSTRAP_ALPHA / 2)
            y_lower = np.percentile(boot_preds, lower_q, axis=0)
            y_upper = np.percentile(boot_preds, upper_q, axis=0)

    # 若 bootstrap 未生成有效结果，退回协方差方法
    if y_lower is None or y_upper is None:
        y_lower, y_upper = conf_interval(x_sorted, exp_sat_func, popt, pcov, tval)

    r2, r_value, mae, rmse, mape = compute_metrics(y, fit_line)
    label = r'$y = {:.3f} (1 - e^{{-{:.3f} (x - {:.3f})}}) + {:.3f}$'.format(*popt)
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def fit_reciprocal(x, y):
    """
    反比例函数拟合：y = a + b / x

    注意：当 x 中包含 0 时，该模型会数值不稳定，因此会跳过 x=0 的点。
    """

    # 过滤掉 x == 0 的点以避免除零
    mask = x != 0
    if not np.any(mask):
        raise ValueError("x 全为 0，无法进行反比例拟合（y = a + b/x）")

    x_use = x[mask]
    y_use = y[mask]

    def recip_func(x_in, a, b):
        return a + b / x_in

    # 给一个相对稳健的初始值
    a0 = np.mean(y_use)
    b0 = 0.0

    popt, pcov = curve_fit(
        recip_func,
        x_use,
        y_use,
        p0=[a0, b0],
        maxfev=20000,
    )

    # 拟合值与残差
    fit_line = recip_func(x_use, *popt)
    residuals = y_use - fit_line
    dof = len(x_use) - len(popt)
    if dof <= 0:
        raise RuntimeError("数据点过少，无法计算反比例拟合的置信区间")

    tval = stats.t.ppf(1.0 - 0.05 / 2., dof)

    def conf_interval(x_vals, func, params, cov, t):
        """利用协方差矩阵计算平滑置信区间"""
        y_fit = func(x_vals, *params)
        # 对参数 a, b 的偏导数：
        # d/da (a + b/x) = 1
        # d/db (a + b/x) = 1/x
        grad_a = np.ones_like(x_vals)
        grad_b = 1.0 / x_vals
        gradient = np.vstack((grad_a, grad_b)).T
        sigma = np.sqrt(np.sum(gradient @ cov * gradient, axis=1))
        y_lower_local = y_fit - t * sigma
        y_upper_local = y_fit + t * sigma
        return y_lower_local, y_upper_local

    # 在完整 x 上画曲线（同样去掉 0）
    x_sorted = np.sort(x_use)
    y_fit_sorted = recip_func(x_sorted, *popt)
    y_lower, y_upper = conf_interval(x_sorted, recip_func, popt, pcov, tval)

    # 评价指标仍然基于原始数据（忽略 x=0 的点）
    r2, _, mae, rmse, mape = compute_metrics(y_use, fit_line)
    label = r'$y = {:.3f} + \dfrac{{{:.3f}}}{{x}}$'.format(*popt)
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def fit_power(x, y):
    """
    幂函数拟合：y = a + b * x^c

    - 当 c ≈ -1 时，类似反比例函数；
    - c 也可以拟合成 -2、-0.5 等任意实数指数。

    注意：需要 x > 0 才能稳定处理 x^c（尤其是 c 非整数时）。
    """
    # 仅保留 x > 0 的样本
    mask = x > 0
    if not np.any(mask):
        raise ValueError("x 全为非正数，无法进行幂函数拟合（y = a + b * x^c，需要 x > 0）")

    x_use = x[mask]
    y_use = y[mask]

    def power_func(x_in, a, b, c):
        # 为了数值稳定，对 x_in 做一个轻微裁剪，避免 0 和过小的值
        x_safe = np.clip(x_in, 1e-8, None)
        return a + b * np.exp(np.clip(c * np.log(x_safe), -60, 60))

    # 初始值：a 取均值，b 取 1，c 取 -1（类似反比例），通常较稳健
    a0 = np.mean(y_use)
    b0 = 1.0
    c0 = -1.0

    popt, pcov = curve_fit(
        power_func,
        x_use,
        y_use,
        p0=[a0, b0, c0],
        maxfev=20000,
    )

    # 拟合值与残差
    fit_line = power_func(x_use, *popt)
    residuals = y_use - fit_line
    dof = len(x_use) - len(popt)
    if dof <= 0:
        raise RuntimeError("数据点过少，无法计算幂函数拟合的置信区间")

    tval = stats.t.ppf(1.0 - 0.05 / 2., dof)

    def conf_interval(x_vals, func, params, cov, t):
        """利用协方差矩阵计算平滑置信区间"""
        x_safe = np.clip(x_vals, 1e-8, None)
        a, b, c = params
        y_fit = func(x_safe, a, b, c)

        # 对参数 a, b, c 的偏导：
        # d/da (a + b*x^c) = 1
        # d/db (a + b*x^c) = x^c
        # d/dc (a + b*x^c) = b*x^c*ln(x)
        x_pow_c = np.exp(np.clip(c * np.log(x_safe), -60, 60))
        grad_a = np.ones_like(x_safe)
        grad_b = x_pow_c
        grad_c = b * x_pow_c * np.log(x_safe)
        gradient = np.vstack((grad_a, grad_b, grad_c)).T

        sigma = np.sqrt(np.sum(gradient @ cov * gradient, axis=1))
        y_lower_local = y_fit - t * sigma
        y_upper_local = y_fit + t * sigma
        return y_lower_local, y_upper_local

    # 在使用的 x 上画曲线
    x_sorted = np.sort(x_use)
    y_fit_sorted = power_func(x_sorted, *popt)
    y_lower, y_upper = conf_interval(x_sorted, power_func, popt, pcov, tval)

    # 评价指标基于 x>0 的子集
    r2, _, mae, rmse, mape = compute_metrics(y_use, fit_line)

    label = r'$y = {:.3f} + {:.3f} \cdot x^{{{:.3f}}}$'.format(*popt)
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def _clean_xy(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    mask = np.isfinite(x) & np.isfinite(y)
    return x[mask], y[mask]


def _safe_mape(y_true, y_pred):
    denom = np.where(np.abs(y_true) < 1e-12, np.nan, y_true)
    value = np.nanmean(np.abs((y_true - y_pred) / denom))
    return value if np.isfinite(value) else np.nan


def _mean_by_unique_x(x, y):
    order = np.argsort(x)
    x_sorted = x[order]
    y_sorted = y[order]
    unique_x, inverse = np.unique(x_sorted, return_inverse=True)
    y_mean = np.zeros_like(unique_x, dtype=float)
    counts = np.zeros_like(unique_x, dtype=float)
    for idx, group in enumerate(inverse):
        y_mean[group] += y_sorted[idx]
        counts[group] += 1
    y_mean /= np.maximum(counts, 1)
    return unique_x, y_mean


def _constant_interval(y_fit, residuals, alpha=BOOTSTRAP_ALPHA):
    if len(residuals) <= 2:
        return y_fit, y_fit
    sigma = np.std(residuals, ddof=1)
    z = stats.norm.ppf(1 - alpha / 2)
    return y_fit - z * sigma, y_fit + z * sigma


def _resolve_log_offset(values, offset, eps=LOG_EPS):
    values = np.asarray(values, dtype=float)
    if offset == 'auto':
        min_value = np.min(values)
        return max(0.0, -min_value + eps)
    return float(offset)


def _linear_confidence_band(x_design, params, cov, dof, alpha=BOOTSTRAP_ALPHA):
    y_fit = x_design @ params
    if dof <= 0:
        return y_fit, y_fit, y_fit
    tval = stats.t.ppf(1.0 - alpha / 2.0, dof)
    var = np.sum((x_design @ cov) * x_design, axis=1)
    se = np.sqrt(np.maximum(var, 0.0))
    return y_fit, y_fit - tval * se, y_fit + tval * se


def _fit_quantile_regression_core(x, y, tau=QUANTILE_TAU):
    from scipy.optimize import linprog

    x, y = _clean_xy(x, y)
    if len(x) < 5:
        raise ValueError("not enough finite points")
    tau = float(tau)
    if not 0 < tau < 1:
        raise ValueError("QUANTILE_TAU must be between 0 and 1")

    x_mean = np.mean(x)
    x_scale = np.std(x, ddof=1)
    if not np.isfinite(x_scale) or x_scale <= 1e-12:
        x_scale = 1.0
    xs = (x - x_mean) / x_scale
    design = np.column_stack([np.ones_like(xs), xs])
    n, p = design.shape

    # y - X beta = u - v; minimize tau*u + (1-tau)*v.
    c = np.r_[np.zeros(p), tau * np.ones(n), (1 - tau) * np.ones(n)]
    a_eq = np.hstack([design, np.eye(n), -np.eye(n)])
    bounds = [(None, None)] * p + [(0, None)] * (2 * n)
    result = linprog(c, A_eq=a_eq, b_eq=y, bounds=bounds, method='highs')
    if not result.success:
        raise RuntimeError(f"quantile regression failed: {result.message}")

    params_scaled = result.x[:p]
    intercept = params_scaled[0] - params_scaled[1] * x_mean / x_scale
    slope = params_scaled[1] / x_scale
    params = np.array([intercept, slope])

    def predict(x_new):
        x_new = np.asarray(x_new, dtype=float)
        return params[0] + params[1] * x_new

    return x, y, params, predict


def _fit_log_ols_core(x, y):
    x, y = _clean_xy(x, y)
    x_offset = _resolve_log_offset(x, LOG_X_OFFSET)
    y_offset = _resolve_log_offset(y, LOG_Y_OFFSET)
    x_shifted = x + x_offset
    y_shifted = y + y_offset
    mask = (x_shifted > 0) & (y_shifted > 0)
    if mask.sum() < 5:
        raise ValueError("too few positive points after log offsets")

    x_use = x[mask]
    y_use = y[mask]
    log_x = np.log(x_use + x_offset)
    log_y = np.log(y_use + y_offset)
    design = np.column_stack([np.ones_like(log_x), log_x])
    params = np.linalg.lstsq(design, log_y, rcond=None)[0]
    residuals = log_y - design @ params
    dof = len(log_y) - design.shape[1]
    mse = np.sum(residuals ** 2) / max(dof, 1)
    cov = mse * np.linalg.pinv(design.T @ design)

    def predict(x_new):
        x_new = np.asarray(x_new, dtype=float)
        shifted = x_new + x_offset
        out = np.full_like(x_new, np.nan, dtype=float)
        valid = shifted > 0
        if np.any(valid):
            log_pred = params[0] + params[1] * np.log(shifted[valid])
            out[valid] = np.exp(log_pred) - y_offset
        return out

    return x_use, y_use, params, cov, dof, x_offset, y_offset, predict


def _quantile_bins(x, n_bins=BINNED_N_BINS):
    x = np.asarray(x, dtype=float)
    n_bins = max(2, min(int(n_bins), len(np.unique(x))))
    quantiles = np.linspace(0, 1, n_bins + 1)
    edges = np.quantile(x, quantiles)
    edges = np.unique(edges)
    if len(edges) < 3:
        edges = np.linspace(np.min(x), np.max(x), min(n_bins, len(x)) + 1)
        edges = np.unique(edges)
    if len(edges) < 3:
        raise ValueError("too few unique x values for quantile bins")
    bin_ids = np.digitize(x, edges[1:-1], right=True)
    return bin_ids, len(edges) - 1


def _weighted_log_ols_core(x, y, weights=None):
    x, y = _clean_xy(x, y)
    x_offset = _resolve_log_offset(x, LOG_X_OFFSET)
    y_offset = _resolve_log_offset(y, LOG_Y_OFFSET)
    x_shifted = x + x_offset
    y_shifted = y + y_offset
    mask = (x_shifted > 0) & (y_shifted > 0)
    if weights is None:
        weights = np.ones_like(x, dtype=float)
    else:
        weights = np.asarray(weights, dtype=float)
    mask &= np.isfinite(weights) & (weights > 0)
    if mask.sum() < 5:
        raise ValueError("too few positive weighted points")

    x_use = x[mask]
    y_use = y[mask]
    weights_use = weights[mask]
    log_x = np.log(x_use + x_offset)
    log_y = np.log(y_use + y_offset)
    design = np.column_stack([np.ones_like(log_x), log_x])
    sqrt_w = np.sqrt(weights_use)
    weighted_design = design * sqrt_w[:, None]
    weighted_y = log_y * sqrt_w
    params = np.linalg.lstsq(weighted_design, weighted_y, rcond=None)[0]
    residuals = log_y - design @ params
    dof = len(log_y) - design.shape[1]
    sigma2 = np.sum(weights_use * residuals ** 2) / max(dof, 1)
    cov = sigma2 * np.linalg.pinv(design.T @ (weights_use[:, None] * design))

    def predict(x_new):
        x_new = np.asarray(x_new, dtype=float)
        shifted = x_new + x_offset
        out = np.full_like(x_new, np.nan, dtype=float)
        valid = shifted > 0
        if np.any(valid):
            log_pred = params[0] + params[1] * np.log(shifted[valid])
            out[valid] = np.exp(log_pred) - y_offset
        return out

    return x_use, y_use, params, cov, dof, x_offset, y_offset, weights_use, predict


def _fit_density_balanced_log_ols_core(x, y):
    x, y = _clean_xy(x, y)
    bin_ids, n_bins = _quantile_bins(x)
    counts = np.bincount(bin_ids, minlength=n_bins).astype(float)
    weights = 1.0 / np.maximum(counts[bin_ids], 1.0)
    weights *= len(weights) / np.sum(weights)
    return _weighted_log_ols_core(x, y, weights)


def _fit_quantile_binned_log_ols_core(x, y):
    x, y = _clean_xy(x, y)
    bin_ids, n_bins = _quantile_bins(x)
    bx, by, bw, bc = [], [], [], []
    for bin_id in range(n_bins):
        mask = bin_ids == bin_id
        count = int(mask.sum())
        if count < BINNED_MIN_COUNT:
            continue
        if BINNED_STAT == 'mean':
            bx.append(float(np.mean(x[mask])))
            by.append(float(np.mean(y[mask])))
        else:
            bx.append(float(np.median(x[mask])))
            by.append(float(np.median(y[mask])))
        bw.append(float(count))
        bc.append(count)
    if len(bx) < 5:
        raise ValueError("too few populated quantile bins")
    bx = np.asarray(bx, dtype=float)
    by = np.asarray(by, dtype=float)
    # Each populated bin gets equal influence; within-bin counts are kept for reporting only.
    weights = np.ones_like(bx, dtype=float)
    core = _weighted_log_ols_core(bx, by, weights)
    return (*core, np.asarray(bc, dtype=int))


def _fit_log_robust_core(x, y, loss):
    x, y = _clean_xy(x, y)
    x_offset = _resolve_log_offset(x, LOG_X_OFFSET)
    y_offset = _resolve_log_offset(y, LOG_Y_OFFSET)
    x_shifted = x + x_offset
    y_shifted = y + y_offset
    mask = (x_shifted > 0) & (y_shifted > 0)
    if mask.sum() < 5:
        raise ValueError("too few positive points after log offsets")

    x_use = x[mask]
    y_use = y[mask]
    log_x = np.log(x_use + x_offset)
    log_y = np.log(y_use + y_offset)
    _, _, params, cov, dof, weights, log_predict = _fit_robust_linear_core(log_x, log_y, loss)

    def predict(x_new):
        x_new = np.asarray(x_new, dtype=float)
        shifted = x_new + x_offset
        out = np.full_like(x_new, np.nan, dtype=float)
        valid = shifted > 0
        if np.any(valid):
            log_pred = log_predict(np.log(shifted[valid]))
            out[valid] = np.exp(log_pred) - y_offset
        return out

    return x_use, y_use, params, cov, dof, x_offset, y_offset, weights, predict


def _robust_weights(u, loss):
    abs_u = np.abs(u)
    if loss == 'huber':
        weights = np.ones_like(abs_u)
        mask = abs_u > HUBER_T
        weights[mask] = HUBER_T / np.maximum(abs_u[mask], 1e-12)
        return weights
    if loss == 'tukey':
        weights = np.zeros_like(abs_u)
        mask = abs_u < TUKEY_C
        ratio = u[mask] / TUKEY_C
        weights[mask] = (1 - ratio ** 2) ** 2
        return weights
    raise ValueError(f"Unknown robust loss: {loss}")


def _fit_robust_linear_core(x, y, loss):
    x, y = _clean_xy(x, y)
    if len(x) < 5:
        raise ValueError("not enough finite points")
    design = np.column_stack([np.ones_like(x), x])
    params = np.linalg.lstsq(design, y, rcond=None)[0]

    for _ in range(ROBUST_MAX_ITER):
        residuals = y - design @ params
        scale = np.median(np.abs(residuals - np.median(residuals))) / 0.6745
        if not np.isfinite(scale) or scale <= 1e-12:
            scale = np.std(residuals, ddof=1)
        if not np.isfinite(scale) or scale <= 1e-12:
            break
        weights = _robust_weights(residuals / scale, loss)
        weights = np.maximum(weights, 1e-8)
        weighted_design = design * np.sqrt(weights)[:, None]
        weighted_y = y * np.sqrt(weights)
        next_params = np.linalg.lstsq(weighted_design, weighted_y, rcond=None)[0]
        if np.linalg.norm(next_params - params) <= ROBUST_TOL * (1 + np.linalg.norm(params)):
            params = next_params
            break
        params = next_params

    residuals = y - design @ params
    scale = np.median(np.abs(residuals - np.median(residuals))) / 0.6745
    if not np.isfinite(scale) or scale <= 1e-12:
        scale = np.std(residuals, ddof=1)
    weights = _robust_weights(residuals / max(scale, 1e-12), loss)
    weights = np.maximum(weights, 1e-8)
    xtwx = design.T @ (weights[:, None] * design)
    dof = len(y) - design.shape[1]
    sigma2 = np.sum(weights * residuals ** 2) / max(dof, 1)
    cov = sigma2 * np.linalg.pinv(xtwx)

    def predict(x_new):
        x_new = np.asarray(x_new, dtype=float)
        return params[0] + params[1] * x_new

    return x, y, params, cov, dof, weights, predict


def _kernel_predict(x_train, y_train, x_pred, bandwidth):
    x_train = np.asarray(x_train, dtype=float)
    y_train = np.asarray(y_train, dtype=float)
    x_pred = np.asarray(x_pred, dtype=float)
    bandwidth = max(float(bandwidth), 1e-12)
    dist = (x_pred[:, None] - x_train[None, :]) / bandwidth
    weights = np.exp(-0.5 * dist ** 2)
    weight_sum = weights.sum(axis=1)
    pred = np.empty_like(x_pred, dtype=float)
    ok = weight_sum > 1e-12
    pred[ok] = (weights[ok] @ y_train) / weight_sum[ok]
    if np.any(~ok):
        nearest = np.argmin(np.abs(x_pred[~ok, None] - x_train[None, :]), axis=1)
        pred[~ok] = y_train[nearest]
    return pred


def _build_auto_predictor(candidate, x_train, y_train):
    x_train, y_train = _clean_xy(x_train, y_train)
    if len(x_train) < 5:
        raise ValueError("not enough finite points")

    if candidate == 'log_ols':
        _, _, params, _, _, x_offset, y_offset, predict = _fit_log_ols_core(x_train, y_train)
        return predict, f'log-log OLS beta={params[1]:.3f}'

    if candidate == 'density_balanced_log_ols':
        _, _, params, _, _, _, _, _, predict = _fit_density_balanced_log_ols_core(x_train, y_train)
        return predict, f'density-balanced beta={params[1]:.3f}'

    if candidate == 'quantile_binned_log_ols':
        *core, bin_counts = _fit_quantile_binned_log_ols_core(x_train, y_train)
        params = core[2]
        predict = core[8]
        return predict, f'quantile-binned beta={params[1]:.3f}'

    if candidate == 'log_robust_huber':
        _, _, params, _, _, _, _, _, predict = _fit_log_robust_core(x_train, y_train, 'huber')
        return predict, f'log Huber beta={params[1]:.3f}'

    if candidate == 'log_robust_tukey':
        _, _, params, _, _, _, _, _, predict = _fit_log_robust_core(x_train, y_train, 'tukey')
        return predict, f'log Tukey beta={params[1]:.3f}'

    if candidate == 'robust_huber':
        _, _, params, _, _, _, predict = _fit_robust_linear_core(x_train, y_train, 'huber')
        return predict, f'Huber robust y={params[1]:.3g}x+{params[0]:.3g}'

    if candidate == 'robust_tukey':
        _, _, params, _, _, _, predict = _fit_robust_linear_core(x_train, y_train, 'tukey')
        return predict, f'Tukey robust y={params[1]:.3g}x+{params[0]:.3g}'

    if candidate == 'linear':
        coef = np.polyfit(x_train, y_train, deg=1)
        return lambda x_new: np.polyval(coef, x_new), 'linear'

    if candidate == 'poly2':
        coef = np.polyfit(x_train, y_train, deg=2)
        return lambda x_new: np.polyval(coef, x_new), 'quadratic'

    if candidate == 'poly3':
        coef = np.polyfit(x_train, y_train, deg=3)
        return lambda x_new: np.polyval(coef, x_new), 'cubic'

    if candidate == 'exp':
        x_mean = np.mean(x_train)

        def exp_func(x_in, a, b):
            return a * np.exp(np.clip(b * (x_in - x_mean), -50, 50))

        popt, _ = curve_fit(
            exp_func, x_train, y_train, p0=[max(np.mean(y_train), 1e-6), 0.001],
            bounds=([0, -1], [np.inf, 1]), maxfev=20000
        )
        return lambda x_new: exp_func(np.asarray(x_new), *popt), 'exponential'

    if candidate == 'exp_saturation':
        x0_init = np.min(x_train)
        y0 = np.min(y_train)
        ymax = np.max(y_train)
        p0 = [max(ymax - y0, 1e-6), 0.01, x0_init, y0]
        bounds = ([0, 0, np.min(x_train) - abs(np.min(x_train)), -np.inf],
                  [np.inf, np.inf, np.max(x_train) + abs(np.max(x_train)), np.inf])

        def exp_sat_func(x_in, a, b, x0, c):
            return a * (1 - np.exp(-np.clip(b * (x_in - x0), -60, 60))) + c

        popt, _ = curve_fit(exp_sat_func, x_train, y_train, p0=p0, bounds=bounds, maxfev=20000)
        return lambda x_new: exp_sat_func(np.asarray(x_new), *popt), 'exp saturation'

    if candidate == 'reciprocal':
        mask = np.abs(x_train) > 1e-12
        if mask.sum() < 5:
            raise ValueError("too few non-zero x values")
        x_use = x_train[mask]
        y_use = y_train[mask]

        def recip_func(x_in, a, b):
            return a + b / x_in

        popt, _ = curve_fit(recip_func, x_use, y_use, p0=[np.mean(y_use), 0.0], maxfev=20000)

        def predict(x_new):
            x_new = np.asarray(x_new, dtype=float)
            out = np.full_like(x_new, np.nan, dtype=float)
            valid = np.abs(x_new) > 1e-12
            out[valid] = recip_func(x_new[valid], *popt)
            return out

        return predict, 'reciprocal'

    if candidate == 'power':
        mask = x_train > 0
        if mask.sum() < 5:
            raise ValueError("too few positive x values")
        x_use = x_train[mask]
        y_use = y_train[mask]

        def power_func(x_in, a, b, c):
            x_safe = np.clip(x_in, 1e-8, None)
            return a + b * np.exp(np.clip(c * np.log(x_safe), -60, 60))

        popt, _ = curve_fit(power_func, x_use, y_use, p0=[np.mean(y_use), 1.0, -1.0], maxfev=20000)

        def predict(x_new):
            x_new = np.asarray(x_new, dtype=float)
            out = np.full_like(x_new, np.nan, dtype=float)
            valid = x_new > 0
            out[valid] = power_func(x_new[valid], *popt)
            return out

        return predict, 'power'

    if candidate.startswith('spline'):
        unique_x, y_mean = _mean_by_unique_x(x_train, y_train)
        if len(unique_x) < 5:
            raise ValueError("too few unique x values")
        factor = 1.0 if candidate == 'spline_smooth' else 0.2
        smooth = factor * len(unique_x) * np.var(y_mean)
        spline = UnivariateSpline(unique_x, y_mean, s=smooth)
        label = 'smoothing spline' if candidate == 'spline_smooth' else 'flexible spline'
        return lambda x_new: spline(np.asarray(x_new)), label

    if candidate.startswith('kernel'):
        x_std = np.std(x_train, ddof=1)
        factor = KERNEL_SMOOTH_BW_FACTOR if candidate == 'kernel_smooth' else KERNEL_FLEXIBLE_BW_FACTOR
        bandwidth = factor * 1.06 * x_std * (len(x_train) ** (-1 / 5))
        if not np.isfinite(bandwidth) or bandwidth <= 0:
            bandwidth = max((np.max(x_train) - np.min(x_train)) / 20, 1e-6)
        label = 'kernel smooth' if candidate == 'kernel_smooth' else 'flexible kernel'
        return lambda x_new: _kernel_predict(x_train, y_train, np.asarray(x_new), bandwidth), label

    raise ValueError(f"Unknown candidate: {candidate}")


def _cv_rmse(candidate, x, y, folds=AUTO_CV_FOLDS, random_state=BOOTSTRAP_RANDOM_STATE):
    x, y = _clean_xy(x, y)
    n = len(x)
    folds = max(2, min(folds, n))
    rng = np.random.default_rng(random_state)
    indices = rng.permutation(n)
    fold_indices = np.array_split(indices, folds)
    y_true_all = []
    y_pred_all = []

    for valid_idx in fold_indices:
        train_idx = np.setdiff1d(indices, valid_idx, assume_unique=True)
        predict, _ = _build_auto_predictor(candidate, x[train_idx], y[train_idx])
        pred = predict(x[valid_idx])
        ok = np.isfinite(pred)
        if np.any(ok):
            y_true_all.append(y[valid_idx][ok])
            y_pred_all.append(pred[ok])

    if not y_true_all:
        raise ValueError("no finite CV predictions")
    y_true_all = np.concatenate(y_true_all)
    y_pred_all = np.concatenate(y_pred_all)
    if len(y_true_all) < max(5, int(0.7 * n)):
        raise ValueError("too many invalid CV predictions")
    return np.sqrt(np.mean((y_true_all - y_pred_all) ** 2))


def fit_poly(x, y, degree):
    x, y = _clean_xy(x, y)
    coef = np.polyfit(x, y, deg=degree)
    predict = lambda x_new: np.polyval(coef, x_new)
    x_sorted = np.linspace(np.min(x), np.max(x), 300)
    y_fit_sorted = predict(x_sorted)
    y_pred = predict(x)
    residuals = y - y_pred
    y_lower, y_upper = _constant_interval(y_fit_sorted, residuals)
    r2, _, mae, rmse, _ = compute_metrics(y, y_pred)
    mape = _safe_mape(y, y_pred)
    label = f'poly{degree}'
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def fit_auto_nonparametric(x, y, candidate):
    x, y = _clean_xy(x, y)
    predict, label = _build_auto_predictor(candidate, x, y)
    x_sorted = np.linspace(np.min(x), np.max(x), 300)
    y_fit_sorted = predict(x_sorted)
    y_pred = predict(x)
    ok = np.isfinite(y_pred)
    r2, _, mae, rmse, _ = compute_metrics(y[ok], y_pred[ok])
    mape = _safe_mape(y[ok], y_pred[ok])

    y_lower, y_upper = None, None
    if BOOTSTRAP_ITERS > 0:
        rng = np.random.default_rng(BOOTSTRAP_RANDOM_STATE)
        boot_preds = []
        for _ in range(BOOTSTRAP_ITERS):
            idx = rng.integers(0, len(x), len(x))
            try:
                boot_predict, _ = _build_auto_predictor(candidate, x[idx], y[idx])
                boot_pred = boot_predict(x_sorted)
                if np.all(np.isfinite(boot_pred)):
                    boot_preds.append(boot_pred)
            except Exception:
                continue
        if boot_preds:
            boot_preds = np.vstack(boot_preds)
            lower_q = 100 * BOOTSTRAP_ALPHA / 2
            upper_q = 100 * (1 - BOOTSTRAP_ALPHA / 2)
            y_lower = np.percentile(boot_preds, lower_q, axis=0)
            y_upper = np.percentile(boot_preds, upper_q, axis=0)

    if y_lower is None or y_upper is None:
        residuals = y[ok] - y_pred[ok]
        y_lower, y_upper = _constant_interval(y_fit_sorted, residuals)

    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def fit_log_ols(x, y):
    x_use, y_use, params, cov, dof, x_offset, y_offset, predict = _fit_log_ols_core(x, y)
    x_sorted = np.linspace(np.min(x_use), np.max(x_use), 300)
    log_x_grid = np.log(x_sorted + x_offset)
    grid_design = np.column_stack([np.ones_like(log_x_grid), log_x_grid])
    log_fit, log_lower, log_upper = _linear_confidence_band(grid_design, params, cov, dof)
    y_fit_sorted = np.exp(log_fit) - y_offset
    y_lower = np.exp(log_lower) - y_offset
    y_upper = np.exp(log_upper) - y_offset

    y_pred = predict(x_use)
    ok = np.isfinite(y_pred)
    r2, _, mae, rmse, _ = compute_metrics(y_use[ok], y_pred[ok])
    mape = _safe_mape(y_use[ok], y_pred[ok])
    label = r'log-log OLS: $\beta_1$={:.3f}'.format(params[1])
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def _log_ols_plot_result(x_reference, y_reference, params, cov, dof, x_offset, y_offset, predict, label):
    x_sorted = np.linspace(np.min(x_reference), np.max(x_reference), 300)
    log_x_grid = np.log(x_sorted + x_offset)
    grid_design = np.column_stack([np.ones_like(log_x_grid), log_x_grid])
    log_fit, log_lower, log_upper = _linear_confidence_band(grid_design, params, cov, dof)
    y_fit_sorted = np.exp(log_fit) - y_offset
    y_lower = np.exp(log_lower) - y_offset
    y_upper = np.exp(log_upper) - y_offset

    y_pred = predict(x_reference)
    ok = np.isfinite(y_pred)
    r2, _, mae, rmse, _ = compute_metrics(y_reference[ok], y_pred[ok])
    mape = _safe_mape(y_reference[ok], y_pred[ok])
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def fit_density_balanced_log_ols(x, y):
    x_all, y_all = _clean_xy(x, y)
    x_use, y_use, params, cov, dof, x_offset, y_offset, weights, predict = _fit_density_balanced_log_ols_core(x, y)
    label = r'density-balanced log OLS: $\beta_1$={:.3f}'.format(params[1])
    return _log_ols_plot_result(x_all, y_all, params, cov, dof, x_offset, y_offset, predict, label)


def fit_quantile_binned_log_ols(x, y):
    x_all, y_all = _clean_xy(x, y)
    x_bins, y_bins, params, cov, dof, x_offset, y_offset, weights, predict, bin_counts = _fit_quantile_binned_log_ols_core(x, y)
    label = r'quantile-binned log OLS: $\beta_1$={:.3f}, bins={}'.format(params[1], len(x_bins))
    return _log_ols_plot_result(x_all, y_all, params, cov, dof, x_offset, y_offset, predict, label)


def fit_quantile_regression(x, y):
    x_use, y_use, params, predict = _fit_quantile_regression_core(x, y)
    x_sorted = np.linspace(np.min(x_use), np.max(x_use), 300)
    y_fit_sorted = predict(x_sorted)
    y_pred = predict(x_use)
    r2, _, mae, rmse, _ = compute_metrics(y_use, y_pred)
    mape = _safe_mape(y_use, y_pred)

    y_lower, y_upper = None, None
    if BOOTSTRAP_ITERS > 0:
        rng = np.random.default_rng(BOOTSTRAP_RANDOM_STATE)
        boot_preds = []
        for _ in range(BOOTSTRAP_ITERS):
            idx = rng.integers(0, len(x_use), len(x_use))
            try:
                _, _, _, boot_predict = _fit_quantile_regression_core(x_use[idx], y_use[idx], QUANTILE_TAU)
                boot_preds.append(boot_predict(x_sorted))
            except Exception:
                continue
        if boot_preds:
            boot_preds = np.vstack(boot_preds)
            lower_q = 100 * BOOTSTRAP_ALPHA / 2
            upper_q = 100 * (1 - BOOTSTRAP_ALPHA / 2)
            y_lower = np.percentile(boot_preds, lower_q, axis=0)
            y_upper = np.percentile(boot_preds, upper_q, axis=0)

    if y_lower is None or y_upper is None:
        residuals = y_use - y_pred
        y_lower, y_upper = _constant_interval(y_fit_sorted, residuals)

    label = r'quantile regression: $\tau$={:.2f}, slope={:.3g}'.format(QUANTILE_TAU, params[1])
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def fit_log_robust(x, y, loss='huber'):
    x_use, y_use, params, cov, dof, x_offset, y_offset, weights, predict = _fit_log_robust_core(x, y, loss)
    x_sorted = np.linspace(np.min(x_use), np.max(x_use), 300)
    log_x_grid = np.log(x_sorted + x_offset)
    grid_design = np.column_stack([np.ones_like(log_x_grid), log_x_grid])
    log_fit, log_lower, log_upper = _linear_confidence_band(grid_design, params, cov, dof)
    y_fit_sorted = np.exp(log_fit) - y_offset
    y_lower = np.exp(log_lower) - y_offset
    y_upper = np.exp(log_upper) - y_offset

    y_pred = predict(x_use)
    ok = np.isfinite(y_pred)
    r2, _, mae, rmse, _ = compute_metrics(y_use[ok], y_pred[ok])
    mape = _safe_mape(y_use[ok], y_pred[ok])
    downweighted = np.mean(weights < 0.5) * 100
    method = 'log Huber' if loss == 'huber' else 'log Tukey'
    label = r'{}: $\beta_1$={:.3f}, w<0.5={:.0f}%'.format(method, params[1], downweighted)
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def fit_robust_linear(x, y, loss='huber'):
    x_use, y_use, params, cov, dof, weights, predict = _fit_robust_linear_core(x, y, loss)
    x_sorted = np.linspace(np.min(x_use), np.max(x_use), 300)
    grid_design = np.column_stack([np.ones_like(x_sorted), x_sorted])
    y_fit_sorted, y_lower, y_upper = _linear_confidence_band(grid_design, params, cov, dof)
    y_pred = predict(x_use)
    r2, _, mae, rmse, _ = compute_metrics(y_use, y_pred)
    mape = _safe_mape(y_use, y_pred)
    downweighted = np.mean(weights < 0.5) * 100
    method = 'Huber' if loss == 'huber' else 'Tukey'
    label = f'{method} robust: y={params[1]:.3g}x+{params[0]:.3g}, w<0.5={downweighted:.0f}%'
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


def fit_auto(x, y, feature_name=None):
    x, y = _clean_xy(x, y)
    scores = []
    failures = []
    for candidate in AUTO_FIT_CANDIDATES:
        try:
            score = _cv_rmse(candidate, x, y)
            scores.append((score, candidate))
        except Exception as exc:
            failures.append((candidate, str(exc)))

    if not scores:
        failure_text = '; '.join(f'{name}: {err}' for name, err in failures)
        raise RuntimeError(f"All auto fit candidates failed. {failure_text}")

    scores.sort(key=lambda item: item[0])
    best_rmse, best_candidate = scores[0]
    if best_candidate == 'linear':
        result = fit_linear(x, y)
    elif best_candidate == 'log_ols':
        result = fit_log_ols(x, y)
    elif best_candidate == 'density_balanced_log_ols':
        result = fit_density_balanced_log_ols(x, y)
    elif best_candidate == 'quantile_binned_log_ols':
        result = fit_quantile_binned_log_ols(x, y)
    elif best_candidate == 'log_robust_huber':
        result = fit_log_robust(x, y, 'huber')
    elif best_candidate == 'log_robust_tukey':
        result = fit_log_robust(x, y, 'tukey')
    elif best_candidate == 'robust_huber':
        result = fit_robust_linear(x, y, 'huber')
    elif best_candidate == 'robust_tukey':
        result = fit_robust_linear(x, y, 'tukey')
    elif best_candidate == 'exp':
        result = fit_exp(x, y)
    elif best_candidate == 'exp_saturation':
        result = fit_exp_saturation(x, y)
    elif best_candidate == 'reciprocal':
        result = fit_reciprocal(x, y)
    elif best_candidate == 'power':
        result = fit_power(x, y)
    elif best_candidate == 'poly2':
        result = fit_poly(x, y, 2)
    elif best_candidate == 'poly3':
        result = fit_poly(x, y, 3)
    else:
        result = fit_auto_nonparametric(x, y, best_candidate)

    x_fit, y_fit, y_lower, y_upper, r2, mae, rmse, mape, model_label = result
    label = f'auto: {model_label}'

    prefix = f"[{feature_name}] " if feature_name else ""
    top = ', '.join(f'{name}={score:.5f}' for score, name in scores[:5])
    print(f"{prefix}Auto selected {best_candidate} (CV RMSE={best_rmse:.5f}). Top: {top}")
    return x_fit, y_fit, y_lower, y_upper, r2, mae, rmse, mape, label


def _build_pysr_model(random_state: int):
    from pysr import PySRRegressor  # type: ignore
    return PySRRegressor(
        niterations=120,
        populations=8,
        maxsize=25,
        unary_operators=["exp", "log", "tanh"],
        binary_operators=["+", "-", "*", "/", "^"],
        model_selection="best",
        elementwise_loss="loss(x, y) = (x - y)^2",
        procs=0,  # use all available CPU cores
        progress=False,
        deterministic=True,
        parallelism="serial",
        random_state=random_state,
    )


def fit_pysr(x, y):
    """Symbolic regression via PySR."""
    try:
        from pysr import PySRRegressor  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "PySR 未安装，请先执行 `pip install pysr`，再运行 `python -m pysr install` "
            "以准备 Julia 依赖。"
        ) from exc

    x_feat = x.reshape(-1, 1)
    model = _build_pysr_model(random_state=0)
    model.fit(x_feat, y)
    y_pred = model.predict(x_feat)
    residuals = y - y_pred
    x_sorted = np.sort(x)
    y_fit_sorted = model.predict(x_sorted.reshape(-1, 1))

    # Bootstrap 区间（重新拟合，开销较大，可调整 BOOTSTRAP_ITERS）
    y_lower, y_upper = None, None
    if BOOTSTRAP_ITERS > 0:
        rng = np.random.default_rng(BOOTSTRAP_RANDOM_STATE)
        boot_preds = []
        for i in range(BOOTSTRAP_ITERS):
            if USE_SMOOTHED_RESIDUAL_BOOTSTRAP:
                # 残差加噪 bootstrap：使用核密度估计生成连续噪声
                xb, yb = smoothed_residual_bootstrap(
                    x, residuals, model,
                    n_samples=len(x), random_state=BOOTSTRAP_RANDOM_STATE + i
                )
            else:
                # 传统 bootstrap：直接重采样
                idx = rng.integers(0, len(x), len(x))
                xb, yb = x[idx], y[idx]
            
            boot_model = _build_pysr_model(random_state=i + 1)
            try:
                boot_model.fit(xb.reshape(-1, 1), yb)
                boot_preds.append(boot_model.predict(x_sorted.reshape(-1, 1)))
            except Exception:
                continue
        if boot_preds:
            boot_preds = np.vstack(boot_preds)
            lower_q = 100 * BOOTSTRAP_ALPHA / 2
            upper_q = 100 * (1 - BOOTSTRAP_ALPHA / 2)
            y_lower = np.percentile(boot_preds, lower_q, axis=0)
            y_upper = np.percentile(boot_preds, upper_q, axis=0)

    # 若 bootstrap 未生成有效结果，退回常宽带
    if y_lower is None or y_upper is None:
        conf = stats.norm.ppf(1 - BOOTSTRAP_ALPHA / 2) * np.std(residuals, ddof=1)
        y_lower = y_fit_sorted - conf
        y_upper = y_fit_sorted + conf
    best_eq = str(model.get_best()["equation"])
    if len(best_eq) > 60:
        best_eq = best_eq[:57] + "..."
    label = f'PySR: {best_eq}'
    r2, r_value, mae, rmse, mape = compute_metrics(y, y_pred)
    return x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, label


fig = plt.figure(figsize=(20, 5))
fig.patch.set_alpha(0)
outer = gridspec.GridSpec(1, 4, wspace=0.15, hspace=0.0)

for i, feature in enumerate(FEATURES):
    x = DF[feature].values
    y = DF[f'Normalized carbon emissions_{kind}'].values

    if fit_kind == 'auto':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_auto(x, y, feature)
    elif fit_kind == 'linear':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_linear(x, y)
    elif fit_kind == 'log_ols':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_log_ols(x, y)
    elif fit_kind == 'density_balanced_log_ols':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_density_balanced_log_ols(x, y)
    elif fit_kind == 'quantile_binned_log_ols':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_quantile_binned_log_ols(x, y)
    elif fit_kind == 'quantile_regression':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_quantile_regression(x, y)
    elif fit_kind == 'log_robust_huber':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_log_robust(x, y, 'huber')
    elif fit_kind == 'log_robust_tukey':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_log_robust(x, y, 'tukey')
    elif fit_kind == 'robust_huber':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_robust_linear(x, y, 'huber')
    elif fit_kind == 'robust_tukey':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_robust_linear(x, y, 'tukey')
    elif fit_kind == 'exp':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_exp(x, y)
    elif fit_kind == 'exp_saturation':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_exp_saturation(x, y)
    elif fit_kind == 'reciprocal':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_reciprocal(x, y)
    elif fit_kind == 'power':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_power(x, y)
    elif fit_kind == 'poly2':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_poly(x, y, 2)
    elif fit_kind == 'poly3':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_poly(x, y, 3)
    elif fit_kind == 'spline':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_auto_nonparametric(x, y, 'spline_smooth')
    elif fit_kind == 'kernel':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_auto_nonparametric(x, y, 'kernel_smooth')
    elif fit_kind == 'pysr':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_pysr(x, y)
    else:
        raise ValueError(
            "fit_kind must be one of: auto, linear, exp, exp_saturation, reciprocal, "
            "power, poly2, poly3, spline, kernel, log_ols, density_balanced_log_ols, "
            "quantile_binned_log_ols, quantile_regression, log_robust_huber, log_robust_tukey, "
            "robust_huber, robust_tukey, pysr"
        )

    inner = gridspec.GridSpecFromSubplotSpec(
        2,
        2,
        subplot_spec=outer[i],
        height_ratios=[1, 4],
        width_ratios=[4, 1],
        wspace=0.0,
        hspace=0.0
    )
    ax_top = fig.add_subplot(inner[0, 0])
    ax_main = fig.add_subplot(inner[1, 0], sharex=ax_top)
    ax_right = fig.add_subplot(inner[1, 1], sharey=ax_main)
    ax_top.set_facecolor('none')
    ax_main.set_facecolor('none')
    ax_right.set_facecolor('none')

    color = PALETTE[i % len(PALETTE)]

    ax_main.scatter(x, y, c=color, alpha=0.8, s=14)
    if SHOW_BINNED_POINTS and fit_kind == 'quantile_binned_log_ols':
        try:
            x_bins, y_bins, *_ = _fit_quantile_binned_log_ols_core(x, y)
            ax_main.scatter(
                x_bins,
                y_bins,
                facecolors='none',
                edgecolors='black',
                linewidths=1.2,
                s=42,
                zorder=4,
            )
        except Exception:
            pass
    ax_main.plot(x_sorted, y_fit_sorted, color=color, linewidth=2)
    if y_lower is not None and y_upper is not None:
        ax_main.fill_between(x_sorted, y_lower, y_upper, color=color, alpha=0.2)

    ax_top.hist(x, bins=30, color=color, alpha=0.8)
    ax_right.hist(y, bins=30, orientation='horizontal', color=color, alpha=0.8)

    margin_ratio = 0.02
    x_min, x_max = np.min(x), np.max(x)
    y_min, y_max = np.min(y), np.max(y)
    x_range = x_max - x_min if x_max > x_min else 1.0
    y_range = y_max - y_min if y_max > y_min else 1.0
    ax_main.set_xlim(x_min - margin_ratio * x_range, x_max + margin_ratio * x_range)
    ax_main.set_ylim(y_min - margin_ratio * y_range, y_max + margin_ratio * y_range)
    ax_top.set_xlim(ax_main.get_xlim())
    ax_right.set_ylim(ax_main.get_ylim())

    ax_main.set_xlabel(display_name(feature), fontsize=22, fontweight='bold')
    if i == 0:
        ax_main.set_ylabel('Normalized carbon emissions', fontsize=22, fontweight='bold')

    ax_main.tick_params(axis='x', which='both', width=1.2, length=4, labelsize=14)
    ax_main.tick_params(axis='y', which='both', width=1.2, length=4, labelsize=14)

    ax_top.tick_params(axis='x', labelbottom=False)
    ax_top.tick_params(axis='y', left=False, labelleft=False)
    ax_right.tick_params(axis='y', labelleft=False)
    ax_right.tick_params(axis='x', bottom=False, labelbottom=False)
    for spine in ax_top.spines.values():
        spine.set_visible(False)
    for spine in ax_right.spines.values():
        spine.set_visible(False)

plt.subplots_adjust(left=0.04, right=0.995, top=0.98, bottom=0.12, wspace=0.15)
plt.savefig(f'figures/first4_features_fit_{kind}.svg', format='svg', bbox_inches='tight', transparent=True)
plt.show()
