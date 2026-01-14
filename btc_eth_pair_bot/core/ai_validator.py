import json
from dataclasses import dataclass
from typing import Any, Dict

from openai import OpenAI


@dataclass
class AIValidationResult:
    """
    Container for AI validation outcome.
    """

    decision: str
    confidence: int
    market_regime: str
    reason: str
    risk_note: str

    @property
    def is_valid(self) -> bool:
        """
        Determine whether signal is valid based on decision and confidence.
        """
        return self.decision == "APPROVE" and self.confidence >= 70


class AIValidator:
    """
    AI validation layer using OpenAI models.
    """

    def __init__(self, api_key: str, model: str, temperature: float, min_confidence: int):
        """
        Initialize OpenAI client and validation configuration.
        """
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.min_confidence = int(min_confidence)

    def build_payload(
        self,
        btc_price: float,
        eth_price: float,
        ratio: float,
        rsi: float,
        bb_upper: float,
        bb_lower: float,
        zscore: float,
        volume_btc: float,
        volume_eth: float,
        raw_direction: str,
        timeframe: str,
    ) -> Dict[str, Any]:
        """
        Build the JSON payload that will be sent to the OpenAI model.
        """
        return {
            "btc_price": btc_price,
            "eth_price": eth_price,
            "eth_btc_ratio": ratio,
            "rsi": rsi,
            "bollinger_bands": {
                "upper": bb_upper,
                "lower": bb_lower,
            },
            "zscore": zscore,
            "volumes": {
                "btc_volume": volume_btc,
                "eth_volume": volume_eth,
            },
            "raw_direction": raw_direction,
            "timeframe": timeframe,
        }

    def _build_system_prompt(self) -> str:
        """
        Build the system prompt for the model to respond with strict JSON.
        """
        return (
            "You are a risk-aware quantitative trading validator for a market-neutral "
            "BTC/ETH pair trading strategy. You receive factual indicator values and a "
            "raw signal direction. Your tasks are:\n"
            "1) Determine if the signal should be APPROVE or REJECT.\n"
            "2) Identify the current market regime.\n"
            "3) Provide a confidence score from 0 to 100.\n"
            "4) Clearly explain the reasoning based only on the provided indicators.\n"
            "5) Provide a risk note that emphasizes hedged pair-trade nature and risks.\n"
            "You MUST respond in STRICT JSON with keys:\n"
            '{\n'
            '  "decision": "APPROVE" | "REJECT",\n'
            '  "confidence": 0-100,\n'
            '  "market_regime": "string",\n'
            '  "reason": "string",\n'
            '  "risk_note": "string"\n'
            "}\n"
            "Do not include any additional keys or text outside JSON."
        )

    def _build_user_prompt(self, payload: Dict[str, Any]) -> str:
        """
        Build the user message including all required numeric fields and context.
        """
        return (
            "Evaluate the following BTC/ETH pair trading signal:\n\n"
            f"BTC price (USDT): {payload['btc_price']}\n"
            f"ETH price (USDT): {payload['eth_price']}\n"
            f"ETH/BTC ratio: {payload['eth_btc_ratio']}\n"
            f"RSI (14) on ratio: {payload['rsi']}\n"
            f"Bollinger Bands (20, 2) on ratio - lower: {payload['bollinger_bands']['lower']}, "
            f"upper: {payload['bollinger_bands']['upper']}\n"
            f"Z-Score (50-period): {payload['zscore']}\n"
            f"BTC volume: {payload['volumes']['btc_volume']}\n"
            f"ETH volume: {payload['volumes']['eth_volume']}\n"
            f"Raw signal direction: {payload['raw_direction']}\n"
            f"Timeframe: {payload['timeframe']}\n\n"
            "Consider whether the setup is consistent with a mean-reversion pair-trade "
            "between BTC and ETH or if the market is more likely in a trending or "
            "structural break regime where such a trade is riskier. "
            "Assess the relative strength, volatility, and volume context. "
            "Return your JSON assessment only."
        )

    def validate_signal(self, payload: Dict[str, Any]) -> AIValidationResult:
        """
        Call the OpenAI Chat Completions API to validate the signal and parse the response.
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                temperature=self.temperature,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": self._build_system_prompt()},
                    {"role": "user", "content": self._build_user_prompt(payload)},
                ],
            )
            content = response.choices[0].message.content

            data = json.loads(content)

            decision = str(data.get("decision", "REJECT")).upper()
            confidence = int(data.get("confidence", 0))
            market_regime = str(data.get("market_regime", "unknown"))
            reason = str(data.get("reason", "No reason provided."))
            risk_note = str(
                data.get(
                    "risk_note",
                    "Pair trading involves risks including divergence and structural breaks.",
                )
            )

            if confidence < self.min_confidence or decision not in ("APPROVE", "REJECT"):
                decision = "REJECT"

            return AIValidationResult(
                decision=decision,
                confidence=confidence,
                market_regime=market_regime,
                reason=reason,
                risk_note=risk_note,
            )

        except Exception as exc:
            return AIValidationResult(
                decision="REJECT",
                confidence=0,
                market_regime="error",
                reason=f"Failed to validate via AI: {exc}",
                risk_note=(
                    "Signal automatically rejected due to AI validation error. "
                    "No trade should be taken based on this alert."
                ),
            )

