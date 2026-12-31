"""Paid work that takes longer than a connection lasts."""

import json
import threading
import time

import pytest

from app.api import simulation as api
from app.models.task import TaskManager
from app.services import objection_themes
from app.services.simulation_runner import SimulationRunner
from app.utils.locale import get_locale
from test_discussion_plan import _call, folder  # noqa: F401


@pytest.fixture
def slow(folder, monkeypatch):  # noqa: F811
    """A survey that answers only when it is told to."""
    release, calls = threading.Event(), []

    def batch(_cls, **kwargs):
        calls.append(kwargs)
        release.wait(10)
        return {"success": True, "result": {"results": {"reddit_0": {"response": "Hm."}}}}

    monkeypatch.setattr(api, "ANSWER_DIRECTLY_SECONDS", 0.05)
    monkeypatch.setattr(SimulationRunner, "check_env_alive", classmethod(lambda *_: True))
    monkeypatch.setattr(SimulationRunner, "interview_agents_batch", classmethod(batch))
    yield folder, release, calls
    release.set()


def _wait(task_id):
    for _ in range(200):
        task = TaskManager().get_task(task_id)
        if task.status.value in ("completed", "failed"):
            return task
        time.sleep(0.02)
    raise AssertionError("still running")


def _ask(folder, **changes):  # noqa: F811
    return _call("post", f"/api/simulation/{folder.name}/ask", question="Why?", agent_ids=[0], **changes)


def test_a_long_survey_goes_on_after_the_answer_and_is_kept(slow):
    folder, release, _ = slow  # noqa: F811
    status, body = _ask(folder, keep=True)
    task_id = body["data"]["task_id"]

    assert status == 202
    assert _call("get", f"/api/simulation/{folder.name}/survey")[1]["data"] == {"task_id": task_id, "survey": None}

    release.set()
    assert _wait(task_id).result["answers"][0]["text"] == "Hm."
    kept = _call("get", f"/api/simulation/{folder.name}/survey")[1]["data"]
    assert kept["task_id"] is None
    assert kept["survey"]["question"] == "Why?" and kept["survey"]["answers"][0]["text"] == "Hm."


def test_a_question_to_one_person_does_not_replace_the_survey(slow):
    folder, release, _ = slow  # noqa: F811
    release.set()
    _ask(folder, keep=True)
    _call("post", f"/api/simulation/{folder.name}/ask", question="Other?", agent_ids=[0])

    survey = _call("get", f"/api/simulation/{folder.name}/survey")[1]["data"]["survey"]
    assert survey is None or survey["question"] == "Why?"


def test_a_failure_in_the_background_is_reported(slow, monkeypatch):
    folder, release, _ = slow  # noqa: F811

    def fail(_cls, **_):
        release.wait(10)
        raise RuntimeError("no credit left")

    monkeypatch.setattr(SimulationRunner, "interview_agents_batch", classmethod(fail))
    _, body = _ask(folder)
    release.set()

    assert "no credit left" in _wait(body["data"]["task_id"]).error


def test_the_same_count_is_not_paid_for_twice(folder, monkeypatch):  # noqa: F811
    release, calls = threading.Event(), []

    def count(_simulation_id):
        calls.append(get_locale())
        release.wait(10)
        return {"themes": []}

    monkeypatch.setattr(api, "ANSWER_DIRECTLY_SECONDS", 0.05)
    monkeypatch.setattr(objection_themes, "count_themes", count)
    first = _call("post", f"/api/simulation/{folder.name}/themes")[1]["data"]["task_id"]
    second = _call("post", f"/api/simulation/{folder.name}/themes")[1]["data"]["task_id"]
    release.set()

    assert first == second and calls == ["en"]
    assert _wait(first).result == {"themes": []}


def test_a_new_discussion_does_not_show_the_old_survey(folder):  # noqa: F811
    (folder / "survey.json").write_text(json.dumps({"question": "Old"}))
    SimulationRunner.cleanup_simulation_logs(folder.name)

    assert not (folder / "survey.json").exists()
