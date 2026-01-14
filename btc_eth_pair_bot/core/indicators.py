import numpy as np
import pandas as pd


class Indicators:
    def __init__(self) -> None:
        pass

    @staticmethod
    def ema(series: pd.Series, length: int) -> pd.Series:
        return series.ewm(span=length, adjust=False).mean()

    @staticmethod
    def rsi(series: pd.Series, length: int = 14) -> pd.Series:
        delta = series.diff()
        gain = delta.clip(lower=0.0)
        loss = -delta.clip(upper=0.0)
        avg_gain = gain.rolling(window=length, min_periods=length).mean()
        avg_loss = loss.rolling(window=length, min_periods=length).mean()
        avg_loss = avg_loss.replace(0.0, np.nan)
        rs = avg_gain / avg_loss
        rsi = 100.0 - (100.0 / (1.0 + rs))
        return rsi

    @staticmethod
    def macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
        ema_fast = series.ewm(span=fast, adjust=False).mean()
        ema_slow = series.ewm(span=slow, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        histogram = macd_line - signal_line
        return pd.DataFrame(
            {
                "macd": macd_line,
                "macd_signal": signal_line,
                "macd_hist": histogram,
            },
            index=series.index,
        )


class PairAnalytics:
    def __init__(self, zscore_window: int = 50) -> None:
        self.zscore_window = zscore_window

    def compute_relative_return(
        self,
        base: pd.Series,
        quote: pd.Series,
    ) -> pd.Series:
        base_ret = base.pct_change()
        quote_ret = quote.pct_change()
        return quote_ret - base_ret

    def compute_spread_and_zscore(self, spread: pd.Series) -> pd.DataFrame:
        rolling_mean = spread.rolling(window=self.zscore_window, min_periods=self.zscore_window).mean()
        rolling_std = spread.rolling(window=self.zscore_window, min_periods=self.zscore_window).std()
        rolling_std = rolling_std.replace(0.0, np.nan)
        zscore = (spread - rolling_mean) / rolling_std
        return pd.DataFrame({"spread": spread, "zscore": zscore}, index=spread.index)

