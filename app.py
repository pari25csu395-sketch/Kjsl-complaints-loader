
import streamlit as st
import duckdb
import pandas as pd

st.set_page_config(
    page_title="CivicPulse Dashboard",
    page_icon="📊",
    layout="wide"
)

st.title("CivicPulse - Complaint Analytics Dashboard")
st.write("Explore complaint patterns using interactive filters.")

# Connect to the existing database in read-only mode
@st.cache_data
def load_data():
    con = duckdb.connect("complaints.duckdb", read_only=True)

    df = con.execute("""
        SELECT REG_DT, COMP_TYPE, ZONE, LOCALITY, STATUS
        FROM complaints
    """).fetchdf()

    con.close()

    # Convert mixed date formats into proper dates
    df["REG_DT"] = pd.to_datetime(
        df["REG_DT"],
        format="mixed",
        dayfirst=True,
        errors="coerce"
    )

    # Standardize casing and extra spaces for filtering
    for col in ["COMP_TYPE", "ZONE", "LOCALITY", "STATUS"]:
        df[col] = df[col].fillna("Unknown").astype(str).str.strip()

    df["COMP_TYPE"] = df["COMP_TYPE"].str.upper()
    df["ZONE"] = df["ZONE"].str.upper()
    df["LOCALITY"] = df["LOCALITY"].str.upper()
    df["STATUS"] = df["STATUS"].str.upper()

    df = df.dropna(subset=["REG_DT"])
    df["DATE"] = df["REG_DT"].dt.date

    return df


df = load_data()

if df.empty:
    st.warning("No complaint data available.")
    st.stop()

# Sidebar filters
st.sidebar.header("Dashboard Filters")

min_date = df["DATE"].min()
max_date = df["DATE"].max()

date_range = st.sidebar.date_input(
    "Select date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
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
selected_category = st.sidebar.selectbox(
    "Complaint Category",
    categories
)

areas = ["All"] + sorted(df["ZONE"].unique().tolist())
selected_area = st.sidebar.selectbox(
    "Area / Zone",
    areas
)

# Apply filters
filtered_df = df[
    (df["DATE"] >= start_date) &
    (df["DATE"] <= end_date)
].copy()

if selected_category != "All":
    filtered_df = filtered_df[
        filtered_df["COMP_TYPE"] == selected_category
    ]

if selected_area != "All":
    filtered_df = filtered_df[
        filtered_df["ZONE"] == selected_area
    ]

st.divider()

# Summary metrics
col1, col2, col3 = st.columns(3)

col1.metric("Total Complaints", f"{len(filtered_df):,}")

col2.metric(
    "Closed Complaints",
    f"{(filtered_df['STATUS'] == 'CLOSED').sum():,}"
)

col3.metric(
    "Areas Covered",
    filtered_df["ZONE"].nunique()
)

st.divider()

# Ranked table
st.subheader("🏆 Ranked Localities by Complaint Volume")

if filtered_df.empty:
    st.info("No complaints match the selected filters.")
else:
    ranked = (
        filtered_df.groupby("LOCALITY")
        .size()
        .reset_index(name="Complaint Count")
        .sort_values("Complaint Count", ascending=False)
        .head(10)
        .reset_index(drop=True)
    )

    ranked.index = ranked.index + 1
    ranked.index.name = "Rank"

    st.dataframe(ranked, use_container_width=True)

    # Daily complaint trend
    st.subheader("📈 Daily Complaint Trends")

    daily = (
        filtered_df.groupby("DATE")
        .size()
        .reset_index(name="Complaints")
    )

    all_days = pd.DataFrame({
        "DATE": pd.date_range(
            start=start_date,
            end=end_date,
            freq="D"
        ).date
    })

    daily = all_days.merge(daily, on="DATE", how="left")
    daily["Complaints"] = daily["Complaints"].fillna(0)

    st.line_chart(
        daily.set_index("DATE"),
        y="Complaints"
    )

st.caption("CivicPulse | Complaint Analytics")
