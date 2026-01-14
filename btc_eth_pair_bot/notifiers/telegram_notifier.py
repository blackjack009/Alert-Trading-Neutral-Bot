import logging
from typing import Iterable, List

import requests

from ai.ai_analyzer import AIMarketView
from core.ai_validator import AIValidationResult


logger = logging.getLogger(__name__)


class TelegramNotifier:
    TELEGRAM_API_BASE = "https://api.telegram.org"

    def __init__(self, bot_token: str, chat_id: str, timeout_seconds: int = 10) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout_seconds = timeout_seconds

    def _build_url(self, method: str) -> str:
        return f"{self.TELEGRAM_API_BASE}/bot{self.bot_token}/{method}"

    def send_message(self, text: str) -> None:
        url = self._build_url("sendMessage")
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }
        try:
            response = requests.post(
                url,
                json=payload,
                timeout=self.timeout_seconds,
            )
            if not response.ok:
                logger.error(
                    "Telegram send_message failed: status=%s body=%s",
                    response.status_code,
                    response.text,
                )
        except Exception:
            logger.exception("Telegram send_message exception")

    def format_pair_signal_alert(
        self,
        signal_type: str,
        btc_price: float,
        eth_price: float,
        btc_trend: str,
        eth_trend: str,
        spread_pct: float,
        timeframe: str,
        ai_summary: str,
        ai_confidence: float,
    ) -> str:
        lines = [
            "📊 *BTC–ETH Futures Pair Signal*",
            "",
            f"*Signal:* `{signal_type}`",
            f"*Timeframe:* `{timeframe}`",
            "",
            "*Prices & Trend*",
            f"- BTCUSDT: `{btc_price:.2f}` | Trend: `{btc_trend}`",
            f"- ETHUSDT: `{eth_price:.2f}` | Trend: `{eth_trend}`",
            "",
            f"*Spread (ETH - BTC):* `{spread_pct:+.2f}%`",
            "",
            "*AI Confirmation*",
            f"- Summary: {ai_summary}",
            f"- Confidence: `{ai_confidence:.1f}` / 100",
        ]
        return "\n".join(lines)

    def format_market_outlook(
        self,
        timeframe: str,
        snapshot: dict,
        ai_views: Iterable[AIMarketView],
    ) -> str:
        lines: List[str] = [
            f"🧭 *Market Outlook {timeframe}*",
            "",
        ]
        for symbol, vals in snapshot.items():
            lines.append(f"📊 *{symbol}*")
            lines.append(f"Price: `{vals['price']:.2f}`")
            lines.append(
                "EMA20 / EMA50 / EMA200: "
                f"`{vals['ema20']:.2f}` / `{vals['ema50']:.2f}` / `{vals['ema200']:.2f}`"
            )
            lines.append(f"RSI(14): `{vals['rsi']:.1f}`")
            if "trend_state" in vals:
                lines.append(f"Trend: `{vals['trend_state']}`")
            if "spread" in vals:
                lines.append(f"Spread: `{vals['spread']:+.2f}%`")
            view = next((v for v in ai_views if v.symbol == symbol), None)
            if view is not None:
                lines.append(f"AI Bias: `{view.bias}`")
                lines.append(f"Confidence: `{view.confidence:.1f}`%")
                lines.append(f"AI: {view.summary}")
            lines.append("")
        return "\n".join(lines)

