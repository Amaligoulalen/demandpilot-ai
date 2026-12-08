"""Assistant: answers questions from the application's computed results."""

from __future__ import annotations

import streamlit as st

from components import api_client as api
from components.sidebar import data_banner, select_product, select_store
from components.style import note, setup_page

setup_page("Assistant", "Posez une question simple sur vos ventes ou vos prévisions")
health = data_banner()
store = select_store(key="ai_store")
product = select_product(store, allow_all=True, key="ai_product")
st.sidebar.caption("Ces choix servent si votre question ne précise pas de magasin ou de produit.")

if health["llm_enabled"]:
    note("Gemini reformule les réponses. Les chiffres proviennent toujours des calculs de l'application.")
else:
    st.info("Mode classique : les réponses utilisent des modèles de texte et les calculs de l'application. Gemini peut être activé avec une clé dans le fichier .env.")

SUGGESTIONS = {
    "🏬 Magasin le plus actif": "Quel magasin a la demande la plus élevée ?",
    "📦 Produits à surveiller": "Quels produits devrais-je surveiller ?",
    "📈 Évolution des ventes": "Quels produits ont une demande en hausse ou en baisse ?",
    "🎯 Fiabilité des prévisions": "Quelle était la précision de la dernière prévision ?",
    "💡 Expliquer une prévision": "Explique la prévision de ce produit simplement.",
}

if "messages" not in st.session_state:
    st.session_state.messages = []

heading, clear_col = st.columns([4, 1])
with heading:
    st.markdown("### Suggestions pour démarrer")
with clear_col:
    if st.button("Effacer la discussion", key="clear_chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

clicked = None
for row in (list(SUGGESTIONS.items())[:2], list(SUGGESTIONS.items())[2:4], list(SUGGESTIONS.items())[4:]):
    cols = st.columns(2)
    for col, (label, question_text) in zip(cols, row):
        if col.button(label, key=f"suggestion_{label}", help=question_text, use_container_width=True):
            clicked = question_text

tool_labels = {
    "get_top_stores": "Comparaison de la demande entre magasins",
    "get_top_products": "Classement des produits vendus",
    "get_demand_changes": "Évolution récente des ventes",
    "get_forecast": "Calcul de prévision",
    "get_forecast_metrics": "Évaluation des prévisions passées",
    "get_inventory_risks": "Estimation de la couverture du stock",
}

def show_tool_summary(tools: list[dict], key: str) -> None:
    """Show plain-language provenance with optional raw tool output."""
    with st.expander("Comment cette réponse a-t-elle été obtenue ?"):
        for tool in tools:
            st.write("• " + tool_labels.get(tool.get("tool", ""), "Analyse des données"))
        if st.checkbox("Afficher les détails techniques", key=key):
            st.json(tools)


for index, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("tools"):
            show_tool_summary(message["tools"], f"show_tool_details_{index}")

question = st.chat_input("Ex. : quel produit vendre davantage la semaine prochaine ?") or clicked
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("J'analyse les données…"):
                reply = api.post("/agent/chat", api.query(message=question, store_id=store, product_id=product))
            st.markdown(reply["answer"])
            st.session_state.messages.append({"role": "assistant", "content": reply["answer"], "tools": reply["tools_used"]})
            if reply["tools_used"]:
                show_tool_summary(reply["tools_used"], "show_tool_details_current")
        except api.ApiError as exc:
            st.error(str(exc))
