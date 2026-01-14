import time
import logging
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, Optional

import ccxt
import pandas as pd
import yaml

from core.data_fetcher import BybitDataFetcher
from core.ratio_engine import RatioEngine
from core.indicator_engine import IndicatorEngine
from core.signal_engine import SignalEngine, RawSignal
from core.ai_validator import AIValidator, AIValidationResult
from core.indicators import Indicators, PairAnalytics
from core.pair_strategy import PairStrategy
from ai.ai_analyzer import AIAnalyzer
from schedulers.timeframe_scheduler import TimeframeScheduler
from notifiers.telegram_notifier import TelegramNotifier


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("btc_eth_pair_bot")


def load_yaml_config(path: Path) -> Dict[str, Any]:
    """
    Load YAML configuration from a file path.
    """
    with path.open("r") as f:
        return yaml.safe_load(f)


def init_state_db(db_path: Path) -> sqlite3.Connection:
    """
    Initialize SQLite database connection and required tables.
    Ensures that the state table for cooldown tracking exists.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS signal_state (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            direction TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            last_signal_ts INTEGER NOT NULL,
            UNIQUE(direction, timeframe)
        )
        """
    )
    conn.commit()
    return conn


def get_last_signal_timestamp(
    conn: sqlite3.Connection, direction: str, timeframe: str
) -> Optional[int]:
    """
    Retrieve the last signal timestamp (epoch seconds) for a given direction and timeframe.
    Returns None if no entry is found.
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT last_signal_ts
        FROM signal_state
        WHERE direction = ? AND timeframe = ?
        """,
        (direction, timeframe),
    )
    row = cursor.fetchone()
    return int(row[0]) if row else None


def update_last_signal_timestamp(
    conn: sqlite3.Connection, direction: str, timeframe: str, ts: int
) -> None:
    """
    Upsert the last signal timestamp for a given direction and timeframe.
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO signal_state (direction, timeframe, last_signal_ts)
        VALUES (?, ?, ?)
        ON CONFLICT(direction, timeframe)
        DO UPDATE SET last_signal_ts = excluded.last_signal_ts
        """,
        (direction, timeframe, ts),
    )
    conn.commit()


def is_on_cooldown(
    conn: sqlite3.Connection,
    direction: str,
    timeframe: str,
    now_ts: int,
    cooldown_minutes: int,
) -> bool:
    """
    Check if a signal for the given direction and timeframe is still on cooldown.
    """
    last_ts = get_last_signal_timestamp(conn, direction, timeframe)
    if last_ts is None:
        return False
    elapsed_minutes = (now_ts - last_ts) / 60.0
    return elapsed_minutes < cooldown_minutes


def main() -> None:
    """
    Main loop orchestrating data fetch, indicator computation, AI validation, and alerting.
    """
    base_dir = Path(__file__).resolve().parent

    settings_path = base_dir / "config" / "settings.yaml"
    settings = load_yaml_config(settings_path)

    exchange_name = settings["exchange_name"]
    timeframe = settings["timeframe"]
    candle_limit = int(settings["candle_limit"])
    polling_interval_seconds = int(settings["polling_interval_seconds"])

    telegram_bot_token = settings.get("telegram_bot_token")
    telegram_chat_id = settings.get("telegram_chat_id")
    if not telegram_bot_token or telegram_bot_token.startswith("YOUR_"):
        logger.error("Invalid telegram_bot_token in settings.yaml. Exiting.")
        raise SystemExit(1)
    if not telegram_chat_id or telegram_chat_id.startswith("YOUR_"):
        logger.error("Invalid telegram_chat_id in settings.yaml. Exiting.")
        raise SystemExit(1)

    bybit_api_key = settings.get("bybit_api_key") or None
    bybit_api_secret = settings.get("bybit_api_secret") or None

    db_path = base_dir / "data" / "state.db"
    conn = init_state_db(db_path)

    exchange_class = getattr(ccxt, exchange_name)
    exchange_config: Dict[str, Any] = {
        "enableRateLimit": True,
        "options": {"defaultType": settings.get("market_type", "swap")},
    }
    if bybit_api_key and bybit_api_secret:
        exchange_config["apiKey"] = bybit_api_key
        exchange_config["secret"] = bybit_api_secret

    exchange = exchange_class(exchange_config)
    exchange.has["fetchCurrencies"] = False

    data_fetcher = BybitDataFetcher(exchange=exchange)
    ratio_engine = RatioEngine()
    indicator_engine = IndicatorEngine()
    indicators = Indicators()
    pair_analytics = PairAnalytics()
    pair_strategy = PairStrategy(
        spread_threshold=1.0,
        zscore_threshold=1.5,
    )
    ai_validator = AIValidator(
        api_key=settings["openai_api_key"],
        model=settings["openai_model"],
        temperature=0.2,
        min_confidence=50.0,
    )
    ai_analyzer = AIAnalyzer(
        api_key=settings["openai_api_key"],
        model=settings["openai_model"],
        temperature=0.2,
    )
    telegram_notifier = TelegramNotifier(
        bot_token=telegram_bot_token,
        chat_id=telegram_chat_id,
    )

    logger.info("Starting BTC–ETH Pair Trading Alert Bot main loop...")
    telegram_notifier.send_message("✅ BTC–ETH Pair Alert Bot STARTED successfully")

    heartbeat_interval_minutes = 60

    outlook_timeframes = settings.get("outlook_timeframes", ["30m", "1h", "4h", "1d"])
    outlook_intervals = settings.get(
        "outlook_intervals_seconds",
        {"30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400},
    )
    scheduler = TimeframeScheduler(intervals_seconds=outlook_intervals)

    futures_symbols = settings.get("futures_symbols", {})

    def heartbeat_worker() -> None:
        while True:
            time.sleep(heartbeat_interval_minutes * 60)
            try:
                telegram_notifier.send_message("💓 Bot alive | BTC–ETH Pair Alert running")
            except Exception as exc:
                logger.exception("Heartbeat send failed: %s", exc)

    heartbeat_thread = threading.Thread(
        target=heartbeat_worker,
        name="heartbeat-thread",
        daemon=True,
    )
    heartbeat_thread.start()

    while True:
        loop_start_ts = int(time.time())
        try:
            multi_dfs = data_fetcher.fetch_multiple_assets(
                symbols=futures_symbols,
                timeframe=timeframe,
                limit=candle_limit,
            )

            btc_df = multi_dfs.get("BTC")
            eth_df = multi_dfs.get("ETH")
            if btc_df is None or eth_df is None:
                logger.warning("Missing BTC or ETH data for timeframe loop, skipping.")
                time.sleep(polling_interval_seconds)
                continue

            btc_price = float(btc_df["close"].iloc[-1])
            eth_price = float(eth_df["close"].iloc[-1])

            if len(btc_df) > 1:
                btc_prev_close = float(btc_df["close"].iloc[-2])
            else:
                btc_prev_close = btc_price
            if len(eth_df) > 1:
                eth_prev_close = float(eth_df["close"].iloc[-2])
            else:
                eth_prev_close = eth_price

            btc_pct_change = (
                ((btc_price - btc_prev_close) / btc_prev_close) * 100.0
                if btc_prev_close != 0
                else 0.0
            )
            eth_pct_change = (
                ((eth_price - eth_prev_close) / eth_prev_close) * 100.0
                if eth_prev_close != 0
                else 0.0
            )
            spread_pct = eth_pct_change - btc_pct_change

            ratio_df = ratio_engine.compute_ratio_series(
                btc_df=btc_df,
                eth_df=eth_df,
            )
            indicators_df = indicator_engine.compute_indicators(ratio_df=ratio_df)
            if indicators_df.empty:
                logger.warning("Indicator DataFrame is empty, skipping this iteration.")
                time.sleep(polling_interval_seconds)
                continue

            latest_row = indicators_df.iloc[-1]

            spread_series = pair_analytics.compute_relative_return(
                base=btc_df["close"],
                quote=eth_df["close"],
            )
            pair_df = pair_analytics.compute_spread_and_zscore(spread_series)
            pair_signal = pair_strategy.detect_pair_signal(pair_df)
            if pair_signal is not None:
                btc_trend = "Bullish" if btc_price > btc_df["close"].ewm(span=50, adjust=False).mean().iloc[-1] else "Bearish"
                eth_trend = "Bullish" if eth_price > eth_df["close"].ewm(span=50, adjust=False).mean().iloc[-1] else "Bearish"
                ai_views = ai_analyzer.analyze(
                    snapshot={
                        "BTC": {
                            "price": btc_price,
                            "ema20": indicators.ema(btc_df["close"], 20).iloc[-1],
                            "ema50": indicators.ema(btc_df["close"], 50).iloc[-1],
                            "ema200": indicators.ema(btc_df["close"], 200).iloc[-1],
                            "rsi": indicators.rsi(btc_df["close"], 14).iloc[-1],
                            "trend_state": btc_trend,
                            "spread": spread_pct,
                        },
                        "ETH": {
                            "price": eth_price,
                            "ema20": indicators.ema(eth_df["close"], 20).iloc[-1],
                            "ema50": indicators.ema(eth_df["close"], 50).iloc[-1],
                            "ema200": indicators.ema(eth_df["close"], 200).iloc[-1],
                            "rsi": indicators.rsi(eth_df["close"], 14).iloc[-1],
                            "trend_state": eth_trend,
                            "spread": spread_pct,
                        },
                    },
                    timeframe=timeframe,
                )
                btc_ai = next((v for v in ai_views if v.symbol == "BTC"), None)
                ai_summary = btc_ai.summary if btc_ai is not None else ""
                ai_conf = btc_ai.confidence if btc_ai is not None else 0.0
                alert_message = telegram_notifier.format_pair_signal_alert(
                    signal_type=pair_signal.signal_type.value,
                    btc_price=btc_price,
                    eth_price=eth_price,
                    btc_trend=btc_trend,
                    eth_trend=eth_trend,
                    spread_pct=pair_signal.spread_pct,
                    timeframe=timeframe,
                    ai_summary=ai_summary,
                    ai_confidence=ai_conf,
                )
                telegram_notifier.send_message(alert_message)

            now_ts = int(time.time())
            for tf in outlook_timeframes:
                if not scheduler.should_run(tf, now_ts=now_ts):
                    continue
                snapshot = {}
                for symbol, df in multi_dfs.items():
                    price = float(df["close"].iloc[-1])
                    ema20 = indicators.ema(df["close"], 20).iloc[-1]
                    ema50 = indicators.ema(df["close"], 50).iloc[-1]
                    ema200 = indicators.ema(df["close"], 200).iloc[-1]
                    rsi_val = indicators.rsi(df["close"], 14).iloc[-1]
                    if price > ema50 > ema200:
                        trend_state = "Bullish"
                    elif price < ema50 < ema200:
                        trend_state = "Bearish"
                    else:
                        trend_state = "Ranging"
                    snapshot[symbol] = {
                        "price": price,
                        "ema20": ema20,
                        "ema50": ema50,
                        "ema200": ema200,
                        "rsi": rsi_val,
                        "trend_state": trend_state,
                    }
                ai_views = ai_analyzer.analyze(snapshot=snapshot, timeframe=tf)
                outlook_message = telegram_notifier.format_market_outlook(
                    timeframe=tf,
                    snapshot=snapshot,
                    ai_views=ai_views,
                )
                telegram_notifier.send_message(outlook_message)

        except Exception as e:
            logger.exception("Error in main loop: %s", e)

        elapsed = int(time.time()) - loop_start_ts
        sleep_time = max(1, polling_interval_seconds - elapsed)
        time.sleep(sleep_time)


if __name__ == "__main__":
    main()
