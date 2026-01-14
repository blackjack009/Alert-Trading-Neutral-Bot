import pandas as pd


class RatioEngine:
    """
    Engine for computing ETH/BTC ratio series from BTCUSDT and ETHUSDT OHLCV data.
    """

    def compute_ratio_series(
        self,
        btc_df: pd.DataFrame,
        eth_df: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Compute ETH/BTC ratio based on close prices, aligned on timestamps.
        """
        btc = btc_df[["timestamp", "close", "volume"]].rename(
            columns={"close": "btc_close", "volume": "btc_volume"}
        )
        eth = eth_df[["timestamp", "close", "volume"]].rename(
            columns={"close": "eth_close", "volume": "eth_volume"}
        )

        merged = pd.merge(btc, eth, on="timestamp", how="inner").sort_values(
            "timestamp"
        )

        merged["ratio"] = merged["eth_close"] / merged["btc_close"]

        merged.set_index("timestamp", inplace=True)

        merged = merged[
            ["ratio", "btc_close", "eth_close", "btc_volume", "eth_volume"]
        ]

        return merged

