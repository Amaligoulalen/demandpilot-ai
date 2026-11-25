"""Performance: metrics, actual versus predicted, model comparison and error analysis."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from components import api_client as api
from components import charts
from components.sidebar import data_banner, select_product, select_store
from components.style import fmt, kpi_card, note, pct, setup_page, show_figure, show_table

setup_page("Performance", "How well the forecasting models predicted data they had not seen")
data_banner()
store = select_store(key="pf_store")
product = select_product(store, allow_all=True, key="pf_product")
horizon = st.sidebar.slider("Validation horizon (days)", 7, 90, 28)

with st.spinner("Running chronological validation..."):
    result = api.call_or_stop(api.get, "/forecasts/metrics", api.query(store_id=store, product_id=product, horizon=horizon))

metrics, explanations = result["metrics"], result["explanations"]
for warning in result["warnings"]:
    note(warning)

cols = st.columns(3)
kpi_card(cols[0], "MAE", fmt(metrics["mae"], 2), "average miss, units per day")
kpi_card(cols[1], "RMSE", fmt(metrics["rmse"], 2), "penalises large misses")
kpi_card(cols[2], "WAPE", pct(metrics["wape"]), "total error / total sales" if metrics["wape"] is not None else "undefined: no sales in the window")
st.caption(f"Selected model: {result['selected_model'].replace('_', ' ')} ({result['selection_rule']}). "
           "Validation is chronological: each model is trained on the past and tested on the following days.")

with st.expander("What do these metrics mean?"):
    for key in ("mae", "rmse", "wape", "mape"):
        st.markdown(f"**{key.upper()}** - {explanations[key]}")

backtest = pd.DataFrame(result["backtest"])
backtest["date"] = pd.to_datetime(backtest["date"])
show_figure(charts.actual_vs_predicted_chart(backtest))

st.markdown("#### Model comparison")
comparison = pd.DataFrame(result["model_comparison"])
left, right = st.columns([3, 2])
with left:
    show_figure(charts.model_comparison_chart(comparison))
with right:
    table = comparison[["model", "status", "mae", "rmse", "wape", "selected"]].copy()
    table["wape"] = table["wape"].map(lambda v: pct(v) if pd.notna(v) else "n/a")
    for col in ("mae", "rmse"):
        table[col] = table[col].map(lambda v: f"{v:.2f}" if pd.notna(v) else "n/a")
    show_table(table)
skipped = comparison[comparison["status"] == "skipped"]
for row in skipped.itertuples():
    st.caption(f"{row.model} was not evaluated: {row.reason}")

st.markdown("#### Error analysis")
a, b = st.columns(2)
with a:
    show_figure(charts.residual_chart(backtest))
with b:
    show_figure(charts.error_by_weekday_chart(backtest))
bias = (backtest["predicted"] - backtest["actual"]).sum() / max(backtest["actual"].sum(), 1e-9)
st.write(f"Over the validation windows the model {'over' if bias > 0 else 'under'}-predicted total sales by {abs(bias):.1%}.")
