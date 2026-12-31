import json
from pathlib import Path

import pytest
from flask import Flask

from app.api import simulation_bp
from app.models.project import ProjectManager
from app.services.report_agent import Report, ReportManager, ReportStatus
from app.services.simulation_manager import SimulationManager
from app.services.simulation_runner import SimulationRunner


@pytest.fixture
def simulation_id(monkeypatch, tmp_path):
    simulations = str(tmp_path / "simulations")
    monkeypatch.setattr(ProjectManager, "PROJECTS_DIR", str(tmp_path / "projects"))
    monkeypatch.setattr(ReportManager, "REPORTS_DIR", str(tmp_path / "reports"))
    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", simulations)
    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", simulations)
    monkeypatch.setattr(SimulationRunner, "get_interview_history", classmethod(
        lambda _cls, _id, limit: [
            {"agent_id": 1, "platform": "reddit", "prompt": "Would you pay?", "response": "Never."},
            {"agent_id": 0, "platform": "reddit", "prompt": "Would you pay?", "response": "Maybe."},
        ]))
    project = ProjectManager.create_project()
    project.simulation_requirement = "How do salons react?"
    ProjectManager.save_project(project)
    ProjectManager.save_extracted_text(project.project_id, "The price rises to 49.")
    simulation = SimulationManager().create_simulation(project.project_id, "graph")
    folder = tmp_path / "simulations" / simulation.simulation_id
    (folder / "simulation_config.json").write_text(json.dumps({"agent_configs": [
        {"agent_id": 0, "entity_name": "Anna Nowak", "entity_type": "SalonOwner", "stance": "neutral"},
        {"agent_id": 1, "entity_name": "Ewa Lis", "entity_type": "Stylist", "stance": "opposing"},
    ]}))
    (folder / "reddit_profiles.json").write_text(json.dumps([
        {"persona": "Owns a salon."}, {"persona": "Rents a chair.", "evidence": ["January is empty."]}]))
    (folder / "reddit").mkdir()
    (folder / "reddit" / "actions.jsonl").write_text(json.dumps({
        "round": 1, "timestamp": "1", "agent_id": 0, "agent_name": "Anna Nowak",
        "action_type": "CREATE_POST", "action_args": {"content": "Too much.", "post_id": 1}}) + "\n")
    ReportManager.save_report(Report(
        report_id="report-1", simulation_id=simulation.simulation_id, graph_id="graph",
        simulation_requirement="?", status=ReportStatus.COMPLETED, markdown_content="# The report"))
    return simulation.simulation_id


def _get(path):
    app = Flask(__name__)
    app.register_blueprint(simulation_bp, url_prefix="/api/simulation")
    return app.test_client().get(path)


def test_one_file_holds_everything_needed_to_check_a_report(simulation_id):
    response = _get(f"/api/simulation/{simulation_id}/export")
    text = response.get_data(as_text=True)

    assert response.status_code == 200
    assert f"{simulation_id}.md" in response.headers["Content-Disposition"]
    for part in ("How do salons react?", "The price rises to 49.", "# The report",
                 '[P1] Anna Nowak', '"Too much."', "Rents a chair.", "January is empty.", "opposing", "Never."):
        assert part in text
    assert text.count("Would you pay?") == 1  # one question, many answers


def test_an_unknown_simulation_is_not_found(simulation_id):
    assert _get("/api/simulation/sim_missing/export").status_code == 404


def test_the_file_holds_the_counted_answers(simulation_id, monkeypatch):
    from app.services import run_export

    monkeypatch.setattr(run_export, "poll_results", lambda _id: {"question": "Would you pay 49?"})

    text = _get(f"/api/simulation/{simulation_id}/export").get_data(as_text=True)

    assert "# PART: Same question before and after" in text and "Would you pay 49?" in text


def test_an_answer_from_before_the_discussion_is_marked(simulation_id, monkeypatch):
    folder = Path(SimulationManager.SIMULATION_DATA_DIR) / simulation_id
    config = json.loads((folder / "simulation_config.json").read_text())
    config["poll"] = {"platform": "reddit", "question": "Pay?", "options": ["Yes", "No"],
                      "prompts": [{"agent_id": 0, "prompt": "Pay? A) Yes B) No"}]}
    (folder / "simulation_config.json").write_text(json.dumps(config))
    (folder / "poll_before.json").write_text('{"0": "A) Fine."}')
    monkeypatch.setattr(SimulationRunner, "get_interview_history", classmethod(lambda _cls, _id, limit: [
        {"agent_id": 0, "platform": "reddit", "prompt": "Pay? A) Yes B) No", "response": "B) Too much."},
        {"agent_id": 0, "platform": "reddit", "prompt": "Pay? A) Yes B) No", "response": "A) Fine."}]))

    text = _get(f"/api/simulation/{simulation_id}/export").get_data(as_text=True)

    assert "**Anna Nowak** (reddit, before the discussion): A) Fine." in text
    assert "**Anna Nowak** (reddit): B) Too much." in text
