"""Settings the user makes before a discussion, and what can be counted after it."""

import json

import pytest
from flask import Flask

from app.api import simulation_bp
from app.models.project import ProjectManager
from app.services import discussion_plan as plan
from app.services.report_evidence import ReportEvidence
from app.services.simulation_manager import SimulationManager, SimulationStatus
from app.services.simulation_runner import RunnerStatus, SimulationRunner, SimulationRunState

NAMES = ["Anna Nowak", "Ewa Lis", "Piotr Maj"]


@pytest.fixture
def folder(monkeypatch, tmp_path):
    simulations = str(tmp_path / "simulations")
    monkeypatch.setattr(ProjectManager, "PROJECTS_DIR", str(tmp_path / "projects"))
    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", simulations)
    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", simulations)
    monkeypatch.setattr(SimulationRunner, "_run_states", {})
    manager = SimulationManager()
    state = manager.create_simulation(ProjectManager.create_project().project_id, "graph")
    state.status = SimulationStatus.READY
    state.config_generated = True
    state.entities_count = 3
    manager._save_simulation_state(state)
    path = tmp_path / "simulations" / state.simulation_id
    (path / "simulation_config.json").write_text(json.dumps({
        "simulation_id": state.simulation_id,
        "time_config": {"total_simulation_hours": 10, "minutes_per_round": 60},
        "agent_configs": [{"agent_id": i, "entity_name": name} for i, name in enumerate(NAMES)],
        "event_config": {"scheduled_events": [], "initial_posts": [
            {"content": "Old message", "poster_agent_id": 0}, {"content": "Reply", "poster_agent_id": 1}]},
    }))
    (path / "reddit_profiles.json").write_text(json.dumps([{"name": name} for name in NAMES]))
    (path / "twitter_profiles.csv").write_text("name\n")
    return path


def _call(method, path, **payload):
    app = Flask(__name__)
    app.register_blueprint(simulation_bp, url_prefix="/api/simulation")
    client = app.test_client()
    response = client.get(path) if method == "get" else client.post(path, json=payload)
    return response.status_code, response.get_json()


def _config(folder):
    return json.loads((folder / "simulation_config.json").read_text())


def _save(folder, **changes):
    payload = {"excluded": [], "events": [], "poll": None, **changes}
    return _call("post", f"/api/simulation/{folder.name}/plan", **payload)


POLL = {"question": "Would you pay 49?", "options": ["Yes", "Only yearly", "No"]}


def test_the_plan_is_written_where_the_simulation_reads_it(folder):
    status, _ = _save(folder, excluded=[2], poll=POLL, events=[
        {"round": 3, "poster_agent_id": 1, "content": " A rival cuts its price "}])

    config = _config(folder)
    assert status == 200
    assert [bool(agent.get("excluded")) for agent in config["agent_configs"]] == [False, False, True]
    assert config["event_config"]["scheduled_events"] == [
        {"round": 3, "poster_agent_id": 1, "content": "A rival cuts its price"}]
    assert [item["agent_id"] for item in config["poll"]["prompts"]] == [0, 1]
    assert config["poll"]["platform"] == "reddit"
    assert "Would you pay 49?" in config["poll"]["prompts"][0]["prompt"]


def test_a_new_plan_replaces_the_old_one(folder):
    _save(folder, excluded=[2], poll=POLL)
    _save(folder)

    config = _config(folder)
    assert "poll" not in config
    assert not any(agent.get("excluded") for agent in config["agent_configs"])


@pytest.mark.parametrize("changes", [
    {"excluded": [9]},
    {"excluded": [0, 1]},                                                    # one person cannot discuss
    {"events": [{"round": 0, "poster_agent_id": 0, "content": "x"}]},
    {"events": [{"round": 11, "poster_agent_id": 0, "content": "x"}]},       # after the last round
    {"events": [{"round": 1, "poster_agent_id": 0, "content": "  "}]},
    {"events": [{"round": 1, "poster_agent_id": 2, "content": "x"}], "excluded": [2]},
    {"poll": {"question": " ", "options": ["Yes", "No"]}},
    {"poll": {"question": "?", "options": ["Yes"]}},
    {"poll": {"question": "?", "options": ["Yes", "yes "]}},
])
def test_a_plan_that_cannot_work_is_refused_and_changes_nothing(folder, changes):
    before = _config(folder)

    status, body = _save(folder, **changes)

    assert status == 400 and body["error"]
    assert _config(folder) == before


def test_the_only_author_of_first_posts_cannot_be_left_out(folder):
    config = _config(folder)
    config["event_config"]["initial_posts"].pop()  # only Anna is left
    (folder / "simulation_config.json").write_text(json.dumps(config))

    status, body = _save(folder, excluded=[0])

    assert status == 400 and "Anna Nowak" in body["error"]
    assert _config(folder) == config


def test_a_running_discussion_keeps_its_plan(folder):
    SimulationRunner._run_states[folder.name] = SimulationRunState(
        simulation_id=folder.name, runner_status=RunnerStatus.RUNNING)

    assert _save(folder, excluded=[2])[0] == 409


def test_options_change_their_order_so_that_the_first_has_no_advantage():
    orders = {tuple(plan.option_order(POLL["options"], index)) for index in range(30)}

    assert len(orders) > 3
    assert plan.option_order(POLL["options"], 4) == plan.option_order(POLL["options"], 4)


@pytest.mark.parametrize("answer, expected", [
    ("B", "Only yearly"), ("**B)** because it is cheaper", "Only yearly"), ("Answer: B.\nBecause", "Only yearly"),
    ("Only yearly. I need the discount.", "Only yearly"),
    ("D) It does not concern me", None),
    ("A yearly price would be better", "unclear"), ("I would think about it", "unclear"),
    (None, "unclear"), ("F) none", "unclear"),
])
def test_a_choice_is_read_only_when_it_is_certain(answer, expected):
    assert plan.read_choice(answer, ["Yes", "Only yearly", "No"]) == (
        plan.UNCLEAR if expected == "unclear" else expected)


def _answer(option, agent_id):
    letter = "ABC"[plan.option_order(POLL["options"], agent_id).index(option)]
    return f"{letter}) my reason"


def test_answers_before_and_after_are_counted_and_changes_named(folder):
    _save(folder, poll=POLL)
    (folder / "poll_before.json").write_text(json.dumps(
        {"0": _answer("Yes", 0), "1": _answer("No", 1), "2": _answer("No", 2)}))
    (folder / "poll_after.json").write_text(json.dumps(
        {"0": _answer("No", 0), "1": _answer("No", 1), "2": None}))

    result = plan.poll_results(folder.name)

    assert result["options"] == [
        {"option": "Yes", "before": 1, "after": 0},
        {"option": "Only yearly", "before": 0, "after": 0},
        {"option": "No", "before": 2, "after": 2},
    ]
    assert result["unsure"] == {"before": 0, "after": 0}
    assert result["unclear"] == {"before": 0, "after": 1}
    # Somebody without a readable answer did not change their mind.
    assert [(c["name"], c["before"], c["after"]) for c in result["changes"]] == [("Anna Nowak", "Yes", "No")]
    assert "my reason" in result["changes"][0]["reason"]


def test_there_is_no_result_before_the_discussion_or_without_a_question(folder):
    assert plan.poll_results(folder.name) is None
    _save(folder, poll=POLL)
    assert plan.poll_results(folder.name) is None


def test_starting_again_removes_the_old_answers(folder):
    for name in ("poll_before.json", "poll_after.json"):
        (folder / name).write_text("{}")

    SimulationRunner.cleanup_simulation_logs(folder.name)

    assert not list(folder.glob("poll_*.json"))


# ----- versions of a message -----

def _variant(folder, **payload):
    return _call("post", f"/api/simulation/{folder.name}/variant", **payload)


def test_a_version_has_the_same_people_and_another_message(folder):
    _save(folder, excluded=[2], poll=POLL)
    (folder / "poll_after.json").write_text("{}")
    (folder / "run_state.json").write_text("{}")

    status, body = _variant(folder, name="B", posts=["New message", "Reply"])

    copy = folder.parent / body["data"]["simulation_id"]
    config = _config(copy)
    state = SimulationManager().get_simulation(copy.name)
    assert status == 200
    assert [post["content"] for post in config["event_config"]["initial_posts"]] == ["New message", "Reply"]
    assert config["agent_configs"] == _config(folder)["agent_configs"]
    assert config["poll"] == _config(folder)["poll"]
    assert config["simulation_id"] == copy.name
    assert (copy / "reddit_profiles.json").read_text() == (folder / "reddit_profiles.json").read_text()
    assert not (copy / "run_state.json").exists() and not (copy / "poll_after.json").exists()
    assert (state.status, state.variant_name, state.variant_of) == (SimulationStatus.READY, "B", folder.name)
    assert state.run_graph_id is None
    assert _config(folder)["event_config"]["initial_posts"][0]["content"] == "Old message"


@pytest.mark.parametrize("payload", [
    {"name": "B", "posts": ["Only one"]}, {"name": "B", "posts": ["", "Reply"]},
    {"name": " ", "posts": ["New", "Reply"]},
])
def test_a_version_needs_a_name_and_every_message(folder, payload):
    assert _variant(folder, **payload)[0] == 400
    assert len(list(folder.parent.iterdir())) == 1


def test_the_same_message_can_be_repeated_to_see_the_influence_of_chance(folder):
    status, body = _variant(folder, name="Original again", posts=["Old message", "Reply"])

    assert status == 200 and body["data"]["variant_name"] == "Original again"


def test_versions_are_compared_with_the_original_whichever_one_is_asked(folder):
    second = _variant(folder, name="B", posts=["New message", "Reply"])[1]["data"]["simulation_id"]
    third = _call("post", f"/api/simulation/{second}/variant", name="C", posts=["Third", "Reply"])[1]["data"]
    (folder / "reddit").mkdir()
    (folder / "reddit" / "actions.jsonl").write_text(json.dumps({
        "round": 0, "timestamp": "1", "agent_id": 0, "agent_name": "Anna Nowak",
        "action_type": "CREATE_POST", "action_args": {"content": "Old message", "post_id": 1}}) + "\n")

    _, body = _call("get", f"/api/simulation/{third['simulation_id']}/compare")

    versions = body["data"]["versions"]
    assert [item["name"] for item in versions] == ["", "B", "C"]
    assert [item["posts"][0] for item in versions] == ["Old message", "New message", "Third"]
    assert [item["statistics"]["statements"] if item["statistics"] else None for item in versions] == [1, None, None]


# ----- survey -----

def test_a_survey_is_asked_once_and_counted(folder, monkeypatch):
    asked = {}

    def batch(_cls, simulation_id, interviews, platform, timeout):
        asked.update(platform=platform, ids=[item["agent_id"] for item in interviews])
        return {"success": True, "result": {"results": {
            "reddit_0": {"response": _answer("Yes", 0)}, "reddit_1": {"response": None}}}}

    monkeypatch.setattr(SimulationRunner, "check_env_alive", classmethod(lambda *_: True))
    monkeypatch.setattr(SimulationRunner, "interview_agents_batch", classmethod(batch))
    status, body = _call("post", f"/api/simulation/{folder.name}/ask", agent_ids=[0, 1], **POLL)

    data = body["data"]
    assert status == 200
    assert asked == {"platform": "reddit", "ids": [0, 1]}
    assert data["counts"]["options"][0] == {"option": "Yes", "count": 1}
    assert data["counts"]["unclear"] == 1
    assert [(a["name"], a["choice"]) for a in data["answers"]] == [("Anna Nowak", "Yes"), ("Ewa Lis", None)]


def test_an_open_question_is_not_counted(folder, monkeypatch):
    monkeypatch.setattr(SimulationRunner, "check_env_alive", classmethod(lambda *_: True))
    monkeypatch.setattr(SimulationRunner, "interview_agents_batch", classmethod(
        lambda _cls, **_kwargs: {"success": True, "result": {"results": {"reddit_0": {"response": "Hm."}}}}))

    _, body = _call("post", f"/api/simulation/{folder.name}/ask", agent_ids=[0], question="Why?", options=[])

    assert body["data"]["counts"] is None
    assert body["data"]["answers"][0]["text"] == "Hm."


def test_answers_are_kept_when_they_cannot_be_grouped(folder, monkeypatch):
    monkeypatch.setattr(SimulationRunner, "check_env_alive", classmethod(lambda *_: True))
    monkeypatch.setattr(SimulationRunner, "interview_agents_batch", classmethod(
        lambda _cls, **_kwargs: {"success": True, "result": {"results": {"reddit_0": {"response": "Hm."}}}}))

    def fail(*_args, **_kwargs):
        raise RuntimeError("no themes")

    monkeypatch.setattr("app.services.objection_themes.group_texts", fail)
    status, body = _call("post", f"/api/simulation/{folder.name}/ask",
                         agent_ids=[0], question="Why?", group_answers=True)

    assert status == 200
    assert body["data"]["answers"][0]["text"] == "Hm."
    assert (body["data"]["themes"], body["data"]["themes_error"]) == (None, "no themes")


@pytest.mark.parametrize("changes", [
    {"excluded": [2]}, {"poll": POLL}, {"token_limit": 1000},
    {"events": [{"round": 1, "poster_agent_id": 0, "content": "x"}]},
])
def test_a_plan_is_not_ignored_by_a_run_on_one_platform(folder, monkeypatch, changes):
    started = []
    monkeypatch.setattr(SimulationRunner, "start_simulation", classmethod(
        lambda _cls, **kwargs: started.append(kwargs["platform"]) or SimulationRunState(simulation_id=folder.name)))

    assert _call("post", "/api/simulation/start", simulation_id=folder.name, platform="twitter")[0] == 200
    _save(folder, **changes)
    status, body = _call("post", "/api/simulation/start", simulation_id=folder.name, platform="twitter")

    assert status == 400 and body["error"]
    assert started == ["twitter"]


# ----- report -----

def test_left_out_people_are_not_called_silent(folder):
    _save(folder, excluded=[2])

    assert ReportEvidence.from_simulation(folder.name).statistics()["accounts"] == 2
