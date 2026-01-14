import logging
from typing import Dict

import requests

from core.ai_context import AIContextResult
from core.signal_engine import MarketState

logger = logging.getLogger(__name__)


class TelegramNotifier:
    TELEGRAM_API_BASE = "https://api.telegram.org"

    def __init__(
        self,
        bot_token: str,
        chat_id: str,
        timeout_seconds: int = 10,
    ) -> None:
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
            resp = requests.post(url, json=payload, timeout=self.timeout_seconds)
            if not resp.ok:
                logger.error(
                    "Telegram send_message failed: status=%s body=%s",
                    resp.status_code,
                    resp.text,
                )
        except Exception:
            logger.exception("Telegram send_message exception")

    def format_neutral_message(
        self,
        timeframe_metrics: Dict[str, Dict[str, float]],
        neutral_confidence: float,
        ai_ctx: AIContextResult,
    ) -> str:
        lines = [
            "🟡 *MARKET NEUTRAL — WAIT MODE*",
            "",
            "This delta-neutral BTC–ETH system currently sees no high-conviction edge.",
            "",
        ]
        for tf, m in timeframe_metrics.items():
            lines.extend(
                [
                    f"⏱ *{tf}*",
                    f"- BTC price: `{m['btc_price']:.2f}`",
                    f"- ETH price: `{m['eth_price']:.2f}`",
                    f"- Spread (ETH - BTC): `{m['spread_pct']:+.2f}%`",
                    f"- Z-Score(spread): `{m['zscore']:.2f}`",
                    f"- Correlation: `{m['correlation']:.2f}`",
                    f"- Volatility: `{m['volatility']:.2f}`",
                    f"- Funding diff (ETH - BTC): `{m['funding_diff']:+.6f}`",
                    "",
                ]
            )
        lines.extend(
            [
                f"Neutral Confidence Score: `{neutral_confidence:.1f}` / 100",
                "",
                "*AI Context*",
                f"- Regime: `{ai_ctx.regime}`",
                f"- Relative strength: `{ai_ctx.relative_strength}`",
                f"- Mean reversion probability: `{ai_ctx.mean_reversion_probability:.1f}`%",
                f"- Confidence: `{ai_ctx.confidence:.1f}`%",
                f"- Risk narrative: {ai_ctx.risk_narrative}",
                "",
                "Waiting = capital protection. No trade is a valid and preferred outcome.",
                "",
                "⚠️ Not financial advice.",
            ]
        )
        return "\n".join(lines)

    def format_signal_message(
        self,
        state: MarketState,
        driving_timeframe: str,
        tf_metrics: Dict[str, float],
        ema_trend: Dict[str, str],
        ai_ctx: AIContextResult,
    ) -> str:
        if state == MarketState.LONG_ETH_SHORT_BTC:
            state_label = "🟢 DELTA-NEUTRAL SIGNAL — LONG ETH / SHORT BTC"
        elif state == MarketState.SHORT_ETH_LONG_BTC:
            state_label = "🔵 DELTA-NEUTRAL SIGNAL — SHORT ETH / LONG BTC"
        else:
            state_label = "🟡 MARKET NEUTRAL"

        lines = [
            state_label,
            "",
            f"Timeframe: *{driving_timeframe}*",
            "",
            "*Prices*",
            f"- BTC price: `{tf_metrics['btc_price']:.2f}`",
            f"- ETH price: `{tf_metrics['eth_price']:.2f}`",
            "",
            "*EMA Trend Structure*",
            f"- BTC: `{ema_trend['BTC']}`",
            f"- ETH: `{ema_trend['ETH']}`",
            "",
            "*Pair Metrics*",
            f"- Spread (ETH - BTC): `{tf_metrics['spread_pct']:+.2f}%`",
            f"- Z-Score(spread): `{tf_metrics['zscore']:.2f}`",
            f"- Correlation: `{tf_metrics['correlation']:.2f}`",
            f"- Funding diff (ETH - BTC): `{tf_metrics['funding_diff']:+.6f}`",
            "",
            "*AI Context*",
            f"- Regime: `{ai_ctx.regime}`",
            f"- Relative strength: `{ai_ctx.relative_strength}`",
            f"- Mean reversion probability: `{ai_ctx.mean_reversion_probability:.1f}`%",
            f"- Confidence: `{ai_ctx.confidence:.1f}`%",
            f"- Risk narrative: {ai_ctx.risk_narrative}",
            "",
            "Reminder: equal USD notional on BTC and ETH legs to remain delta-neutral.",
            "",
            "⚠️ Not financial advice.",
        ]
        return "\n".join(lines)

