
import os
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
LATEST_SCAN = DATA_DIR / "latest_scan.csv"
SCAN_HISTORY = DATA_DIR / "scan_history.csv"
NEWS_CACHE = DATA_DIR / "news_cache.csv"

st.set_page_config(page_title="Monster Screener", page_icon="MS", layout="wide")

# -----------------------------
# Professional theme / CSS
# -----------------------------
st.markdown(
    """
    <style>
        .main .block-container {padding-top: 2.2rem; max-width: 1500px;}
        [data-testid="stSidebar"] {background: #101218; border-right: 1px solid rgba(255,255,255,0.08);} 
        h1, h2, h3 {letter-spacing: -0.03em;}
        .ms-card {
            border: 1px solid rgba(255,255,255,0.10);
            background: linear-gradient(180deg, rgba(255,255,255,0.045), rgba(255,255,255,0.018));
            border-radius: 16px;
            padding: 1rem 1.15rem;
            min-height: 112px;
            box-shadow: 0 8px 28px rgba(0,0,0,0.20);
        }
        .ms-label {font-size: .75rem; color: #9CA3AF; text-transform: uppercase; letter-spacing: .10em;}
        .ms-value {font-size: 2rem; font-weight: 700; color: #F9FAFB; line-height: 1.1; margin-top: .35rem;}
        .ms-sub {font-size: .85rem; color: #9CA3AF; margin-top: .35rem;}
        .ms-panel {
            border: 1px solid rgba(255,255,255,0.10);
            background: rgba(255,255,255,0.030);
            border-radius: 18px;
            padding: 1.15rem;
            margin-bottom: 1rem;
        }
        .ms-logo {
            height: 42px; width: 42px; border-radius: 12px;
            background: linear-gradient(135deg, #E5E7EB 0%, #6B7280 100%);
            color: #0B0E14; display: inline-flex; align-items:center; justify-content:center;
            font-weight: 850; font-size: 1.05rem; letter-spacing: -0.05em; margin-right:.75rem;
        }
        .ms-title-wrap {display:flex; align-items:center; margin-bottom: .35rem;}
        .ms-news-item {border-bottom: 1px solid rgba(255,255,255,.08); padding: .65rem 0;}
        .ms-news-item:last-child {border-bottom: none;}
        .ms-tag {display:inline-block; padding: .15rem .45rem; border-radius: 999px; font-size:.72rem; background: rgba(156,163,175,.18); color:#D1D5DB; margin-right:.35rem;}
        .ms-good {color:#86EFAC;} .ms-warn {color:#FCD34D;} .ms-bad {color:#FCA5A5;}
        div[data-testid="stMetric"] {background: rgba(255,255,255,0.025); border:1px solid rgba(255,255,255,.08); border-radius:16px; padding:1rem;}
        .stDataFrame {border:1px solid rgba(255,255,255,.08); border-radius:16px; overflow:hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------
# Data generation / loading
# -----------------------------
SAMPLE_TICKERS = [
    ("FIVN", "Five9", "AI Customer Service", "Software"),
    ("PATH", "UiPath", "AI Workflow Automation", "Software"),
    ("BILL", "BILL Holdings", "AI Finance Workflows", "Fintech"),
    ("VRNS", "Varonis", "AI Data Security", "Cybersecurity"),
    ("PCOR", "Procore", "Construction AI", "Construction Technology"),
    ("ALKT", "Alkami", "Banking Software", "Fintech"),
    ("QTWO", "Q2 Holdings", "Banking Software", "Fintech"),
    ("FRSH", "Freshworks", "AI Customer Support", "Software"),
    ("CCCS", "CCC Intelligent", "Insurance Claims AI", "Insurance Technology"),
    ("RXST", "RxSight", "Healthcare Technology", "Healthcare Innovation"),
    ("EVCM", "Evolent", "Healthcare Administration", "Healthcare Innovation"),
    ("TDC", "Teradata", "Enterprise Data AI", "Data Infrastructure"),
    ("RMBS", "Rambus", "AI Memory/IP", "Semiconductors"),
    ("QRVO", "Qorvo", "RF/Semiconductor", "Semiconductors"),
    ("KVYO", "Klaviyo", "AI Marketing", "Software"),
    ("INOD", "Innodata", "AI Data Engineering", "AI Services"),
    ("TENB", "Tenable", "Cyber Exposure", "Cybersecurity"),
    ("BL", "BlackLine", "Accounting Automation", "Fintech"),
    ("APPF", "AppFolio", "Property Software", "Property Technology"),
    ("S", "SentinelOne", "AI Cybersecurity", "Cybersecurity"),
    ("HIMS", "Hims & Hers", "Healthcare Distribution", "Healthcare Innovation"),
    ("DOCN", "DigitalOcean", "Cloud Infrastructure", "Data Infrastructure"),
    ("YOU", "Clear Secure", "Identity Verification", "Cybersecurity"),
    ("IOT", "Samsara", "Industrial IoT", "Industrial Automation"),
    ("GLBE", "Global-e", "Cross-Border Commerce", "Commerce Infrastructure"),
    ("AEHR", "Aehr Test Systems", "Semiconductor Testing", "Semiconductors"),
]

NEWS_ITEMS = [
    {"category": "Market Intelligence", "headline": "Software and automation names remain the highest-density opportunity group in the sample universe.", "impact": "Neutral"},
    {"category": "Timing", "headline": "Several candidates show improving technical setups but remain meaningfully below prior highs.", "impact": "Positive"},
    {"category": "Risk", "headline": "Names with high debt are being penalized in the Quality Score until balance sheets improve.", "impact": "Caution"},
    {"category": "Theme", "headline": "AI applied to workflow automation, customer support, construction, banking, and security is prioritized over pure AI hype.", "impact": "Positive"},
]

def build_sample_scan(seed: int = 11, n_extra: int = 0) -> pd.DataFrame:
    np.random.seed(seed)
    rows = []
    tickers = SAMPLE_TICKERS.copy()
    for ticker, company, theme, sector in tickers:
        market_cap = round(np.random.uniform(0.8, 14.8), 2)
        revenue_growth = round(np.random.uniform(6, 46), 1)
        fcf_margin = round(np.random.uniform(-8, 22), 1)
        gross_margin = round(np.random.uniform(35, 86), 1)
        debt_label = np.random.choice(["Net cash", "Low", "Moderate", "High"], p=[0.28, 0.42, 0.22, 0.08])
        debt_score_map = {"Net cash": 95, "Low": 82, "Moderate": 58, "High": 25}
        ai_score = int(np.random.randint(45, 97))
        technical_score = int(np.random.randint(35, 96))
        news_score = int(np.random.randint(30, 94))
        insider_score = int(np.random.randint(20, 88))
        institutional_score = int(np.random.randint(25, 92))
        valuation_score = int(np.random.randint(35, 90))
        rsi = round(np.random.uniform(40, 73), 1)
        macd = np.random.choice(["Bullish", "Neutral", "Bearish"], p=[0.56, 0.27, 0.17])
        stoch = round(np.random.uniform(30, 88), 1)
        off_high = round(np.random.uniform(5, 62), 1)
        revenue_acceleration = round(np.random.uniform(-6, 18), 1)
        opportunity = np.round((min(revenue_growth * 2.1, 100) * .35 + ai_score * .25 + valuation_score * .20 + min(off_high * 1.5, 100) * .20), 1)
        quality = np.round((max(fcf_margin + 20, 0) * 1.8 * .25 + gross_margin * .25 + debt_score_map[debt_label] * .30 + institutional_score * .20), 1)
        timing = np.round((technical_score * .35 + news_score * .25 + insider_score * .20 + institutional_score * .20), 1)
        monster = np.round(opportunity * .40 + quality * .35 + timing * .25, 1)
        gem = bool((monster >= 82) and (market_cap <= 15) and (revenue_growth >= 18) and (debt_label != "High") and (off_high >= 10))
        rows.append({
            "Rank": 0,
            "Ticker": ticker,
            "Company": company,
            "Theme": theme,
            "Sector": sector,
            "Market Cap ($B)": market_cap,
            "Revenue Growth %": revenue_growth,
            "Revenue Acceleration": revenue_acceleration,
            "FCF Margin %": fcf_margin,
            "Gross Margin %": gross_margin,
            "Debt": debt_label,
            "RSI": rsi,
            "MACD": macd,
            "Stoch %K": stoch,
            "% Off 52W High": off_high,
            "AI Disruption Score": ai_score,
            "Technical Score": technical_score,
            "News Score": news_score,
            "Insider Score": insider_score,
            "Institutional Score": institutional_score,
            "Valuation Score": valuation_score,
            "Opportunity Score": float(opportunity),
            "Quality Score": float(quality),
            "Timing Score": float(timing),
            "Monster Score": float(monster),
            "Gem Status": "Qualified" if gem else "Watch",
            "Why Ranked": explain_rank(theme, revenue_growth, off_high, debt_label, macd, gem),
            "Last Updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
    df = pd.DataFrame(rows).sort_values("Monster Score", ascending=False).reset_index(drop=True)
    df["Rank"] = df.index + 1
    return df

def explain_rank(theme, growth, off_high, debt, macd, gem):
    parts = [f"{theme} use case", f"{growth:.1f}% revenue growth", f"{off_high:.1f}% below 52-week high"]
    if debt in ["Net cash", "Low"]:
        parts.append("manageable balance sheet")
    if macd == "Bullish":
        parts.append("technical timing improving")
    if gem:
        parts.append("passes gem criteria")
    return "; ".join(parts) + "."

def ensure_data() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    if not LATEST_SCAN.exists():
        df = build_sample_scan()
        df.to_csv(LATEST_SCAN, index=False)
    if not NEWS_CACHE.exists():
        pd.DataFrame(NEWS_ITEMS).to_csv(NEWS_CACHE, index=False)
    if not SCAN_HISTORY.exists():
        hist = pd.DataFrame(columns=["Scan Time", "Universe Coverage", "Qualified Opportunities", "Average Score", "Top Score"])
        hist.to_csv(SCAN_HISTORY, index=False)

def load_scan() -> pd.DataFrame:
    ensure_data()
    return pd.read_csv(LATEST_SCAN)

def load_news() -> pd.DataFrame:
    ensure_data()
    return pd.read_csv(NEWS_CACHE)

def run_demo_scan() -> pd.DataFrame:
    df = build_sample_scan(seed=int(datetime.now().strftime("%H%M%S")) % 9999)
    df.to_csv(LATEST_SCAN, index=False)
    hist = pd.read_csv(SCAN_HISTORY) if SCAN_HISTORY.exists() else pd.DataFrame()
    new_row = pd.DataFrame([{
        "Scan Time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Universe Coverage": len(df),
        "Qualified Opportunities": int((df["Gem Status"] == "Qualified").sum()),
        "Average Score": round(df["Monster Score"].mean(), 1),
        "Top Score": round(df["Monster Score"].max(), 1),
    }])
    pd.concat([hist, new_row], ignore_index=True).to_csv(SCAN_HISTORY, index=False)
    pd.DataFrame(NEWS_ITEMS).to_csv(NEWS_CACHE, index=False)
    return df

def grade(score):
    if score >= 85: return "High"
    if score >= 75: return "Developing"
    return "Watch"

ensure_data()
df = load_scan()
news_df = load_news()

# -----------------------------
# Sidebar
# -----------------------------
st.sidebar.markdown("""
<div style="display:flex; align-items:center; gap:.7rem; margin-bottom:1rem;">
    <div class="ms-logo">MS</div>
    <div>
        <div style="font-size:1.15rem; font-weight:750;">Monster Screener</div>
        <div style="color:#9ca3af; font-size:.82rem;">Opportunity Research Platform</div>
    </div>
</div>
""", unsafe_allow_html=True)

page = st.sidebar.radio(
    "Navigation",
    ["Dashboard", "Top Opportunities", "Research", "Categories", "News Intelligence", "Portfolio Builder", "Weekly Scan", "Settings"],
)

st.sidebar.markdown("---")
st.sidebar.subheader("Filters")
min_score = st.sidebar.slider("Minimum Monster Score", 0, 100, 60)
sectors = st.sidebar.multiselect("Sector", sorted(df["Sector"].unique()), default=list(sorted(df["Sector"].unique())))
max_market_cap = st.sidebar.slider("Max market cap ($B)", 1.0, 25.0, 15.0, 0.5)
only_gems = st.sidebar.checkbox("Qualified opportunities only", value=False)

filtered = df[(df["Monster Score"] >= min_score) & (df["Sector"].isin(sectors)) & (df["Market Cap ($B)"] <= max_market_cap)]
if only_gems:
    filtered = filtered[filtered["Gem Status"] == "Qualified"]
filtered = filtered.sort_values("Monster Score", ascending=False).reset_index(drop=True)

# -----------------------------
# Reusable components
# -----------------------------
def header(title, subtitle):
    st.markdown(f"""
    <div class="ms-title-wrap"><div class="ms-logo">MS</div><div>
        <h1 style="margin:0;">{title}</h1>
        <div style="color:#9CA3AF; margin-top:.15rem;">{subtitle}</div>
    </div></div>
    """, unsafe_allow_html=True)

def card(label, value, sub=""):
    st.markdown(f"""
    <div class="ms-card">
        <div class="ms-label">{label}</div>
        <div class="ms-value">{value}</div>
        <div class="ms-sub">{sub}</div>
    </div>
    """, unsafe_allow_html=True)

def show_news_panel(n=4):
    st.markdown("<div class='ms-panel'><div class='ms-label'>News Intelligence</div>", unsafe_allow_html=True)
    for _, item in news_df.head(n).iterrows():
        st.markdown(f"""
        <div class='ms-news-item'>
            <span class='ms-tag'>{item['category']}</span><span class='ms-tag'>{item['impact']}</span>
            <div style='margin-top:.35rem;'>{item['headline']}</div>
        </div>
        """, unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# Dashboard
# -----------------------------
if page == "Dashboard":
    header("Monster Screener", "Professional opportunity discovery for companies improving faster than the market realizes.")

    last_updated = df["Last Updated"].iloc[0] if "Last Updated" in df.columns and len(df) else "Not available"
    st.caption(f"Last scan: {last_updated} | Data mode: sample/fallback unless live APIs are connected")

    c1, c2, c3, c4 = st.columns(4)
    with c1: card("Universe Coverage", f"{len(df):,}", "Current scanned universe")
    with c2: card("Qualified Opportunities", f"{(df['Gem Status'] == 'Qualified').sum()}", "Passed core criteria")
    with c3: card("Highest Monster Score", f"{df['Monster Score'].max():.1f}", "Top ranked opportunity")
    with c4: card("Average Score", f"{df['Monster Score'].mean():.1f}", "Across current universe")

    left, right = st.columns([2.2, 1])
    with left:
        st.subheader("Top Opportunities")
        cols = ["Rank", "Ticker", "Company", "Theme", "Sector", "Market Cap ($B)", "Revenue Growth %", "% Off 52W High", "Opportunity Score", "Quality Score", "Timing Score", "Monster Score", "Gem Status"]
        st.dataframe(filtered[cols].head(20), use_container_width=True, hide_index=True)
    with right:
        gems = df[df["Gem Status"] == "Qualified"].head(5)
        st.markdown("<div class='ms-panel'><div class='ms-label'>Gems of the Week</div>", unsafe_allow_html=True)
        if len(gems) == 0:
            st.write("No qualified opportunities in the current scan.")
        for _, r in gems.iterrows():
            st.markdown(f"""
            <div class='ms-news-item'>
                <div style='font-weight:700;'>{r['Ticker']} — {r['Company']}</div>
                <div style='color:#9CA3AF; font-size:.88rem;'>{r['Theme']}</div>
                <div style='margin-top:.25rem;'>Score: <strong>{r['Monster Score']:.1f}</strong></div>
            </div>
            """, unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
        show_news_panel(4)

    st.subheader("Score Distribution")
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(filtered.head(15), x="Ticker", y="Monster Score", hover_data=["Company", "Theme", "Sector"], template="plotly_dark")
        fig.update_layout(height=360, margin=dict(l=20, r=20, t=30, b=20))
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        fig2 = px.scatter(filtered, x="Opportunity Score", y="Timing Score", size="Quality Score", color="Sector", hover_name="Ticker", template="plotly_dark")
        fig2.update_layout(height=360, margin=dict(l=20, r=20, t=30, b=20))
        st.plotly_chart(fig2, use_container_width=True)

elif page == "Top Opportunities":
    header("Top Opportunities", "Ranked by Opportunity, Quality, Timing, and final Monster Score.")
    st.dataframe(filtered, use_container_width=True, hide_index=True)

elif page == "Research":
    header("Company Research", "Single-company review with score breakdown, technicals, and ranking explanation.")
    ticker = st.selectbox("Select a company", df["Ticker"].tolist())
    row = df[df["Ticker"] == ticker].iloc[0]
    st.subheader(f"{row['Ticker']} — {row['Company']}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Monster Score", row["Monster Score"])
    c2.metric("Opportunity", row["Opportunity Score"])
    c3.metric("Quality", row["Quality Score"])
    c4.metric("Timing", row["Timing Score"])

    left, right = st.columns([1.2, 1])
    with left:
        st.markdown("### Why it ranked")
        st.write(row["Why Ranked"])
        st.markdown("### Technicals")
        tech = pd.DataFrame([
            {"Metric": "RSI", "Value": row["RSI"]},
            {"Metric": "MACD", "Value": row["MACD"]},
            {"Metric": "Stoch %K", "Value": row["Stoch %K"]},
            {"Metric": "% Off 52W High", "Value": row["% Off 52W High"]},
        ])
        st.dataframe(tech, use_container_width=True, hide_index=True)
    with right:
        score_data = pd.DataFrame({
            "Category": ["AI Disruption", "Technical", "News", "Insider", "Institutional", "Valuation"],
            "Score": [row["AI Disruption Score"], row["Technical Score"], row["News Score"], row["Insider Score"], row["Institutional Score"], row["Valuation Score"]]
        })
        fig = px.bar(score_data, x="Category", y="Score", range_y=[0,100], template="plotly_dark")
        fig.update_layout(height=360, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig, use_container_width=True)

elif page == "Categories":
    header("Categories", "Opportunity groups used to organize the research universe.")
    cat = filtered.groupby("Sector").agg(
        Companies=("Ticker", "count"),
        Avg_Score=("Monster Score", "mean"),
        Top_Score=("Monster Score", "max"),
        Qualified=("Gem Status", lambda x: (x == "Qualified").sum())
    ).reset_index().sort_values("Top_Score", ascending=False)
    st.dataframe(cat, use_container_width=True, hide_index=True)
    fig = px.bar(cat, x="Sector", y="Top_Score", hover_data=["Companies", "Qualified"], template="plotly_dark")
    st.plotly_chart(fig, use_container_width=True)

elif page == "News Intelligence":
    header("News Intelligence", "Condensed market and company intelligence used by the Timing Score.")
    st.dataframe(news_df, use_container_width=True, hide_index=True)
    show_news_panel(10)

elif page == "Portfolio Builder":
    header("Portfolio Builder", "Build a model allocation from the highest-ranked opportunities.")
    capital = st.number_input("Portfolio size", min_value=1000, max_value=1000000, value=24000, step=1000)
    risk = st.selectbox("Risk style", ["Balanced Growth", "High Conviction", "Aggressive Growth"])
    n = st.slider("Number of holdings", 3, 12, 6)
    picks = filtered.head(n).copy()
    if len(picks) == 0:
        st.warning("No opportunities match the current filters.")
    else:
        if risk == "High Conviction":
            weights = np.array([n-i for i in range(n)], dtype=float)
        elif risk == "Aggressive Growth":
            weights = np.array([1.8 if i < max(2, n//3) else 0.8 for i in range(n)], dtype=float)
        else:
            weights = np.ones(n)
        weights = weights / weights.sum()
        picks["Weight %"] = np.round(weights * 100, 1)
        picks["Allocation $"] = np.round(weights * capital, 2)
        st.dataframe(picks[["Ticker", "Company", "Opportunity Score", "Quality Score", "Timing Score", "Monster Score", "Weight %", "Allocation $"]], use_container_width=True, hide_index=True)
        fig = px.pie(picks, names="Ticker", values="Allocation $", template="plotly_dark")
        st.plotly_chart(fig, use_container_width=True)

elif page == "Weekly Scan":
    header("Weekly Scan", "Run or schedule the weekly data refresh and scoring workflow.")
    st.markdown("""
    <div class="ms-panel">
        <div class="ms-label">Automation Flow</div>
        <div style="margin-top:.5rem; color:#D1D5DB;">Pull universe, refresh technicals, refresh news, recalculate scores, update rankings, save scan history.</div>
    </div>
    """, unsafe_allow_html=True)
    c1, c2 = st.columns([1,1])
    with c1:
        if st.button("Run Weekly Scan", use_container_width=True):
            run_demo_scan()
            st.success("Weekly scan completed using sample/fallback data. Reload the page to view updated rankings.")
        st.write("Current version uses sample/fallback data. Live API hooks are prepared for the next build.")
    with c2:
        hist = pd.read_csv(SCAN_HISTORY) if SCAN_HISTORY.exists() else pd.DataFrame()
        st.subheader("Scan History")
        st.dataframe(hist.tail(10), use_container_width=True, hide_index=True)
    st.subheader("Windows Automation")
    st.code('schtasks /Create /SC WEEKLY /D SUN /TN "Monster Screener Weekly Scan" /TR "python C:\\path\\to\\monster_screener_website_v3\\scripts\\weekly_scan.py" /ST 20:00', language="powershell")

elif page == "Settings":
    header("Settings", "Configure API keys and data mode.")
    st.info("Do not paste private API keys into public code. Store keys in a local .env file.")
    st.code("ALPHA_VANTAGE_API_KEY=your_key_here\nFMP_API_KEY=optional_future_key", language="text")
    st.write("Live integrations planned: Alpha Vantage for news/technicals, FMP for fundamentals and bulk universe screening.")
