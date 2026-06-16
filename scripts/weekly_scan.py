
"""Monster Screener weekly scan runner.

Current V3 behaviour:
- Rebuilds fallback/sample scan data
- Updates latest_scan.csv
- Appends scan_history.csv

Next live-data upgrades:
- Pull tickers from a full universe provider
- Pull technicals/news from Alpha Vantage
- Pull fundamentals from FMP or another bulk provider
"""
from datetime import datetime
from pathlib import Path
import sys

# Reuse app data generator safely by importing from project root.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import run_demo_scan, SCAN_HISTORY

if __name__ == "__main__":
    df = run_demo_scan()
    print(f"Monster Screener weekly scan complete at {datetime.now():%Y-%m-%d %H:%M}")
    print(f"Rows scanned: {len(df)}")
    print(f"Top score: {df['Monster Score'].max():.1f}")
    print(f"History file: {SCAN_HISTORY}")
