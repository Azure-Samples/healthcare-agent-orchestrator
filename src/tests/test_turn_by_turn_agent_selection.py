# Copyright (c) Microsoft Corporation.
# Licensed under the MIT license.

import sys
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from semantic_kernel.contents.chat_history import ChatHistory  # noqa: E402
from semantic_kernel.contents.chat_message_content import ChatMessageContent  # noqa: E402
from semantic_kernel.contents.utils.author_role import AuthorRole  # noqa: E402

from evaluation.metrics.base import AgentEvaluationMetric  # noqa: E402
from evaluation.metrics.turn_by_turn_agent_selection import TurnByTurnAgentSelectionEvaluator  # noqa: E402


def _chat(*messages: tuple[AuthorRole, str | None, str]) -> ChatHistory:
    history = ChatHistory()
    for role, name, content in messages:
        history.add_message(ChatMessageContent(role=role, name=name, content=content))
    return history


def _evaluator() -> TurnByTurnAgentSelectionEvaluator:
    return TurnByTurnAgentSelectionEvaluator(evaluation_llm_service=Mock(), scenario="default")


def test_valid_agents_are_loaded_from_the_scenario_config():
    agents = AgentEvaluationMetric.load_valid_agents("default")

    assert {"Orchestrator", "PatientHistory", "ClinicalGuidelines", "ReportCreation"} <= set(agents)


def test_plan_recognizes_mixed_case_scenario_agents():
    plan = ("1. **PatientHistory** loads the timeline. 2. **Radiology** reviews images. "
            "3. **ClinicalGuidelines** proposes treatment. 4. **ReportCreation** builds the report. **Note**: ...")

    assert _evaluator()._extract_planned_agents(plan) == [
        "PatientHistory", "Radiology", "ClinicalGuidelines", "ReportCreation"]


def test_planned_agents_do_not_leak_into_the_next_chat():
    evaluator = _evaluator()
    planned_chat = _chat(
        (AuthorRole.USER, None, "Prepare the tumor board for patient 1"),
        (AuthorRole.ASSISTANT, "Orchestrator", "Plan: **Radiology** then **PatientStatus**"),
        (AuthorRole.ASSISTANT, "Radiology", "Imaging reviewed."),
    )
    unplanned_chat = _chat(
        (AuthorRole.USER, None, "Status for patient 2"),
        (AuthorRole.ASSISTANT, "PatientStatus", "Patient 2 is stable."),
    )

    evaluator._split_chat_history(planned_chat)
    after_other_chat = evaluator._split_chat_history(unplanned_chat)
    alone = _evaluator()._split_chat_history(unplanned_chat)

    assert evaluator.planned_agents == []
    assert [len(segment.messages) for segment in after_other_chat] == [len(segment.messages) for segment in alone]
