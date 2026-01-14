import os
from dataclasses import dataclass
from typing import Tuple


@dataclass
class ExchangeConfig:
    api_key: str
    api_secret: str
    testnet: bool
    timeout_ms: int


@dataclass
class TelegramConfig:
    bot_token: str
    chat_id: str


@dataclass
class OpenAIConfig:
    api_key: str
    model: str


@dataclass
class BotConfig:
    timeframes: Tuple[str, ...]
    lookback: int
    zscore_lookback: int
    spread_threshold_pct: float
    zscore_threshold: float
    correlation_threshold: float


@dataclass
class AppConfig:
    exchange: ExchangeConfig
    telegram: TelegramConfig
    openai: OpenAIConfig
    bot: BotConfig


def _env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def load_config() -> AppConfig:
    exchange = ExchangeConfig(
        api_key=_env("BYBIT_API_KEY"),
        api_secret=_env("BYBIT_API_SECRET"),
        testnet=os.environ.get("BYBIT_TESTNET", "false").lower() == "true",
        timeout_ms=int(os.environ.get("BYBIT_TIMEOUT_MS", "10000")),
    )
    telegram = TelegramConfig(
        bot_token=_env("TELEGRAM_BOT_TOKEN"),
        chat_id=_env("TELEGRAM_CHAT_ID"),
    )
    openai_cfg = OpenAIConfig(
        api_key=_env("OPENAI_API_KEY"),
        model=os.environ.get("OPENAI_MODEL", "gpt-4.1-mini"),
    )
    bot_cfg = BotConfig(
        timeframes=("30m", "1h", "4h"),
        lookback=int(os.environ.get("LOOKBACK_CANDLES", "200")),
        zscore_lookback=int(os.environ.get("ZSCORE_LOOKBACK", "50")),
        spread_threshold_pct=float(os.environ.get("SPREAD_THRESHOLD_PCT", "1.5")),
        zscore_threshold=float(os.environ.get("ZSCORE_THRESHOLD", "2.0")),
        correlation_threshold=float(os.environ.get("CORRELATION_THRESHOLD", "0.7")),
    )
    return AppConfig(
        exchange=exchange,
        telegram=telegram,
        openai=openai_cfg,
        bot=bot_cfg,
    )

