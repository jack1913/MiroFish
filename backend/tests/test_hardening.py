"""Error answers, uploaded files and the memory of the Twitter recommendations."""

from pathlib import Path

import pytest

from app import create_app
from app.models.project import ProjectManager
from app.services.report_agent import ReportManager
from app.services.simulation_manager import SimulationManager
from app.services.simulation_runner import SimulationRunner
from app.utils.file_parser import FileParser

SCRIPTS = Path(__file__).parents[1] / "scripts"


@pytest.mark.parametrize("owner, method, path", [
    (SimulationManager, "list_simulations", "/api/simulation/list"),
    (ReportManager, "list_reports", "/api/report/list"),
    (ProjectManager, "get_project", "/api/graph/data/graph"),
])
def test_an_error_tells_the_reason_but_not_the_code_behind_it(monkeypatch, caplog, owner, method, path):
    def fail(*_args, **_kwargs):
        raise RuntimeError("disk is full")

    monkeypatch.setattr(owner, method, fail)
    if owner is ProjectManager:
        monkeypatch.setattr("app.api.graph.GraphBuilderService", fail)

    response = create_app().test_client().get(path)

    assert response.status_code == 500
    assert response.get_json() == {"success": False, "error": "disk is full"}


@pytest.mark.parametrize("name", ["brief.md", "brief.txt"])
def test_an_invisible_mark_at_the_start_of_a_file_is_dropped(tmp_path, name):
    path = tmp_path / name
    path.write_bytes("\ufeff# Zażółć".encode("utf-8"))

    assert FileParser.extract_text(str(path)) == "# Zażółć"


def test_a_failed_model_call_is_explained(monkeypatch):
    def fail(*_args, **_kwargs):
        raise RuntimeError("the provider is overloaded")

    monkeypatch.setattr("app.api.simulation.objection_themes.count_themes", fail)

    response = create_app().test_client().post("/api/simulation/sim_1/themes")

    assert response.status_code == 500
    assert response.get_json() == {"success": False, "error": "the provider is overloaded"}


def test_a_crashed_simulation_is_explained_by_its_last_line(tmp_path):
    log = tmp_path / "simulation.log"
    log.write_text('Traceback (most recent call last):\n  File "/app/run.py", line 3\nRuntimeError: no memory left\n\n')

    assert SimulationRunner._crash_reason(str(tmp_path)) == "RuntimeError: no memory left"
    # A killed process writes no error, so its last line is not the reason.
    log.write_text("[08:51:37] [Reddit] Round 7 of 10\n")
    assert SimulationRunner._crash_reason(str(tmp_path)) == ""
    log.write_text("")
    assert SimulationRunner._crash_reason(str(tmp_path)) == ""
