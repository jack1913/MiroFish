"""Objections sorted by a model that cannot see the versions, and counted by the program."""

import json
import re

import pytest
from flask import Flask

from app.api import simulation_bp
from app.models.project import ProjectManager
from app.services import discussion_plan, objection_themes
from app.services.simulation_manager import SimulationManager
from app.utils.llm_client import LLMResponseError

NAMES = ["Anna Nowak", "Ewa Lis", "Piotr Maj"]
PRICE, TRUST = {"label": "Too expensive"}, {"label": "Does not trust the seller"}


class Sorter:
    """Finds the themes by their words, as a good model would."""

    def __init__(self, themes=(PRICE, TRUST), forget=(), broken=None):
        self.themes, self.forget, self.broken = list(themes), set(forget), broken
        self.prompts = []

    def chat_json(self, messages, **_):
        prompt = messages[-1]["content"]
        self.prompts.append(prompt)
        if len(self.prompts) == 1:
            return {"themes": self.themes}
        if self.broken is not None:
            return self.broken
        answer = {}
        for number, text in re.findall(r"^(\d+): (.*)$", prompt, re.M):
            if text in self.forget:
                self.forget.discard(text)
                continue
            answer[number] = [i for i, word in ((1, "price"), (2, "trust")) if word in text]
        return {"statements": answer}


@pytest.fixture
def original():
    manager = SimulationManager()
    state = manager.create_simulation(ProjectManager.create_project().project_id, "graph")
    (_folder(state.simulation_id) / "simulation_config.json").write_text(json.dumps({
        "agent_configs": [{"agent_id": i, "entity_name": name} for i, name in enumerate(NAMES)],
        "event_config": {"initial_posts": [{"content": "Our price is fair", "poster_agent_id": 0}]},
    }))
    return state.simulation_id


def _folder(simulation_id):
    from pathlib import Path

    return Path(SimulationManager.SIMULATION_DATA_DIR) / simulation_id


def _discuss(simulation_id, *statements):
    folder = _folder(simulation_id) / "reddit"
    folder.mkdir(exist_ok=True)
    said = [(0, "Our price is fair"), *statements]
    (folder / "actions.jsonl").write_text("\n".join(json.dumps({
        "round": 1, "timestamp": f"2026-01-01T10:{i:02d}:00", "agent_id": agent, "agent_name": NAMES[agent],
        "action_type": "CREATE_POST", "action_args": {"content": text, "post_id": i},
    }) for i, (agent, text) in enumerate(said)))


@pytest.fixture
def versions(original):
    copy = discussion_plan.create_variant(original, "B", ["Our price is fair"]).simulation_id
    _discuss(original, (1, "The price is too high"), (1, "Again: that price!"), (2, "I do not trust them"))
    _discuss(copy, (2, "price and trust are both a problem"), (1, "Nice"))
    return original, copy


def test_people_are_counted_not_posts(versions):
    original, copy = versions

    result = objection_themes.count_themes(copy, Sorter())

    price, trust = result["themes"]
    assert price["label"] == "Too expensive"
    assert [price["versions"][v]["people"] for v in versions] == [1, 1]
    assert [trust["versions"][v]["people"] for v in versions] == [1, 1]
    assert [s["text"] for s in price["versions"][original]["statements"]] == [
        "The price is too high", "Again: that price!"]
    assert price["versions"][copy]["statements"][0]["name"] == "Piotr Maj"
    assert result["speakers"] == {original: ["Ewa Lis", "Piotr Maj"], copy: ["Ewa Lis", "Piotr Maj"]}
    assert result["unsorted"] == 0


def test_the_model_does_not_see_who_wrote_what_in_which_version(versions):
    sorter = Sorter()
    objection_themes.count_themes(versions[0], sorter)

    text = "\n".join(sorter.prompts)
    assert not any(name in text for name in NAMES) and versions[1] not in text
    assert "Our price is fair" not in text  # written by the user


def test_a_forgotten_statement_is_asked_about_again(versions):
    result = objection_themes.count_themes(versions[0], Sorter(forget=["I do not trust them"]))

    assert result["themes"][1]["versions"][versions[0]]["people"] == 1
    assert result["unsorted"] == 0


@pytest.mark.parametrize("broken", [{}, {"statements": []}, {"statements": {"1": "price", "2": [9], "x": [1]}}])
def test_statements_that_could_not_be_sorted_are_reported(versions, broken):
    result = objection_themes.count_themes(versions[0], Sorter(broken=broken))

    assert result["unsorted"] == 5


def test_one_failed_batch_does_not_waste_the_others(versions, monkeypatch):
    monkeypatch.setattr(objection_themes, "BATCH_SIZE", 2)

    class Unreliable(Sorter):
        def chat_json(self, messages, **options):
            if "price is too high" in messages[-1]["content"] and self.prompts:
                raise LLMResponseError("LLM returned invalid JSON")
            return super().chat_json(messages, **options)

    result = objection_themes.count_themes(versions[0], Unreliable())

    assert 1 <= result["unsorted"] <= 2


def test_a_count_in_which_every_batch_failed_is_an_error(versions):
    class Broken(Sorter):
        def chat_json(self, messages, **options):
            if self.prompts:
                raise ConnectionError("overloaded")
            return super().chat_json(messages, **options)

    with pytest.raises(ConnectionError):
        objection_themes.count_themes(versions[0], Broken())


def test_a_discussion_without_objections_has_no_themes(versions):
    assert objection_themes.count_themes(versions[0], Sorter(themes=[]))["themes"] == []


def _call(method, simulation_id, action):
    app = Flask(__name__)
    app.register_blueprint(simulation_bp, url_prefix="/api/simulation")
    response = getattr(app.test_client(), method)(f"/api/simulation/{simulation_id}/{action}")
    return response.status_code, response.get_json()


def test_the_counts_are_kept_until_someone_says_more(versions, monkeypatch):
    original, copy = versions
    monkeypatch.setattr(objection_themes, "LLMClient", Sorter)
    assert _call("get", copy, "compare")[1]["data"]["themes"] is None

    status, body = _call("post", copy, "themes")

    assert status == 200 and body["data"]["outdated"] is False
    assert _call("get", original, "compare")[1]["data"]["themes"] == body["data"]
    _discuss(copy, (1, "The price again"))
    assert _call("get", original, "compare")[1]["data"]["themes"]["outdated"] is True


def test_nothing_to_count_is_refused(original):
    assert _call("post", original, "themes")[0] == 400
    assert _call("post", "sim_missing", "themes")[0] == 404


def test_open_answers_are_grouped_and_linked_to_the_people():
    result = objection_themes.group_texts("Why did it fail?", {4: "the price", 7: "no trust", 9: "price and trust"}, Sorter())

    assert [theme["agent_ids"] for theme in result["themes"]] == [[4, 9], [7, 9]]
    assert result["unsorted"] == 0


def test_a_count_saved_by_an_older_version_is_offered_again(original):
    """It held only numbers of speakers, and the page needs their names."""
    with open(objection_themes._themes_path(original), "w") as f:
        json.dump({"signature": "x", "themes": [], "speakers": {original: 3}, "unsorted": 0}, f)

    assert _call("get", original, "compare")[1]["data"]["themes"] is None
