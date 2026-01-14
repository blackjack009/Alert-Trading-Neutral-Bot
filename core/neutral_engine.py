from dataclasses import dataclass
from typing import Dict, List


@dataclass
class NeutralInput:
    spread_pct: float
    zscore: float
    correlation: float
    funding_diff: float
    volatility: float


class NeutralConfidenceEngine:
    def __init__(
        self,
        spread_ref_pct: float = 1.5,
        zscore_ref: float = 2.0,
        funding_ref: float = 0.01,
        volatility_ref: float = 2.0,
    ) -> None:
        self.spread_ref_pct = spread_ref_pct
        self.zscore_ref = zscore_ref
        self.funding_ref = funding_ref
        self.volatility_ref = volatility_ref

    def _score_spread(self, spread_pct: float) -> float:
        x = abs(spread_pct) / self.spread_ref_pct
        return max(0.0, 1.0 - min(1.0, x))

    def _score_zscore(self, zscore: float) -> float:
        x = abs(zscore) / self.zscore_ref
        return max(0.0, 1.0 - min(1.0, x))

    def _score_correlation(self, corr: float) -> float:
        return max(0.0, min(1.0, corr))

    def _score_funding(self, funding_diff: float) -> float:
        x = abs(funding_diff) / self.funding_ref
        return max(0.0, 1.0 - min(1.0, x))

    def _score_volatility(self, vol: float) -> float:
        x = vol / self.volatility_ref
        return max(0.0, 1.0 - min(1.0, x))

    def compute_neutral_confidence(
        self,
        per_timeframe: Dict[str, NeutralInput],
    ) -> float:
        scores: List[float] = []
        for _, m in per_timeframe.items():
            s_spread = self._score_spread(m.spread_pct)
            s_z = self._score_zscore(m.zscore)
            s_corr = self._score_correlation(m.correlation)
            s_funding = self._score_funding(m.funding_diff)
            s_vol = self._score_volatility(m.volatility)
            scores.append((s_spread + s_z + s_corr + s_funding + s_vol) / 5.0)
        if not scores:
            return 0.0
        return float(sum(scores) / len(scores) * 100.0)

