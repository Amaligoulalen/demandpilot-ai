"""Plain-language vocabulary and prompts used by the assistant."""

from __future__ import annotations

MODEL_LABELS = {
    "naive": ("Naive", "it repeats the last observed value"),
    "moving_average": ("Moving average", "it uses the average of the last 7 days"),
    "seasonal_naive": ("Seasonal naive", "it repeats last week's pattern day by day"),
    "seasonal_average": ("Seasonal average", "it averages the same weekday over the last 4 weeks"),
    "exponential_smoothing": ("Exponential smoothing", "it combines recent level, trend and weekly pattern, giving more weight to recent days"),
}

STATUS_LABELS = {
    "out_of_stock_reported": "stock reported at zero (confirmed by the stock file)",
    "estimated_risk_high": "estimated high stock risk",
    "estimated_risk_watch": "estimated stock risk to watch",
    "monitor_demand_change": "demand change to monitor (no stock data)",
    "possible_overstock": "possible overstock",
    "ok": "no risk detected",
    "no_stock_data": "no stock data",
}

HELP_TEXT = (
    "I can answer using the project's calculated results. Try one of these:\n"
    "- Explain the forecast for FOODS_1_001 in CA_1\n"
    "- What is expected for FOODS_2_001 next month?\n"
    "- How accurate was the last forecast for HOUSEHOLD_1_001?\n"
    "- Which store has the highest demand?\n"
    "- Which products should we monitor?\n"
    "- Which products have increasing or declining demand?"
)

HELP_TEXT_FR = (
    "Je peux répondre à partir des résultats calculés par l'application. Essayez par exemple :\n"
    "- Explique la prévision du produit FOODS_1_001 dans le magasin CA_1\n"
    "- Quelle demande est prévue pour FOODS_2_001 le mois prochain ?\n"
    "- Quelle était la fiabilité de la dernière prévision pour HOUSEHOLD_1_001 ?\n"
    "- Quel magasin a la demande la plus élevée ?\n"
    "- Quels produits devrais-je surveiller ?\n"
    "- Quels produits sont en hausse ou en baisse ?"
)

LLM_SYSTEM_PROMPT = (
    "You are DemandPilot's reporting assistant for retail planners. "
    "You receive FACTS computed by the application and a DRAFT answer. "
    "Rewrite the draft in clear, concise business language. "
    "Strict rules: use ONLY numbers, product ids and store ids that appear in FACTS or DRAFT; "
    "never invent sales values, forecasts, metrics or identifiers; "
    "do not claim stock-out probabilities; keep every caveat from the draft; "
    "answer in the language of the user's question."
)
