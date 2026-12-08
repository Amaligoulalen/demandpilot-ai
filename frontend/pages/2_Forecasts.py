"""Forecasts: choose store, product and horizon; see the projection and its explanation."""

from __future__ import annotations

import numpy as np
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
horizon = st.sidebar.slider("Forecast horizon (days)", 7, 90, 28,
                            help="How many upcoming days to estimate. The baseline model uses past sales; planned calendar scenarios can be added below.")

with st.spinner("Validating candidate models and forecasting..."):
    result = api.call_or_stop(api.post, "/forecasts", api.query(store_id=store, product_id=product, horizon=horizon))
    history = api.call_or_stop(api.get, "/sales/history", api.query(store_id=store, product_id=product))
    summary = api.call_or_stop(api.get, "/sales/summary", api.query(store_id=store, product_id=product))

forecast = pd.DataFrame(result["forecast"])
forecast["date"] = pd.to_datetime(forecast["date"])
forecast["baseline_prediction"] = forecast["prediction"]
hist = pd.DataFrame(history["points"])
hist["date"] = pd.to_datetime(hist["date"])

# A descriptive uncertainty envelope from the selected model's chronological
# backtest errors. It is not a formal statistical confidence interval.
backtest = pd.DataFrame(result["backtest"])
if not backtest.empty:
    abs_errors = (backtest["actual"] - backtest["predicted"]).abs().to_numpy()
    error_margin = float(np.quantile(abs_errors, 0.80))
    forecast["lower_bound"] = (forecast["baseline_prediction"] - error_margin).clip(lower=0)
    forecast["upper_bound"] = forecast["baseline_prediction"] + error_margin
else:
    error_margin = None
future_dates = forecast["date"].dt.strftime("%Y-%m-%d").tolist()
calendar_effects = summary.get("calendar_effects", {})
planned_calendar = {}
calendar_factor = pd.Series(1.0, index=forecast.index)
for label, flag, uplift_key in (
    ("Promotion", "promotion", "promotion_uplift"),
    ("Holiday / event", "holiday", "holiday_uplift"),
):
    uplift = calendar_effects.get(uplift_key)
    if uplift is None:
        st.caption(f"{label} scenario unavailable: historical data has no comparable flagged and ordinary days.")
        continue
    planned = st.multiselect(
        f"Planned {label.lower()} days (optional)", future_dates,
        help=f"Select future {label.lower()} dates. The scenario applies the average historical {label.lower()} effect for this product and store.",
        key=f"fc_{flag}_dates",
    )
    planned_calendar[flag] = {"dates": planned, "uplift": uplift}
    if planned:
        selected_days = forecast["date"].dt.strftime("%Y-%m-%d").isin(planned)
        calendar_factor.loc[selected_days] *= max(0.0, 1.0 + uplift)

active_calendar = {key: value for key, value in planned_calendar.items() if value["dates"]}
for column in ("prediction", "lower_bound", "upper_bound"):
    if column in forecast:
        base_column = "baseline_prediction" if column == "prediction" else column
        forecast[column] = forecast[base_column] * calendar_factor

recent_avg = hist["sales"].dropna().tail(horizon).mean()
baseline_total = float(forecast["baseline_prediction"].sum())
scenario_total = float(forecast["prediction"].sum())
daily = scenario_total / horizon
change = None if not recent_avg else daily / recent_avg - 1

cols = st.columns(4)
kpi_card(cols[0], f"Expected demand, next {horizon} days", fmt(scenario_total, 0), "units")
kpi_card(cols[1], "Expected per day", fmt(daily, 1), f"{pct(change, True)} vs the previous {horizon} days")
kpi_card(cols[2], "Selected model", result["selected_model"].replace("_", " ").capitalize(), result["selection_rule"])
kpi_card(cols[3], "Baseline validation WAPE", pct(result["metrics"].get("wape")), "lower is better")

for warning in result["warnings"]:
    note(warning)
if active_calendar:
    scenario_delta = scenario_total - baseline_total
    assumptions = ", ".join(
        f"{name} {len(item['dates'])} day(s) ({pct(item['uplift'], True)} historical uplift)"
        for name, item in active_calendar.items()
    )
    st.info(
        f"Calendar scenario: {assumptions}. Estimated total changes from {fmt(baseline_total, 0)} to "
        f"{fmt(scenario_total, 0)} units ({scenario_delta:+,.1f} units). This is a what-if estimate, not a guaranteed effect."
    )

st.write("")
show_figure(charts.forecast_chart(hist, forecast))
if error_margin is not None:
    st.caption(
        f"Shaded range: baseline forecast +/- {fmt(error_margin, 1)} units, based on the 80th percentile "
        "of absolute errors in chronological backtests. It is a rough historical error range, not a formal "
        "confidence interval or a guarantee of future coverage."
    )

st.markdown("#### Baseline explanation")
who = f"{product} in {store}" if store else f"{product} in all stores"
reply = api.call_or_stop(api.post, "/agent/chat", api.query(
    message=f"Explain the forecast for {who} next {horizon} days", store_id=store, product_id=product, horizon=horizon))
st.markdown(reply["answer"])
if active_calendar:
    st.caption("The assistant explanation above describes the baseline. Calendar what-if effects are applied separately to the displayed forecast.")

with st.expander("How to read this forecast"):
    st.markdown(
        f"**What the estimate means.** DemandPilot estimates about **{fmt(daily, 1)} units per day** "
        f"({fmt(scenario_total, 0)} units over {horizon} days) for {who}. "
        f"This is a statistical estimate from past sales, not a purchase order."
    )
    st.markdown(
        f"**Why this model?** `{result['selected_model']}` was selected using chronological "
        f"backtests: it was compared with the other available methods on earlier periods. "
        f"Its baseline validation WAPE is {pct(result['metrics'].get('wape'))}. A lower WAPE means "
        "smaller total error on those historical test periods; it does not guarantee future accuracy."
    )
    effects = summary.get("calendar_effects", {})
    weekday_profile = summary.get("weekday_profile", {})
    if weekday_profile:
        peak_day, peak_ratio = max(weekday_profile.items(), key=lambda item: item[1])
        low_day, low_ratio = min(weekday_profile.items(), key=lambda item: item[1])
        st.markdown(
            f"**Patterns in the history.** The strongest weekday is **{peak_day}** "
            f"({peak_ratio:.2f} times the average); the quietest is **{low_day}** ({low_ratio:.2f} times)."
        )
    observed_effects = []
    for label, key in (("promotion days", "promotion_uplift"), ("holiday/event days", "holiday_uplift")):
        value = effects.get(key)
        if value is not None:
            observed_effects.append(f"{label}: {pct(value, True)} versus ordinary days")
    if observed_effects:
        st.markdown("**Calendar patterns observed:** " + "; ".join(observed_effects) + ".")
    st.caption(
        "These calendar figures describe past sales only. Selected calendar what-if effects use historical average "
        "uplifts; they are not learned by the forecasting model and are not causal proof. If promotion and holiday "
        "dates overlap, effects are applied independently. Prices, weather and other future external factors are not included."
    )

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
            projected_shortfall = max(0.0, scenario_total - item["current_stock"])
            cumulative = forecast["prediction"].cumsum()
            exhausted = forecast.loc[cumulative > item["current_stock"], "date"]
            if projected_shortfall > 0:
                st.warning(
                    f"In this {horizon}-day forecast scenario, demand exceeds the stock snapshot by "
                    f"about {fmt(projected_shortfall, 1)} units. Stock may be exhausted around "
                    f"{exhausted.iloc[0].strftime('%Y-%m-%d') if not exhausted.empty else 'the end of the horizon'}."
                )
            else:
                st.success("The stock snapshot covers the forecast demand over this selected horizon, before considering any safety stock.")
            st.caption("Scenario check uses the current stock snapshot and estimated demand only; it does not include replenishments, supplier lead times or a safety-stock policy.")
        else:
            st.caption("No inventory snapshot is configured for this product, so stock coverage cannot be checked.")

with st.expander("Forecast table"):
    display_columns = ["date", "prediction"]
    if {"lower_bound", "upper_bound"} <= set(forecast.columns):
        display_columns.extend(["lower_bound", "upper_bound"])
    table = forecast[display_columns].copy()
    table["date"] = table["date"].dt.strftime("%Y-%m-%d")
    for column in display_columns[1:]:
        table[column] = table[column].round(1)
    st.dataframe(table, hide_index=True)
    st.download_button("Download CSV", table.to_csv(index=False), file_name=f"forecast_{product}.csv", mime="text/csv")
