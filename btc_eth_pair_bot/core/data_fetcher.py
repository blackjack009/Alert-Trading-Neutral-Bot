from typing import Any, Dict, List, Mapping, Sequence

import ccxt
import pandas as pd


class BybitDataFetcher:
    """
    Data fetcher for Bybit using CCXT's public REST market data API.
    Supports both spot and linear futures (USDT perpetual) depending on
    how the underlying CCXT exchange instance is configured.
    """

    def __init__(self, exchange: ccxt.Exchange) -> None:
        self.exchange = exchange

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
    ) -> List[Sequence[Any]]:
        """
        Fetch OHLCV candles for a given symbol and timeframe from Bybit via CCXT.
        The symbol format for Bybit USDT perpetual futures should be:
          - BTC/USDT:USDT
          - ETH/USDT:USDT
          - etc.
        """
        return self.exchange.fetch_ohlcv(symbol=symbol, timeframe=timeframe, limit=limit)

    @staticmethod
    def to_dataframe(ohlcv: List[Sequence[Any]]) -> pd.DataFrame:
        """
        Convert a list of OHLCV candles to a pandas DataFrame.
        """
        df = pd.DataFrame(
            ohlcv,
            columns=["timestamp", "open", "high", "low", "close", "volume"],
        )
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        return df

    def fetch_multiple_assets(
        self,
        symbols: Mapping[str, str],
        timeframe: str,
        limit: int,
    ) -> Dict[str, pd.DataFrame]:
        """
        Fetch OHLCV data for multiple logical asset names across the same timeframe.

        Args:
            symbols: mapping from logical asset name (e.g. \"BTC\") to CCXT symbol
                     (e.g. \"BTC/USDT:USDT\" for Bybit USDT perpetual).
            timeframe: CCXT timeframe string, e.g. \"30m\", \"1h\", \"4h\", \"1d\".
            limit: number of candles to request.

        Returns:
            Dict mapping logical asset symbol to OHLCV DataFrame.
        """
        result: Dict[str, pd.DataFrame] = {}
        for asset, ccxt_symbol in symbols.items():
            ohlcv = self.fetch_ohlcv(symbol=ccxt_symbol, timeframe=timeframe, limit=limit)
            result[asset] = self.to_dataframe(ohlcv)
        return result
