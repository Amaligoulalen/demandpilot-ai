"""Fiabilité: compare les méthodes et détaille les erreurs passées."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from components import api_client as api
from components import charts
from components.sidebar import data_banner, select_product, select_store
from components.style import fmt, kpi_card, note, pct, setup_page, show_figure, show_table

setup_page("Fiabilité des prévisions", "Voyez comment les méthodes ont fonctionné sur des périodes passées")
data_banner()
store = select_store(key="pf_store")
product = select_product(store, allow_all=True, key="pf_product")
horizon = st.sidebar.slider("Période à vérifier (jours)", 7, 90, 28,
                            help="L'application cache cette période aux méthodes puis compare leurs estimations aux ventes réelles.")

with st.spinner("Comparaison des méthodes sur l'historique…"):
    result = api.call_or_stop(api.get, "/forecasts/metrics", api.query(store_id=store, product_id=product, horizon=horizon))

metrics, explanations = result["metrics"], result["explanations"]
for warning in result["warnings"]:
    note(warning)

cols = st.columns(3)
kpi_card(cols[0], "Erreur moyenne (MAE)", fmt(metrics["mae"], 2), "écart moyen, en unités par jour")
kpi_card(cols[1], "Erreur forte (RMSE)", fmt(metrics["rmse"], 2), "pénalise davantage les grands écarts")
kpi_card(cols[2], "Erreur relative (WAPE)", pct(metrics["wape"]), "erreur rapportée aux ventes totales" if metrics["wape"] is not None else "indisponible : aucune vente sur la période")
st.caption(f"Méthode retenue : {result['selected_model'].replace('_', ' ')} ({result['selection_rule']}). "
           "Chaque méthode utilise le passé, puis ses estimations sont comparées aux jours suivants.")

with st.expander("Comprendre les indicateurs"):
    labels = {"mae": "MAE", "rmse": "RMSE", "wape": "WAPE", "mape": "MAPE"}
    for key in ("mae", "rmse", "wape", "mape"):
        st.markdown(f"**{labels[key]}** — {explanations[key]}")

backtest = pd.DataFrame(result["backtest"])
backtest["date"] = pd.to_datetime(backtest["date"])
show_figure(charts.actual_vs_predicted_chart(backtest))

st.markdown("#### Comparer les méthodes")
comparison = pd.DataFrame(result["model_comparison"])
left, right = st.columns([3, 2])
with left:
    show_figure(charts.model_comparison_chart(comparison))
with right:
    table = comparison[["model", "status", "mae", "rmse", "wape", "selected"]].copy()
    table = table.rename(columns={"model": "Méthode", "status": "État", "mae": "MAE", "rmse": "RMSE", "wape": "WAPE", "selected": "Retenue"})
    table["WAPE"] = table["WAPE"].map(lambda v: pct(v) if pd.notna(v) else "n/d")
    for col in ("MAE", "RMSE"):
        table[col] = table[col].map(lambda v: f"{v:.2f}" if pd.notna(v) else "n/d")
    show_table(table)
skipped = comparison[comparison["status"] == "skipped"]
for row in skipped.itertuples():
    st.caption(f"{row.model} n'a pas été évaluée : {row.reason}")

st.markdown("#### Comprendre les écarts")
a, b = st.columns(2)
with a:
    show_figure(charts.residual_chart(backtest))
with b:
    show_figure(charts.error_by_weekday_chart(backtest))
bias = (backtest["predicted"] - backtest["actual"]).sum() / max(backtest["actual"].sum(), 1e-9)
st.write(f"Sur les périodes vérifiées, la méthode a {'surestimé' if bias > 0 else 'sous-estimé'} les ventes totales de {abs(bias):.1%}.")
