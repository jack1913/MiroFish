"""Several wordings or prices shown to the same people, without a discussion."""

import json
import re
import threading

import pytest

from app.services import message_comparison as message_test
from app.services.run_export import export_run
from test_discussion_plan import _call, folder  # noqa: F401

VERSIONS = ["Kwitek costs 49 zloty.", "Kwitek costs 29 zloty."]


class Model:
    def __init__(self, react, themes=None):
        self.react, self.themes, self.prompts, self.lock = react, themes, [], threading.Lock()

    def chat_json(self, messages, **_):
        prompt = messages[-1]["content"]
        with self.lock:
            self.prompts.append(prompt)
        if "Return JSON: {\"themes\"" in prompt:
            if self.themes is None:
                raise RuntimeError("no themes")
            return {"themes": [{"label": label} for label in self.themes]}
        if "STATEMENTS" in prompt:
            block = prompt.split("STATEMENTS\n", 1)[1]
            return {"statements": {
                number: [1] if "price" in text else []
                for number, text in re.findall(r"^(\d+): (.*)$", block, re.M)}}
        return self.react(prompt)


def _react(prompt):
    if "29 zloty" in prompt:
        return {"reason": "Fine for me", "missing": "", "decision": "accept"}
    return {"reason": "The price is too high", "missing": "A trial", "decision": "refuse"}


@pytest.fixture
def people(folder):  # noqa: F811
    (folder / "reddit_profiles.json").write_text(json.dumps(
        [{"name": n, "persona": f"{n} runs a salon."} for n in ("Anna Nowak", "Ewa Lis", "Piotr Maj")]))
    return folder


def test_nobody_sees_the_other_versions(people):
    model = Model(_react, ["Price"])
    message_test.run_message_test(people.name, VERSIONS, [0, 1], model)

    asked = [p for p in model.prompts if "runs a salon" in p]
    assert len(asked) == 4
    assert all(("49 zloty" in p) != ("29 zloty" in p) for p in asked)


def test_answers_and_objections_are_counted_per_version(people):
    result = message_test.run_message_test(people.name, VERSIONS, [0, 1], Model(_react, ["Price"]))

    first, second = result["versions"]
    assert (first["counts"]["refuse"], first["counts"]["accept"]) == (2, 0)
    assert (second["counts"]["refuse"], second["counts"]["accept"]) == (0, 2)
    assert [a["name"] for a in first["answers"]] == ["Anna Nowak", "Ewa Lis"]
    assert result["themes"] == [{"label": "Price", "agent_ids": [[0, 1], []]}]
    assert message_test.read_message_test(people.name) == result
    assert "The price is too high" in export_run(people.name)


def test_one_missing_answer_does_not_lose_the_others(people):
    def react(prompt):
        return {"decision": "maybe?"} if "Anna" in prompt else _react(prompt)

    result = message_test.run_message_test(people.name, VERSIONS, [0, 1], Model(react, []))

    assert [v["failed"] for v in result["versions"]] == [1, 1]
    assert [len(v["answers"]) for v in result["versions"]] == [1, 1]


def test_answers_are_kept_when_objections_cannot_be_sorted(people):
    result = message_test.run_message_test(people.name, VERSIONS, [0, 1], Model(_react))

    assert result["themes"] is None and result["themes_error"] == "no themes"
    assert result["versions"][0]["counts"]["refuse"] == 2


def test_if_nobody_answers_it_is_an_error(people):
    with pytest.raises(RuntimeError):
        message_test.run_message_test(people.name, VERSIONS, [0], Model(lambda _: {}))
    assert message_test.read_message_test(people.name) is None


@pytest.mark.parametrize("payload", [
    {"versions": ["one"], "agent_ids": [0]}, {"versions": ["a", " "], "agent_ids": [0]},
    {"versions": ["a", "a "], "agent_ids": [0]}, {"versions": list("abcde"), "agent_ids": [0]},
    {"versions": ["a", "b"], "agent_ids": []}, {"versions": ["a", "b"], "agent_ids": [9]},
    {"versions": ["a", "x" * 3001], "agent_ids": [0]},
])
def test_requests_that_cannot_work_are_refused(people, payload):
    assert _call("post", f"/api/simulation/{people.name}/message-test", **payload)[0] == 400


def test_answers_that_were_not_sorted_are_reported(people):
    class Forgetful(Model):
        def chat_json(self, messages, **_):
            answer = super().chat_json(messages)
            if "statements" in answer:
                answer["statements"] = {"1": answer["statements"].get("1", [])}
            return answer

    result = message_test.run_message_test(people.name, VERSIONS, [0, 1, 2], Forgetful(_react, ["Price"]))
    assert result["unsorted"] == 4  # asked twice, one answer each time


def test_people_on_twitter_alone_can_be_asked(people):
    from app.services.simulation_manager import SimulationManager
    manager = SimulationManager()
    state = manager.get_simulation(people.name)
    state.enable_reddit = False
    manager._save_simulation_state(state)
    (people / "reddit_profiles.json").unlink()
    (people / "twitter_profiles.csv").write_text("name,user_char\nAnna Nowak,Anna runs a salon.\n")

    assert message_test.run_message_test(people.name, VERSIONS, [0], Model(_react, []))["versions"][0]["counts"]["refuse"] == 1
