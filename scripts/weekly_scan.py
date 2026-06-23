"""
Monster Screener weekly scan runner.
Phase 2: Live Alpha Vantage technical data test.
"""

from datetime import datetime
from pathlib import Path
import os
import time
import requests
import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
LATEST_SCAN = DATA_DIR / "latest_scan.csv"
SCAN_HISTORY = DATA_DIR / "scan_history.csv"

load_dotenv(ROOT / ".env")

API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY")

TICKERS = ["FIVN", "QRVO", "YOU", "PCOR", "ALKT"]
def get_company_overview(ticker):
    return alpha_request({
        "function": "OVERVIEW",
        "symbol": ticker
    })
def alpha_request(params):
    url = "https://www.alphavantage.co/query"
    params["apikey"] = API_KEY
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def get_indicator(ticker, function, key_name):
    data = alpha_request({
        "function": function,
        "symbol": ticker,
        "interval": "daily",
        "time_period": 14,
        "series_type": "close",
    })

    if key_name not in data:
        return None

    latest_date = sorted(data[key_name].keys())[-1]
    latest_values = data[key_name][latest_date]
    return latest_values


def get_rsi(ticker):
    values = get_indicator(ticker, "RSI", "Technical Analysis: RSI")
    if not values:
        return None
    return float(values["RSI"])


def get_macd(ticker):
    data = alpha_request({
        "function": "MACD",
        "symbol": ticker,
        "interval": "daily",
        "series_type": "close",
    })

    key = "Technical Analysis: MACD"
    if key not in data:
        return None, None, "Unknown"

    latest_date = sorted(data[key].keys())[-1]
    values = data[key][latest_date]

    macd = float(values["MACD"])
    signal = float(values["MACD_Signal"])

    status = "Bullish" if macd > signal else "Bearish"
    return macd, signal, status


def get_stoch(ticker):
    data = alpha_request({
        "function": "STOCH",
        "symbol": ticker,
        "interval": "daily",
    })

    key = "Technical Analysis: STOCH"
    if key not in data:
        return None, None

    latest_date = sorted(data[key].keys())[-1]
    values = data[key][latest_date]

    return float(values["SlowK"]), float(values["SlowD"])


def get_sma(ticker, period):
    data = alpha_request({
        "function": "SMA",
        "symbol": ticker,
        "interval": "daily",
        "time_period": period,
        "series_type": "close",
    })

    key = "Technical Analysis: SMA"
    if key not in data:
        return None

    latest_date = sorted(data[key].keys())[-1]
    return float(data[key][latest_date]["SMA"])


def safe_number(value, default=None):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def calculate_technical_score(row):
    score = 0
    notes = []

    rsi = safe_number(row.get("RSI"))
    stoch_k = safe_number(row.get("Stoch %K"))
    sma_50 = safe_number(row.get("SMA 50"))
    sma_200 = safe_number(row.get("SMA 200"))
    macd_status = row.get("MACD", "Unknown")

    if rsi is not None:
        if 50 <= rsi <= 65:
            score += 25
            notes.append("RSI in healthy momentum range")
        elif 45 <= rsi < 50:
            score += 15
            notes.append("RSI improving but not confirmed")
        elif 65 < rsi <= 75:
            score += 12
            notes.append("RSI strong but becoming extended")
        elif rsi > 75:
            score += 3
            notes.append("RSI extended")

    if macd_status == "Bullish":
        score += 30
        notes.append("MACD bullish")
    elif macd_status == "Neutral":
        score += 10
        notes.append("MACD neutral")

    if stoch_k is not None:
        if 50 <= stoch_k <= 80:
            score += 20
            notes.append("Stochastic confirms momentum")
        elif 40 <= stoch_k < 50:
            score += 10
            notes.append("Stochastic improving")
        elif stoch_k > 80:
            score += 5
            notes.append("Stochastic extended")

    if sma_50 is not None and sma_200 is not None:
        if sma_50 > sma_200:
            score += 25
            notes.append("SMA 50 above SMA 200")
        else:
            notes.append("Long-term trend not confirmed")

    score = min(score, 100)

    if score >= 75:
        setup = "Bullish"
    elif score >= 55:
        setup = "Improving"
    elif score >= 35:
        setup = "Neutral"
    else:
        setup = "Weak"

    return round(score, 1), setup, "; ".join(notes)


def calculate_opportunity_score(row, technical_score):
    # Placeholder until fundamentals, valuation, AI disruption, and TAM data are added.
    base_score = 45
    technical_bonus = technical_score * 0.25
    return round(min(base_score + technical_bonus, 100), 1)


def calculate_quality_score(row):
    # Placeholder until balance sheet, margins, FCF, dilution, and debt data are added.
    return 60.0


def calculate_timing_score(row, technical_score):
    # For now, timing is mostly technical confirmation.
    return round(technical_score, 1)


def calculate_monster_score(opportunity_score, quality_score, timing_score):
    return round(
        opportunity_score * 0.40
        + quality_score * 0.35
        + timing_score * 0.25,
        1
    )


def determine_gem_status(monster_score, technical_setup):
    if monster_score >= 80 and technical_setup in ["Bullish", "Improving"]:
        return "Qualified"
    return "Watch"


def score_row(row):
    technical_score, technical_setup, technical_notes = calculate_technical_score(row)

    opportunity_score = calculate_opportunity_score(row, technical_score)
    quality_score = calculate_quality_score(row)
    timing_score = calculate_timing_score(row, technical_score)

    monster_score = calculate_monster_score(
        opportunity_score,
        quality_score,
        timing_score
    )

    row["Technical Score"] = technical_score
    row["Technical Setup"] = technical_setup
    row["Technical Notes"] = technical_notes
    row["Opportunity Score"] = opportunity_score
    row["Quality Score"] = quality_score
    row["Timing Score"] = timing_score
    row["Monster Score"] = monster_score
    row["Gem Status"] = determine_gem_status(monster_score, technical_setup)

    return row


def run_live_scan():
    if not API_KEY:
        raise ValueError("Missing ALPHA_VANTAGE_API_KEY in .env file.")

    DATA_DIR.mkdir(exist_ok=True)

    rows = []

    for ticker in TICKERS:
        print(f"Scanning {ticker}...")

        rsi = get_rsi(ticker)
        time.sleep(12)

        macd_value, macd_signal, macd_status = get_macd(ticker)
        time.sleep(12)

        stoch_k, stoch_d = get_stoch(ticker)
        time.sleep(12)

        sma_50 = get_sma(ticker, 50)
        time.sleep(12)

        sma_200 = get_sma(ticker, 200)
        time.sleep(12)

        row = {
            "Rank": 0,
            "Ticker": ticker,
            "Company": ticker,
            "Theme": "Live Technical Test",
            "Sector": "TBD",
            "Market Cap ($B)": 0,
            "Revenue Growth %": 0,
            "% Off 52W High": 0,
            "RSI": round(rsi, 1) if rsi else None,
            "MACD Value": round(macd_value, 4) if macd_value else None,
            "MACD Signal": round(macd_signal, 4) if macd_signal else None,
            "MACD": macd_status,
            "Stoch %K": round(stoch_k, 1) if stoch_k else None,
            "Stoch %D": round(stoch_d, 1) if stoch_d else None,
            "SMA 50": round(sma_50, 2) if sma_50 else None,
            "SMA 200": round(sma_200, 2) if sma_200 else None,
        }

        row = score_row(row)
        rows.append(row)

    df = pd.DataFrame(rows)
    df = df.sort_values("Monster Score", ascending=False).reset_index(drop=True)
    df["Rank"] = df.index + 1

    df.to_csv(LATEST_SCAN, index=False)

    history_row = pd.DataFrame([{
        "Scan Time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Universe Coverage": len(df),
        "Qualified Opportunities": len(df[df["Gem Status"] == "Gem"]),
        "Average Score": round(df["Monster Score"].mean(), 1),
        "Top Score": round(df["Monster Score"].max(), 1),
    }])

    if SCAN_HISTORY.exists():
        old = pd.read_csv(SCAN_HISTORY)
        history = pd.concat([old, history_row], ignore_index=True)
    else:
        history = history_row

    history.to_csv(SCAN_HISTORY, index=False)

    return df
print(get_company_overview("QRVO"))

if __name__ == "__main__":
    df = run_live_scan()
    print("Live technical scan complete.")
    print(f"Rows scanned: {len(df)}")
    print(f"Top score: {df['Monster Score'].max():.1f}")
    print(f"Saved to: {LATEST_SCAN}")