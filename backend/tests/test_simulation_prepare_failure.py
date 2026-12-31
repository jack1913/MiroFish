import json

import pytest

from app import create_app
from app.config import Config
from app.services import simulation_manager as simulation_manager_module
from app.services.simulation_manager import (
    SimulationManager,
    SimulationState,
    SimulationStatus,
)
from app.services.zep_entity_reader import FilteredEntities


def _write_failed_state(root, simulation_id="sim_failed"):
    sim_dir = root / simulation_id
    sim_dir.mkdir(parents=True)
    (sim_dir / "state.json").write_text(
        json.dumps(
            {
                "status": "failed",
                "error": "no usable entities",
                "entities_count": 0,
                "profiles_generated": False,
                "config_generated": False,
            }
        ),
        encoding="utf-8",
    )
    return simulation_id


def test_realtime_endpoints_expose_terminal_failure(tmp_path, monkeypatch):
    simulation_id = _write_failed_state(tmp_path)
    monkeypatch.setattr(Config, "OASIS_SIMULATION_DATA_DIR", str(tmp_path))

    app = create_app()
    app.config.update(TESTING=True)
    client = app.test_client()

    config_response = client.get(f"/api/simulation/{simulation_id}/config/realtime")
    profile_response = client.get(f"/api/simulation/{simulation_id}/profiles/realtime")

    assert config_response.status_code == 200
    expected_config_state = {
        "status": "failed",
        "error": "no usable entities",
        "generation_stage": "failed",
        "profiles_generated": False,
        "config_generated": False,
        "is_generating": False,
    }
    for key, expected in expected_config_state.items():
        assert config_response.json["data"][key] == expected
    assert profile_response.status_code == 200
    assert profile_response.json["data"]["status"] == "failed"
    assert profile_response.json["data"]["error"] == "no usable entities"
    assert profile_response.json["data"]["is_generating"] is False


def test_zero_entities_persists_failed_state_and_raises(tmp_path, monkeypatch):
    class EmptyReader:
        def filter_defined_entities(self, **kwargs):
            return FilteredEntities(
                entities=[],
                entity_types=set(),
                total_count=3,
                filtered_count=0,
            )

    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(simulation_manager_module, "ZepEntityReader", EmptyReader)

    manager = SimulationManager()
    state = SimulationState(
        simulation_id="sim_empty",
        project_id="project",
        graph_id="graph",
        status=SimulationStatus.READY,
        profiles_generated=True,
        config_generated=True,
        config_reasoning="stale",
        error="stale",
    )
    manager._save_simulation_state(state)

    with pytest.raises(ValueError, match="没有找到符合条件的实体"):
        manager.prepare_simulation(
            simulation_id=state.simulation_id,
            simulation_requirement="requirement",
            document_text="document",
        )

    persisted = json.loads(
        (tmp_path / state.simulation_id / "state.json").read_text(encoding="utf-8")
    )
    assert persisted["status"] == "failed"
    assert persisted["profiles_generated"] is False
    assert persisted["config_generated"] is False
    assert persisted["config_reasoning"] == ""
    assert "没有找到符合条件的实体" in persisted["error"]


def test_asking_again_joins_the_preparation_that_is_running(tmp_path, monkeypatch):
    """A reloaded page must not pay for the same people twice."""
    import threading

    from app.api import simulation as api
    from app.models.project import Project, ProjectManager, ProjectStatus

    monkeypatch.setattr(Config, "OASIS_SIMULATION_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", str(tmp_path))
    project = Project(
        project_id="proj_1", name="P", status=ProjectStatus.GRAPH_COMPLETED, created_at="", updated_at="",
        simulation_requirement="Question?")
    monkeypatch.setattr(ProjectManager, "get_project", lambda project_id: project)
    monkeypatch.setattr(ProjectManager, "get_extracted_text", lambda project_id: "text")

    class Reader:
        def filter_defined_entities(self, **kwargs):
            return FilteredEntities(entities=[], entity_types={"Person"}, total_count=2, filtered_count=2)

    monkeypatch.setattr(api, "ZepEntityReader", Reader)
    release, started = threading.Event(), []

    def prepare(self, simulation_id, **kwargs):
        started.append(simulation_id)
        release.wait(5)
        return self.get_simulation(simulation_id)

    monkeypatch.setattr(SimulationManager, "prepare_simulation", prepare)
    SimulationManager()._save_simulation_state(
        SimulationState(simulation_id="sim_twice", project_id="proj_1", graph_id="graph"))
    client = create_app().test_client()

    try:
        first, second = [
            client.post("/api/simulation/prepare", json={"simulation_id": "sim_twice"}).json["data"] for _ in range(2)]
    finally:
        release.set()

    assert second["task_id"] == first["task_id"]
    assert second["expected_entities_count"] == 2
    assert started == ["sim_twice"]
