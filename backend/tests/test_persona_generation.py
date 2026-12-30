import csv
import json
from types import SimpleNamespace

import pytest

from app.services.oasis_profile_generator import OasisProfileGenerator
from app.services.simulation_config_generator import SimulationConfigGenerator
from app.services.zep_entity_reader import EntityNode

ANSWER = {
    "bio": "Runs a salon in Radom.",
    "persona": "Anna Nowak books visits in a paper calendar.",
    "age": 43, "gender": "female", "mbti": "ISTJ", "country": "Poland",
    "profession": "Hairdresser", "interested_topics": ["salons"],
    "stance": "opposing",
    "stance_reason": "Anna Nowak will not pay 49 a month for something paper does.",
}


def _entity(entity_type, name="Anna Nowak"):
    return EntityNode(
        uuid=f"uuid-{name}", name=name, labels=["Entity", entity_type],
        summary=f"{name} is a salon owner.", attributes={},
    )


def _with_answers(cls, *answers):
    """A generator whose model gives these answers; records the prompts."""
    prompts, replies = [], iter(answers)

    def create(**kwargs):
        prompts.append(kwargs["messages"][-1]["content"])
        return SimpleNamespace(choices=[SimpleNamespace(
            finish_reason="stop",
            message=SimpleNamespace(content=json.dumps(next(replies))),
        )])

    generator = object.__new__(cls)
    generator.model_name = "claude-haiku-5-5"
    generator.base_url = "https://api.anthropic.com/v1/"
    generator.graph_id = None
    generator.client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return generator, prompts


def _profile(entity_type, answer=ANSWER):
    generator, prompts = _with_answers(OasisProfileGenerator, answer)
    [profile] = generator.generate_profiles_from_entities(
        [_entity(entity_type)], simulation_requirement="Kwitek raises its price to 49.")
    return generator, profile, prompts[0]


def test_an_unlisted_type_lets_the_model_decide_between_person_and_organization():
    _, profile, prompt = _profile("Customer")

    assert "先判断" in prompt
    assert '固定填"other"' not in prompt
    assert (profile.age, profile.gender) == (43, "female")


@pytest.mark.parametrize("entity_type, expected", [
    ("Student", '"male" 或 "female"'),
    ("Company", '固定填"other"'),
])
def test_known_types_are_still_decided_by_the_code(entity_type, expected):
    _, _, prompt = _profile(entity_type)

    assert expected in prompt
    assert "先判断" not in prompt


def test_the_attitude_is_asked_about_the_simulated_event():
    _, _, prompt = _profile("Customer")

    assert "Kwitek raises its price to 49." in prompt


def test_accounts_act_on_the_attitude_shown_to_the_user(tmp_path):
    generator, profile, _ = _profile("Customer")
    generator.save_profiles([profile], str(tmp_path / "r.json"), "reddit")
    generator.save_profiles([profile], str(tmp_path / "t.csv"), "twitter")

    assert profile.stance == "opposing"
    assert ANSWER["stance_reason"] in json.loads((tmp_path / "r.json").read_text())[0]["persona"]
    with (tmp_path / "t.csv").open(newline="") as handle:
        assert ANSWER["stance_reason"] in next(csv.DictReader(handle))["user_char"]


def test_an_unknown_attitude_is_not_presented_as_neutral():
    _, profile, _ = _profile("Customer", {**ANSWER, "stance": "furious"})

    assert profile.stance is None


def test_the_config_takes_attitudes_from_the_personas():
    generator, prompts = _with_answers(
        SimulationConfigGenerator,
        {"agent_configs": [{"agent_id": 0, "activity_level": 0.7, "stance": "supportive"}]},
    )
    [config] = generator._generate_agent_configs_batch(
        entities=[_entity("Customer")], start_idx=0,
        simulation_requirement="?", stances={"uuid-Anna Nowak": "opposing"})

    assert config.stance == "opposing"
    assert "stance" not in prompts[0]


def test_opening_posts_are_planned_from_the_document_even_with_a_large_cast():
    generator, prompts = _with_answers(
        SimulationConfigGenerator, {"initial_posts": [], "hot_topics": []})
    cast = [_entity("Customer", f"Person {i}") for i in range(20)]
    for person in cast:
        person.summary = "A long description. " * 20
        person.labels = ["Entity", f"Type{person.name[-1]}"]

    generator._generate_event_config(
        generator._build_context("?", "The new price is 49.", cast * 3), "?", cast)

    assert "The new price is 49." in prompts[0]
