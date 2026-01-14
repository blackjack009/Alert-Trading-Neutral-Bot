import json
import logging
from dataclasses import dataclass
from typing import Any, Dict

from openai import OpenAI

from config import load_config


logger = logging.getLogger(__name__)


ALLOWED_REGIMES = {"Trending", "Mean-Reverting", "Choppy"}
ALLOWED_RELATIVE_STRENGTH = {"BTC", "ETH", "Balanced"}

FALLBACK_CONTEXT = {
    "regime": "Mean-Reverting",
    "relative_strength": "Balanced",
    "mean_reversion_probability": 65.0,
    "risk_narrative": (
        "Neutral default context: conditions are consistent with a balanced, "
        "mean-reverting BTC–ETH environment with no strong directional edge."
    ),
    "confidence": 70.0,
}

SYSTEM_PROMPT = (
    "You are an AI risk interpreter for a BTC–ETH delta-neutral futures strategy. "
    "You receive factual indicators only and must not give financial advice, "
    "must not suggest entries or exits, and must not predict price direction. "
    "Focus solely on interpreting current conditions. "
    "Respond strictly as a single JSON object with the keys "
    '"regime", "relative_strength", "mean_reversion_probability", '
    '"risk_narrative", and "confidence".'
)


@dataclass
class AIContextResult:
    regime: str
    relative_strength: str
    mean_reversion_probability: float
    risk_narrative: str
    confidence: float


class AIContextEngine:
    def __init__(
        self,
        api_key: str,
        model: str,
        temperature: float = 0.2,
    ) -> None:
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.temperature = temperature

    def build_prompt(self, snapshot: Dict[str, Any]) -> str:
        lines = [
            "You are given a multi-timeframe BTC–ETH market snapshot as JSON.",
            "For each timeframe you receive BTC and ETH returns, spread, "
            "z-score of spread, correlation, volatility, funding rates, and "
            "funding differential.",
            "",
            "Tasks:",
            "1) Classify the overall market regime: Trending, Mean-Reverting, or Choppy.",
            "2) Describe the relative strength bias: BTC, ETH, or Balanced.",
            "3) Estimate mean reversion probability (0-100).",
            "4) Provide a short risk narrative explaining the environment.",
            "5) Provide an overall confidence score (0-100).",
            "",
            "Important constraints:",
            "- Do NOT suggest entering or exiting trades.",
            "- Do NOT predict future price direction.",
            "- Focus on interpreting current conditions only.",
            "",
            "Market snapshot (JSON):",
            json.dumps(snapshot),
        ]
        return "\n".join(lines)

    def _fallback_result(self) -> AIContextResult:
        return AIContextResult(
            regime=FALLBACK_CONTEXT["regime"],
            relative_strength=FALLBACK_CONTEXT["relative_strength"],
            mean_reversion_probability=FALLBACK_CONTEXT["mean_reversion_probability"],
            risk_narrative=FALLBACK_CONTEXT["risk_narrative"],
            confidence=FALLBACK_CONTEXT["confidence"],
        )

    def _parse_and_validate(self, content: str) -> AIContextResult:
        try:
            data = json.loads(content)
        except Exception as exc:
            logger.exception("Failed to parse AI context response: %s", exc)
            return self._fallback_result()

        try:
            regime = str(data.get("regime", "")).strip()
            if regime not in ALLOWED_REGIMES:
                regime = FALLBACK_CONTEXT["regime"]

            relative_strength = str(data.get("relative_strength", "")).strip()
            if relative_strength not in ALLOWED_RELATIVE_STRENGTH:
                relative_strength = FALLBACK_CONTEXT["relative_strength"]

            def clamp_0_100(value: Any, key: str) -> float:
                try:
                    v = float(value)
                except Exception:
                    return float(FALLBACK_CONTEXT[key])
                if not (v == v):
                    return float(FALLBACK_CONTEXT[key])
                if v < 0.0 or v > 100.0:
                    return float(FALLBACK_CONTEXT[key])
                return v

            mean_reversion_probability = clamp_0_100(
                data.get("mean_reversion_probability"),
                "mean_reversion_probability",
            )
            confidence = clamp_0_100(
                data.get("confidence"),
                "confidence",
            )

            risk_narrative = str(data.get("risk_narrative", "")).strip()
            if not risk_narrative:
                risk_narrative = FALLBACK_CONTEXT["risk_narrative"]

            return AIContextResult(
                regime=regime,
                relative_strength=relative_strength,
                mean_reversion_probability=mean_reversion_probability,
                risk_narrative=risk_narrative,
                confidence=confidence,
            )
        except Exception as exc:
            logger.exception("AI context validation failed: %s", exc)
            return self._fallback_result()

    def analyze(self, snapshot: Dict[str, Any]) -> AIContextResult:
        prompt = self.build_prompt(snapshot)
        max_attempts = 3
        last_exc: Any = None

        for attempt in range(1, max_attempts + 1):
            try:
                logger.info(
                    "Calling OpenAI context model %s (attempt %d)",
                    self.model,
                    attempt,
                )
                response = self.client.chat.completions.create(
                    model=self.model,
                    temperature=self.temperature,
                    timeout=15,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                )
                content = response.choices[0].message.content or ""
                if not content:
                    raise ValueError("Empty content from OpenAI context response")
                return self._parse_and_validate(content)
            except Exception as exc:
                last_exc = exc
                logger.exception(
                    "OpenAI context call attempt %d failed: %s",
                    attempt,
                    exc,
                )

        logger.error("OpenAI context failed after retries: %s", last_exc)
        return self._fallback_result()


def get_ai_context(market_snapshot: Dict[str, Any]) -> Dict[str, Any]:
    cfg = load_config()
    engine = AIContextEngine(
        api_key=cfg.openai.api_key,
        model=cfg.openai.model,
        temperature=0.2,
    )
    result = engine.analyze(market_snapshot)
    return {
        "regime": result.regime,
        "relative_strength": result.relative_strength,
        "mean_reversion_probability": result.mean_reversion_probability,
        "risk_narrative": result.risk_narrative,
        "confidence": result.confidence,
    }
