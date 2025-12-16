from typing import Tuple
import numpy as np
import pandas as pd


def basic_stats(series: pd.Series) -> dict:
    return {
        "mean": float(series.mean()) if len(series) else float("nan"),
        "std": float(series.std()) if len(series) else float("nan"),
    }


def returns(series: pd.Series) -> pd.Series:
    return series.pct_change()


def hedge_ratio_ols(y: pd.Series, x: pd.Series) -> float:
    df = pd.concat([y, x], axis=1).dropna()
    if df.empty:
        return float("nan")
    y1 = df.iloc[:, 0].to_numpy(dtype=float)
    x1 = df.iloc[:, 1].to_numpy(dtype=float)
    X = np.column_stack([np.ones_like(x1), x1])  # add constant
    beta_hat, *_ = np.linalg.lstsq(X, y1, rcond=None)
    return float(beta_hat[1])


def spread(y: pd.Series, x: pd.Series, beta: float) -> pd.Series:
    return y - beta * x


def zscore(series: pd.Series, window: int) -> pd.Series:
    r = series.rolling(window)
    m = r.mean()
    s = r.std(ddof=0)
    return (series - m) / s


def rolling_corr(a: pd.Series, b: pd.Series, window: int) -> pd.Series:
    return a.rolling(window).corr(b)


def adf_test(series: pd.Series) -> dict:
    try:
        from statsmodels.tsa.stattools import adfuller
    except Exception:
        return {"pvalue": float("nan"), "stat": float("nan"), "error": "ADF unavailable (statsmodels/scipy not installed or incompatible)"}
    s = series.dropna()
    if len(s) < 10:
        return {"pvalue": float("nan"), "stat": float("nan")}
    stat, pvalue, _, _, crit, _ = adfuller(s, autolag="AIC")
    return {"pvalue": float(pvalue), "stat": float(stat), "crit": crit}
