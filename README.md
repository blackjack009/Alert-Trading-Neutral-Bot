# BTC–ETH Pair Trading & Delta-Neutral Bots

This repository contains two distinct implementations of a BTC–ETH pair trading bot. Both bots aim to identify statistical arbitrage opportunities between Bitcoin (BTC) and Ethereum (ETH) futures, but they differ in complexity, configuration, and features.

## 📂 Project Structure

- **[main.py](file:///Users/blackrooted/Documents/Github%20Upload/ALERT-TRADING/main.py)**: Entry point for the **Delta-Neutral Futures Alert Bot** (Simpler, Env-based).
- **[btc_eth_pair_bot/](file:///Users/blackrooted/Documents/Github%20Upload/ALERT-TRADING/btc_eth_pair_bot/)**: Directory containing the **Advanced Pair Trading Bot** (Advanced, YAML-based, SQLite state).

---

## 🤖 Bot 1: Delta-Neutral Futures Alert Bot (Root Version)

A lightweight, environment-variable configured bot designed for simplicity and delta-neutral monitoring.

### Features
- **Market Neutral Default**: Defaults to "Wait Mode" to protect capital.
- **Metrics**: Monitors Spread, Z-Score (50-period), Correlation (0.7 threshold), and Funding Rates.
- **AI Context**: Uses OpenAI to interpret market regime (Trending/Mean-Reverting) without triggering trades directly.
- **Configuration**: Fully managed via `.env`.

### 🚀 Setup & Usage

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configuration**:
   - Copy `.env.example` to `.env`:
     ```bash
     cp .env.example .env
     ```
   - Edit `.env` with your API keys:
     - `BYBIT_API_KEY`, `BYBIT_API_SECRET`
     - `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
     - `OPENAI_API_KEY`

3. **Run**:
   ```bash
   python main.py
   ```

### 🧠 Logic ([main.py](file:///Users/blackrooted/Documents/Github%20Upload/ALERT-TRADING/main.py))
- **Signal Logic**:
  - **Long ETH / Short BTC**: Spread ≥ 1.5%, Z-Score ≥ 2.0, Correlation ≥ 0.7.
  - **Short ETH / Long BTC**: Spread ≤ -1.5%, Z-Score ≤ -2.0, Correlation ≥ 0.7.
- **Notification**: Sends a Telegram message every cycle (default 60s) with market stats and AI analysis.

---

## 🤖 Bot 2: Advanced Pair Trading Bot (Folder Version)

A more sophisticated version featuring state persistence, advanced scheduling, and YAML-based configuration.

### Features
- **State Persistence**: Uses SQLite (`state.db`) to track signals and prevent spam/duplicates.
- **Market Outlooks**: Periodic analysis (30m, 1h, 4h, 1d) scheduled independently of the main loop.
- **AI Validator**: Validates signals with a confidence score and provides a "Go/No-Go" decision.
- **YAML Config**: Centralized settings for symbols, timeframes, and API keys.

### 🚀 Setup & Usage

1. **Install Dependencies**:
   ```bash
   pip install -r btc_eth_pair_bot/requirements.txt
   ```

2. **Configuration**:
   - Edit **[btc_eth_pair_bot/config/settings.yaml](file:///Users/blackrooted/Documents/Github%20Upload/ALERT-TRADING/btc_eth_pair_bot/config/settings.yaml)**:
     - Add your `telegram_bot_token`, `telegram_chat_id`.
     - Add `openai_api_key` and `bybit_api_key`/`secret`.
   - Tuning thresholds in **[btc_eth_pair_bot/config/thresholds.yaml](file:///Users/blackrooted/Documents/Github%20Upload/ALERT-TRADING/btc_eth_pair_bot/config/thresholds.yaml)**.

3. **Run**:
   ```bash
   python btc_eth_pair_bot/main.py
   ```

### 🧠 Logic ([btc_eth_pair_bot/main.py](file:///Users/blackrooted/Documents/Github%20Upload/ALERT-TRADING/btc_eth_pair_bot/main.py))
- **Scheduler**: Runs market outlooks at specific intervals (e.g., every 30 mins, 4 hours).
- **AI Analysis**:
  - **Validator**: Checks entry signals against current market structure.
  - **Analyzer**: Provides broad market outlooks.
- **Database**: Stores the timestamp of the last signal to enforce cooldowns (default 45 mins).

---

## 🔑 Key Configuration Files

### 1. `.env` (For Bot 1)
| Variable | Description |
|----------|-------------|
| `BYBIT_API_KEY` | Your Bybit API Key |
| `TELEGRAM_BOT_TOKEN` | Bot Father token |
| `OPENAI_API_KEY` | OpenAI API Key (GPT-4) |
| `SPREAD_THRESHOLD_PCT` | Spread % to trigger signal (default 1.5) |
| `ZSCORE_THRESHOLD` | Z-Score trigger (default 2.0) |

### 2. `settings.yaml` (For Bot 2)
| Key | Description |
|-----|-------------|
| `timeframe` | Primary trading timeframe (e.g., "15m") |
| `candle_limit` | Number of candles to fetch (e.g., 200) |
| `outlook_timeframes` | List of timeframes for periodic market summaries |
| `min_confidence` | Minimum AI confidence score (0-100) to validate a trade |

---

## ⚠️ Disclaimer

**This software is for educational purposes only.**
- Cryptocurrency trading involves high risk.
- These bots are experimental and may contain bugs.
- **Always** test on Testnet before using real funds.
- The authors are not responsible for any financial losses incurred.
