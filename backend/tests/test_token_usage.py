"""How many tokens each step used, read back from what the calls reported."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import create_app
from app.models.project import ProjectManager
from app.services import oasis_profile_generator
from app.services.simulation_ipc import SimulationIPCClient
from app.services.simulation_manager import SimulationManager
from app.utils import token_usage
from app.utils.graph_store import GraphStore, _count_calls
from app.utils.openai_chat_compat import create_chat_completion
from graph_fakes import HashEmbedder, ScriptedLLM

SCRIPTS = Path(__file__).parents[1] / "scripts"


def _client(usage):
    response = SimpleNamespace(usage=usage)
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **_: response)))


def _ask(usage=SimpleNamespace(prompt_tokens=100, completion_tokens=7)):
    create_chat_completion(_client(usage), model="claude-haiku-5-5", messages=[])


def test_calls_are_added_up_per_step(tmp_path):
    with token_usage.count_tokens(tmp_path, "people"):
        _ask()
        _ask()
    with token_usage.count_tokens(tmp_path, "report"):
        _ask()
    _ask()  # belongs to nothing

    assert token_usage.read_usage(tmp_path) == [
        {"step": "people", "model": "claude-haiku-5-5", "calls": 2, "input": 200, "output": 14, "unknown": 0},
        {"step": "report", "model": "claude-haiku-5-5", "calls": 1, "input": 100, "output": 7, "unknown": 0},
    ]


def test_a_provider_that_reports_nothing_is_not_counted_as_free(tmp_path):
    with token_usage.count_tokens(tmp_path, "report"):
        _ask()
        _ask(usage=None)

    assert token_usage.read_usage(tmp_path)[0] | {"model": ""} == {
        "step": "report", "model": "", "calls": 2, "input": 100, "output": 7, "unknown": 1}


def test_a_deleted_project_does_not_break_the_answer(tmp_path):
    with token_usage.count_tokens(tmp_path / "deleted", "report"):
        _ask()

    assert token_usage.read_usage(tmp_path / "deleted") == []


def test_people_created_in_parallel_are_counted(tmp_path, monkeypatch):
    generator = object.__new__(oasis_profile_generator.OasisProfileGenerator)
    generator.graph_id = None

    def create(entity, user_id, **_):
        _ask()
        return oasis_profile_generator.OasisAgentProfile(
            user_id=user_id, user_name="a", name=entity.name, bio="", persona="")

    monkeypatch.setattr(generator, "generate_profile_from_entity", create)
    people = [SimpleNamespace(name=name, uuid=name, summary="", get_entity_type=lambda: "Person")
              for name in ("Anna", "Ewa", "Piotr")]
    with token_usage.count_tokens(tmp_path, "people"):
        generator.generate_profiles_from_entities(people, parallel_count=3)

    assert token_usage.read_usage(tmp_path)[0]["calls"] == 3


def test_the_graph_is_counted_although_it_works_in_its_own_thread(tmp_path):
    class Reporting(ScriptedLLM):
        async def generate_response(self, *args, **kwargs):
            token_usage.record("scripted", 50, 5)
            return await super().generate_response(*args, **kwargs)

    store = GraphStore(tmp_path / "graphs", llm=(Reporting(), "scripted"), embedder=HashEmbedder())
    try:
        store.set_ontology("graph", {"entity_types": [], "edge_types": []})
        with token_usage.count_tokens(tmp_path, "document"):
            store.add_texts("graph", ["Person:Anna CRITICIZES Organization:Council."],
                            source_description="test", language_instruction="English")
    finally:
        store.close()

    [row] = token_usage.read_usage(tmp_path)
    assert row["step"] == "document" and row["model"] == "scripted"
    assert row["calls"] >= 1 and row["input"] == 50 * row["calls"]


@pytest.mark.parametrize("usage", [
    SimpleNamespace(prompt_tokens=30, completion_tokens=3),  # OpenAI format
    SimpleNamespace(input_tokens=30, output_tokens=3),       # Anthropic format
])
def test_every_answer_of_the_graph_model_is_counted_once(tmp_path, usage):
    async def create(**_):
        return SimpleNamespace(usage=usage)

    endpoint = SimpleNamespace(create=create)
    _count_calls(endpoint, "local")
    with token_usage.count_tokens(tmp_path, "document"):
        asyncio.run(endpoint.create(model="local"))
        asyncio.run(endpoint.create(model="local"))

    [row] = token_usage.read_usage(tmp_path)
    assert (row["calls"], row["input"], row["output"]) == (2, 60, 6)


def test_an_interview_for_a_report_belongs_to_the_report(tmp_path, monkeypatch):
    client = SimulationIPCClient(str(tmp_path))
    sent = []
    monkeypatch.setattr(client, "send_command", lambda command_type, args, timeout: sent.append(args["step"]))

    with token_usage.count_tokens(tmp_path, "report"):
        client.send_batch_interview([])
    client.send_batch_interview([])
    client.send_interview(0, "Why?")

    assert sent == ["report", "questions", "questions"]


def test_the_simulator_writes_what_the_app_reads(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import token_log

    async def arun(*_args, **_kwargs):
        return SimpleNamespace(usage=SimpleNamespace(prompt_tokens=40, completion_tokens=4))

    monkeypatch.setattr(token_log, "step", "discussion")
    model = token_log.log_tokens(SimpleNamespace(arun=arun, model_type="local"), str(tmp_path))
    asyncio.run(model.arun([]))
    token_log.step = "questions"
    asyncio.run(model.arun([]))

    assert [(row["step"], row["input"], row["output"]) for row in token_usage.read_usage(tmp_path)] == [
        ("discussion", 40, 4), ("questions", 40, 4)]


@pytest.mark.parametrize("script", ["run_parallel_simulation.py", "run_reddit_simulation.py", "run_twitter_simulation.py"])
def test_every_script_logs_its_tokens(script):
    text = (SCRIPTS / script).read_text("utf-8")

    assert "log_tokens(" in text and 'token_log.step = args.get("step", "questions")' in text


def test_a_simulation_shows_its_own_steps_and_the_document(tmp_path):
    manager = SimulationManager()
    project = ProjectManager.create_project()
    state = manager.create_simulation(project.project_id, "graph")
    with token_usage.count_tokens(ProjectManager._get_project_dir(project.project_id), "document"):
        _ask()
    with token_usage.count_tokens(manager._get_simulation_dir(state.simulation_id), "report"):
        _ask()

    client = create_app().test_client()
    body = client.get(f"/api/simulation/{state.simulation_id}/usage").get_json()

    assert [row["step"] for row in body["data"]["steps"]] == ["document", "report"]
    assert client.get("/api/simulation/sim_missing/usage").status_code == 404
