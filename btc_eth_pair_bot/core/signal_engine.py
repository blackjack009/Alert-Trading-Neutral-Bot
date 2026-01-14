from dataclasses import dataclass
from enum import Enum
from typing import Optional

import pandas as pd


class SignalDirection(str, Enum):
    """
    Enum representing pair trading directions.
    """

    SHORT_ETH_LONG_BTC = "SHORT_ETH_LONG_BTC"
    LONG_ETH_SHORT_BTC = "LONG_ETH_SHORT_BTC"


@dataclass
class RawSignal:
    """
    Dataclass representing a raw, pre-AI pair trading signal based on indicators.
    """

    direction: SignalDirection
    rsi: float
    ratio: float
    bb_upper: float
    bb_lower: float
    zscore: float


class SignalEngine:
    """
    Engine for generating raw trading signals from indicator values and thresholds.
    """

    def __init__(
        self,
        rsi_upper: float,
        rsi_lower: float,
        zscore_upper: float,
        zscore_lower: float,
    ) -> None:
        self.rsi_upper = float(rsi_upper)
        self.rsi_lower = float(rsi_lower)
        self.zscore_upper = float(zscore_upper)
        self.zscore_lower = float(zscore_lower)

    def detect_raw_signal(self, latest_row: pd.Series) -> Optional[RawSignal]:
        """
        Detect raw signal from the latest indicator values.
        """
        rsi = float(latest_row["rsi"])
        ratio = float(latest_row["ratio"])
        bb_upper = float(latest_row["bb_upper"])
        bb_lower = float(latest_row["bb_lower"])
        zscore = float(latest_row["zscore"])

        if (
            rsi > self.rsi_upper
            and ratio >= bb_upper
            and zscore >= self.zscore_upper
        ):
            return RawSignal(
                direction=SignalDirection.SHORT_ETH_LONG_BTC,
                rsi=rsi,
                ratio=ratio,
                bb_upper=bb_upper,
                bb_lower=bb_lower,
                zscore=zscore,
            )

        if (
            rsi < self.rsi_lower
            and ratio <= bb_lower
            and zscore <= self.zscore_lower
        ):
            return RawSignal(
                direction=SignalDirection.LONG_ETH_SHORT_BTC,
                rsi=rsi,
                ratio=ratio,
                bb_upper=bb_upper,
                bb_lower=bb_lower,
                zscore=zscore,
            )

        return None

