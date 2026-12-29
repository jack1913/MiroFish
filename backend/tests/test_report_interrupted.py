import json

import pytest

from app.services.report_agent import (
    Report,
    ReportLogger,
    ReportManager,
    ReportStatus,
)
from app.utils.zep_lifecycle import register_graph_reader, unregister_graph_reader


@pytest.fixture(autouse=True)
def storage(monkeypatch, tmp_path):
    monkeypatch.setattr("app.config.Config.UPLOAD_FOLDER", str(tmp_path))
    monkeypatch.setattr(ReportManager, "REPORTS_DIR", str(tmp_path / "reports"))


def _save(report_id, status, created_at="2026-01-01"):
    ReportManager.save_report(Report(
        report_id=report_id,
        simulation_id="sim-1",
        graph_id="graph-1",
        simulation_requirement="?",
        status=status,
        created_at=created_at,
    ))
    ReportLogger(report_id).log_planning_start()


def _actions(report_id):
    return [log["action"] for log in ReportManager.get_agent_log(report_id)["logs"]]


def test_report_without_a_running_thread_is_failed_once():
    _save("report-1", ReportStatus.PLANNING)

    ReportManager.fail_if_interrupted("report-1")
    ReportManager.fail_if_interrupted("report-1")

    report = ReportManager.get_report("report-1")
    assert report.status == ReportStatus.FAILED
    assert report.error
    assert _actions("report-1") == ["planning_start", "error"]


def test_partial_last_log_line_does_not_hide_the_error():
    _save("report-1", ReportStatus.PLANNING)
    with open(ReportManager._get_agent_log_path("report-1"), "ab") as f:
        f.write(json.dumps({"a": "ż"}, ensure_ascii=False).encode()[:-3])

    ReportManager.fail_if_interrupted("report-1")

    assert _actions("report-1") == ["planning_start", "error"]


def test_running_and_finished_reports_are_left_alone():
    _save("running", ReportStatus.PLANNING)
    _save("finished", ReportStatus.COMPLETED)
    register_graph_reader("graph-1", "running")
    try:
        ReportManager.fail_if_interrupted("running")
        ReportManager.fail_if_interrupted("finished")
        ReportManager.fail_if_interrupted("missing")
    finally:
        unregister_graph_reader("graph-1", "running")

    assert ReportManager.get_report("running").status == ReportStatus.PLANNING
    assert ReportManager.get_report("finished").status == ReportStatus.COMPLETED


def test_simulation_report_is_the_newest_completed_one():
    _save("old", ReportStatus.COMPLETED, "2026-01-01")
    _save("new", ReportStatus.COMPLETED, "2026-01-02")
    _save("failed", ReportStatus.FAILED, "2026-01-03")

    assert ReportManager.get_report_by_simulation("sim-1").report_id == "new"
    assert ReportManager.get_report_by_simulation("sim-2") is None


def test_report_being_written_is_the_current_one_and_broken_files_are_skipped():
    _save("old", ReportStatus.COMPLETED, "2026-01-01")
    _save("new", ReportStatus.PLANNING, "2026-01-02")
    _save("broken", ReportStatus.COMPLETED, "2026-01-03")
    with open(ReportManager._get_report_path("broken"), "w") as f:
        f.write('{"report_id":')
    register_graph_reader("graph-1", "new")
    try:
        assert ReportManager.get_current_report("sim-1").report_id == "new"
        assert ReportManager.get_report_by_simulation("sim-1").report_id == "old"
    finally:
        unregister_graph_reader("graph-1", "new")

    # Without its thread the new report is an interrupted one.
    assert ReportManager.get_current_report("sim-1").report_id == "old"
