"""DemandPilot AI - Streamlit entry page (run: streamlit run frontend/app.py)."""

from __future__ import annotations

import streamlit as st
from components.sidebar import data_banner
from components.style import kpi_card, setup_page

setup_page("DemandPilot", "Comprendre les ventes et anticiper les besoins de chaque magasin")
health = data_banner()

cols = st.columns(3)
kpi_card(cols[0], "Ventes chargées", f"{health['n_rows']:,}", "lignes dans le jeu de données")
kpi_card(cols[1], "Source des ventes", "Démonstration" if "synthetic" in health["data_source"] else "Jeu fourni",
         "Le bandeau à gauche précise la provenance")
kpi_card(cols[2], "Assistant", "Gemini activé" if health["llm_enabled"] else "Mode classique",
         "Ses réponses s'appuient sur les calculs de l'application")

st.markdown("### Par où commencer ?")
st.markdown(
    """
- **Ventes** : repérez les produits les plus vendus et les tendances récentes.
- **Prévisions** : choisissez un produit et un magasin pour estimer la demande à venir.
- **Fiabilité** : comparez les méthodes et voyez leurs erreurs sur des périodes passées.
- **Assistant** : posez vos questions en français sur les données et les prévisions.
"""
)
actions = st.columns(3)
actions[0].page_link("pages/1_Ventes.py", label="📊 Explorer les ventes", use_container_width=True)
actions[1].page_link("pages/2_Prévisions.py", label="🔮 Faire une prévision", use_container_width=True)
actions[2].page_link("pages/4_Assistant.py", label="💬 Poser une question", use_container_width=True)

st.markdown("### À retenir")
st.markdown(
    """
- DemandPilot aide à la décision : il ne passe aucune commande.
- Les prévisions s'appuient sur l'historique et ne connaissent pas automatiquement les événements futurs.
- Le résultat affiché dépend du jeu de données indiqué dans le bandeau à gauche.
"""
)
