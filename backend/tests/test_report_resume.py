"""A report that goes on after an error, its model, and whom it interviews."""

import json

import pytest

from app.config import Config
from app.services import report_agent as module
from app.services.report_agent import ReportAgent, ReportManager, ReportStatus
from app.services.report_evidence import ReportEvidence
from app.services.zep_tools import ZepToolsService
from app.utils.locale import t
from test_report_writing import BASELINE, TOOL, _agent, _evidence

OUTLINE = {"title": "Report", "summary": "Short", "sections": [{"title": "Objections"}, {"title": "Conditions"}]}
FIRST = 'Final Answer: First part. She said "I am leaving Kwitek tomorrow morning".'


def _interrupted(monkeypatch, tmp_path):
    agent, _ = _agent(monkeypatch, tmp_path, BASELINE, OUTLINE, TOOL, TOOL, FIRST)
    agent.evidence.add_interview("Ewa Lis", "I would stay for a discount.")
    report = agent.generate_report(report_id="report-1")  # no answers left for the second chapter
    assert report.status == ReportStatus.FAILED


def test_finished_chapters_are_not_written_again(monkeypatch, tmp_path):
    _interrupted(monkeypatch, tmp_path)
    agent, model = _agent(monkeypatch, tmp_path, TOOL, TOOL, "Final Answer: Second part [I1].")
    report = agent.generate_report(report_id="report-1", resume=True)

    text = report.markdown_content
    assert report.status == ReportStatus.COMPLETED and report.error is None
    assert text.index("First part.") < text.index("Second part [I1]")
    assert len(model.requests) == 3
    assert "First part." in model.requests[0]     # the writer still knows what it wrote
    assert BASELINE in text                       # paid for once
    assert t("report.aboutQuotes", count=1, checked=1) in text
    log = [json.loads(line)["action"] for line in (tmp_path / "report-1" / "agent_log.jsonl").read_text().splitlines()]
    assert log.index("error") < log.index("report_resumed") < log.index("report_complete")


def test_a_report_that_failed_before_its_plan_starts_from_the_beginning(monkeypatch, tmp_path):
    agent, _ = _agent(monkeypatch, tmp_path)
    agent.generate_report(report_id="report-1")
    agent, _ = _agent(monkeypatch, tmp_path, BASELINE, OUTLINE, TOOL, TOOL, "Final Answer: A.", TOOL, TOOL, "Final Answer: B.")

    assert agent.generate_report(report_id="report-1", resume=True).status == ReportStatus.COMPLETED


def test_a_report_does_not_mix_two_discussions(monkeypatch, tmp_path):
    _interrupted(monkeypatch, tmp_path)
    agent, model = _agent(monkeypatch, tmp_path)
    other = _evidence()
    other.statements["P1"].text = "Something else."
    monkeypatch.setattr(ReportEvidence, "from_simulation", classmethod(lambda *_: other))

    report = agent.generate_report(report_id="report-1", resume=True)
    assert report.error == t("report.discussionChanged") and model.requests == []


@pytest.mark.parametrize("name, expected", [("claude-opus-5-6", "claude-opus-5-6"), (None, "claude-haiku-5-5")])
def test_the_report_can_have_its_own_model(monkeypatch, name, expected):
    monkeypatch.setattr(Config, "LLM_API_KEY", "key")
    monkeypatch.setattr(Config, "LLM_MODEL_NAME", "claude-haiku-5-5")
    monkeypatch.setattr(Config, "REPORT_LLM_MODEL_NAME", name)

    assert ReportAgent("graph", "sim", "?", zep_tools=object()).llm.model == expected


# ----- interviews -----

PEOPLE = [{"agent_id": i, "stance": stance, "type": "Owner"} for i, stance in enumerate(
    ["supportive"] * 8 + ["opposing"] * 2 + ["neutral"] * 2)]


def test_every_attitude_is_interviewed_equally():
    chosen = ZepToolsService._choose_interviewees(PEOPLE, 6, [])
    stances = [PEOPLE[i]["stance"] for i in chosen]

    assert {s: stances.count(s) for s in set(stances)} == {"supportive": 2, "opposing": 2, "neutral": 2}


def test_later_interviews_ask_people_who_were_not_asked_yet():
    interviewed = []
    for _ in range(3):
        ZepToolsService._choose_interviewees(PEOPLE, 4, interviewed)

    assert sorted(interviewed) == list(range(12))


def test_the_report_says_how_many_were_asked(monkeypatch, tmp_path):
    agent, _ = _agent(monkeypatch, tmp_path)
    agent.baseline = BASELINE
    agent.evidence.add_interview("Ewa Lis", "Yes.")
    agent.evidence.interviews_asked = 1

    assert t("report.aboutInterviews", people=1, accounts=2) in agent._about_section().content
