# 8FB4DC蓝 #FFC839黄 #F5867F红  # 70CDBE绿  C2B1D7紫  F58E87红色

import numpy as np
import matplotlib.pyplot as plt
from scipy import stats
import pandas as pd
import matplotlib
from scipy.optimize import curve_fit
import matplotlib.gridspec as gridspec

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
DF = pd.read_excel("./data/数据_0307.xlsx", sheet_name='Sheet3')
kind = '10OD'
# 可选：linear / exp / exp_saturation / reciprocal / power / pysr
fit_kind = 'reciprocal'

# SHAP排序文件
SHAP_ORDER_CSV = './output/shap_values_10OD.csv'

shap_order = pd.read_csv(SHAP_ORDER_CSV)
FEATURES = shap_order['feature'].tolist()[:4]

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
        return a + b * np.power(x_safe, c)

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
        x_pow_c = np.power(x_safe, c)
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

    if fit_kind == 'linear':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_linear(x, y)
    elif fit_kind == 'exp':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_exp(x, y)
    elif fit_kind == 'exp_saturation':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_exp_saturation(x, y)
    elif fit_kind == 'reciprocal':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_reciprocal(x, y)
    elif fit_kind == 'power':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_power(x, y)
    elif fit_kind == 'pysr':
        x_sorted, y_fit_sorted, y_lower, y_upper, r2, mae, rmse, mape, fit_label = fit_pysr(x, y)
    else:
        raise ValueError("fit_kind must be one of: linear, exp, exp_saturation, reciprocal, power, pysr")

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

    ax_main.set_xlabel(feature, fontsize=22, fontweight='bold')
    if i == 0:
        ax_main.set_ylabel('Normalized carbon emissions', fontsize=22, fontweight='bold')

    ax_main.text(
        x_min + 0.6 * x_range,
        y_min + 0.75 * y_range,
        f'$R^2$={r2:.2f}\nMAE={mae:.4f}\nRMSE={rmse:.4f}\nMAPE={mape:.4f}',
        fontsize=16
    )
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
