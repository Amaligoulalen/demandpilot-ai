"""Overview: KPIs, history, top products and demand trends."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from components import api_client as api
from components import charts
from components.sidebar import data_banner, select_store
from components.style import fmt, kpi_card, pct, setup_page, show_figure, show_table

setup_page("Overview", "Historical sales for the selected store")
data_banner()
store = select_store(key="ov_store")

summary = api.call_or_stop(api.get, "/sales/summary", api.query(store_id=store))

top = st.columns(4)
kpi_card(top[0], "Total sales", fmt(summary["total_sales"], 0), "units over the whole period")
kpi_card(top[1], "Average daily sales", fmt(summary["avg_daily_sales"], 1), "units per day")
kpi_card(top[2], "Products", str(summary["n_products"]), "distinct product ids")
kpi_card(top[3], "Stores", str(summary["n_stores"]), "distinct store ids")
st.write("")
bottom = st.columns(4)
kpi_card(bottom[0], "Minimum daily sales", fmt(summary["min_daily_sales"], 0), "lowest day, all products")
kpi_card(bottom[1], "Maximum daily sales", fmt(summary["max_daily_sales"], 0), "highest day, all products")
kpi_card(bottom[2], "Zero-sales days", str(summary["zero_sales_days"]), "days with no recorded sale")
kpi_card(bottom[3], "Missing days", str(summary["missing_days"]), "days without data (not counted as zero)")

history = api.call_or_stop(api.get, "/sales/history", api.query(store_id=store))
frame = pd.DataFrame(history["points"])
frame["date"] = pd.to_datetime(frame["date"])
st.write("")
show_figure(charts.history_chart(frame, "Daily sales, all products" + (f" in {store}" if store else ", all stores")))

left, right = st.columns(2)
with left:
    ranking = pd.DataFrame(api.call_or_stop(api.get, "/sales/top-products", api.query(store_id=store, n=8))["items"])
    show_figure(charts.ranking_chart(ranking, "product_id", "total_sales", "Top products by total sales"))
with right:
    changes = pd.DataFrame(api.call_or_stop(api.get, "/insights/demand-changes", api.query(store_id=store))["items"])
    show_figure(charts.demand_change_chart(changes))

st.markdown("#### Demand trends")
rising = changes[changes["direction"] == "increasing"]
falling = changes[changes["direction"] == "declining"]
unknown = changes[changes["direction"] == "unknown"]
cols = st.columns(3)
cols[0].markdown("**Increasing**")
cols[0].write(", ".join(f"{r.product_id} ({pct(r.change_pct, True)})" for r in rising.itertuples()) or "None")
cols[1].markdown("**Declining**")
cols[1].write(", ".join(f"{r.product_id} ({pct(r.change_pct, True)})" for r in falling.itertuples()) or "None")
cols[2].markdown("**Not enough history**")
cols[2].write(", ".join(unknown["product_id"]) or "None")

with st.expander("Data quality and calendar effects"):
    trend = summary["trend"]
    st.write(f"Period: {summary['start_date']} to {summary['end_date']} ({summary['n_days']} days). "
             f"Missing sales values in the source file: {summary['missing_sales_values']}.")
    effects = summary["calendar_effects"]
    st.write(f"Promotion days sell {pct(effects.get('promotion_uplift'), True)} versus ordinary days; "
             f"holiday days {pct(effects.get('holiday_uplift'), True)}.")
    profile = pd.DataFrame({"Weekday": list(summary["weekday_profile"]), "Index (1.00 = average day)": list(summary["weekday_profile"].values())})
    show_table(profile)
