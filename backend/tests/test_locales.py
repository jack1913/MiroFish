import json
import re
from pathlib import Path

import pytest
from flask import Flask

from app.api.simulation import optimize_interview_prompt
from app.services.zep_graph_memory_updater import AgentActivity
from app.utils.locale import get_language_instruction, get_locale, set_locale, t

LOCALES = Path(__file__).parents[2] / "locales"


def load(name):
    return json.loads((LOCALES / f"{name}.json").read_text(encoding="utf-8"))


def flatten(value, prefix=""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from flatten(item, f"{prefix}{key}.")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from flatten(item, f"{prefix}{index}.")
    else:
        yield prefix, value


@pytest.mark.parametrize("name", ["pl", "zh"])
def test_translation_has_the_same_keys_and_placeholders_as_english(name):
    def placeholders(messages):
        # Plural forms are separated by " | " and their number depends on the language.
        found = {}
        for key, text in flatten(messages):
            forms = {tuple(sorted(re.findall(r"\{\w+\}", form))) for form in text.split(" | ")}
            assert len(forms) == 1, f"{key}: the plural forms have different placeholders"
            found[key] = forms.pop()
        return found

    assert placeholders(load(name)) == placeholders(load("en"))


@pytest.mark.parametrize("name", ["en", "pl"])
def test_translation_is_free_of_chinese_text(name):
    assert [k for k, v in flatten(load(name)) if re.search("[一-鿿]", v)] == []


@pytest.mark.parametrize(
    ("header", "expected"),
    [(None, "en"), ("pl", "pl"), ("zh", "zh"), ("xx", "en"), ("en-US,en;q=0.9", "en")],
)
def test_request_language(header, expected):
    headers = {"Accept-Language": header} if header else {}
    with Flask(__name__).test_request_context(headers=headers):
        assert get_locale() == expected


def test_polish_reaches_messages_and_prompts():
    with Flask(__name__).test_request_context(headers={"Accept-Language": "pl"}):
        assert t("api.projectNotFound", id="p1") == "Nie znaleziono projektu: p1"
        assert get_language_instruction() == "Odpowiadaj po polsku."
        prompt = optimize_interview_prompt("Co sądzisz?")
        assert "Odpowiadaj po polsku." in prompt
        assert not re.search("[一-鿿]", prompt)


def test_threads_default_to_english():
    import threading

    seen = []
    thread = threading.Thread(target=lambda: seen.append(get_locale()))
    thread.start()
    thread.join()
    assert seen == ["en"]


@pytest.mark.parametrize(
    ("action", "args", "text"),
    [
        ("CREATE_POST", {"content": "Hi"}, 'published a post: "Hi"'),
        ("LIKE_POST", {"post_author_name": "Bo", "post_content": "Hi"},
         'liked Bo\'s post: "Hi"'),
        ("QUOTE_POST", {"original_author_name": "Bo", "quote_content": "Yes"},
         'quoted Bo\'s post and added: "Yes"'),
        ("CREATE_COMMENT", {"content": "Yes", "post_content": "Hi"},
         'commented on a post: "Hi". The comment: "Yes"'),
        ("FOLLOW", {"target_user_name": "Bo"}, "followed Bo"),
        ("MUTE", {}, "muted a user"),
        ("TREND", {}, "performed the action TREND"),
    ],
)
def test_activity_text_for_the_graph(action, args, text):
    activity = AgentActivity("reddit", 1, "Ann", action, args, 2, "2026-01-01T10:00:00")

    assert activity.to_episode_text() == f"[2026-01-01T10:00:00] [reddit round 2] Ann: {text}"
