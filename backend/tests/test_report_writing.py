"""The report agent with a scripted model and a small finished discussion."""

import json
from types import SimpleNamespace

import pytest

from app.services import report_agent as module
from app.services.report_agent import ReportAgent, ReportManager, ReportStatus
from app.services.report_evidence import ReportEvidence
from app.services.simulation_runner import AgentAction
from app.services.simulation_manager import SimulationManager
from app.services.zep_tools import ZepToolsService
from app.utils.locale import get_strict_language_instruction, set_locale, t

TOOL = '<tool_call>{"name": "quick_search", "parameters": {"query": "price"}}</tool_call>'
DOCUMENT = "Kwitek raises its price to 49 zloty."


def _evidence():
    post = AgentAction(
        round_num=1, timestamp="1", platform="reddit", agent_id=0, agent_name="Anna Nowak",
        action_type="CREATE_POST", action_args={"content": "49 zloty is a lot for me.", "post_id": 1})
    return ReportEvidence([post], {0: "Anna Nowak", 1: "Ewa Lis"}, DOCUMENT)


class Model:
    """Answers in order and remembers every request."""

    def __init__(self, *answers):
        self.answers = iter(answers)
        self.requests = []

    def _next(self, messages):
        self.requests.append("\n".join(message["content"] for message in messages))
        return next(self.answers)

    def chat(self, messages, **_kwargs):
        return self._next(messages)

    def chat_json(self, messages, **_kwargs):
        return self._next(messages)


def _agent(monkeypatch, tmp_path, *answers):
    monkeypatch.setattr(ReportManager, "REPORTS_DIR", str(tmp_path))
    monkeypatch.setattr(ReportEvidence, "from_simulation", classmethod(lambda _cls, _id: _evidence()))
    tools = SimpleNamespace(
        get_simulation_context=lambda **_kwargs: {"related_facts": ["[document] A fact."]},
        quick_search=lambda **_kwargs: SimpleNamespace(to_text=lambda: "[document] A fact."))
    model = Model(*answers)
    return ReportAgent("graph", "sim", "How do salons react?", llm_client=model, zep_tools=tools), model


BASELINE = "Salon owners will object to the price."
OUTLINE = {"title": "Report", "summary": "Short", "sections": [{"title": "Objections"}]}


def _report(monkeypatch, tmp_path, *section):
    agent, model = _agent(monkeypatch, tmp_path, BASELINE, OUTLINE, *section)
    report = agent.generate_report(report_id="report-1")
    assert report.status == ReportStatus.COMPLETED, report.error
    return report.markdown_content, model


def test_the_writer_sees_real_posts_before_choosing_sections_and_writing(monkeypatch, tmp_path):
    _, model = _report(monkeypatch, tmp_path, TOOL, TOOL, "Final Answer: Done.")

    planning, writing = model.requests[1], model.requests[2]
    assert '[P1] Anna Nowak' in planning
    assert '"49 zloty is a lot for me."' in writing


def test_only_real_words_are_printed_as_quotations(monkeypatch, tmp_path):
    text, _ = _report(monkeypatch, tmp_path, TOOL, TOOL,
                      'Final Answer: She doubts.\n\n> [P1]\n\n> "Every salon will leave next week."')

    assert '> "49 zloty is a lot for me."\n> — Anna Nowak' in text
    assert "Every salon will leave next week." in text
    assert '"Every salon' not in text


@pytest.mark.parametrize("broken", [
    'Let me look. <tool_call>{"name": "quick_search", "parameters"',
    '{"name": "quick_search", "parameters": {}}',
    'Final Answer: <tool_result>made up</tool_result>',
])
def test_raw_tool_text_never_becomes_a_section(monkeypatch, tmp_path, broken):
    text, _ = _report(monkeypatch, tmp_path, TOOL, TOOL, broken, broken, broken, broken, broken)

    assert "tool_call" not in text and "quick_search" not in text and "made up" not in text
    assert t("report.sectionGenFailedContent") in text


def test_a_broken_answer_is_asked_for_again(monkeypatch, tmp_path):
    text, _ = _report(monkeypatch, tmp_path, TOOL, TOOL,
                      'Final Answer: <tool_call>{"name"', "Final Answer: Repaired.")

    assert "Repaired." in text


def test_the_closing_section_states_what_the_run_covers(monkeypatch, tmp_path):
    text, _ = _report(monkeypatch, tmp_path, TOOL, TOOL,
                      'Final Answer: About 70% agree. She said "I am leaving Kwitek tomorrow morning".')

    closing = text[text.index(f"## {t('report.aboutTitle')}"):]
    assert "Ewa Lis" in closing          # took part but never spoke
    assert "70%" in closing              # a figure from nowhere
    assert BASELINE in closing           # what a plain answer already predicted
    assert t("report.aboutLimits") in closing


def test_the_plain_answer_is_given_the_document_and_not_the_discussion(monkeypatch, tmp_path):
    _, model = _report(monkeypatch, tmp_path, TOOL, TOOL, "Final Answer: Done.")

    assert DOCUMENT in model.requests[0]
    assert "49 zloty is a lot for me." not in model.requests[0]
    assert BASELINE in model.requests[2]


def test_no_prompt_calls_the_discussion_a_forecast(monkeypatch, tmp_path):
    _, model = _report(monkeypatch, tmp_path, TOOL, TOOL, "Final Answer: Done.")

    prompts = "\n".join(model.requests) + module.CHAT_SYSTEM_PROMPT_TEMPLATE
    for word in ("未来预测报告", "上帝视角", "就是对未来", "68%"):
        assert word not in prompts


def test_an_empty_run_is_refused(monkeypatch, tmp_path):
    agent, _ = _agent(monkeypatch, tmp_path)
    monkeypatch.setattr(ReportEvidence, "from_simulation", classmethod(
        lambda _cls, _id: ReportEvidence([], {0: "Anna"}, DOCUMENT)))

    report = agent.generate_report(report_id="report-1")

    assert report.status == ReportStatus.FAILED
    assert report.error == t("report.nothingSaid")


# ----- tools -----

def _tools(monkeypatch, *, edges=(), episodes=None):
    service = object.__new__(ZepToolsService)
    service._llm_client = Model({"sub_queries": ["why"]})
    service.store = SimpleNamespace(
        search=lambda *_args, **_kwargs: SimpleNamespace(edges=list(edges), nodes=[]),
        get_edges=lambda _id: list(edges), get_nodes=lambda _id: [], get_node=lambda *_: None,
        get_episode_sources=lambda _id: episodes or {})
    return service


def _edge(uuid, fact, *episodes):
    return SimpleNamespace(
        uuid=uuid, name="SAYS", fact=fact, source_node_uuid="a", target_node_uuid="b",
        episodes=list(episodes), created_at=None, valid_at=None, invalid_at=None, expired_at=None)


@pytest.mark.parametrize("search", ["quick_search", "panorama_search", "insight_forge"])
def test_facts_say_whether_they_come_from_the_document_or_the_discussion(monkeypatch, search):
    tools = _tools(monkeypatch, edges=[
        _edge("1", "Anna owns a salon.", "doc"), _edge("2", "Anna refuses to pay.", "talk"),
        _edge("3", "Ewa rents a chair.", "doc", "talk"),
    ], episodes={"doc": "MiroFish source document chunk", "talk": "MiroFish reddit simulation activity"})
    arguments = {"graph_id": "g", "query": "price"}
    if search == "insight_forge":
        arguments["simulation_requirement"] = "?"

    text = getattr(tools, search)(**arguments).to_text()

    assert "[document] Anna owns a salon." in text
    assert "[discussion] Anna refuses to pay." in text
    assert "[document+discussion] Ewa rents a chair." in text
    assert '"Anna' not in text  # a fact is a summary, not somebody's words


def _interview(monkeypatch, results, config=None):
    from app.services import simulation_runner

    asked = []
    monkeypatch.setattr(SimulationManager, "get_simulation", lambda *_: None)
    monkeypatch.setattr(SimulationManager, "get_simulation_config", lambda *_: config)
    service = _tools(monkeypatch)
    service._llm_client = Model({"questions": ["Why?"]})  # the model does not choose the people
    monkeypatch.setattr(service, "_load_agent_profiles", lambda _id: [
        {"name": "Anna Nowak", "username": "anna_123", "bio": ""},
        {"name": "Ewa Lis", "username": "ewa_456", "bio": ""}])

    def batch(_cls, **kwargs):
        asked.extend(item["agent_id"] for item in kwargs["interviews"])
        return {"success": True, "result": {"results": results}}

    monkeypatch.setattr(simulation_runner.SimulationRunner, "interview_agents_batch", classmethod(batch))
    return service.interview_agents("sim", "price"), asked


def test_people_without_an_answer_are_not_counted_as_interviewed(monkeypatch):
    result, asked = _interview(
        monkeypatch, {"reddit_0": {"response": "Too expensive."}, "reddit_1": {"response": None}})

    assert sorted(asked) == [0, 1]
    assert [interview.agent_name for interview in result.interviews] == ["Anna Nowak"]
    assert (result.asked_count, result.interviewed_count) == (2, 1)


def test_nobody_is_interviewed_twice(monkeypatch):
    _, asked = _interview(monkeypatch, {"reddit_0": {"response": "No."}})

    assert sorted(asked) == [0, 1]


def test_interview_answers_get_numbers_the_writer_can_cite(monkeypatch, tmp_path):
    result, _ = _interview(monkeypatch, {"reddit_0": {"response": "Too expensive for me."}})
    agent, _ = _agent(monkeypatch, tmp_path)
    agent.zep_tools.interview_agents = lambda **_kwargs: result

    text = agent._execute_tool("interview_agents", {"interview_topic": "price"})

    assert "[I1]" in text and "Too expensive for me." in text
    assert "Anna Nowak" in agent.evidence.check('> "Too expensive for me" [I1]')


def test_every_file_of_a_report_is_in_its_own_folder(monkeypatch, tmp_path):
    _report(monkeypatch, tmp_path, TOOL, TOOL, "Final Answer: Done.")

    names = {path.name for path in (tmp_path / "report-1").iterdir()}
    assert {"agent_log.jsonl", "console_log.txt", "full_report.md"} <= names


def test_progress_of_a_new_report_is_not_hidden_by_an_older_one(monkeypatch):
    from flask import Flask

    from app.api import report as report_api
    from app.models.task import TaskManager

    monkeypatch.setattr(ReportManager, "get_report_by_simulation", classmethod(
        lambda _cls, _id: SimpleNamespace(status=ReportStatus.COMPLETED, report_id="old")))
    task_id = TaskManager().create_task("report_generate")

    def status(**payload):
        with Flask(__name__).test_request_context(method="POST", json=payload):
            return report_api.get_generate_status().get_json()["data"]

    assert status(task_id=task_id, simulation_id="sim")["status"] == "pending"
    assert status(simulation_id="sim")["report_id"] == "old"


def test_the_plain_answer_is_requested_in_the_language_of_the_report(monkeypatch, tmp_path):
    """A Chinese request with the rule at its end was answered in Chinese."""
    _, model = _report(monkeypatch, tmp_path, TOOL, TOOL, "Final Answer: Done.")

    request = model.requests[0].replace(DOCUMENT, "")
    assert not any("\u4e00" <= character <= "\u9fff" for character in request)


def test_the_closing_section_admits_that_nobody_could_be_interviewed(monkeypatch, tmp_path):
    agent, _ = _agent(monkeypatch, tmp_path)
    agent.evidence.interviews_asked = 3

    content = agent._about_section().content

    assert t("report.aboutNoInterviews") in content
    assert t("report.aboutInterviews", people=0, accounts=2) not in content


def test_the_closing_section_explains_references(monkeypatch, tmp_path):
    text, _ = _report(monkeypatch, tmp_path, TOOL, TOOL, "Final Answer: She doubts it [P1].")

    assert "She doubts it [P1]." in text
    assert t("report.aboutReferences") in text


POLL = {
    "question": "Would you pay 49?",
    "options": [{"option": "Yes", "before": 3, "after": 1}, {"option": "No", "before": 0, "after": 2}],
    "unsure": {"before": 1, "after": 0}, "unclear": {"before": 0, "after": 1},
    "changes": [{"name": "Anna Nowak", "before": "Yes", "after": "No", "reason": "B) Too much."}],
}


def test_the_report_shows_the_counted_answers_and_the_writer_knows_them(monkeypatch, tmp_path):
    monkeypatch.setattr(module, "poll_results", lambda _id: POLL)
    text, model = _report(monkeypatch, tmp_path, TOOL, TOOL, "Final Answer: Done.")

    closing = text[text.index(f"## {t('report.aboutTitle')}"):]
    assert "| Yes | 3 | 1 |" in closing and "| No | 0 | 2 |" in closing
    assert "Anna Nowak: Yes → No" in closing
    assert "Yes: 3 → 1" in model.requests[1] and "Yes: 3 → 1" in model.requests[2]


def test_people_who_were_left_out_are_not_interviewed(monkeypatch):
    _, asked = _interview(monkeypatch, {"reddit_1": {"response": "No."}}, {
        "agent_configs": [{"agent_id": 0, "entity_name": "Anna Nowak", "excluded": True},
                          {"agent_id": 1, "entity_name": "Ewa Lis"}]})

    assert asked == [1]


CHINESE = {"title": "Kwitek涨价至49兹罗提的讨论", "summary": "沙龙的反应", "sections": [{"title": "反对意见"}]}


def test_a_plan_in_the_wrong_language_is_asked_for_again(monkeypatch, tmp_path):
    agent, model = _agent(monkeypatch, tmp_path, CHINESE, OUTLINE)

    assert agent.plan_outline().title == "Report"
    assert len(model.requests) == 2


def test_a_plan_that_stays_in_the_wrong_language_is_replaced(monkeypatch, tmp_path):
    agent, _ = _agent(monkeypatch, tmp_path, CHINESE, CHINESE)

    assert agent.plan_outline().title == t("report.defaultTitle")


def test_a_chinese_name_in_a_title_is_not_a_wrong_language(monkeypatch, tmp_path):
    named = {**OUTLINE, "title": "How salons in Radom reacted to 小红书"}
    agent, model = _agent(monkeypatch, tmp_path, named)

    assert agent.plan_outline().title == named["title"] and len(model.requests) == 1


@pytest.mark.parametrize("text", [
    '„49 zloty is a lot for me" [P1], a „pusty fotel” to argument. Dalej: „a lot for me" [P1].',
    '„49 zloty is a lot for me“ [P1] und „a lot for me“ [P1].',
    '„49 zloty is a lot for me” [P1] i "a lot for me" [P1].',
])
def test_polish_and_german_quotation_marks_stay_in_pairs(text):
    evidence = _evidence()

    assert evidence.check(text) == text
    assert evidence.unsupported_quotes == 0


def test_the_language_is_named_in_the_request():
    set_locale("pl")
    try:
        assert "Polski" in get_strict_language_instruction()
    finally:
        set_locale("en")
