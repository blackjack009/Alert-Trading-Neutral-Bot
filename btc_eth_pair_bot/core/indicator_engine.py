import numpy as np
import pandas as pd


class IndicatorEngine:
    """
    Engine for computing technical indicators on the ETH/BTC ratio series.
    Indicators:
      - RSI(14)
      - Bollinger Bands (20, 2)
      - Z-Score using SMA(50) and STD(50)
    """

    def __init__(
        self,
        rsi_length: int = 14,
        bb_length: int = 20,
        bb_std: float = 2.0,
        zscore_window: int = 50,
    ) -> None:
        self.rsi_length = rsi_length
        self.bb_length = bb_length
        self.bb_std = bb_std
        self.zscore_window = zscore_window

    def _compute_rsi(self, series: pd.Series) -> pd.Series:
        """
        Compute classic Wilder-style RSI for a given price series.
        """
        delta = series.diff()
        gain = delta.clip(lower=0.0)
        loss = -delta.clip(upper=0.0)

        avg_gain = gain.rolling(window=self.rsi_length, min_periods=self.rsi_length).mean()
        avg_loss = loss.rolling(window=self.rsi_length, min_periods=self.rsi_length).mean()

        avg_loss = avg_loss.replace(0.0, np.nan)
        rs = avg_gain / avg_loss
        rsi = 100.0 - (100.0 / (1.0 + rs))

        return rsi

    def _compute_bollinger_bands(self, series: pd.Series) -> pd.DataFrame:
        """
        Compute Bollinger Bands (middle, upper, lower) using simple moving average.
        """
        mid = series.rolling(window=self.bb_length, min_periods=self.bb_length).mean()
        std = series.rolling(window=self.bb_length, min_periods=self.bb_length).std()

        upper = mid + self.bb_std * std
        lower = mid - self.bb_std * std

        return pd.DataFrame(
            {
                "bb_lower": lower,
                "bb_middle": mid,
                "bb_upper": upper,
            },
            index=series.index,
        )

    def compute_indicators(self, ratio_df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute RSI, Bollinger Bands, and Z-Score on the ETH/BTC ratio.
        """
        df = ratio_df.copy()

        df["rsi"] = self._compute_rsi(df["ratio"])

        bbands = self._compute_bollinger_bands(df["ratio"])
        df = pd.concat([df, bbands], axis=1)

        rolling_mean = df["ratio"].rolling(window=self.zscore_window, min_periods=self.zscore_window).mean()
        rolling_std = df["ratio"].rolling(window=self.zscore_window, min_periods=self.zscore_window).std()

        rolling_std = rolling_std.replace(0, np.nan)
        df["zscore"] = (df["ratio"] - rolling_mean) / rolling_std

        df = df.dropna(subset=["rsi", "bb_lower", "bb_upper", "zscore"])

        return df
