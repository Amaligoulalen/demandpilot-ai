"""Forecasts: choose store, product and horizon; see the projection and its explanation."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from components import api_client as api
from components import charts
from components.sidebar import data_banner, select_product, select_store
from components.style import fmt, kpi_card, note, pct, setup_page, show_figure

setup_page("Forecasts", "Projected demand for a store and product")
data_banner()
store = select_store(key="fc_store")
product = select_product(store, key="fc_product")
horizon = st.sidebar.slider("Forecast horizon (days)", 7, 90, 28)

with st.spinner("Validating candidate models and forecasting..."):
    result = api.call_or_stop(api.post, "/forecasts", api.query(store_id=store, product_id=product, horizon=horizon))
    history = api.call_or_stop(api.get, "/sales/history", api.query(store_id=store, product_id=product))

forecast = pd.DataFrame(result["forecast"])
forecast["date"] = pd.to_datetime(forecast["date"])
hist = pd.DataFrame(history["points"])
hist["date"] = pd.to_datetime(hist["date"])
recent_avg = hist["sales"].dropna().tail(horizon).mean()
daily = result["total_expected_demand"] / horizon
change = None if not recent_avg else daily / recent_avg - 1

cols = st.columns(4)
kpi_card(cols[0], f"Expected demand, next {horizon} days", fmt(result["total_expected_demand"], 0), "units")
kpi_card(cols[1], "Expected per day", fmt(daily, 1), f"{pct(change, True)} vs the previous {horizon} days")
kpi_card(cols[2], "Selected model", result["selected_model"].replace("_", " ").capitalize(), result["selection_rule"])
kpi_card(cols[3], "Validation WAPE", pct(result["metrics"].get("wape")), "lower is better")

for warning in result["warnings"]:
    note(warning)

st.write("")
show_figure(charts.forecast_chart(hist, forecast))
st.caption(result["uncertainty_note"])

st.markdown("#### Explanation")
who = f"{product} in {store}" if store else f"{product} in all stores"
reply = api.call_or_stop(api.post, "/agent/chat", api.query(
    message=f"Explain the forecast for {who} next {horizon} days", store_id=store, product_id=product, horizon=horizon))
st.markdown(reply["answer"])

if store:
    risks = api.call_or_stop(api.get, "/insights/inventory-risks", api.query(store_id=store))
    item = next((i for i in risks["items"] if i["product_id"] == product), None)
    if item:
        st.markdown("#### Inventory view")
        st.write(item["note"])
        if item["stock_data_available"]:
            st.write(f"Current stock: {fmt(item['current_stock'], 0)} units; expected demand "
                     f"{fmt(item['expected_daily_demand'], 1)} per day; estimated cover "
                     f"{fmt(item['days_of_cover'], 1)} days. This is an estimate, not a stock-out probability.")

with st.expander("Forecast table"):
    table = forecast.assign(date=forecast["date"].dt.strftime("%Y-%m-%d"), prediction=forecast["prediction"].round(1))
    st.dataframe(table, hide_index=True)
    st.download_button("Download CSV", table.to_csv(index=False), file_name=f"forecast_{product}.csv", mime="text/csv")
