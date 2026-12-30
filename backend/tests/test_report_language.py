from types import SimpleNamespace

from app.services.report_agent import ReportAgent, ReportOutline, ReportSection
from app.services.report_evidence import ReportEvidence
from app.utils.locale import set_locale

RULE = "Odpowiadaj po polsku."


def test_report_repeats_the_language_wherever_output_is_requested():
    replies = iter(
        ['<tool_call>{"name": "quick_search", "parameters": {"query": "x"}}</tool_call>'] * 3
        + ["Final Answer: Gotowe."]
    )
    last_messages = []

    def chat(messages, **_kwargs):
        assert RULE in messages[0]["content"]
        last_messages.append(messages[-1]["content"])
        return next(replies)

    agent = object.__new__(ReportAgent)
    agent.llm = SimpleNamespace(chat=chat)
    agent.report_logger = None
    agent.simulation_requirement = "wymaganie"
    agent.tools = {}
    agent.baseline = ""
    agent.poll = None
    agent.evidence = ReportEvidence([], {}, "")
    agent._execute_tool = lambda *_args, **_kwargs: "中文结果"
    section = ReportSection(title="Wstęp")
    outline = ReportOutline(title="Raport", summary="Opis", sections=[section])

    set_locale("pl")
    try:
        result = agent._generate_section_react(section, outline, [])
    finally:
        set_locale("en")

    assert result == "Gotowe."
    assert len(last_messages) == 4
    assert all(RULE in message for message in last_messages)
