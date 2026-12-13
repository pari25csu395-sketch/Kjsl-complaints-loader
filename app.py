import streamlit as st
import duckdb
import pandas as pd
from pathlib import Path

st.set_page_config(
    page_title="CivicPulse | Complaint Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = Path(__file__).parent / "dashboard_data.duckdb"


@st.cache_data
def load_data(db_path: str, modified_time: float):
    """Load only the dashboard-safe columns from the sanitized database."""
    con = duckdb.connect(db_path, read_only=True)
    try:
        df = con.execute("""
            SELECT REG_DT, COMP_TYPE, ZONE, LOCALITY, STATUS
            FROM complaints
        """).fetchdf()
    finally:
        con.close()

    df["REG_DT"] = pd.to_datetime(
        df["REG_DT"], format="mixed", dayfirst=True, errors="coerce"
    )

    for col in ["COMP_TYPE", "ZONE", "LOCALITY", "STATUS"]:
        df[col] = df[col].fillna("Unknown").astype(str).str.strip()
        df[col] = df[col].replace("", "Unknown").str.upper()

    df = df.dropna(subset=["REG_DT"]).copy()
    df["DATE"] = df["REG_DT"].dt.date
    return df


# ------------------------------ Styling ---------------------------------
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #f7f9ff 0%, #eef3ff 100%);
        color: #1f3154;
    }
    [data-testid="stHeader"] {
        background: rgba(247, 249, 255, 0.88);
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #172b4d 0%, #263f68 100%);
    }
    [data-testid="stSidebar"] * {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] > div,
    [data-testid="stSidebar"] input {
        background: #ffffff !important;
        color: #203557 !important;
        border-radius: 10px !important;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] span {
        color: #203557 !important;
    }
    .hero {
        padding: 26px 30px;
        border-radius: 20px;
        background: linear-gradient(110deg, #17345f 0%, #315fa0 58%, #557fbd 100%);
        color: white;
        margin: 8px 0 24px 0;
        box-shadow: 0 10px 28px rgba(34, 65, 112, 0.18);
    }
    .hero-kicker {
        font-size: 14px;
        font-weight: 800;
        letter-spacing: 2px;
        color: #c9e2ff;
        margin-bottom: 9px;
    }
    .hero h1 {
        color: white !important;
        font-size: 42px !important;
        line-height: 1.2 !important;
        margin: 0 0 10px 0 !important;
        font-weight: 800 !important;
    }
    .hero p {
        color: #e7f0ff !important;
        font-size: 17px !important;
        margin: 0 !important;
    }
    .metric-card {
        padding: 20px 22px;
        min-height: 126px;
        border-radius: 17px;
        box-shadow: 0 7px 20px rgba(31, 49, 84, 0.09);
        border: 1px solid rgba(255,255,255,0.85);
    }
    .metric-label {
        font-size: 15px;
        font-weight: 700;
        color: #344767;
        margin-bottom: 10px;
    }
    .metric-value {
        font-size: 35px;
        line-height: 1.1;
        font-weight: 800;
        color: #172b4d;
    }
    .metric-note {
        font-size: 13px;
        color: #536783;
        margin-top: 7px;
    }
    .section-heading {
        color: #1d355d;
        font-size: 26px;
        font-weight: 800;
        margin: 20px 0 12px 0;
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid #d9e2f1;
        border-radius: 12px;
        overflow: hidden;
    }
    div[data-testid="stMetric"] {
        background: white;
        padding: 14px 18px;
        border-radius: 14px;
        box-shadow: 0 4px 14px rgba(31,49,84,0.07);
    }
    h2, h3 {
        color: #1d355d !important;
        font-weight: 800 !important;
    }
    p, label, [data-testid="stCaptionContainer"] {
        font-size: 15px;
    }
    @media (max-width: 800px) {
        .hero h1 { font-size: 30px !important; }
        .hero { padding: 22px; }
        .metric-value { font-size: 29px; }
    }
</style>
""", unsafe_allow_html=True)


# ------------------------------ Header ----------------------------------
st.markdown("""
<div class="hero">
    <div class="hero-kicker">PUBLIC SERVICE INTELLIGENCE</div>
    <h1>CivicPulse — Complaint Analytics</h1>
    <p>Explore complaint patterns, compare areas and track daily complaint volumes.</p>
</div>
""", unsafe_allow_html=True)


# ------------------------------ Load data -------------------------------
if not DB_PATH.exists():
    st.error(
        "Dashboard data file was not found. Keep dashboard_data.duckdb "
        "in the same folder as app.py."
    )
    st.stop()

try:
    df = load_data(str(DB_PATH), DB_PATH.stat().st_mtime)
except Exception as exc:
    st.error(f"Could not load dashboard data: {exc}")
    st.stop()

if df.empty:
    st.warning("No complaint data available.")
    st.stop()


# ------------------------------ Filters ---------------------------------
st.sidebar.markdown("## 🎛️ Dashboard Filters")
st.sidebar.caption("Choose a date range, complaint category and area.")

min_date = df["DATE"].min()
max_date = df["DATE"].max()

date_range = st.sidebar.date_input(
    "📅 Registration date",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

if isinstance(date_range, (tuple, list)):
    if len(date_range) == 2:
        start_date, end_date = date_range
    elif len(date_range) == 1:
        start_date = end_date = date_range[0]
    else:
        start_date, end_date = min_date, max_date
else:
    start_date = end_date = date_range

categories = ["All"] + sorted(df["COMP_TYPE"].unique().tolist())
selected_category = st.sidebar.selectbox("🏷️ Complaint category", categories)

areas = ["All"] + sorted(df["ZONE"].unique().tolist())
selected_area = st.sidebar.selectbox("📍 Area / Zone", areas)

filtered_df = df[
    (df["DATE"] >= start_date) & (df["DATE"] <= end_date)
].copy()

if selected_category != "All":
    filtered_df = filtered_df[filtered_df["COMP_TYPE"] == selected_category]

if selected_area != "All":
    filtered_df = filtered_df[filtered_df["ZONE"] == selected_area]


# ------------------------------ KPI cards -------------------------------
total_complaints = len(filtered_df)
closed_complaints = int((filtered_df["STATUS"] == "CLOSED").sum())
areas_covered = int(filtered_df["ZONE"].nunique())

k1, k2, k3 = st.columns(3)
with k1:
    st.markdown(f"""
    <div class="metric-card" style="background:linear-gradient(135deg,#e5f1ff,#ffffff);">
      <div class="metric-label">📋 Total Complaints</div>
      <div class="metric-value">{total_complaints:,}</div>
      <div class="metric-note">Complaints matching current filters</div>
    </div>""", unsafe_allow_html=True)
with k2:
    st.markdown(f"""
    <div class="metric-card" style="background:linear-gradient(135deg,#e3f8ef,#ffffff);">
      <div class="metric-label">✅ Closed Complaints</div>
      <div class="metric-value">{closed_complaints:,}</div>
      <div class="metric-note">Status marked as CLOSED</div>
    </div>""", unsafe_allow_html=True)
with k3:
    st.markdown(f"""
    <div class="metric-card" style="background:linear-gradient(135deg,#fff0df,#ffffff);">
      <div class="metric-label">📍 Areas Covered</div>
      <div class="metric-value">{areas_covered:,}</div>
      <div class="metric-note">Unique zones in current selection</div>
    </div>""", unsafe_allow_html=True)


# ------------------------------ Ranked table ----------------------------
st.markdown('<div class="section-heading">🏆 Ranked Localities by Complaint Volume</div>',
            unsafe_allow_html=True)

if filtered_df.empty:
    st.info("No complaints match the selected filters. Try changing the filters.")
else:
    ranked = (
        filtered_df.groupby("LOCALITY")
        .size()
        .reset_index(name="Complaint Count")
        .sort_values(["Complaint Count", "LOCALITY"], ascending=[False, True])
        .head(10)
        .reset_index(drop=True)
    )
    ranked.index = ranked.index + 1
    ranked.index.name = "Rank"
    st.dataframe(ranked, width="stretch", height=390)


# ------------------------------ Daily trend -----------------------------
st.markdown('<div class="section-heading">📈 Daily Complaint Trends</div>',
            unsafe_allow_html=True)

if filtered_df.empty:
    st.info("Daily trend will appear when complaints match the selected filters.")
else:
    daily = (
        filtered_df.groupby("DATE")
        .size()
        .reset_index(name="Complaints")
    )
    all_days = pd.DataFrame({
        "DATE": pd.date_range(start=start_date, end=end_date, freq="D").date
    })
    daily = all_days.merge(daily, on="DATE", how="left")
    daily["Complaints"] = daily["Complaints"].fillna(0).astype(int)
    st.line_chart(daily.set_index("DATE"), y="Complaints", color="#3976B9",
                  width="stretch", height=360)

st.caption("CivicPulse • Complaint Analytics Dashboard")
