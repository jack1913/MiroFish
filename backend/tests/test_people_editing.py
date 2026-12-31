"""People described by behaviour, changed by the user, and accounts that are the same."""

import csv
import json

import pytest

from app.services.cast_check import check_cast
from app.services.oasis_profile_generator import OasisProfileGenerator
from app.services.simulation_manager import SimulationManager, SimulationStatus
from test_discussion_plan import _call, _config, folder  # noqa: F401


# ----- the description -----

@pytest.mark.parametrize("build", ["_build_individual_persona_prompt", "_build_group_persona_prompt"])
def test_a_person_is_described_by_habits_and_not_by_invented_memories(build):
    generator = object.__new__(OasisProfileGenerator)
    prompt = getattr(generator, build)("Anna", "Customer", "Runs a salon.", {}, "")

    for invented in ("口头禅", "个人爱好", "个人记忆", "机构记忆", "已有动作与反应", "2000字"):
        assert invented not in prompt
    for wanted in ("不要编造", "拒绝", "改变"):
        assert wanted in prompt


# ----- changing a person -----

@pytest.fixture
def cast(folder):  # noqa: F811
    people = [{"user_id": i, "name": name, "bio": f"Bio {i}", "persona": f"Old {i}"}
              for i, name in enumerate(["Anna Nowak", "Ewa Lis", "Piotr Maj"])]
    (folder / "reddit_profiles.json").write_text(json.dumps(people))
    with open(folder / "twitter_profiles.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["user_id", "name", "username", "user_char", "description"])
        writer.writerows([i, p["name"], f"u{i}", f"{p['bio']} {p['persona']}", p["bio"]] for i, p in enumerate(people))
    config = _config(folder)
    for agent in config["agent_configs"]:
        agent["stance"] = "neutral"
    (folder / "simulation_config.json").write_text(json.dumps(config))
    return folder


def _change(folder, agent_id=1, **changes):  # noqa: F811
    payload = {"persona": "Pays in cash.\nHates subscriptions.", "stance": "opposing", **changes}
    return _call("post", f"/api/simulation/{folder.name}/people/{agent_id}", **payload)


def _descriptions(folder):  # noqa: F811
    with open(folder / "twitter_profiles.csv", newline="") as f:
        return [row["user_char"] for row in csv.DictReader(f)]


def test_a_changed_person_is_the_same_on_both_platforms(cast):
    status, _ = _change(cast)

    reddit = json.loads((cast / "reddit_profiles.json").read_text())
    assert status == 200
    assert [p["persona"] for p in reddit] == ["Old 0", "Pays in cash.\nHates subscriptions.", "Old 2"]
    assert _descriptions(cast) == ["Bio 0 Old 0", "Bio 1 Pays in cash. Hates subscriptions.", "Bio 2 Old 2"]
    assert [a["stance"] for a in _config(cast)["agent_configs"]] == ["neutral", "opposing", "neutral"]


@pytest.mark.parametrize("changes", [
    {"persona": "  "}, {"persona": "x" * 5001}, {"stance": "angry"}, {"agent_id": 7},
    {"persona": "Old 1"},  # a new label alone changes nothing, because people act on the text
])
def test_a_change_that_cannot_work_is_refused(cast, changes):
    before = _config(cast), _descriptions(cast)

    assert _change(cast, **changes)[0] == 400
    assert (_config(cast), _descriptions(cast)) == before


def test_people_stay_the_same_once_they_have_talked(cast):
    manager = SimulationManager()
    state = manager.get_simulation(cast.name)
    state.status = SimulationStatus.COMPLETED
    manager._save_simulation_state(state)

    assert _change(cast)[0] == 400


def test_versions_keep_the_same_people(cast):
    _, body = _call("post", f"/api/simulation/{cast.name}/variant", name="B", posts=["x", "y"])

    assert _change(cast)[0] == 400
    assert _change(cast.parent / body["data"]["simulation_id"])[0] == 400


# ----- one account twice -----

def _account(name, gender="other"):
    return {"name": name, "gender": gender, "persona": f"{name} " + "about its own business " * 30}


def test_a_name_inside_another_name_is_reported():
    cast = [_account("Kwitek"), _account("Kwitek Software"), _account("Booksy"), _account("Kwiteka")]

    assert check_cast(cast, [])["same_name"] == [[0, 1]]
    assert check_cast(cast, [1])["same_name"] == []


def test_an_owner_and_their_company_are_two_accounts():
    cast = [_account("Anna Nowak", "female"), _account("Salon Anna Nowak"), _account("Anna", "female")]

    assert check_cast(cast, [])["same_name"] == [[2, 0]]


def test_people_of_a_past_discussion_stay_even_if_it_looks_ready(cast):
    (cast / "reddit").mkdir()
    (cast / "reddit" / "actions.jsonl").write_text("{}\n")

    assert _change(cast)[0] == 400


@pytest.mark.parametrize("missing", ["twitter_profiles.csv", "reddit_profiles.json"])
def test_a_person_on_one_platform_can_be_changed(cast, missing):
    (cast / missing).unlink()

    assert _change(cast)[0] == 200
    assert _config(cast)["agent_configs"][1]["stance"] == "opposing"
