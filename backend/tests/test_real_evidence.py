"""People based on real words, and a simulation checked against what really happened."""

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import create_app
from app.models.project import ProjectManager
from app.services import known_result, oasis_profile_generator
from app.services.evidence import assign_excerpts, split_excerpts
from app.services.simulation_manager import SimulationManager


class Model:
    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def chat_json(self, messages, **_):
        self.prompts.append(messages[-1]["content"])
        answer = self.answers.pop(0)
        return answer(self.prompts[-1]) if callable(answer) else answer

    def chat(self, messages, **_):
        return self.chat_json(messages)


def _entity(name):
    return SimpleNamespace(name=name, summary=f"{name} runs a salon.", uuid=name, attributes={},
                           related_edges=[], related_nodes=[], get_entity_type=lambda: "Owner")


# ----- evidence -----

def test_excerpts_are_separated_by_an_empty_line():
    assert split_excerpts("One line\nstill one.\n \n\nTwo.\n") == ["One line still one.", "Two."]
    assert split_excerpts("") == []


@pytest.mark.parametrize("text", ["x" * 1501, "\n\n".join(map(str, range(61)))])
def test_too_much_evidence_is_refused_instead_of_cut(text):
    with pytest.raises(ValueError):
        split_excerpts(text)


def test_each_excerpt_belongs_to_one_person_at_most():
    model = Model({"excerpts": {"1": 2, "2": None, "3": 2, "4": 99, "5": "1"}})
    people = [_entity("Anna"), _entity("Ewa")]

    assert assign_excerpts(people, ["a", "b", "c", "d", "e"], model) == {1: ["a", "c"]}
    assert assign_excerpts(people, [], Model()) == {}


def test_a_person_is_written_from_their_own_excerpts_only(monkeypatch):
    prompts = {}

    def answer(_client, messages, **_):
        prompt = messages[-1]["content"]
        prompts["Ewa" if "Ewa" in prompt else "Anna"] = prompt
        text = json.dumps({"bio": "b", "persona": "p", "stance": "neutral"})
        return SimpleNamespace(choices=[SimpleNamespace(
            finish_reason="stop", message=SimpleNamespace(content=text))])

    monkeypatch.setattr(oasis_profile_generator, "create_chat_completion", answer)
    generator = object.__new__(oasis_profile_generator.OasisProfileGenerator)
    generator.graph_id, generator.graph_store, generator.client, generator.model_name = None, None, None, "m"
    profiles = generator.generate_profiles_from_entities(
        [_entity("Anna"), _entity("Ewa")], evidence={1: ["January is always empty for me."]})

    assert "January is always empty for me." in prompts["Ewa"]
    assert "January" not in prompts["Anna"]
    assert [profile.evidence for profile in profiles] == [[], ["January is always empty for me."]]


# ----- known result -----

@pytest.fixture
def simulation():
    project = ProjectManager.create_project()
    project.simulation_requirement = "What happens after the price rise?"
    ProjectManager.save_project(project)
    state = SimulationManager().create_simulation(project.project_id, "graph")
    folder = Path(SimulationManager.SIMULATION_DATA_DIR) / state.simulation_id
    (folder / "simulation_config.json").write_text(json.dumps({"agent_configs": [
        {"agent_id": 0, "entity_name": "Anna Nowak"}, {"agent_id": 1, "entity_name": "Ewa Lis"}]}))
    (folder / "reddit").mkdir()
    (folder / "reddit" / "actions.jsonl").write_text("\n".join(json.dumps({
        "round": 1, "timestamp": f"2026-01-01T10:0{i}:00", "agent_id": i, "agent_name": name,
        "action_type": "CREATE_POST", "action_args": {"content": text, "post_id": i},
    }) for i, (name, text) in enumerate([("Anna Nowak", "paper calendar again"), ("Ewa Lis", "what about sundays")])))
    return folder


def _match(prompt):
    words = {"paper": 1, "yearly": 2}
    return {"statements": {
        number: [outcome for word, outcome in words.items() if word in text]
        for number, text in re.findall(r"^(\d+): (.*)$", prompt, re.M)}}


OUTCOMES = ["Salons went back to paper", "Salons asked for a yearly price", " ", "Salons asked for a yearly price"]


def test_real_events_are_looked_up_in_the_simulation_and_in_one_plain_answer(simulation):
    model = Model("- They ask for a yearly price\n2. Some leave for paper",
                  {"themes": [{"label": "paper is enough"}, {"label": "no sunday reminders"}]}, _match)

    result = known_result.check_known_result(simulation.name, OUTCOMES, "What happens?", model)

    first, second = result["outcomes"]
    assert [s["name"] for s in first["statements"]] == ["Anna Nowak"]
    assert first["baseline"] == ["Some leave for paper"]
    assert second["statements"] == [] and second["baseline"] == ["They ask for a yearly price"]
    assert result["not_happened"] == ["no sunday reminders"]
    assert result["unsorted"] == 0
    assert known_result.read_known_result(simulation.name) == result


def test_numbers_inside_the_plain_answer_survive(simulation):
    model = Model("1. 30% of salons leave for paper\n- 2-person salons ask for a yearly price", {"themes": []}, _match)
    first, second = known_result.check_known_result(simulation.name, OUTCOMES, "", model)["outcomes"]

    assert first["baseline"] == ["30% of salons leave for paper"]
    assert second["baseline"] == ["2-person salons ask for a yearly price"]


def test_a_theme_that_was_not_sorted_is_not_called_wrong(simulation):
    def forgetful(prompt):
        answer = _match(prompt)
        for number, text in re.findall(r"^(\d+): (.*)$", prompt, re.M):
            if text == "no sunday reminders":
                del answer["statements"][number]
        return answer

    model = Model("- They ask", {"themes": [{"label": "no sunday reminders"}]}, forgetful, forgetful)
    result = known_result.check_known_result(simulation.name, OUTCOMES, "", model)

    assert result["not_happened"] == [] and result["unsorted"] == 1


def test_the_judge_does_not_see_where_a_statement_comes_from(simulation):
    model = Model("- They ask", {"themes": []}, _match)
    known_result.check_known_result(simulation.name, OUTCOMES, "", model)

    assert "Anna Nowak" not in model.prompts[-1] and "simulat" not in model.prompts[-1].lower()


def test_wrong_requests_are_refused(simulation):
    client = create_app().test_client()

    assert client.get(f"/api/simulation/{simulation.name}/known-result").get_json()["data"] is None
    assert client.post(f"/api/simulation/{simulation.name}/known-result", json={"outcomes": [" "]}).status_code == 400
    assert client.post("/api/simulation/sim_missing/known-result", json={"outcomes": ["x"]}).status_code == 404
