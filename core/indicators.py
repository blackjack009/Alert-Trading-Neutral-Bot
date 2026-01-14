import numpy as np
import pandas as pd


def ema(series: pd.Series, length: int) -> pd.Series:
    return series.ewm(span=length, adjust=False).mean()


def rsi(series: pd.Series, length: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.rolling(window=length, min_periods=length).mean()
    avg_loss = loss.rolling(window=length, min_periods=length).mean()
    avg_loss = avg_loss.replace(0.0, np.nan)
    rs = avg_gain / avg_loss
    rsi_val = 100.0 - (100.0 / (1.0 + rs))
    return rsi_val


def rolling_zscore(series: pd.Series, window: int) -> pd.Series:
    mean = series.rolling(window=window, min_periods=window).mean()
    std = series.rolling(window=window, min_periods=window).std()
    std = std.replace(0.0, np.nan)
    return (series - mean) / std


def returns(series: pd.Series, periods: int = 1) -> pd.Series:
    return series.pct_change(periods=periods) * 100.0


def rolling_correlation(
    a: pd.Series,
    b: pd.Series,
    window: int,
) -> pd.Series:
    return a.rolling(window=window, min_periods=window).corr(b)


def volatility(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window=window, min_periods=window).std()

