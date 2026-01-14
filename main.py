import logging
import os
import time
from typing import Dict

import ccxt
import pandas as pd
from dotenv import load_dotenv

from config import load_config
from core.ai_context import AIContextEngine
from core.data_fetcher import BybitFuturesDataFetcher
from core.indicators import (
    ema,
    returns,
    rolling_correlation,
    rolling_zscore,
    volatility,
)
from core.neutral_engine import NeutralConfidenceEngine, NeutralInput
from core.notifier import TelegramNotifier
from core.signal_engine import MarketState, SignalEngine, TimeframeMetrics


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("delta_neutral_bot")

FUTURES_SYMBOLS = {
    "BTC": "BTC/USDT:USDT",
    "ETH": "ETH/USDT:USDT",
}


def build_exchange(cfg) -> ccxt.Exchange:
    params = {
        "apiKey": cfg.exchange.api_key,
        "secret": cfg.exchange.api_secret,
        "enableRateLimit": True,
        "timeout": cfg.exchange.timeout_ms,
        "options": {"defaultType": "swap"},
    }
    if cfg.exchange.testnet:
        params["urls"] = {"api": {"public": "https://api-testnet.bybit.com"}}
    exchange = ccxt.bybit(params)
    exchange.has["fetchCurrencies"] = False
    return exchange


def compute_timeframe_metrics(
    btc_df: pd.DataFrame,
    eth_df: pd.DataFrame,
    lookback_return: int,
    zscore_lookback: int,
) -> Dict[str, float]:
    btc_ret_series = returns(btc_df["close"], periods=lookback_return)
    eth_ret_series = returns(eth_df["close"], periods=lookback_return)
    btc_ret = float(btc_ret_series.iloc[-1])
    eth_ret = float(eth_ret_series.iloc[-1])
    spread_series = eth_ret_series - btc_ret_series
    spread_pct = float(spread_series.iloc[-1])
    zscore_series = rolling_zscore(spread_series, window=zscore_lookback)
    zscore_val = float(zscore_series.iloc[-1])
    corr_series = rolling_correlation(
        returns(btc_df["close"], periods=1),
        returns(eth_df["close"], periods=1),
        window=zscore_lookback,
    )
    correlation_val = float(corr_series.iloc[-1])
    vol_series = volatility(
        returns(eth_df["close"], periods=1) - returns(btc_df["close"], periods=1),
        window=zscore_lookback,
    )
    vol_val = float(vol_series.iloc[-1])
    return {
        "btc_return": btc_ret,
        "eth_return": eth_ret,
        "spread_pct": spread_pct,
        "zscore": zscore_val,
        "correlation": correlation_val,
        "volatility": vol_val,
    }


def classify_ema_trend(df: pd.DataFrame) -> str:
    close = df["close"]
    e20 = ema(close, 20).iloc[-1]
    e50 = ema(close, 50).iloc[-1]
    e200 = ema(close, 200).iloc[-1]
    price = float(close.iloc[-1])
    if price > e50 > e200:
        return "Bullish"
    if price < e50 < e200:
        return "Bearish"
    return "Ranging"


def main() -> None:
    load_dotenv()
    cfg = load_config()

    exchange = build_exchange(cfg)
    fetcher = BybitFuturesDataFetcher(exchange=exchange)
    signal_engine = SignalEngine(
        spread_threshold_pct=cfg.bot.spread_threshold_pct,
        zscore_threshold=cfg.bot.zscore_threshold,
        correlation_threshold=cfg.bot.correlation_threshold,
    )
    neutral_engine = NeutralConfidenceEngine(
        spread_ref_pct=cfg.bot.spread_threshold_pct,
        zscore_ref=cfg.bot.zscore_threshold,
    )
    ai_engine = AIContextEngine(
        api_key=cfg.openai.api_key,
        model=cfg.openai.model,
        temperature=0.2,
    )
    notifier = TelegramNotifier(
        bot_token=cfg.telegram.bot_token,
        chat_id=cfg.telegram.chat_id,
        timeout_seconds=10,
    )

    notifier.send_message(
        "✅ BTC–ETH Delta-Neutral Futures Alert Bot started.\n"
        "Default state: 🟡 MARKET NEUTRAL — WAIT MODE."
    )

    loop_interval_seconds = int(os.environ.get("LOOP_INTERVAL_SECONDS", "60"))

    while True:
        loop_start = time.time()
        try:
            all_dfs = fetcher.fetch_all_timeframes(
                symbols=FUTURES_SYMBOLS,
                timeframes=list(cfg.bot.timeframes),
                lookback=cfg.bot.lookback,
            )

            funding_btc = fetcher.fetch_funding_rate(FUTURES_SYMBOLS["BTC"])
            funding_eth = fetcher.fetch_funding_rate(FUTURES_SYMBOLS["ETH"])
            funding_diff = funding_eth - funding_btc

            tf_metrics: Dict[str, Dict[str, float]] = {}
            timeframe_signals = []
            neutral_inputs: Dict[str, NeutralInput] = {}

            for tf in cfg.bot.timeframes:
                btc_df = all_dfs["BTC"][tf]
                eth_df = all_dfs["ETH"][tf]
                if len(btc_df) < cfg.bot.zscore_lookback + 2 or len(eth_df) < cfg.bot.zscore_lookback + 2:
                    logger.warning("Insufficient data for timeframe %s, skipping.", tf)
                    continue

                metrics = compute_timeframe_metrics(
                    btc_df=btc_df,
                    eth_df=eth_df,
                    lookback_return=1,
                    zscore_lookback=cfg.bot.zscore_lookback,
                )
                btc_price = float(btc_df["close"].iloc[-1])
                eth_price = float(eth_df["close"].iloc[-1])

                tf_metrics[tf] = {
                    "btc_price": btc_price,
                    "eth_price": eth_price,
                    "spread_pct": metrics["spread_pct"],
                    "zscore": metrics["zscore"],
                    "correlation": metrics["correlation"],
                    "volatility": metrics["volatility"],
                    "funding_diff": funding_diff,
                }

                tf_signal = signal_engine.evaluate_timeframe(
                    TimeframeMetrics(
                        timeframe=tf,
                        spread_pct=metrics["spread_pct"],
                        zscore=metrics["zscore"],
                        correlation=metrics["correlation"],
                    )
                )
                timeframe_signals.append(tf_signal)

                neutral_inputs[tf] = NeutralInput(
                    spread_pct=metrics["spread_pct"],
                    zscore=metrics["zscore"],
                    correlation=metrics["correlation"],
                    funding_diff=funding_diff,
                    volatility=metrics["volatility"],
                )

            snapshot_for_ai = {
                tf: {
                    "btc_price": m["btc_price"],
                    "eth_price": m["eth_price"],
                    "spread_pct": m["spread_pct"],
                    "zscore": m["zscore"],
                    "correlation": m["correlation"],
                    "volatility": m["volatility"],
                    "funding_diff": m["funding_diff"],
                }
                for tf, m in tf_metrics.items()
            }

            if not tf_metrics:
                notifier.send_message(
                    "🟡 MARKET NEUTRAL — insufficient data across timeframes. Waiting."
                )
                time.sleep(loop_interval_seconds)
                continue

            ai_ctx = ai_engine.analyze(snapshot_for_ai)

            overall_state = signal_engine.aggregate(timeframe_signals)
            neutral_conf = neutral_engine.compute_neutral_confidence(neutral_inputs)

            if overall_state == MarketState.MARKET_NEUTRAL:
                text = notifier.format_neutral_message(
                    timeframe_metrics=tf_metrics,
                    neutral_confidence=neutral_conf,
                    ai_ctx=ai_ctx,
                )
                notifier.send_message(text)
            else:
                non_neutral = [
                    s for s in timeframe_signals if s.state == overall_state
                ]
                non_neutral_sorted = sorted(
                    non_neutral,
                    key=lambda s: cfg.bot.timeframes.index(s.timeframe),
                )
                driving_tf = non_neutral_sorted[0].timeframe
                driving_metrics = tf_metrics[driving_tf]

                btc_df_drive = all_dfs["BTC"][driving_tf]
                eth_df_drive = all_dfs["ETH"][driving_tf]
                ema_trend = {
                    "BTC": classify_ema_trend(btc_df_drive),
                    "ETH": classify_ema_trend(eth_df_drive),
                }

                text = notifier.format_signal_message(
                    state=overall_state,
                    driving_timeframe=driving_tf,
                    tf_metrics=driving_metrics,
                    ema_trend=ema_trend,
                    ai_ctx=ai_ctx,
                )
                notifier.send_message(text)

        except Exception as exc:
            logger.exception("Error in main loop: %s", exc)
            try:
                notifier.send_message(
                    f"⚠️ Runtime error in delta-neutral bot: {exc}. System remains NEUTRAL."
                )
            except Exception:
                logger.exception("Failed to notify error to Telegram.")

        elapsed = time.time() - loop_start
        sleep_for = max(1.0, loop_interval_seconds - elapsed)
        time.sleep(sleep_for)


if __name__ == "__main__":
    main()
