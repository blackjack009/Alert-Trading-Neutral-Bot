from dataclasses import dataclass
from enum import Enum
from typing import Dict, List


class MarketState(str, Enum):
    MARKET_NEUTRAL = "MARKET_NEUTRAL"
    LONG_ETH_SHORT_BTC = "LONG_ETH_SHORT_BTC"
    SHORT_ETH_LONG_BTC = "SHORT_ETH_LONG_BTC"


@dataclass
class TimeframeMetrics:
    timeframe: str
    spread_pct: float
    zscore: float
    correlation: float


@dataclass
class TimeframeSignal:
    timeframe: str
    state: MarketState
    spread_pct: float
    zscore: float
    correlation: float


class SignalEngine:
    def __init__(
        self,
        spread_threshold_pct: float,
        zscore_threshold: float,
        correlation_threshold: float,
    ) -> None:
        self.spread_threshold_pct = spread_threshold_pct
        self.zscore_threshold = zscore_threshold
        self.correlation_threshold = correlation_threshold

    def evaluate_timeframe(self, m: TimeframeMetrics) -> TimeframeSignal:
        state = MarketState.MARKET_NEUTRAL
        if (
            m.spread_pct >= self.spread_threshold_pct
            and m.zscore >= self.zscore_threshold
            and m.correlation >= self.correlation_threshold
        ):
            state = MarketState.LONG_ETH_SHORT_BTC
        elif (
            m.spread_pct <= -self.spread_threshold_pct
            and m.zscore <= -self.zscore_threshold
            and m.correlation >= self.correlation_threshold
        ):
            state = MarketState.SHORT_ETH_LONG_BTC
        return TimeframeSignal(
            timeframe=m.timeframe,
            state=state,
            spread_pct=m.spread_pct,
            zscore=m.zscore,
            correlation=m.correlation,
        )

    def aggregate(self, signals: List[TimeframeSignal]) -> MarketState:
        non_neutral = [s for s in signals if s.state != MarketState.MARKET_NEUTRAL]
        if not non_neutral:
            return MarketState.MARKET_NEUTRAL
        directions = {s.state for s in non_neutral}
        if len(directions) > 1:
            return MarketState.MARKET_NEUTRAL
        if len(non_neutral) < 2:
            return MarketState.MARKET_NEUTRAL
        return non_neutral[0].state

    def build_signal_summary(self, signals: List[TimeframeSignal]) -> Dict[str, str]:
        return {s.timeframe: s.state.value for s in signals}

