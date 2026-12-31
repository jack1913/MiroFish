"""A report that goes on after an error, its model, and whom it interviews."""

import json

import pytest

from app import create_app
from app.config import Config
from app.services import report_agent as module
from app.services.report_agent import ReportAgent, ReportManager, ReportStatus
from app.services.report_evidence import ReportEvidence
from app.services.zep_tools import ZepToolsService
from app.utils.locale import set_locale, t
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


@pytest.mark.parametrize("report_id", ["../../projects/p1", "report_x/../y", {"a": 1}, 7])
def test_a_report_number_cannot_be_a_path(report_id):
    response = create_app().test_client().post(
        "/api/report/generate", json={"simulation_id": "sim_1", "resume_report_id": report_id})

    assert response.status_code == 400


def test_chapters_of_an_older_report_are_not_mixed_into_a_new_plan(monkeypatch, tmp_path):
    folder = tmp_path / "report-1"
    folder.mkdir()
    (folder / "section_03.md").write_text("## Old\n\nOld chapter [P9].\n")
    agent, _ = _agent(monkeypatch, tmp_path, BASELINE, OUTLINE, TOOL, TOOL, "Final Answer: A.", TOOL, TOOL, "Final Answer: B.")

    assert "Old chapter" not in agent.generate_report(report_id="report-1", resume=True).markdown_content
    log = [json.loads(line) for line in (folder / "agent_log.jsonl").read_text().splitlines()]
    assert log[0]["details"]["from_the_beginning"] is True


def test_a_report_keeps_its_language(monkeypatch, tmp_path):
    set_locale("pl")
    try:
        _interrupted(monkeypatch, tmp_path)
        set_locale("en")
        agent, _ = _agent(monkeypatch, tmp_path, TOOL, TOOL, "Final Answer: Druga.")
        text = agent.generate_report(report_id="report-1", resume=True).markdown_content
        set_locale("pl")
        assert t("report.aboutLimits") in text
    finally:
        set_locale("en")


def test_attitudes_stay_balanced_over_several_interviews():
    people = [{"agent_id": i, "stance": ("supportive", "opposing", "neutral")[i % 3], "type": "Owner"} for i in range(60)]
    interviewed = []
    for _ in range(4):
        ZepToolsService._choose_interviewees(people, 5, interviewed)

    counts = [sum(i % 3 == rest for i in interviewed) for rest in range(3)]
    assert max(counts) - min(counts) <= 1
