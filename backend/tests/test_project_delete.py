from types import SimpleNamespace

import pytest
from flask import Flask

from app.api import graph as graph_api
from app.models.project import ProjectManager
from app.models.task import TaskManager
from app.services.report_agent import Report, ReportManager, ReportStatus
from app.services.simulation_manager import SimulationManager
from app.services.simulation_runner import (
    RunnerStatus,
    SimulationRunner,
    SimulationRunState,
)


@pytest.fixture
def project(monkeypatch, tmp_path):
    simulations = str(tmp_path / "simulations")
    monkeypatch.setattr(ProjectManager, "PROJECTS_DIR", str(tmp_path / "projects"))
    monkeypatch.setattr(ReportManager, "REPORTS_DIR", str(tmp_path / "reports"))
    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", simulations)
    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", simulations)
    monkeypatch.setattr(SimulationRunner, "_run_states", {})
    monkeypatch.setattr(
        graph_api,
        "GraphBuilderService",
        lambda: SimpleNamespace(delete_graph=lambda _graph_id: None),
    )
    project = ProjectManager.create_project()
    project.graph_id = "graph-new"
    ProjectManager.save_project(project)
    return project


def _simulation(project_id, status):
    simulation = SimulationManager().create_simulation(project_id, "graph-old")
    SimulationRunner._save_run_state(
        SimulationRunState(simulation_id=simulation.simulation_id, runner_status=status)
    )
    ReportManager.save_report(Report(
        report_id=f"report-{simulation.simulation_id}",
        simulation_id=simulation.simulation_id,
        graph_id="graph-old",
        simulation_requirement="?",
        status=ReportStatus.COMPLETED,
    ))
    return simulation.simulation_id


def _delete(project_id):
    with Flask(__name__).test_request_context():
        result = graph_api.delete_project(project_id)
    return result[1] if isinstance(result, tuple) else result.status_code


def _remaining():
    return {s.simulation_id for s in SimulationManager().list_simulations()}


def test_deleting_a_project_removes_only_its_simulations_and_reports(project, monkeypatch):
    closed = []
    monkeypatch.setattr(
        SimulationRunner, "close_idle_environment", classmethod(lambda _cls, i: closed.append(i))
    )
    mine = _simulation(project.project_id, RunnerStatus.COMPLETED)
    other = _simulation("proj-other", RunnerStatus.COMPLETED)

    assert _delete(project.project_id) == 200

    assert closed == [mine]
    assert _remaining() == {other}
    assert [r.simulation_id for r in ReportManager.list_reports()] == [other]
    assert SimulationRunner.get_run_state(mine) is None
    assert ProjectManager.get_project(project.project_id) is None


def test_project_with_a_running_simulation_on_an_older_graph_is_kept(project):
    running = _simulation(project.project_id, RunnerStatus.RUNNING)

    assert _delete(project.project_id) == 409
    assert _remaining() == {running}
    assert ProjectManager.get_project(project.project_id) is not None


def test_project_is_kept_while_people_are_being_prepared(project):
    task_id = TaskManager().create_task(
        "simulation_prepare", metadata={"project_id": project.project_id}
    )
    try:
        assert _delete(project.project_id) == 409
    finally:
        TaskManager().fail_task(task_id, "test")
