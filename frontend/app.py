"""DemandPilot AI - Streamlit entry page (run: streamlit run frontend/app.py)."""

from __future__ import annotations

import streamlit as st
from components.sidebar import data_banner
from components.style import kpi_card, setup_page

setup_page("DemandPilot AI", "Demand forecasting decision support for retail planning")
health = data_banner()

cols = st.columns(3)
kpi_card(cols[0], "Records loaded", f"{health['n_rows']:,}", "Rows in the sales dataset")
kpi_card(cols[1], "Data source", "Synthetic sample" if "synthetic" in health["data_source"] else "Provided dataset",
         "See data/README.md")
kpi_card(cols[2], "Assistant mode", "LLM-assisted" if health["llm_enabled"] else "Deterministic",
         "Answers always come from computed results")

st.markdown("### What you can do")
st.markdown(
    """
- **Overview** - explore historical sales, top products and demand trends.
- **Forecasts** - choose a store, a product and a horizon; the best model is selected on validation data.
- **Performance** - see MAE, RMSE and WAPE, compare models, and inspect the errors.
- **AI Assistant** - ask questions; answers are built from the application's own calculations.
"""
)
st.markdown("### Good to know")
st.markdown(
    """
- DemandPilot supports decisions. It never places purchase or production orders.
- Forecasts are statistical projections from past sales. They do not know about future promotions or events.
- Stock risks are estimates based on recent demand and an optional stock snapshot, not stock-out probabilities.
"""
)
