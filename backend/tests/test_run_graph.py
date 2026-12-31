"""Every discussion writes to its own copy of the document's graph."""

from types import SimpleNamespace

import pytest
from flask import Flask

from app.api import graph as graph_api
from app.api import report as report_api
from app.api import simulation as simulation_api
from app.models.project import ProjectManager, ProjectStatus
from app.services import simulation_manager as manager_module
from app.services.report_agent import ReportManager
from app.services.report_agent import Report, ReportManager, ReportStatus
from app.services.simulation_manager import SimulationManager, SimulationStatus
from app.services.simulation_runner import (
    RunnerStatus,
    SimulationRunner,
    SimulationRunState,
)
from app.utils.zep_lifecycle import get_graph_readers, unregister_graph_reader


@pytest.fixture
def world(monkeypatch, tmp_path):
    simulations = str(tmp_path / "simulations")
    monkeypatch.setattr(ProjectManager, "PROJECTS_DIR", str(tmp_path / "projects"))
    monkeypatch.setattr(ReportManager, "REPORTS_DIR", str(tmp_path / "reports"))
    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", simulations)
    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", simulations)
    monkeypatch.setattr(SimulationRunner, "_run_states", {})

    calls = SimpleNamespace(copied=[], deleted=[], started=[])
    store = SimpleNamespace(copy_graph=lambda source, target: calls.copied.append((source, target)))
    monkeypatch.setattr(manager_module, "get_graph_store", lambda: store)
    monkeypatch.setattr(
        graph_api, "GraphBuilderService", lambda: SimpleNamespace(delete_graph=calls.deleted.append))

    def start(_cls, **kwargs):
        calls.started.append(kwargs["graph_id"])
        return SimulationRunState(simulation_id=kwargs["simulation_id"])

    monkeypatch.setattr(SimulationRunner, "start_simulation", classmethod(start))
    monkeypatch.setattr(simulation_api, "_check_simulation_prepared", lambda _id: (True, {}))

    project = ProjectManager.create_project()
    project.graph_id = "seed"
    project.status = ProjectStatus.GRAPH_COMPLETED
    project.simulation_requirement = "?"
    ProjectManager.save_project(project)
    return SimpleNamespace(calls=calls, project=project)


def _simulation(world):
    manager = SimulationManager()
    state = manager.create_simulation(world.project.project_id, "seed")
    state.status = SimulationStatus.READY
    manager._save_simulation_state(state)
    return state.simulation_id


def _post(function, *args, **payload):
    with Flask(__name__).test_request_context(method="POST", json=payload):
        result = function(*args)
    response, status = result if isinstance(result, tuple) else (result, result.status_code)
    return response.get_json(), status


def _start(simulation_id):
    return _post(simulation_api.start_simulation, simulation_id=simulation_id,
                 enable_graph_memory_update=True)


def test_two_discussions_of_one_project_do_not_share_a_graph(world):
    first, second = _simulation(world), _simulation(world)

    assert _start(first)[1] == 200
    assert _start(second)[1] == 200

    assert [source for source, _ in world.calls.copied] == ["seed", "seed"]
    assert world.calls.started == [target for _, target in world.calls.copied]
    assert len({"seed", *world.calls.started}) == 3


def test_the_page_can_find_the_graph_of_the_discussion(world):
    simulation_id = _simulation(world)
    _start(simulation_id)

    assert SimulationManager().get_simulation(simulation_id).to_dict()["run_graph_id"] == (
        world.calls.started[0])


def test_the_report_reads_the_graph_of_its_own_discussion(world, monkeypatch):
    simulation_id = _simulation(world)
    _start(simulation_id)
    SimulationRunner._save_run_state(
        SimulationRunState(simulation_id=simulation_id, runner_status=RunnerStatus.COMPLETED))
    parked = []
    monkeypatch.setattr(report_api.threading, "Thread", lambda target, daemon: SimpleNamespace(
        start=lambda: parked.append(target)))

    body, status = _post(report_api.generate_report, simulation_id=simulation_id)

    run_graph = world.calls.started[0]
    report_id = body["data"]["report_id"]
    try:
        assert status == 200
        assert get_graph_readers(run_graph) == [report_id]
        # Neither the copy nor the original may go while the report reads it.
        assert _start(simulation_id)[1] == 409
        assert _post(graph_api.reset_project, world.project.project_id)[1] == 409
        assert _post(graph_api.delete_project, world.project.project_id)[1] == 409
        assert world.calls.deleted == []
    finally:
        unregister_graph_reader(run_graph, report_id)


def test_deleting_a_project_deletes_the_graphs_of_its_discussions(world, monkeypatch):
    monkeypatch.setattr(SimulationRunner, "close_idle_environment", classmethod(lambda *_: None))
    _start(_simulation(world))

    assert _post(graph_api.delete_project, world.project.project_id)[1] == 200

    assert sorted(world.calls.deleted) == sorted(["seed", world.calls.started[0]])


@pytest.mark.parametrize("status", [
    RunnerStatus.STARTING, RunnerStatus.RUNNING, RunnerStatus.PAUSED, RunnerStatus.STOPPING,
])
def test_a_second_start_leaves_the_graph_of_a_running_discussion_alone(world, status):
    simulation_id = _simulation(world)
    SimulationRunner._save_run_state(
        SimulationRunState(simulation_id=simulation_id, runner_status=status))

    assert _start(simulation_id)[1] == 409
    assert world.calls.copied == []


def test_a_start_waits_until_the_previous_discussion_is_saved(world, monkeypatch):
    simulation_id = _simulation(world)
    monkeypatch.setattr(simulation_api.ZepGraphMemoryManager, "get_updater",
                        classmethod(lambda _cls, _id: object()))

    assert _start(simulation_id)[1] == 409
    assert world.calls.copied == []


def test_a_start_sees_a_graph_created_by_another_request(world, monkeypatch):
    """The state is read again after waiting for the lock, not from the first read."""
    simulation_id = _simulation(world)
    _start(simulation_id)
    run_graph = world.calls.started[0]
    original = simulation_api.graph_lifecycle_lock

    # This request read the state before the other one stored the graph's ID.
    state = SimulationManager().get_simulation(simulation_id)
    state.run_graph_id = None
    SimulationManager()._save_simulation_state(state)

    def lock(graph_id):
        state.run_graph_id = run_graph
        SimulationManager()._save_simulation_state(state)
        return original(graph_id)

    monkeypatch.setattr(simulation_api, "graph_lifecycle_lock", lock)
    simulation_api_readers = {run_graph: ["report-1"]}
    monkeypatch.setattr(simulation_api, "get_graph_readers",
                        lambda graph_id: simulation_api_readers.get(graph_id, []))

    assert _start(simulation_id)[1] == 409
    assert len(world.calls.copied) == 1


def test_a_new_discussion_without_a_graph_does_not_keep_the_old_one(world, monkeypatch):
    simulation_id = _simulation(world)
    _start(simulation_id)
    old_graph = world.calls.started[0]
    monkeypatch.setattr(manager_module, "get_graph_store", lambda: SimpleNamespace(
        delete_graph=world.calls.deleted.append))

    assert _post(simulation_api.start_simulation, simulation_id=simulation_id)[1] == 200

    assert world.calls.deleted == [old_graph]
    assert SimulationManager().get_simulation(simulation_id).run_graph_id is None


def test_a_discussion_whose_graph_write_failed_can_go_on(world, monkeypatch):
    simulation_id = _simulation(world)
    _start(simulation_id)
    manager = SimulationManager()
    state = manager.get_simulation(simulation_id)
    state.status = SimulationStatus.FAILED
    manager._save_simulation_state(state)
    SimulationRunner._save_run_state(
        SimulationRunState(simulation_id=simulation_id, runner_status=RunnerStatus.FAILED))
    pending = {simulation_id: object()}
    monkeypatch.setattr(simulation_api.ZepGraphMemoryManager, "get_updater", pending.get)
    stopped = []

    def stop(_cls, stopped_id):
        stopped.append(stopped_id)
        pending.clear()
        state = SimulationRunState(simulation_id=stopped_id, runner_status=RunnerStatus.STOPPED)
        SimulationRunner._save_run_state(state)
        return state

    monkeypatch.setattr(SimulationRunner, "stop_simulation", classmethod(stop))

    body, status = _post(simulation_api.start_simulation, simulation_id=simulation_id,
                         enable_graph_memory_update=True, resume=True)

    assert status == 200, body
    assert stopped == [simulation_id]
    assert len(world.calls.copied) == 1  # the graph with the earlier posts is kept


def test_a_failed_report_goes_on_under_its_own_number(world, monkeypatch, tmp_path):
    monkeypatch.setattr(ReportManager, "REPORTS_DIR", str(tmp_path / "reports"))
    simulation_id = _simulation(world)
    _start(simulation_id)
    SimulationRunner._save_run_state(
        SimulationRunState(simulation_id=simulation_id, runner_status=RunnerStatus.COMPLETED))
    monkeypatch.setattr(report_api.threading, "Thread", lambda target, daemon: SimpleNamespace(start=lambda: None))
    run_graph, report_id = world.calls.started[0], "report_0123456789ab"

    def save(status):
        ReportManager.save_report(Report(
            report_id=report_id, simulation_id=simulation_id, graph_id=run_graph,
            simulation_requirement="?", status=status))

    def resume(simulation=simulation_id):
        body, status = _post(report_api.generate_report, simulation_id=simulation, resume_report_id=report_id)
        return status, body.get("data", {}).get("report_id")

    assert resume()[0] == 404
    save(ReportStatus.COMPLETED)
    assert resume()[0] == 409
    save(ReportStatus.GENERATING)  # the server stopped while writing it
    try:
        assert resume() == (200, report_id)
        assert resume()[0] == 409  # a second click
    finally:
        unregister_graph_reader(run_graph, report_id)
