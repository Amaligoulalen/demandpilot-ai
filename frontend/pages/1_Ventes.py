"""Ventes: chiffres clés, historique et tendances de la demande."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from components import api_client as api
from components import charts
from components.sidebar import data_banner, select_store
from components.style import fmt, kpi_card, pct, setup_page, show_figure, show_table

setup_page("Ventes", "Découvrez les volumes vendus et les tendances par magasin")
data_banner()
store = select_store(key="ov_store")

summary = api.call_or_stop(api.get, "/sales/summary", api.query(store_id=store))

top = st.columns(4)
kpi_card(top[0], "Ventes totales", fmt(summary["total_sales"], 0), "unités sur la période")
kpi_card(top[1], "Moyenne quotidienne", fmt(summary["avg_daily_sales"], 1), "unités par jour")
kpi_card(top[2], "Produits", str(summary["n_products"]), "références distinctes")
kpi_card(top[3], "Magasins", str(summary["n_stores"]), "sites distincts")
st.write("")
bottom = st.columns(4)
kpi_card(bottom[0], "Minimum journalier", fmt(summary["min_daily_sales"], 0), "tous produits confondus")
kpi_card(bottom[1], "Maximum journalier", fmt(summary["max_daily_sales"], 0), "tous produits confondus")
kpi_card(bottom[2], "Jours sans vente", str(summary["zero_sales_days"]), "aucune vente enregistrée")
kpi_card(bottom[3], "Jours manquants", str(summary["missing_days"]), "sans données, non comptés à zéro")

history = api.call_or_stop(api.get, "/sales/history", api.query(store_id=store))
frame = pd.DataFrame(history["points"])
frame["date"] = pd.to_datetime(frame["date"])
st.write("")
show_figure(charts.history_chart(frame, "Ventes quotidiennes" + (f" — {store}" if store else " — tous les magasins")))

left, right = st.columns(2)
with left:
    ranking = pd.DataFrame(api.call_or_stop(api.get, "/sales/top-products", api.query(store_id=store, n=8))["items"])
    show_figure(charts.ranking_chart(ranking, "product_id", "total_sales", "Produits les plus vendus"))
with right:
    changes = pd.DataFrame(api.call_or_stop(api.get, "/insights/demand-changes", api.query(store_id=store))["items"])
    show_figure(charts.demand_change_chart(changes))

st.markdown("#### Évolution de la demande")
rising = changes[changes["direction"] == "increasing"]
falling = changes[changes["direction"] == "declining"]
unknown = changes[changes["direction"] == "unknown"]
cols = st.columns(3)
cols[0].markdown("**En hausse**")
cols[0].write(", ".join(f"{r.product_id} ({pct(r.change_pct, True)})" for r in rising.itertuples()) or "Aucun produit")
cols[1].markdown("**En baisse**")
cols[1].write(", ".join(f"{r.product_id} ({pct(r.change_pct, True)})" for r in falling.itertuples()) or "Aucun produit")
cols[2].markdown("**Historique insuffisant**")
cols[2].write(", ".join(unknown["product_id"]) or "Aucun produit")

with st.expander("Qualité des données et effets du calendrier"):
    trend = summary["trend"]
    st.write(f"Période : du {summary['start_date']} au {summary['end_date']} ({summary['n_days']} jours). "
             f"Valeurs de vente manquantes dans le fichier : {summary['missing_sales_values']}.")
    effects = summary["calendar_effects"]
    st.write(f"Écart des jours de promotion : {pct(effects.get('promotion_uplift'), True)} par rapport aux jours ordinaires ; "
             f"jours fériés : {pct(effects.get('holiday_uplift'), True)}.")
    profile = pd.DataFrame({"Jour de la semaine": list(summary["weekday_profile"]), "Indice (1 = moyenne)": list(summary["weekday_profile"].values())})
    show_table(profile)
