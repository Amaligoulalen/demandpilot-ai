"""Forecasts: choose store, product and horizon; see the projection and its explanation."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st
from components import api_client as api
from components import charts
from components.sidebar import data_banner, select_product, select_store
from components.style import fmt, kpi_card, note, pct, setup_page, show_figure

setup_page("Prévision des ventes", "Estimez la demande à venir pour un produit et un magasin")
data_banner()
store = select_store(key="fc_store")
product = select_product(store, key="fc_product")
horizon = st.sidebar.slider("Prévoir sur combien de jours ?", 7, 90, 28,
                            help="Choisissez la durée de la prévision. Vous pourrez ensuite simuler des promotions ou événements.")

with st.spinner("Analyse des ventes et calcul de la prévision…"):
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
price_elasticity = summary.get("price_elasticity")
planned_price_change = 0
if price_elasticity is not None:
    planned_price_change = st.slider(
        "Variation de prix simulée (%)", min_value=-30, max_value=30, value=0, step=5,
        help="Simulation basée sur l'association historique entre prix et ventes. Ce n'est pas une estimation causale.",
    )
    price_factor = max(0.0, 1 + planned_price_change / 100) ** price_elasticity
else:
    price_factor = 1.0
    st.caption("Simulation de prix indisponible : l'historique de cette série manque de prix variés.")

for label, flag, uplift_key in (
    ("Promotion", "promotion", "promotion_uplift"),
    ("Jour férié / événement", "holiday", "holiday_uplift"),
):
    uplift = calendar_effects.get(uplift_key)
    if uplift is None:
        st.caption(f"Scénario {label.lower()} indisponible : l'historique ne contient pas assez de jours comparables.")
        continue
    planned = st.multiselect(
        f"Dates de {label.lower()} prévues (facultatif)", future_dates,
        help=f"Choisissez les dates concernées. L'application reprend la variation moyenne observée dans l'historique pour ce produit et ce magasin.",
        key=f"fc_{flag}_dates",
    )
    planned_calendar[flag] = {"dates": planned, "uplift": uplift}
    if planned:
        selected_days = forecast["date"].dt.strftime("%Y-%m-%d").isin(planned)
        calendar_factor.loc[selected_days] *= max(0.0, 1.0 + uplift)

active_calendar = {key: value for key, value in planned_calendar.items() if value["dates"]}
has_price_scenario = planned_price_change != 0 and price_elasticity is not None
for column in ("prediction", "lower_bound", "upper_bound"):
    if column in forecast:
        base_column = "baseline_prediction" if column == "prediction" else column
        forecast[column] = forecast[base_column] * calendar_factor * price_factor

recent_avg = hist["sales"].dropna().tail(horizon).mean()
baseline_total = float(forecast["baseline_prediction"].sum())
scenario_total = float(forecast["prediction"].sum())
daily = scenario_total / horizon
change = None if not recent_avg else daily / recent_avg - 1

cols = st.columns(3)
kpi_card(cols[0], f"Ventes estimées sur {horizon} jours", fmt(scenario_total, 0), "unités environ")
kpi_card(cols[1], "Moyenne estimée par jour", fmt(daily, 1), "unités par jour")
kpi_card(cols[2], "Par rapport à la période récente", pct(change, True), f"comparaison avec les {horizon} derniers jours")

if result["warnings"]:
    with st.expander("À savoir sur ces résultats"):
        for warning in result["warnings"]:
            note(warning)
if active_calendar or has_price_scenario:
    scenario_delta = scenario_total - baseline_total
    assumptions = ", ".join(
        f"{('promotion' if name == 'promotion' else 'événement')} : {len(item['dates'])} date(s), "
        f"variation passée de {pct(item['uplift'], True)}"
        for name, item in active_calendar.items()
    )
    if has_price_scenario:
        price_assumption = f"variation de prix {planned_price_change:+d}% ; élasticité historique {price_elasticity:.2f}"
        assumptions = f"{assumptions}, {price_assumption}" if assumptions else price_assumption
    st.info(
        f"Avec ce scénario ({assumptions}), l'estimation passe de {fmt(baseline_total, 0)} à "
        f"{fmt(scenario_total, 0)} unités, soit {scenario_delta:+,.1f} unités. C'est une simulation basée sur le passé, pas une garantie."
    )

st.write("")
show_figure(charts.forecast_chart(hist, forecast))
if error_margin is not None:
    st.caption(
        f"La zone autour de la prévision donne un ordre d'idée des écarts passés (environ +/- {fmt(error_margin, 1)} unités). "
        "Ce n'est pas une garantie ni une fourchette statistique certifiée."
    )

st.markdown("### Comment lire le résultat")
who = f"{product} dans {store}" if store else f"{product} dans tous les magasins"
st.write(
    f"Pour **{product}** dans **{store or 'tous les magasins'}**, l'application estime environ "
    f"**{fmt(scenario_total, 0)} ventes** dans les {horizon} prochains jours. "
    "Elle se base sur les ventes passées et compare plusieurs méthodes pour retenir celle qui a le mieux fonctionné "
    "sur des périodes historiques. La prévision aide à planifier, mais elle ne déclenche aucune commande."
)
if active_calendar or has_price_scenario:
    st.caption("Le scénario ajuste la prévision à partir des associations historiques de prix, promotions et événements ; il ne prouve pas une causalité.")

with st.expander("Pourquoi cette estimation ? (détails)"):
    st.markdown(
        f"**Volume prévu :** environ **{fmt(daily, 1)} unités par jour**, soit "
        f"**{fmt(scenario_total, 0)} unités sur {horizon} jours** pour {who}. "
        "C'est une estimation à partir des ventes passées, pas une commande d'achat."
    )
    model_labels = {
        "naive": "Dernière vente observée",
        "moving_average": "Moyenne des ventes récentes",
        "seasonal_naive": "Répétition du rythme de la semaine passée",
        "seasonal_average": "Moyenne du rythme des dernières semaines",
        "exponential_smoothing": "Lissage de la tendance et du rythme hebdomadaire",
    }
    model_label = model_labels.get(result["selected_model"], result["selected_model"])
    st.markdown(
        f"**Méthode retenue :** {model_label}. Le programme l'a comparée "
        f"aux autres méthodes en simulant des prévisions sur des périodes passées. Son erreur relative moyenne "
        f"(WAPE) était de {pct(result['metrics'].get('wape'))}. Plus ce chiffre est bas, mieux la méthode a prédit "
        "ces périodes passées ; cela ne garantit pas le même résultat dans le futur."
    )
    effects = summary.get("calendar_effects", {})
    weekday_profile = summary.get("weekday_profile", {})
    if weekday_profile:
        peak_day, peak_ratio = max(weekday_profile.items(), key=lambda item: item[1])
        low_day, low_ratio = min(weekday_profile.items(), key=lambda item: item[1])
        weekday_labels = {
            "Monday": "lundi", "Tuesday": "mardi", "Wednesday": "mercredi", "Thursday": "jeudi",
            "Friday": "vendredi", "Saturday": "samedi", "Sunday": "dimanche",
        }
        peak_day = weekday_labels.get(peak_day, peak_day)
        low_day = weekday_labels.get(low_day, low_day)
        st.markdown(
            f"**Rythme de la semaine :** les ventes sont relativement plus fortes le **{peak_day}** "
            f"({peak_ratio:.2f} fois la moyenne) et plus faibles le **{low_day}** ({low_ratio:.2f} fois la moyenne)."
        )
    observed_effects = []
    for label, key in (("jours de promotion", "promotion_uplift"), ("jours fériés / événements", "holiday_uplift")):
        value = effects.get(key)
        if value is not None:
            observed_effects.append(f"{label} : {pct(value, True)} par rapport aux jours ordinaires")
    if observed_effects:
        st.markdown("**Écarts constatés dans l'historique :** " + "; ".join(observed_effects) + ".")
    st.caption(
        "Les effets promotion et événement décrivent le passé. Leur simulation est une règle simple séparée du modèle ; "
        "elle ne prouve pas que ces facteurs ont causé la variation. Si les dates se chevauchent, les effets se cumulent. "
        "Les prix futurs, la météo et les autres facteurs externes ne sont pas pris en compte."
    )

if store:
    risks = api.call_or_stop(api.get, "/insights/inventory-risks", api.query(store_id=store))
    item = next((i for i in risks["items"] if i["product_id"] == product), None)
    if item:
        st.markdown("### Le stock suffira-t-il ?")
        status_messages = {
            "out_of_stock_reported": "Le fichier de stock indique zéro unité alors que le produit a une demande récente.",
            "estimated_risk_high": "Le stock pourrait être inférieur au besoin avant le prochain réapprovisionnement.",
            "estimated_risk_watch": "Le stock mérite une vérification : sa couverture estimée est limitée.",
            "possible_overstock": "Le stock paraît élevé par rapport aux ventes récentes.",
            "ok": "Le stock semble couvrir les ventes estimées sur la période observée.",
            "monitor_demand_change": "La demande a changé récemment. Vérifiez les ventes et le stock.",
            "no_stock_data": "Aucun stock n'est renseigné ; le risque de rupture ne peut pas être évalué.",
        }
        st.write(status_messages.get(item["status"], "Le niveau de stock nécessite une vérification."))
        if item["stock_data_available"]:
            st.write(f"Stock actuel : {fmt(item['current_stock'], 0)} unités ; ventes prévues : "
                     f"{fmt(item['expected_daily_demand'], 1)} par jour ; couverture estimée : "
                     f"{fmt(item['days_of_cover'], 1)} jours. C'est une estimation, pas une probabilité de rupture.")
            projected_shortfall = max(0.0, scenario_total - item["current_stock"])
            cumulative = forecast["prediction"].cumsum()
            exhausted = forecast.loc[cumulative > item["current_stock"], "date"]
            if projected_shortfall > 0:
                st.warning(
                    f"Dans ce scénario, il pourrait manquer environ {fmt(projected_shortfall, 1)} unités. "
                    f"Le stock pourrait être épuisé vers le "
                    f"{exhausted.iloc[0].strftime('%d/%m/%Y') if not exhausted.empty else 'la fin de la période choisie'}."
                )
            else:
                st.success("Le stock actuel couvre les ventes estimées sur la période choisie, sans compter un stock de sécurité.")
            st.caption("Cette estimation ne prend pas en compte les livraisons à venir, les délais fournisseur ni un stock de sécurité.")
        else:
            st.caption("Aucune donnée de stock n'est disponible pour ce produit.")

with st.expander("Voir le détail par jour et télécharger le fichier"):
    display_columns = ["date", "prediction"]
    if {"lower_bound", "upper_bound"} <= set(forecast.columns):
        display_columns.extend(["lower_bound", "upper_bound"])
    table = forecast[display_columns].copy()
    table["date"] = table["date"].dt.strftime("%Y-%m-%d")
    for column in display_columns[1:]:
        table[column] = table[column].round(1)
    table = table.rename(columns={"date": "Date", "prediction": "Ventes estimées", "lower_bound": "Estimation basse", "upper_bound": "Estimation haute"})
    st.dataframe(table, hide_index=True)
    st.download_button("Télécharger le CSV", table.to_csv(index=False), file_name=f"prevision_{product}.csv", mime="text/csv")
