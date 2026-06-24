"""
Monster Screener weekly scan runner.
Phase 2: Live Alpha Vantage technical data test.
"""

from datetime import datetime
from pathlib import Path
import os
import time
import math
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


def get_fundamentals(ticker):
    """
    Fetch fundamental data for a ticker from Alpha Vantage OVERVIEW.
    Returns a dict with safely handled missing values.
    """
    data = get_company_overview(ticker)

    # Basic Alpha Vantage response validation: detect rate-limit or error messages.
    if not isinstance(data, dict):
        print(f"Warning: unexpected Alpha Vantage response for {ticker}: {data!r}")
        data = {}
    for _k in ("Note", "Error Message", "Information"):
        if _k in data:
            print(f"Alpha Vantage warning for {ticker}: {data.get(_k)}")
            return {
                "Sector": "N/A",
                "Industry": "N/A",
                "MarketCap": 0,
                "PERatio": 0,
                "PEGRatio": 0,
                "ProfitMargin": 0,
                "RevenueTTM": 0,
                "ReturnOnEquityTTM": 0,
                "QuarterlyRevenueGrowthYOY": 0,
                "QuarterlyEarningsGrowthYOY": 0,
            }

    return {
        "Sector": data.get("Sector", "N/A"),
        "Industry": data.get("Industry", "N/A"),
        "MarketCap": safe_number(data.get("MarketCapitalization"), 0),
        "PERatio": safe_number(data.get("PERatio"), 0),
        "PEGRatio": safe_number(data.get("PEGRatio"), 0),
        "ProfitMargin": safe_number(data.get("ProfitMargin"), 0),
        "RevenueTTM": safe_number(data.get("RevenueTTM"), 0),
        "ReturnOnEquityTTM": safe_number(data.get("ReturnOnEquityTTM"), 0),
        "QuarterlyRevenueGrowthYOY": safe_number(data.get("QuarterlyRevenueGrowthYOY"), 0),
        "QuarterlyEarningsGrowthYOY": safe_number(data.get("QuarterlyEarningsGrowthYOY"), 0),
    }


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


def calculate_growth_score(fundamentals):
    revenue_growth = safe_number(fundamentals.get("QuarterlyRevenueGrowthYOY"), 0)
    earnings_growth = safe_number(fundamentals.get("QuarterlyEarningsGrowthYOY"), 0)
    revenue_ttm = safe_number(fundamentals.get("RevenueTTM"), 0)

    score = 0

    # Revenue growth: 45 points
    if revenue_growth >= 0.40:
        score += 45
    elif revenue_growth >= 0.25:
        score += 35
    elif revenue_growth >= 0.10:
        score += 25
    elif revenue_growth > 0:
        score += 12

    # Earnings growth: 35 points
    if earnings_growth >= 0.40:
        score += 35
    elif earnings_growth >= 0.20:
        score += 25
    elif earnings_growth >= 0.05:
        score += 15
    elif earnings_growth > 0:
        score += 7

    # Revenue scale: 20 points
    if revenue_ttm >= 5_000_000_000:
        score += 20
    elif revenue_ttm >= 1_000_000_000:
        score += 15
    elif revenue_ttm >= 250_000_000:
        score += 10
    elif revenue_ttm > 0:
        score += 5

    return round(min(score, 100), 1)

def calculate_valuation_score(fundamentals):
    """
    Simple 0-100 valuation score using `PERatio` and `PEGRatio`.

    Rules:
      - Lower PEG is better; negative or missing PEG scores poorly.
      - Extremely high PE is penalized; negative PE scores poorly.
      - Weights: PEG 60%, PE 40%. Missing metrics cause weight normalization.
    """

    pe = safe_number(fundamentals.get("PERatio"), None)
    peg = safe_number(fundamentals.get("PEGRatio"), None)

    def peg_score(x):
        if x is None:
            return None
        x = float(x)
        if x <= 0:
            return 5.0
        if x <= 0.75:
            return 100.0
        if x <= 1.0:
            return 90.0
        if x <= 1.5:
            return 80.0
        if x <= 2.0:
            return 65.0
        if x <= 3.0:
            return 40.0
        return 15.0

    def pe_score(x):
        if x is None:
            return None
        x = float(x)
        if x <= 0:
            return 5.0
        if x <= 10:
            return 100.0
        if x <= 15:
            return 90.0
        if x <= 20:
            return 80.0
        if x <= 30:
            return 60.0
        if x <= 50:
            return 30.0
        return 5.0

    s_peg = peg_score(peg)
    s_pe = pe_score(pe)

    w_peg = 0.6
    w_pe = 0.4

    parts = []
    if s_peg is not None:
        parts.append((s_peg, w_peg))
    if s_pe is not None:
        parts.append((s_pe, w_pe))

    if not parts:
        return 0.0

    total_w = sum(w for _, w in parts)
    score = sum(s * (w / total_w) for s, w in parts)
    return round(max(0.0, min(score, 100.0)), 1)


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


def calculate_quality_score(fundamentals):
    """
    Compute a 0-100 quality score from fundamentals.
    
    Uses:
      - ReturnOnEquityTTM (weight 60%)
      - ProfitMargin (weight 40%)
    
    High values are better. Negative values score poorly.
    Missing metrics are handled by re-normalizing weights.
    """
    
    roe = safe_number(fundamentals.get("ReturnOnEquityTTM"), None)
    pm = safe_number(fundamentals.get("ProfitMargin"), None)

    # Alpha Vantage returns ratios as decimals (e.g. ROE=1.095 => 109.5%, PM=0.13 => 13%)
    # If values look like small decimals, convert to percentage scale for scoring.
    if roe is not None and abs(roe) < 10:
        roe = roe * 100.0
    if pm is not None and abs(pm) < 10:
        pm = pm * 100.0
    
    def score_metric(value, low=-25.0, high=40.0):
        """Convert a percentage value to 0-100 score."""
        if value is None:
            return None
        v = float(value)
        if v <= low:
            return 0.0
        if v >= high:
            return 100.0
        return (v - low) / (high - low) * 100.0
    
    s_roe = score_metric(roe, low=-25.0, high=40.0)
    s_pm = score_metric(pm, low=-10.0, high=30.0)
    
    w_roe = 0.6
    w_pm = 0.4
    
    parts = []
    if s_roe is not None:
        parts.append((s_roe, w_roe))
    if s_pm is not None:
        parts.append((s_pm, w_pm))
    
    if not parts:
        return 0.0
    
    total_w = sum(w for _, w in parts)
    score = sum(s * (w / total_w) for s, w in parts)
    return round(max(0.0, min(score, 100.0)), 1)


def calculate_monster_score(growth_score, quality_score, valuation_score, technical_score):
    """
    Master scoring function with centralized institutional ranking logic.
    
    Weights:
      - Growth:     35%
      - Quality:    25%
      - Valuation:  20%
      - Technical:  20%
    
    Treats None/missing values as 0.
    Returns a 0-100 score rounded to 1 decimal.
    """
    g = growth_score if growth_score is not None else 0.0
    q = quality_score if quality_score is not None else 0.0
    v = valuation_score if valuation_score is not None else 0.0
    t = technical_score if technical_score is not None else 0.0
    
    score = (g * 0.35) + (q * 0.25) + (v * 0.20) + (t * 0.20)
    return round(max(0.0, min(score, 100.0)), 1)


def determine_gem_status(monster_score, technical_setup):
    if monster_score >= 80 and technical_setup in ["Bullish", "Improving"]:
        return "Qualified"
    return "Watch"


def score_row(row):
    technical_score, technical_setup, technical_notes = calculate_technical_score(row)

    fundamentals = row.get("Fundamentals", {})

    growth_score = calculate_growth_score(fundamentals)
    valuation_score = calculate_valuation_score(fundamentals)
    quality_score = calculate_quality_score(fundamentals)

    monster_score = calculate_monster_score(
        growth_score,
        quality_score,
        valuation_score,
        technical_score
    )

    row["Growth Score"] = growth_score
    row["Valuation Score"] = valuation_score
    row["Quality Score"] = quality_score
    row["Technical Score"] = technical_score
    row["Technical Setup"] = technical_setup
    row["Technical Notes"] = technical_notes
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

        fundamentals = get_fundamentals(ticker)
        time.sleep(12)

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
            "Sector": fundamentals.get("Sector", "Unknown"),
            "Industry": fundamentals.get("Industry", "Unknown"),
            "Market Cap ($B)": round(fundamentals.get("MarketCap", 0) / 1_000_000_000, 2),
            "P/E": fundamentals.get("PERatio", 0),
            "PEG": fundamentals.get("PEGRatio", 0),
            "Profit Margin": fundamentals.get("ProfitMargin", 0),
            "Fundamentals": fundamentals,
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

if __name__ == "__main__":
    df = run_live_scan()
    print("Live technical scan complete.")
    print(f"Rows scanned: {len(df)}")
    print(f"Top score: {df['Monster Score'].max():.1f}")
    print(f"Saved to: {LATEST_SCAN}")