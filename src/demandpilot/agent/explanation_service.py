"""Question answering over the application's own results.

Pipeline: understand the question (intent + entities) -> call tools -> build a
deterministic answer from the returned numbers -> optionally let an LLM
rephrase it (rejected if it introduces ungrounded numbers).
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from dataclasses import dataclass, field

from demandpilot.agent.llm import LLMProvider, numbers_are_grounded
from demandpilot.agent.prompts import HELP_TEXT, HELP_TEXT_FR, LLM_SYSTEM_PROMPT, MODEL_LABELS, STATUS_LABELS
from demandpilot.agent.tools import AgentTools
from demandpilot.exceptions import DemandPilotError

logger = logging.getLogger(__name__)

_ID_LIKE = re.compile(r"\b[A-Za-z]+_\d+(?:_\d+)?\b")
_DURATION = re.compile(r"(\d+)[ _]*(day|week|month|jour|semaine|mois)s?")
DEFAULT_HORIZON = 28


@dataclass
class AgentReply:
    """Assistant answer plus the evidence it is based on."""

    answer: str
    intent: str
    source: str = "deterministic"
    tools_used: list[dict] = field(default_factory=list)
    data: dict = field(default_factory=dict)
    entities: dict = field(default_factory=dict)


def _norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(char for char in plain if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "_", plain).strip("_")


def _is_french(text: str) -> bool:
    words = set(_norm(text).split("_"))
    return bool(words & {"quel", "quelle", "quels", "quelles", "magasin", "ventes", "vente",
                         "prevision", "previsions", "explique", "expliquer", "pourquoi", "comment",
                         "demande", "hausse", "baisse", "fiabilite", "surveiller", "combien"})


def _pct(value: float | None, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.0%}" if signed else f"{value:.0%}"


class ExplanationService:
    """Rule-based assistant. Works without any external API."""

    def __init__(self, tools: AgentTools, llm: LLMProvider | None = None) -> None:
        self.tools = tools
        self.llm = llm
        self._entities = tools.list_entities()

    # ------------------------------------------------------------------ #
    # Understanding
    # ------------------------------------------------------------------ #
    def _find_ids(self, text: str, ids: list[str]) -> list[str]:
        haystack = f"_{_norm(text)}_"
        return [i for i in sorted(ids, key=len, reverse=True) if f"_{_norm(i)}_" in haystack]

    @staticmethod
    def _horizon(text: str, default: int) -> int:
        lowered = _norm(text)
        match = _DURATION.search(lowered)
        if match:
            return int(match.group(1)) * {"day": 1, "jour": 1, "week": 7, "semaine": 7, "month": 30, "mois": 30}[match.group(2)]
        for word, days in (("quarter", 90), ("trimestre", 90), ("month", 30), ("mois", 30),
                           ("week", 7), ("semaine", 7), ("tomorrow", 1), ("demain", 1)):
            if word in lowered:
                return days
        return default

    @staticmethod
    def _intent(text: str, has_store_word: bool) -> str:
        t = _norm(text)
        if re.search(r"accura|metric|\bmae\b|rmse|wape|error|erreur|performance|reliab|fiabil|precis|exact|confiance", t):
            return "metrics"
        if has_store_word and re.search(r"highest|most|best|top|biggest|largest|plus_eleve|plus_grand|meilleur|numero_1", t):
            return "top_stores"
        if re.search(r"monitor|surveill|attention|risk|risque|stock|inventory|shortage|rupture|reorder|replenish|reapprovision", t):
            return "monitor"
        if re.search(r"\bwhy\b|pourquoi|explain|explique|expected|attend|forecast|previ|predict|prev|next_(week|month|quarter)|prochaine?_(semaine|mois)|what_will|what_is_going", t):
            return "forecast"
        if re.search(r"increas|augment|hausse|declin|decreas|diminu|baisse|trend|tendance|evolu|growing|falling|dropping|rising", t):
            return "trends"
        if re.search(r"\btop\b|best.?sell|most_sold|plus_vendu|meilleure?_vente|popular|highest|largest", t):
            return "top_products"
        if re.search(r"summary|resum|total|sales|vente|average|moyenne|overview|how_much|how_many|combien", t):
            return "summary"
        return "help"

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def chat(self, message: str, store_id: str | None = None, product_id: str | None = None,
             horizon: int | None = None) -> AgentReply:
        """Answer one question. Never raises for expected errors; explains them instead."""
        message = (message or "").strip()
        french = _is_french(message)
        unknown = [i for i in _ID_LIKE.findall(message)
                   if i.lower() not in {_norm(x) for x in self._entities["products"] + self._entities["stores"]}
                   and _norm(i) not in {_norm(x) for x in self._entities["products"] + self._entities["stores"]}]
        if unknown:
            return AgentReply(
                (f"Je ne trouve pas '{unknown[0]}' dans les données. Produits connus : "
                 f"{', '.join(self._entities['products'])}. Magasins connus : {', '.join(self._entities['stores'])}."
                 if french else f"I could not find '{unknown[0]}' in the data. Known products: "
                 f"{', '.join(self._entities['products'])}. Known stores: {', '.join(self._entities['stores'])}."),
                "unknown_entity")

        stores = self._find_ids(message, self._entities["stores"])
        products = self._find_ids(message, self._entities["products"])
        store = stores[0] if stores else store_id
        product = products[0] if products else product_id
        h = self._horizon(message, horizon or DEFAULT_HORIZON)
        normalized_message = _norm(message)
        intent = self._intent(message, has_store_word=bool(re.search(r"\b(?:stores?|magasins?|sites?)\b", normalized_message)))
        entities = {"store_id": store, "product_id": product, "horizon": h}

        handler = getattr(self, f"_answer_{intent}", None)
        try:
            reply = handler(store, product, h, french) if handler else AgentReply(HELP_TEXT_FR if french else HELP_TEXT, "help")
        except DemandPilotError as exc:
            logger.info("Assistant could not answer: %s", exc)
            reply = AgentReply(f"Impossible de calculer ce résultat : {exc}" if french else f"I could not compute that: {exc}", "error")
        reply.entities = entities
        return self._maybe_polish(message, reply)

    # ------------------------------------------------------------------ #
    # Intent handlers (each builds text only from tool results)
    # ------------------------------------------------------------------ #
    def _call(self, reply_tools: list[dict], name: str, **kwargs):
        reply_tools.append({"tool": name, "arguments": kwargs})
        return getattr(self.tools, name)(**kwargs)

    @staticmethod
    def _scope(store: str | None, product: str | None, french: bool = False) -> str:
        if french:
            return f"{product or 'tous les produits'} dans {store or 'tous les magasins'}"
        return f"{product or 'all products'} in {store or 'all stores'}"

    def _answer_forecast(self, store, product, h, french=False) -> AgentReply:
        if product is None:
            used: list[dict] = []
            changes = self._call(used, "get_demand_changes", store_id=store)
            up = [c for c in changes if c["direction"] == "increasing"][:3]
            text = (f"Indiquez le produit à expliquer (par exemple {self._entities['products'][0]}) et je détaillerai sa prévision."
                    if french else "Tell me which product to explain (for example "
                    f"{self._entities['products'][0]}) and I will describe its forecast.")
            if up:
                text += (" En ce moment, la demande augmente pour : " if french else " Right now, products with rising demand: ") + ", ".join(
                    f"{c['product_id']} ({_pct(c['change_pct'], True)})" for c in up) + "."
            return AgentReply(text, "forecast", tools_used=used, data={"demand_changes": changes})
        used = []
        data = self._call(used, "get_forecast", store_id=store, product_id=product, horizon=h)
        return AgentReply(self._forecast_text(data, french), "forecast", tools_used=used, data={"forecast": data})

    def _forecast_text(self, d: dict, french=False) -> str:
        label, how = MODEL_LABELS.get(d["selected_model"], (d["selected_model"], "statistical model"))
        h, change = d["horizon"], d["change_vs_recent_pct"]
        if french:
            french_models = {
                "naive": ("Dernière valeur", "reprend la dernière vente observée"),
                "moving_average": ("Moyenne mobile", "calcule la moyenne des 7 derniers jours"),
                "seasonal_naive": ("Saisonnier simple", "répète le rythme de la semaine précédente"),
                "seasonal_average": ("Moyenne saisonnière", "moyenne les mêmes jours des 4 dernières semaines"),
                "exponential_smoothing": ("Lissage exponentiel", "combine niveau, tendance et rythme hebdomadaire"),
            }
            label, how = french_models.get(d["selected_model"], (label, how))
        if change is None or abs(change) < 0.05:
            move = "à peu près au même niveau que" if french else "about the same as"
        else:
            move = (f"{abs(change):.0%} {'plus élevée' if change > 0 else 'plus faible'} que"
                    if french else f"{abs(change):.0%} {'higher' if change > 0 else 'lower'} than")
        if french:
            lines = [
                f"**Prévision pour {self._scope(d['store_id'], d['product_id'], french)}, sur les {h} prochains jours**",
                f"- Demande estimée : **{d['total_expected_demand']:.0f} unités** (environ {d['expected_daily_demand']:.1f} par jour), {move} les {h} derniers jours ({d['recent_daily_average']:.1f} par jour).",
                f"- Méthode : {label} ({how}). Elle a été choisie après comparaison sur des périodes passées.",
            ]
            trend = d["trend"]
            if trend.get("change_pct") is not None:
                lines.append(f"- Tendance récente : {trend['recent_avg']:.1f} unités par jour contre {trend['previous_avg']:.1f} auparavant ({_pct(trend['change_pct'], True)}).")
            profile = d["weekday_profile"]
            if profile:
                names = {"Monday": "lundi", "Tuesday": "mardi", "Wednesday": "mercredi", "Thursday": "jeudi", "Friday": "vendredi", "Saturday": "samedi", "Sunday": "dimanche"}
                best, worst = max(profile, key=profile.get), min(profile, key=profile.get)
                lines.append(f"- Rythme hebdomadaire : le {names.get(best, best)} est le plus actif ({profile[best]:.2f}× la moyenne) et le {names.get(worst, worst)} le moins actif ({profile[worst]:.2f}×).")
            promo = d["calendar_effects"].get("promotion_uplift")
            if promo is not None:
                lines.append(f"- Dans l'historique, les jours de promotion différaient de {_pct(promo, True)} des jours ordinaires. Aucune promotion future n'est supposée.")
            metrics = d["metrics"]
            if metrics.get("wape") is not None:
                lines.append(f"- Erreur relative passée (WAPE) : {_pct(metrics['wape'])} ; écart moyen (MAE) : {metrics['mae']:.1f} unité(s) par jour.")
            lines.extend(f"- À savoir : {warning}" for warning in d["warnings"][:3])
            lines.append("- Il n'y a pas d'intervalle prédictif certifié ; l'erreur passée donne seulement un ordre de grandeur.")
            return "\n".join(lines)
        lines = [
            f"**Forecast for {self._scope(d['store_id'], d['product_id'])}, next {h} days**",
            f"- Expected demand: **{d['total_expected_demand']:.0f} units** (about {d['expected_daily_demand']:.1f} per day), "
            f"{move} the last {h} days ({d['recent_daily_average']:.1f} per day).",
            f"- Model: {label} ({how}). Selection rule: {d['selection_rule']}, measured on past data the model had not seen.",
        ]
        trend = d["trend"]
        if trend.get("change_pct") is not None:
            lines.append(f"- Recent trend: the last 28 days averaged {trend['recent_avg']:.1f} per day versus "
                         f"{trend['previous_avg']:.1f} in the 28 days before ({_pct(trend['change_pct'], True)}, {trend['direction']}).")
        profile = d["weekday_profile"]
        if profile:
            best, worst = max(profile, key=profile.get), min(profile, key=profile.get)
            lines.append(f"- Weekly pattern: {best} is the strongest day ({profile[best]:.2f}x the average) and {worst} the weakest ({profile[worst]:.2f}x).")
        promo = d["calendar_effects"].get("promotion_uplift")
        if promo is not None:
            lines.append(f"- Past promotion days sold {_pct(promo, True)} versus normal days; the forecast does not assume any future promotion.")
        m = d["metrics"]
        if m.get("wape") is not None:
            lines.append(f"- Validation accuracy: WAPE {_pct(m['wape'])} (total error relative to total sales), MAE {m['mae']:.1f} units per day.")
        lines.extend(f"- Note: {w}" for w in d["warnings"][:3])
        lines.append("- No prediction interval is provided; use the validation error as a guide to typical accuracy.")
        return "\n".join(lines)

    def _answer_metrics(self, store, product, h, french=False) -> AgentReply:
        used: list[dict] = []
        d = self._call(used, "get_forecast_metrics", store_id=store, product_id=product, horizon=h)
        m = d["metrics"]
        label = MODEL_LABELS.get(d["selected_model"], (d["selected_model"],))[0]
        lines = ([f"**Fiabilité des prévisions pour {self._scope(store, product, french)}** (vérification chronologique, méthode retenue : {label})"] if french
                 else [f"**Forecast accuracy for {self._scope(store, product)}** (chronological validation on past data, selected model: {label})"])
        if m.get("wape") is not None:
            lines.append(f"- WAPE {_pct(m['wape'])} : les estimations s'écartaient d'environ {m['wape'] * 100:.0f}% des unités réellement vendues." if french else f"- WAPE {_pct(m['wape'])}: the forecasts missed about {m['wape'] * 100:.0f}% of the units actually sold.")
        else:
            lines.append("- WAPE non défini : aucune vente sur la période vérifiée." if french else "- WAPE is undefined because there were no sales in the validation window.")
        lines.append(f"- MAE {m['mae']:.2f} unités par jour ; RMSE {m['rmse']:.2f} (pénalise davantage les grands écarts)." if french else f"- MAE {m['mae']:.2f} units per day; RMSE {m['rmse']:.2f} (penalises large misses more).")
        ranked = sorted((c for c in d["model_comparison"] if c["status"] == "ok"),
                        key=lambda c: (c["wape"] is None, c["wape"] or 0))
        if len(ranked) > 1:
            lines.append(("- Méthodes comparées (WAPE) : " if french else "- Compared models (WAPE): ") + "; ".join(f"{c['model']} {_pct(c['wape'])}" for c in ranked) + ".")
        lines.extend(f"- Note: {w}" for w in d["warnings"][:2])
        return AgentReply("\n".join(lines), "metrics", tools_used=used, data={"metrics": d})

    def _answer_top_stores(self, store, product, h, french=False) -> AgentReply:
        used: list[dict] = []
        rows = self._call(used, "get_top_stores", product_id=product, n=5)
        lines = [f"**Magasins classés par ventes totales pour {product or 'tous les produits'}**" if french else f"**Stores ranked by total sales for {product or 'all products'}**"]
        lines += [f"- {r['store_id']} : {r['total_sales']:.0f} unités ({r['avg_daily_sales']:.1f} par jour)" if french else f"- {r['store_id']}: {r['total_sales']:.0f} units ({r['avg_daily_sales']:.1f} per day)" for r in rows]
        lines.append(f"{rows[0]['store_id']} a la demande historique la plus élevée." if french else f"{rows[0]['store_id']} has the highest historical demand in the dataset.")
        return AgentReply("\n".join(lines), "top_stores", tools_used=used, data={"top_stores": rows})

    def _answer_top_products(self, store, product, h, french=False) -> AgentReply:
        used: list[dict] = []
        rows = self._call(used, "get_top_products", store_id=store, n=5)
        lines = [f"**Produits les plus vendus dans {store or 'tous les magasins'}**" if french else f"**Top products in {store or 'all stores'} by total sales**"]
        lines += [f"- {r['product_id']} : {r['total_sales']:.0f} unités ({r['avg_daily_sales']:.1f} par jour)" if french else f"- {r['product_id']}: {r['total_sales']:.0f} units ({r['avg_daily_sales']:.1f} per day)" for r in rows]
        return AgentReply("\n".join(lines), "top_products", tools_used=used, data={"top_products": rows})

    def _answer_trends(self, store, product, h, french=False) -> AgentReply:
        used: list[dict] = []
        rows = self._call(used, "get_demand_changes", store_id=store)
        if product:
            rows = [r for r in rows if r["product_id"] == product]
        lines = [f"**Évolution de la demande dans {store or 'tous les magasins'}** (28 derniers jours comparés aux 28 précédents)" if french else f"**Demand changes in {store or 'all stores'}** (last 28 days vs the 28 days before)"]
        groups = (("En hausse", "increasing"), ("En baisse", "declining"), ("Stable", "stable")) if french else (("Increasing", "increasing"), ("Declining", "declining"), ("Stable", "stable"))
        for title, key in groups:
            group = [r for r in rows if r["direction"] == key]
            if group:
                lines.append(f"- {title}: " + ", ".join(f"{r['product_id']} ({_pct(r['change_pct'], True)})" for r in group))
        unknown = [r["product_id"] for r in rows if r["direction"] == "unknown"]
        if unknown:
            lines.append(("- Historique insuffisant pour conclure : " if french else "- Not enough history to judge: ") + ", ".join(unknown))
        return AgentReply("\n".join(lines), "trends", tools_used=used, data={"demand_changes": rows})

    def _answer_monitor(self, store, product, h, french=False) -> AgentReply:
        used: list[dict] = []
        risks = self._call(used, "get_inventory_risks", store_id=store, horizon=14)
        items = [i for i in risks["items"] if i["status"] in
                 ("out_of_stock_reported", "estimated_risk_high", "estimated_risk_watch", "monitor_demand_change")]
        if product:
            items = [i for i in items if i["product_id"] == product]
        lines = [f"**Produits à surveiller dans {store or 'tous les magasins'}**" if french else f"**Items to monitor in {store or 'all stores'}**"]
        if not risks["stock_data_available"]:
            lines.append("- Aucun stock n'est renseigné : seul le changement de demande peut être surveillé." if french else "- No stock data is loaded, so stock risk cannot be assessed; only demand changes are shown.")
        for i in items[:6]:
            has_cover = i["days_of_cover"] is not None and i["status"] != "out_of_stock_reported"
            cover = f", environ {i['days_of_cover']} jours de couverture" if french and has_cover else (f", about {i['days_of_cover']} days of cover" if has_cover else "")
            status_fr = {
                "out_of_stock_reported": "stock à zéro indiqué dans le fichier",
                "estimated_risk_high": "risque estimé élevé",
                "estimated_risk_watch": "stock à surveiller",
                "monitor_demand_change": "évolution de la demande à surveiller",
                "possible_overstock": "surstock possible", "ok": "aucun risque repéré", "no_stock_data": "aucune donnée de stock",
            }
            status = status_fr.get(i["status"], STATUS_LABELS[i["status"]]) if french else STATUS_LABELS[i["status"]]
            lines.append(f"- {i['product_id']} ({i['store_id']}) : {status}{cover}." if french else f"- {i['product_id']} ({i['store_id']}): {status}{cover}.")
        if not items:
            lines.append("- Rien ne nécessite d'attention selon les données actuelles." if french else "- Nothing requires attention based on the current data.")
        lines.append("Ce sont des estimations, pas des probabilités de rupture." if french else risks["disclaimer"])
        return AgentReply("\n".join(lines), "monitor", tools_used=used, data={"inventory_risks": risks})

    def _answer_summary(self, store, product, h, french=False) -> AgentReply:
        used: list[dict] = []
        s = self._call(used, "get_sales_summary", store_id=store, product_id=product)
        text = (f"**Bilan des ventes pour {self._scope(store, product, french)}** (du {s['start_date']} au {s['end_date']})\n"
                f"- Total : {s['total_sales']:.0f} unités ; moyenne de {s['avg_daily_sales']:.1f} par jour.\n"
                f"- Minimum : {s['min_daily_sales']:.0f}, maximum : {s['max_daily_sales']:.0f} par jour ; "
                f"{s['zero_sales_days']} jour(s) sans vente, {s['missing_days']} jour(s) sans données."
                if french else f"**Sales summary for {self._scope(store, product)}** ({s['start_date']} to {s['end_date']})\n"
                f"- Total sales: {s['total_sales']:.0f} units; average {s['avg_daily_sales']:.1f} per day.\n"
                f"- Minimum {s['min_daily_sales']:.0f}, maximum {s['max_daily_sales']:.0f} per day; "
                f"{s['zero_sales_days']} zero-sales day(s), {s['missing_days']} missing day(s).")
        return AgentReply(text, "summary", tools_used=used, data={"summary": s})

    # ------------------------------------------------------------------ #
    # Optional LLM rewording
    # ------------------------------------------------------------------ #
    def _maybe_polish(self, question: str, reply: AgentReply) -> AgentReply:
        if self.llm is None or reply.intent in ("help", "error", "unknown_entity") or not reply.data:
            return reply
        facts = json.dumps(reply.data, default=str)[:8000]
        prompt = f"QUESTION: {question}\n\nFACTS (JSON): {facts}\n\nDRAFT:\n{reply.answer}"
        try:
            text = self.llm.complete(LLM_SYSTEM_PROMPT, prompt).strip()
        except Exception:  # noqa: BLE001 - any provider failure falls back to the deterministic answer
            logger.exception("LLM call failed; returning the deterministic answer.")
            return reply
        if text and numbers_are_grounded(text, facts + reply.answer):
            reply.answer, reply.source = text, "llm"
        else:
            logger.warning("LLM answer rejected: it contained numbers absent from the computed facts.")
        return reply
