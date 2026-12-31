"""What a run will probably use, and a look at the cast before it starts."""

import json
from pathlib import Path

import pytest

from app import create_app
from app.models.project import ProjectManager
from app.services import run_estimate
from app.services.cast_check import check_cast
from app.services.simulation_config_generator import find_relationships
from app.services.simulation_manager import SimulationManager
from app.services.simulation_runner import RunnerStatus, SimulationRunner, SimulationRunState
from app.services.zep_entity_reader import EntityNode

TIME = {"minutes_per_round": 60, "agents_per_hour_min": 2, "agents_per_hour_max": 4,
        "peak_hours": [11], "peak_activity_multiplier": 2, "off_peak_hours": [0], "off_peak_activity_multiplier": 0}
AGENTS = [{"agent_id": i, "entity_name": str(i), "activity_level": 0.5, "active_hours": list(range(24))}
          for i in range(8)]


def test_turns_follow_the_rules_of_the_simulator():
    config = {"time_config": TIME, "agent_configs": AGENTS}

    # 10:00 -> three of the four willing accounts, 11:00 -> six wanted but four willing
    assert run_estimate.expected_turns(config, 2, [], 1) == 3 + 4
    assert run_estimate.expected_turns(config, 2, [], 2) == 14
    assert run_estimate.expected_turns(config, 2, [0, 1, 2, 3], 1) == 2 + 2


@pytest.mark.parametrize("hour, rounds", [(23, 2)])
def test_nobody_speaks_when_everyone_sleeps(hour, rounds):
    config = {"time_config": {**TIME, "start_hour": hour}, "agent_configs": AGENTS}

    assert run_estimate.expected_turns(config, rounds, [], 1) == 3


@pytest.fixture
def simulation(monkeypatch):
    monkeypatch.setattr(SimulationRunner, "_run_states", {})
    state = SimulationManager().create_simulation(ProjectManager.create_project().project_id, "graph")
    folder = Path(SimulationManager.SIMULATION_DATA_DIR) / state.simulation_id
    (folder / "simulation_config.json").write_text(json.dumps({"time_config": TIME, "agent_configs": AGENTS}))
    return folder


def _get(folder, path):
    response = create_app().test_client().get(f"/api/simulation/{folder.name}/{path}")
    return response.status_code, response.get_json().get("data")


def test_the_estimate_leaves_out_what_was_switched_off(simulation):
    _, full = _get(simulation, "estimate?rounds=2&poll=true")
    _, small = _get(simulation, "estimate?rounds=2&excluded=0,1,2,3&add_to_graph=false")

    assert full["graph"] > 0 == small["graph"]
    assert small["discussion"] < full["discussion"]
    assert full["earlier_runs"] == 0


def test_earlier_discussions_replace_the_default(simulation):
    earlier = json.dumps({"step": "discussion", "model": "m", "input": 999999, "output": 0}) + "\n"
    this_run = json.dumps({"step": "discussion", "model": "m", "input": 1900, "output": 100}) + "\n"
    (simulation / "token_usage.jsonl").write_text(earlier + this_run)
    SimulationRunner._save_run_state(SimulationRunState(
        simulation_id=simulation.name, runner_status=RunnerStatus.COMPLETED, turns=20, usage_offset=len(earlier)))

    _, data = _get(simulation, "estimate?rounds=2")

    assert data["earlier_runs"] == 1
    assert data["discussion"] == 14 * 100


def test_the_estimate_never_goes_beyond_the_planned_length(simulation):
    _, planned = _get(simulation, "estimate?rounds=72")

    assert _get(simulation, "estimate?rounds=999999999999")[1] == planned
    assert _get(simulation, "estimate?rounds=-5")[1]["discussion"] == 0


def test_wrong_requests_are_refused(simulation):
    assert _get(simulation, "estimate?excluded=x")[0] == 400
    assert create_app().test_client().get("/api/simulation/sim_missing/estimate").status_code == 404
    assert create_app().test_client().get("/api/simulation/sim_missing/cast-check").status_code == 404


# ----- cast -----

def _person(name, text):
    return {"name": name, "persona": f"{name} {text}" + " " * 0}


BAKER = ("bakes sourdough bread before dawn in a small shop near the harbour, counts every kilogram of flour, "
         "distrusts apps because the last one lost a week of orders, and talks to regulars about football. ") * 3
NURSE = ("works night shifts at the children's ward, studies for a master's degree on the tram, keeps a budget "
         "in a paper notebook, and joined the hospital union after a dispute over unpaid overtime in spring. ") * 3
COACH = ("trains teenage swimmers at an outdoor pool, drives an old van full of kickboards, negotiates with the "
         "town council about heating costs, and posts race results late every Sunday evening without fail. ") * 3


def test_two_versions_of_one_person_are_found():
    cast = [_person("Ola Baker", BAKER), _person("Jan Nurse", NURSE), _person("Ewa Coach", COACH),
            _person("Iza Oven", BAKER.replace("football", "chess"))]

    assert check_cast(cast, []) == {"same_name": [], "similar": [[0, 3]], "generic": []}
    assert check_cast(cast, [3]) == {"same_name": [], "similar": [], "generic": []}


def test_a_person_without_a_real_description_is_reported():
    cast = [_person("Ola Baker", BAKER), _person("Jan Nurse", NURSE), _person("WHO", "is an organization.")]

    assert check_cast(cast, []) == {"same_name": [], "similar": [], "generic": [2]}


def test_the_same_name_twice_is_one_person():
    cast = [_person("Ola Baker", BAKER), _person("Jan Nurse", NURSE), _person("ola baker", COACH)]

    assert check_cast(cast, [])["similar"] == [[0, 2]]


# ----- relationships -----

def test_accounts_connected_in_the_document_know_each_other():
    def entity(uuid, *edges):
        return EntityNode(uuid, uuid, ["Entity"], "", {}, list(edges))

    people = [
        entity("a", {"target_node_uuid": "c", "fact": "A buys from C"}, {"target_node_uuid": "city", "fact": "A lives here"}),
        entity("b"),
        entity("c", {"source_node_uuid": "a", "fact": "A buys from C"}, {"target_node_uuid": "c", "fact": "itself"}),
    ]

    assert find_relationships(people) == [{"accounts": [0, 2], "fact": "A buys from C"}]
