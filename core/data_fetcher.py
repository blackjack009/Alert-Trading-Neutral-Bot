import logging
import time
from typing import Dict, List, Sequence

import ccxt
import pandas as pd

logger = logging.getLogger(__name__)


class BybitFuturesDataFetcher:
    def __init__(
        self,
        exchange: ccxt.Exchange,
        retries: int = 3,
        retry_sleep_seconds: float = 1.0,
    ) -> None:
        self.exchange = exchange
        self.retries = retries
        self.retry_sleep_seconds = retry_sleep_seconds

    def _with_retries(self, func, *args, **kwargs):
        for attempt in range(1, self.retries + 1):
            try:
                return func(*args, **kwargs)
            except Exception as exc:
                logger.warning(
                    "Data fetch attempt %s/%s failed: %s",
                    attempt,
                    self.retries,
                    exc,
                )
                if attempt == self.retries:
                    raise
                time.sleep(self.retry_sleep_seconds)

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
    ) -> pd.DataFrame:
        raw: List[Sequence] = self._with_retries(
            self.exchange.fetch_ohlcv,
            symbol,
            timeframe=timeframe,
            limit=limit,
        )
        df = pd.DataFrame(
            raw,
            columns=["timestamp", "open", "high", "low", "close", "volume"],
        )
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        df.set_index("timestamp", inplace=True)
        return df

    def fetch_funding_rate(self, symbol: str) -> float:
        try:
            result = self._with_retries(self.exchange.fetch_funding_rate, symbol)
            funding = float(result.get("fundingRate", 0.0))
            return funding
        except Exception as exc:
            logger.warning("Failed to fetch funding rate for %s: %s", symbol, exc)
            return 0.0

    def fetch_all_timeframes(
        self,
        symbols: Dict[str, str],
        timeframes: List[str],
        lookback: int,
    ) -> Dict[str, Dict[str, pd.DataFrame]]:
        out: Dict[str, Dict[str, pd.DataFrame]] = {}
        for logical, ccxt_symbol in symbols.items():
            out[logical] = {}
            for tf in timeframes:
                out[logical][tf] = self.fetch_ohlcv(
                    symbol=ccxt_symbol,
                    timeframe=tf,
                    limit=lookback,
                )
        return out

