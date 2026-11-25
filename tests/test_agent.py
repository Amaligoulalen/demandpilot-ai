"""Assistant behaviour: tools as source of truth, safe LLM usage."""

from __future__ import annotations

import pytest

from demandpilot.agent.explanation_service import ExplanationService
from demandpilot.agent.llm import numbers_are_grounded
from demandpilot.agent.tools import AgentTools


@pytest.fixture(scope="module")
def tools(sample_repo):
    return AgentTools(sample_repo)


@pytest.fixture()
def agent(tools):
    return ExplanationService(tools)


@pytest.mark.parametrize("question, intent", [
    ("Explain the forecast for FOODS_1_001 in CA_1", "forecast"),
    ("What is expected for FOODS_2_001 next month?", "forecast"),
    ("How accurate was the last forecast for HOUSEHOLD_1_001?", "metrics"),
    ("Which store has the highest demand?", "top_stores"),
    ("Which products should we monitor?", "monitor"),
    ("Which products have increasing demand?", "trends"),
    ("What are the top products?", "top_products"),
    ("Give me a sales summary for CA_1", "summary"),
    ("hello", "help"),
])
def test_intents(agent, question, intent):
    assert agent.chat(question).intent == intent


def test_answer_numbers_come_from_tools(agent, tools):
    reply = agent.chat("Explain the forecast for FOODS_1_001 in CA_1")
    data = tools.get_forecast("CA_1", "FOODS_1_001", 28)
    assert f"{data['total_expected_demand']:.0f} units" in reply.answer
    assert reply.entities == {"store_id": "CA_1", "product_id": "FOODS_1_001", "horizon": 28}


def test_month_and_duration_parsing(agent):
    assert agent.chat("forecast FOODS_1_001 for the next 10 days").entities["horizon"] == 10
    assert agent.chat("what is expected for FOODS_1_001 next month").entities["horizon"] == 30


def test_unknown_identifiers_are_never_invented(agent):
    reply = agent.chat("Explain the forecast for FOODS_9_999")
    assert reply.intent == "unknown_entity" and "could not find 'FOODS_9_999'" in reply.answer


def test_missing_product_asks_for_one_instead_of_guessing(agent):
    reply = agent.chat("Why is demand expected to increase?")
    assert reply.intent == "forecast" and "which product" in reply.answer.lower()


def test_context_selection_is_used(agent):
    reply = agent.chat("Explain this forecast", store_id="CA_1", product_id="FOODS_1_002")
    assert reply.entities["product_id"] == "FOODS_1_002" and "FOODS_1_002" in reply.answer


def test_invalid_horizon_is_explained_not_raised(agent):
    reply = agent.chat("forecast FOODS_1_001 for 400 days")
    assert reply.intent == "error" and "horizon" in reply.answer.lower()


def test_monitor_answer_distinguishes_confirmed_from_estimated(agent):
    answer = agent.chat("Which products should we monitor?").answer
    assert "confirmed by the stock file" in answer and "estimated" in answer
    assert "not stock-out probabilities" in answer


def test_tool_registry_exposes_required_tools(tools):
    assert {"get_sales_summary", "get_forecast", "get_forecast_metrics", "get_top_products",
            "get_demand_changes", "get_inventory_risks"} <= set(tools.registry())


def test_numbers_grounding_guard():
    facts = "Expected demand 495 units, about 17.7 per day, WAPE 22"
    assert numbers_are_grounded("Roughly 495 units, 17.7 per day.", facts)
    assert not numbers_are_grounded("Roughly 600 units.", facts)


class _FakeLLM:
    def __init__(self, text=None, fail=False):
        self.text, self.fail = text, fail

    def complete(self, system, user):
        if self.fail:
            raise RuntimeError("provider down")
        return self.text or user.split("DRAFT:\n", 1)[1]  # echo the draft


def test_llm_rewording_is_accepted_when_grounded(tools):
    reply = ExplanationService(tools, _FakeLLM()).chat("Explain the forecast for FOODS_1_001 in CA_1")
    assert reply.source == "llm"


def test_llm_answer_with_invented_numbers_is_rejected(tools):
    reply = ExplanationService(tools, _FakeLLM("Demand will reach 123456 units!")).chat("Explain the forecast for FOODS_1_001")
    assert reply.source == "deterministic" and "123456" not in reply.answer


def test_llm_failure_falls_back_to_deterministic(tools):
    reply = ExplanationService(tools, _FakeLLM(fail=True)).chat("Which store has the highest demand?")
    assert reply.source == "deterministic" and reply.answer
