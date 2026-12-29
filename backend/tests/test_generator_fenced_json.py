from types import SimpleNamespace

import pytest

from app.services.oasis_profile_generator import OasisProfileGenerator
from app.services.simulation_config_generator import SimulationConfigGenerator


def _generator(cls, content):
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason="stop",
                message=SimpleNamespace(content=content),
            )
        ]
    )
    generator = object.__new__(cls)
    generator.model_name = "claude-opus-5-6"
    generator.client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: response)
        )
    )
    return generator


def _unexpected_repair(*args, **kwargs):
    pytest.fail("valid fenced JSON must not go through JSON repair")


def test_profile_generator_parses_fenced_json(monkeypatch):
    generator = _generator(
        OasisProfileGenerator,
        '```json\n{"bio": "Two  spaces", "persona": "Calm"}\n```',
    )
    monkeypatch.setattr(generator, "_try_fix_json", _unexpected_repair)

    result = generator._generate_profile_with_llm(
        entity_name="Alice",
        entity_type="student",
        entity_summary="",
        entity_attributes={},
        context="",
    )

    assert result == {"bio": "Two  spaces", "persona": "Calm"}


def test_simulation_config_generator_parses_fenced_json(monkeypatch):
    generator = _generator(
        SimulationConfigGenerator,
        '```json\n{"reasoning": "Two  spaces"}\n```',
    )
    monkeypatch.setattr(generator, "_try_fix_config_json", _unexpected_repair)

    assert generator._call_llm_with_retry("prompt", "system") == {
        "reasoning": "Two  spaces"
    }
