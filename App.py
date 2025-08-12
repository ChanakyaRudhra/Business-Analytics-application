import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

#setting up the page configuration
st.set_page_config(page_title="Business Analytics Report", page_icon="📊", layout="wide")

#@st: streamlit, it is acting as a decorator
@st.cache_data(show_spinner=False)
def load_data(uploaded_file):
    """Load CSV either from uploader or the bundled demo."""
    if uploaded_file is not None:
        df = pd.read_csv(uploaded_file)
    else:
        df = pd.read_csv("data/sales_demo.csv")

    # Normalize column names
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    # Detect/parse a date column
    date_cols = [c for c in df.columns if "date" in c]
    if len(date_cols) > 0:
        dcol = date_cols[0]
        df[dcol] = pd.to_datetime(df[dcol], errors="coerce")
        df = df.dropna(subset=[dcol]).sort_values(dcol)
    else:
        # fallback: synthesize a date index
        dcol = "order_date"
        df[dcol] = pd.date_range("2024-01-01", periods=len(df), freq="D")
    return df, dcol

#sending values
def kpi_card(label, value, delta=None):
    st.metric(label, value, delta=delta)

def download_csv_button(df, filename):
    return st.download_button(
        label="⬇️ Download filtered data (CSV)",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
    )

# ---------------- UI ----------------
st.title("Business Analytics Report")
st.caption("Upload your CSV or use the demo dataset. Interact with filters to explore KPIs and charts.")

#side panel
with st.sidebar:
    st.header("Controls")
    uploaded_file = st.file_uploader("Upload CSV (optional)", type=["csv"])
    df, date_col = load_data(uploaded_file)

    # Identify common columns
    cat_cols = [c for c in ["region", "segment", "category", "subcategory"] if c in df.columns]
    num_cols = [c for c in ["revenue", "profit", "cost", "units", "price", "discount"] if c in df.columns]

    st.markdown("**Detected columns**")
    st.write("Date:", date_col)
    st.write("Categorical:", cat_cols)
    st.write("Numeric:", num_cols)

    # Date filter
    min_date, max_date = df[date_col].min().date(), df[date_col].max().date()
    date_range = st.date_input("Date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)

    # Category filters
    filters = {}
    for c in cat_cols:
        opts = sorted(df[c].dropna().unique().tolist())
        selected = st.multiselect(f"Filter {c}", options=opts, default=opts)
        filters[c] = selected

# Apply filters
mask = (df[date_col].dt.date >= date_range[0]) & (df[date_col].dt.date <= date_range[1])
for c, selected in filters.items():
    mask &= df[c].isin(selected)
fdf = df[mask].copy()

# ---------------- KPIs ----------------
st.subheader("Key Metrics")
col1, col2, col3, col4 = st.columns(4)
total_rev = float(fdf.get("revenue", pd.Series([0])).sum())
total_profit = float(fdf.get("profit", pd.Series([0])).sum())
orders = len(fdf)
aov = total_rev / max(1, orders)

with col1:
    kpi_card("Total Revenue", f"₹{total_rev:,.0f}")
with col2:
    kpi_card("Total Profit", f"₹{total_profit:,.0f}")
with col3:
    kpi_card("Orders", f"{orders:,}")
with col4:
    kpi_card("Avg. Order Value", f"₹{aov:,.0f}")

st.divider()

# ---------------- Charts ----------------
# 1) Time series: Monthly Revenue
st.subheader("Revenue Over Time")
if "revenue" in fdf.columns:
    ts = (
        fdf[[date_col, "revenue"]]
        .dropna(subset=[date_col])
        .assign(**{date_col: pd.to_datetime(fdf[date_col], errors="coerce")})
        .set_index(date_col)
        .resample("MS")["revenue"].sum()
        .reset_index()
    )
    fig = px.line(ts, x=date_col, y="revenue", markers=True, title="Monthly Revenue")
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Column 'revenue' not found.")

# 2) Category performance bar
st.subheader("Category Performance")
cat_col = "category" if "category" in fdf.columns else None
if cat_col and "revenue" in fdf.columns:
    cat_perf = fdf.groupby(cat_col, as_index=False).agg(revenue=("revenue","sum"), profit=("profit","sum"))
    fig2 = px.bar(cat_perf.sort_values("revenue", ascending=False), x=cat_col, y="revenue", hover_data=["profit"], title="Revenue by Category")
    st.plotly_chart(fig2, use_container_width=True)
else:
    st.info("Need 'category' and 'revenue' columns for this chart.")

# 3) Heatmap: Segment × Category
st.subheader("Segment × Category Heatmap")
if "segment" in fdf.columns and cat_col and "revenue" in fdf.columns:
    pivot = fdf.pivot_table(index="segment", columns=cat_col, values="revenue", aggfunc="sum", fill_value=0)
    fig3 = px.imshow(pivot, text_auto=True, aspect="auto", title="Revenue Heatmap (Segment × Category)")
    st.plotly_chart(fig3, use_container_width=True)
else:
    st.info("Need 'segment', 'category', and 'revenue' for the heatmap.")

# 4) Scatter: Price vs Units
st.subheader("Price vs Units (Revenue as size)")
needed = {"price","units","revenue"}
if needed.issubset(fdf.columns):
    sample = fdf.sample(min(5000, len(fdf)), random_state=42) if len(fdf) > 5000 else fdf
    fig4 = px.scatter(sample, x="price", y="units", size="revenue", color=cat_col if cat_col else None, title="Price vs Units")
    st.plotly_chart(fig4, use_container_width=True)
else:
    st.info("Need 'price', 'units', 'revenue' for this scatter plot.")

# 5) Top products table
st.subheader("Top 10 Products by Revenue")
prod_col = "product" if "product" in fdf.columns else None
if prod_col and "revenue" in fdf.columns:
    prod = fdf.groupby(prod_col, as_index=False).agg(revenue=("revenue","sum"), profit=("profit","sum"), units=("units","sum"))
    prod = prod.sort_values("revenue", ascending=False).head(10)
    st.dataframe(prod, use_container_width=True)
else:
    st.info("Need 'product' and 'revenue' columns to show top products.")

st.divider()
st.subheader("Downloads")
download_csv_button(fdf, "filtered_data.csv")
st.caption("Tip: Columns are case/space tolerant. Recommended: a date column + region/segment/category/subcategory/product + units/price/discount/revenue/cost/profit.")

