from dataclasses import dataclass
from enum import Enum
from typing import Optional

import pandas as pd


class PairSignalType(str, Enum):
    LONG_ETH_SHORT_BTC = "LONG_ETH_SHORT_BTC"
    SHORT_ETH_LONG_BTC = "SHORT_ETH_LONG_BTC"


@dataclass
class PairSignal:
    signal_type: PairSignalType
    spread_pct: float
    zscore: float


class PairStrategy:
    def __init__(
        self,
        spread_threshold: float,
        zscore_threshold: float,
    ) -> None:
        self.spread_threshold = spread_threshold
        self.zscore_threshold = zscore_threshold

    def detect_pair_signal(self, df: pd.DataFrame) -> Optional[PairSignal]:
        latest = df.iloc[-1]
        spread = float(latest["spread"])
        zscore = float(latest["zscore"])
        spread_pct = spread * 100.0
        if spread_pct > self.spread_threshold and zscore > self.zscore_threshold:
            return PairSignal(
                signal_type=PairSignalType.LONG_ETH_SHORT_BTC,
                spread_pct=spread_pct,
                zscore=zscore,
            )
        if spread_pct < -self.spread_threshold and zscore < -self.zscore_threshold:
            return PairSignal(
                signal_type=PairSignalType.SHORT_ETH_LONG_BTC,
                spread_pct=spread_pct,
                zscore=zscore,
            )
        return None

