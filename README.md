
# Monster Screener Website V3 Professional

Monster Screener is an opportunity discovery platform, not a hype screener. The goal is to find companies improving faster than the market realizes.

## What V3 adds

- Professional no-emoji interface
- Top Opportunities dashboard
- Gems of the Week section
- News Intelligence section
- Opportunity / Quality / Timing score framework
- Final Monster Score
- Research page with score breakdown and why-ranked explanation
- Categories page
- Portfolio Builder
- Weekly Scan page
- Demo `Run Weekly Scan` button
- CSV-based scan output: `data/latest_scan.csv`
- Scan history: `data/scan_history.csv`
- Prepared automation script: `scripts/weekly_scan.py`

## Run locally

```powershell
cd "C:\Users\jacob\OneDrive\Desktop\monster_screener_website_v3_professional"
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Launch with a .bat file

Create `Start Monster Screener.bat` on your desktop:

```bat
@echo off
title Monster Screener
cd /d "C:\Users\jacob\OneDrive\Desktop\monster_screener_website_v3_professional"
python -m streamlit run app.py
pause
```

## Weekly automation plan

V3 includes a demo weekly scan. V4 should connect live APIs.

Recommended next data stack:

- Alpha Vantage: technicals and news sentiment
- FMP or another bulk provider: fundamentals and universe screening
- SEC/SEDI/EDGAR later: insider and institutional filings

## Scoring philosophy

Monster Score =

- Opportunity Score: upside potential, growth, market size, valuation disconnect
- Quality Score: balance sheet, margins, cash flow, recurring revenue, durability
- Timing Score: technicals, news, insider activity, institutional activity, recent catalysts

The platform prioritizes under-followed opportunities, not popular stocks.
