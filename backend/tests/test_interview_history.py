import json
import sqlite3

from app.services.simulation_runner import SimulationRunner


def test_history_of_both_platforms_can_be_read_together(monkeypatch, tmp_path):
    """Twitter stores a step number as time, Reddit a date."""
    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", str(tmp_path))
    (tmp_path / "sim-1").mkdir()
    for platform, times in (("twitter", [8, 9]), ("reddit", ["2027-03-01 10:00:00"])):
        connection = sqlite3.connect(tmp_path / "sim-1" / f"{platform}_simulation.db")
        connection.execute("CREATE TABLE trace (user_id, created_at, action, info)")
        connection.executemany("INSERT INTO trace VALUES (0, ?, 'interview', ?)", [
            (time, json.dumps({"prompt": "?", "response": f"{platform} {time}"})) for time in times
        ])
        connection.commit()
        connection.close()

    history = SimulationRunner.get_interview_history("sim-1")

    assert [entry["response"] for entry in history] == [
        "twitter 9", "twitter 8", "reddit 2027-03-01 10:00:00"]
