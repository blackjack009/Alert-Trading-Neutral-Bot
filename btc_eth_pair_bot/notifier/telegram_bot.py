import logging

import requests

from core.ai_validator import AIValidationResult


logger = logging.getLogger(__name__)


class TelegramNotifier:
    """
    Telegram notifier for sending formatted pair trading alerts.
    """

    TELEGRAM_API_BASE = "https://api.telegram.org"

    def __init__(self, bot_token: str, chat_id: str) -> None:
        """
        Initialize with bot token and target chat ID.
        """
        self.bot_token = bot_token
        self.chat_id = chat_id

    def _build_url(self, method: str) -> str:
        """
        Build full Telegram API URL for a given method.
        """
        return f"{self.TELEGRAM_API_BASE}/bot{self.bot_token}/{method}"

    def send_message(self, text: str) -> None:
        """
        Send a plain text message via Telegram Bot API.
        """
        url = self._build_url("sendMessage")
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }
        try:
            response = requests.post(url, json=payload, timeout=10)
            if not response.ok:
                logger.error(
                    "Failed to send Telegram message: %s - %s",
                    response.status_code,
                    response.text,
                )
        except Exception as exc:
            logger.exception("Error sending Telegram message: %s", exc)

    def format_alert_message(
        self,
        direction: str,
        timeframe: str,
        ai_result: AIValidationResult,
        ratio: float,
        rsi: float,
        bb_upper: float,
        bb_lower: float,
        zscore: float,
        btc_price: float,
        eth_price: float,
    ) -> str:
        """
        Format a comprehensive alert message including indicators and AI assessment.
        """
        disclaimer = (
            "⚠️ Risk Disclaimer: This is a *market-neutral BTC/ETH pair trading alert* "
            "generated for informational and educational purposes only. "
            "It is *not* financial advice. Trading crypto assets carries significant "
            "risk, including potential loss of capital. Always perform your own "
            "analysis and use appropriate risk management."
        )

        pair_warning = (
            "🔁 *PAIR-TRADE ONLY WARNING*\n"
            "This signal is designed strictly for *hedged BTC/ETH pair trading* "
            "(e.g., long one leg and short the other) to remain market-neutral. "
            "It is *not* intended for outright directional exposure on BTC or ETH alone."
        )

        message_lines = [
            "📊 *BTC–ETH Pair Trading Alert*",
            "",
            f"*Direction:* `{direction}`",
            f"*Timeframe:* `{timeframe}`",
            "",
            "*Prices*",
            f"- BTCUSDT: `{btc_price:.2f}`",
            f"- ETHUSDT: `{eth_price:.2f}`",
            f"- ETH/BTC ratio: `{ratio:.6f}`",
            "",
            "*Indicators (ETH/BTC)*",
            f"- RSI(14): `{rsi:.2f}`",
            f"- Bollinger Bands(20, 2): lower=`{bb_lower:.6f}`, upper=`{bb_upper:.6f}`",
            f"- Z-Score (50): `{zscore:.2f}`",
            "",
            "*AI Validation*",
            f"- Decision: `{ai_result.decision}`",
            f"- Confidence: `{ai_result.confidence}` / 100",
            f"- Regime: `{ai_result.market_regime}`",
            f"- Reason: {ai_result.reason}",
            f"- Risk Note: {ai_result.risk_note}",
            "",
            pair_warning,
            "",
            disclaimer,
        ]

        return "\n".join(message_lines)

