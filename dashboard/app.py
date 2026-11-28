"""LogiTrack - interactive Streamlit dashboard backed by the SQL database.

Run:  streamlit run dashboard/app.py
Every KPI and chart is produced by a SQL query that includes the sidebar filters.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
from sqlalchemy import bindparam, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.queries import AUX_QUERIES, EXTRA_QUERIES, QUERIES, render  # noqa: E402
from src.utils import get_engine  # noqa: E402

st.set_page_config(page_title="LogiTrack Analytics", page_icon="🚚", layout="wide")
st.markdown("""<style>
div[data-testid="stMetric"]{background:#f6f8fb;border:1px solid #e3e8ef;border-radius:10px;padding:12px 16px}
div[data-testid="stMetricLabel"] p{font-weight:600;color:#4a5568}
</style>""", unsafe_allow_html=True)

Q = {k.split(".")[0]: v for k, v in QUERIES.items()}      # "1" -> sql
QTITLE = {k.split(".")[0]: k for k in QUERIES}
LIST_FILTERS = {"statuses": "v.status", "warehouses": "v.warehouse_name", "route_types": "v.route_type",
                "drivers": "v.driver_name", "vehicle_types": "v.vehicle_type"}
CATEGORY_ORDER = {"distance_category": ["Short", "Medium", "Long", "Very Long"],
                  "experience_level": ["Junior", "Mid", "Senior", "Expert"],
                  "day_of_week": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]}


# ------------------------------------------------------------- data access
@st.cache_resource
def engine():
    return get_engine()


def build_where(f: dict) -> tuple[str, dict, list[str]]:
    parts, params, expanding = ["1=1"], {}, []
    if f.get("date_from") and f.get("date_to"):
        parts.append("v.shipment_date BETWEEN :date_from AND :date_to")
        params.update(date_from=f["date_from"], date_to=f["date_to"])
    for key, col in LIST_FILTERS.items():
        if f.get(key):
            parts.append(f"{col} IN :{key}")
            params[key] = list(f[key])
            expanding.append(key)
    return " AND ".join(parts), params, expanding


def literal_where(f: dict) -> str:
    parts = ["1=1"]
    if f.get("date_from") and f.get("date_to"):
        parts.append(f"v.shipment_date BETWEEN '{f['date_from']}' AND '{f['date_to']}'")
    for key, col in LIST_FILTERS.items():
        if f.get(key):
            parts.append(f"{col} IN ({', '.join(repr(x) for x in f[key])})")
    return " AND ".join(parts)


@st.cache_data(show_spinner=False, ttl=600)
def run_query(sql: str, filters_json: str = "{}") -> pd.DataFrame:
    where, params, expanding = build_where(json.loads(filters_json))
    stmt = text(sql.replace("{where}", where))
    if expanding:
        stmt = stmt.bindparams(*[bindparam(k, expanding=True) for k in expanding])
    with engine().connect() as conn:
        df = pd.read_sql(stmt, conn, params=params)
    for c in df.columns:                       # MySQL returns Decimal -> make numeric
        if df[c].dtype == object:
            conv = pd.to_numeric(df[c], errors="coerce")
            if conv.notna().sum() == df[c].notna().sum() and df[c].notna().any():
                df[c] = conv
    return df


def show(fig) -> None:
    fig.update_layout(template="plotly_white", margin=dict(l=10, r=10, t=50, b=10))
    try:
        st.plotly_chart(fig, width="stretch")
    except Exception:
        st.plotly_chart(fig, use_container_width=True)


def table(df: pd.DataFrame) -> None:
    try:
        st.dataframe(df, width="stretch", hide_index=True)
    except Exception:
        st.dataframe(df, use_container_width=True, hide_index=True)


def fmt(x, nd=1, suffix="") -> str:
    return "N/A" if pd.isna(x) else f"{x:,.{nd}f}{suffix}"


# ----------------------------------------------------------------- sidebar
try:
    opts = lambda col: run_query(f"SELECT DISTINCT {col} AS value FROM vw_delivery_master v "
                                 f"WHERE {col} IS NOT NULL ORDER BY 1")["value"].tolist()
    bounds = run_query("SELECT MIN(v.shipment_date) AS d0, MAX(v.shipment_date) AS d1 FROM vw_delivery_master v").iloc[0]
except Exception as exc:  # database missing / not loaded
    st.error("Could not read the database. Run `python -m src.data_cleaning` and "
             "`python -m src.load_to_sql` first, and check LOGITRACK_DB_URL.")
    st.caption(str(exc)[:300])
    st.stop()

st.sidebar.title("🚚 LogiTrack Filters")
filters: dict = {}
if pd.notna(bounds["d0"]):
    lo, hi = pd.to_datetime(bounds["d0"]).date(), pd.to_datetime(bounds["d1"]).date()
    picked = st.sidebar.date_input("Shipment date range", (lo, hi), min_value=lo, max_value=hi)
    if isinstance(picked, (tuple, list)) and len(picked) == 2:
        filters["date_from"], filters["date_to"] = str(picked[0]), str(picked[1])
filters["statuses"] = st.sidebar.multiselect("Delivery status", opts("v.status"))
filters["warehouses"] = st.sidebar.multiselect("Warehouse", opts("v.warehouse_name"))
filters["route_types"] = st.sidebar.multiselect("Route type", opts("v.route_type"))
filters["drivers"] = st.sidebar.multiselect("Driver", opts("v.driver_name"))
filters["vehicle_types"] = st.sidebar.multiselect("Vehicle type", opts("v.vehicle_type"))
st.sidebar.caption("Leave a filter empty to include all values.")
FJ = json.dumps(filters, sort_keys=True)


def q(sql: str) -> pd.DataFrame:
    return run_query(sql, FJ)


# -------------------------------------------------------------------- body
st.title("LogiTrack: Supply Chain & Logistics Performance")
kpi = q(Q["1"]).iloc[0]
if kpi["total_deliveries"] == 0:
    st.warning("No deliveries match the selected filters.")
    st.stop()

tabs = st.tabs(["📊 Business Overview", "📦 Delivery Analysis", "🧑‍✈️ Driver Performance",
                "🚛 Vehicle & Route Analysis", "💬 Customer Feedback", "🧾 SQL Queries"])

# ---- Business overview
with tabs[0]:
    st.subheader("Business Overview")
    c = st.columns(5)
    c[0].metric("Total Deliveries", f"{int(kpi['total_deliveries']):,}")
    c[1].metric("Total Shipments", f"{int(kpi['total_shipments']):,}")
    c[2].metric("Average Delay (hrs)", fmt(kpi["avg_delay_hours"], 2))
    c[3].metric("Average Rating", fmt(kpi["avg_rating"], 2, " / 5"))
    c[4].metric("Delivery Success Rate", fmt(kpi["success_rate_pct"], 1, "%"))
    c = st.columns(3)
    c[0].metric("Late Deliveries (delay > 0h)", fmt(kpi["delayed_pct"], 1, "%"))
    c[1].metric("Status = 'Delayed'", fmt(kpi["status_delayed_pct"], 1, "%"))
    c[2].metric("Avg Delivery Time (days)", fmt(kpi["avg_delivery_days"], 2))
    with st.expander("KPI calculation rules"):
        st.markdown("""
- **Total Deliveries** - rows in `deliveries` after filters. **Total Shipments** - distinct `shipment_id`.
- **Average Delay Hours** - mean `delay_hours` over *completed* deliveries (Delivered, Delayed); NULL delay counts as 0; Cancelled / In-Transit excluded.
- **Average Rating** - mean of valid ratings (1-5); NULL / invalid ratings are ignored.
- **Delivery Success Rate** - Delivered / (Delivered + Delayed + Cancelled) x 100; In-Transit excluded (not finished).
- **Late Deliveries %** - deliveries with `delay_hours > 0` / all deliveries (includes minor delays on 'Delivered' orders).
- **Status = 'Delayed' %** - deliveries whose status is Delayed (significant delays only) / all deliveries.""")

# ---- Delivery analysis
with tabs[1]:
    st.subheader("Delivery Analysis")
    a, b = st.columns(2)
    df = q(AUX_QUERIES["status_dist"])
    with a:
        show(px.pie(df, names="status", values="deliveries", hole=0.45, title="Delivery Status Distribution"))
    df = q(Q["2"])
    with b:
        show(px.bar(df, x="route_type", y="avg_delay_hours", text_auto=True, color="route_type",
                    title="Average Delay (hrs) by Route Type"))
    df = q(Q["5"])
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=df["delivery_month"], y=df["deliveries"], name="Deliveries", opacity=0.75)
    fig.add_scatter(x=df["delivery_month"], y=df["delayed_pct"], name="Delayed %", mode="lines+markers",
                    secondary_y=True)
    fig.update_layout(title="Monthly Delivery Trends")
    fig.update_yaxes(title_text="Deliveries", secondary_y=False)
    fig.update_yaxes(title_text="Delayed %", secondary_y=True)
    show(fig)
    a, b = st.columns(2)
    df = q(Q["4"]).sort_values("avg_delay_hours", ascending=False)
    with a:
        show(px.bar(df, x="warehouse_name", y="avg_delay_hours", color="success_rate_pct", text_auto=True,
                    title="Average Delay (hrs) by Warehouse", color_continuous_scale="RdYlGn"))
    df = q(Q["10"])
    with b:
        show(px.bar(df, x="day_of_week", y="delayed_pct", text_auto=True, title="Delayed % by Day of Week",
                    category_orders={"day_of_week": CATEGORY_ORDER["day_of_week"]}))
    df = q(Q["8"])
    show(px.bar(df, x="distance_category", y=["avg_delay_hours", "delayed_pct"], barmode="group",
                title="Delay by Distance Category", category_orders={"distance_category": CATEGORY_ORDER["distance_category"]}))

# ---- Driver performance
with tabs[2]:
    st.subheader("Driver Performance")
    top = q(Q["3"])
    if top.empty:
        st.info("Not enough rated deliveries (min. 3 per driver) for the current filters.")
    else:
        fig = px.bar(top, x="avg_rating", y="driver_name", orientation="h", color="success_rate_pct",
                     text="avg_rating", title="Top 10 Drivers by Rating", color_continuous_scale="Blues")
        fig.update_yaxes(autorange="reversed")
        show(fig)
    dl = q(AUX_QUERIES["driver_level"])
    a, b = st.columns(2)
    with a:
        show(px.scatter(dl, x="experience", y="avg_rating", size="deliveries", color="delayed_pct",
                        hover_name="driver_name", title="Driver Experience vs Rating (size = workload)",
                        color_continuous_scale="RdYlGn_r"))
    df = q(Q["9"])
    with b:
        show(px.bar(df, x="experience_level", y="delayed_pct", color="avg_rating", text_auto=True,
                    title="Delayed % by Experience Level (colour = avg rating)",
                    category_orders={"experience_level": CATEGORY_ORDER["experience_level"]}))
    show(px.histogram(dl, x="deliveries", nbins=15, title="Driver Workload Distribution (deliveries per driver)"))

# ---- Vehicle & route
with tabs[3]:
    st.subheader("Vehicle & Route Analysis")
    a, b = st.columns(2)
    df = q(Q["6"])
    with a:
        show(px.bar(df, x="vehicle_type", y="utilization_pct", color="vehicle_type", text_auto=True,
                    title="Vehicle Utilization (avg load / capacity %)"))
    with b:
        show(px.bar(df, x="vehicle_type", y=["avg_delay_hours", "delayed_pct"], barmode="group",
                    title="Vehicle Efficiency: delay by type"))
    vl = q(AUX_QUERIES["vehicle_level"]).head(20)
    show(px.bar(vl, x=vl["vehicle_id"].astype(str), y="deliveries", color="vehicle_type",
                title="Top 20 Vehicles by Deliveries", labels={"x": "vehicle_id"}))
    rp = q(AUX_QUERIES["route_perf"])
    rp["route"] = rp["origin_city"] + " → " + rp["dest_city"]
    worst = rp[rp["deliveries"] >= 3].sort_values("delayed_pct", ascending=False).head(15)
    fig = px.bar(worst, x="delayed_pct", y="route", orientation="h", color="route_type",
                 title="Route Performance: 15 Routes with Highest Delay % (min 3 deliveries)")
    fig.update_yaxes(autorange="reversed")
    show(fig)
    fig = px.scatter(rp, x="distance_km", y="avg_delay_hours", size="deliveries", color="route_type",
                     hover_name="route", title="Distance vs Delay (one point per route)")
    show(fig)
    valid = rp[["distance_km", "avg_delay_hours"]].dropna()
    if len(valid) > 2:
        st.caption(f"Correlation between route distance and average delay: **{valid.corr().iloc[0, 1]:.3f}**")

# ---- Customer feedback
with tabs[4]:
    st.subheader("Customer Feedback")
    a, b = st.columns(2)
    df = q(AUX_QUERIES["rating_dist"])
    with a:
        show(px.bar(df, x="rating", y="feedbacks", text_auto=True, title="Rating Distribution"))
    df = q(Q["7"])
    with b:
        show(px.bar(df, x="status", y="avg_rating", color="status", text_auto=True, title="Average Rating by Delivery Status"))
    df = q(AUX_QUERIES["rating_trend"])
    show(px.line(df, x="delivery_month", y="avg_rating", markers=True, title="Rating Trend Over Time"))

# ---- SQL queries
with tabs[5]:
    st.subheader("SQL Queries")
    st.caption("The 10 key queries behind the dashboard. `{where}` is replaced by the current sidebar filters.")
    st.code("WHERE " + literal_where(filters), language="sql")
    for title, sql in QUERIES.items():
        st.markdown(f"**{title}**")
        st.code(sql, language="sql")
        with st.expander("Result with current filters"):
            table(q(sql))
    with st.expander("Extra analysis queries (LEFT JOIN, subquery)"):
        for title, sql in EXTRA_QUERIES.items():
            st.markdown(f"**{title}**")
            st.code(sql, language="sql")
