import logging
from dataclasses import dataclass
from typing import Dict, List

from openai import OpenAI


logger = logging.getLogger(__name__)


@dataclass
class AIMarketView:
    symbol: str
    timeframe: str
    bias: str
    confidence: float
    summary: str


class AIAnalyzer:
    def __init__(
        self,
        api_key: str,
        model: str,
        temperature: float = 0.2,
    ) -> None:
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.temperature = temperature

    def build_prompt(
        self,
        snapshot: Dict[str, Dict[str, float]],
        timeframe: str,
    ) -> str:
        lines: List[str] = [
            "You are an AI assistant providing market-neutral futures market intelligence.",
            "Task: classify bias (Bullish, Bearish, Sideways), give 0-100 confidence, and a short actionable summary.",
            "Do not give financial advice or price targets.",
            "",
            f"Timeframe: {timeframe}",
            "",
        ]
        for symbol, vals in snapshot.items():
            lines.append(f"{symbol}:")
            lines.append(f"- Price: {vals['price']}")
            lines.append(f"- EMA20: {vals['ema20']}")
            lines.append(f"- EMA50: {vals['ema50']}")
            lines.append(f"- EMA200: {vals['ema200']}")
            lines.append(f"- RSI14: {vals['rsi']}")
            lines.append(f"- TrendState: {vals['trend_state']}")
            if "spread" in vals:
                lines.append(f"- Spread: {vals['spread']}")
            lines.append("")
        lines.append(
            "Respond in strict JSON list form: "
            "[{\"symbol\": \"BTC\", \"bias\": \"Bullish|Bearish|Sideways\", "
            "\"confidence\": 0-100, \"summary\": \"short text\"}, ...]"
        )
        return "\n".join(lines)

    def analyze(
        self,
        snapshot: Dict[str, Dict[str, float]],
        timeframe: str,
    ) -> List[AIMarketView]:
        if not snapshot:
            return []
        prompt = self.build_prompt(snapshot=snapshot, timeframe=timeframe)
        try:
            logger.info("Calling OpenAI model %s for timeframe %s", self.model, timeframe)
            resp = self.client.responses.create(
                model=self.model,
                input=prompt,
                temperature=self.temperature,
            )
            content = resp.output[0].content[0].text
        except Exception:
            logger.exception("OpenAI call failed, returning empty AI views.")
            return []

        try:
            import json

            data = json.loads(content)
            views: List[AIMarketView] = []
            for item in data:
                views.append(
                    AIMarketView(
                        symbol=str(item.get("symbol", "")),
                        timeframe=timeframe,
                        bias=str(item.get("bias", "")),
                        confidence=float(item.get("confidence", 0.0)),
                        summary=str(item.get("summary", "")),
                    )
                )
            return views
        except Exception:
            logger.exception("Failed to parse AI JSON response.")
            return []

