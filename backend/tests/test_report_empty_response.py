from types import SimpleNamespace

import pytest

from app.services.report_agent import ReportAgent, ReportOutline, ReportSection
from app.services.report_evidence import ReportEvidence
from app.utils.llm_client import LLMClient
from app.utils.locale import t


@pytest.mark.parametrize("finish_reason", ["length", "content_filter"])
def test_empty_replies_never_become_empty_messages_or_sections(finish_reason):
    requests = []

    def create(**kwargs):
        requests.append([dict(message) for message in kwargs["messages"]])
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    finish_reason=finish_reason,
                    message=SimpleNamespace(content=None),
                )
            ]
        )

    llm = object.__new__(LLMClient)
    llm.model = "claude-opus-5-6"
    llm.client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    agent = object.__new__(ReportAgent)
    agent.llm = llm
    agent.report_logger = None
    agent.simulation_requirement = "requirement"
    agent.tools = {}
    agent.baseline = ""
    agent.poll = None
    agent.evidence = ReportEvidence([], {}, "")
    section = ReportSection(title="Section")
    outline = ReportOutline(title="Title", summary="Summary", sections=[section])

    result = agent._generate_section_react(section, outline, [])

    assert len(requests) > 1
    assert all(message["content"].strip() for call in requests for message in call)
    assert result == t("report.sectionGenFailedContent")
