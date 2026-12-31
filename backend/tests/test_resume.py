"""A discussion that stopped can go on from its last complete round."""

import json
import os
import sys

import pytest

from app.services import simulation_runner
from app.services.simulation_manager import SimulationManager
from app.services.simulation_runner import RunnerStatus, SimulationRunner, SimulationRunState


def _line(**entry):
    return json.dumps({"timestamp": "2026-01-01T10:00:00", **entry}) + "\n"


ROUND_1 = (_line(event_type="round_start", round=1)
           + _line(round=1, agent_id=0, agent_name="Anna", action_type="CREATE_POST", action_args={"content": "One"})
           + _line(event_type="round_end", round=1, turns=2, failed_turns=1))
ROUND_2 = _line(event_type="round_start", round=2) + _line(
    round=2, agent_id=0, agent_name="Anna", action_type="CREATE_POST", action_args={"content": "Half a round"})


@pytest.fixture
def folder(monkeypatch):
    monkeypatch.setattr(SimulationRunner, "_run_states", {})
    from pathlib import Path

    path = Path(SimulationManager.SIMULATION_DATA_DIR) / "sim_1"
    (path / "reddit").mkdir(parents=True)
    (path / "reddit" / "actions.jsonl").write_text(ROUND_1 + ROUND_2)
    (path / "checkpoint_reddit.json").write_text(json.dumps({"round": 1, "log_size": len(ROUND_1)}))
    (path / "simulation_config.json").write_text(json.dumps({"time_config": {}}))
    return path


def _save(status, pid=None):
    SimulationRunner._save_run_state(SimulationRunState(
        simulation_id="sim_1", runner_status=status, total_rounds=40, process_pid=pid, usage_offset=7))
    SimulationRunner._run_states.clear()  # as after a restart of the server


def test_a_discussion_cut_off_by_a_closed_server_is_marked_as_failed(folder):
    _save(RunnerStatus.RUNNING, pid=2 ** 22 + 1)  # above the highest process ID

    state = SimulationRunner.get_run_state("sim_1")

    assert state.runner_status == RunnerStatus.FAILED and state.error
    assert SimulationRunner.can_resume("sim_1")


def test_a_discussion_that_still_runs_is_left_alone(folder):
    _save(RunnerStatus.RUNNING, pid=os.getpid())

    assert SimulationRunner.get_run_state("sim_1").runner_status == RunnerStatus.RUNNING
    assert not SimulationRunner.can_resume("sim_1")


def test_resuming_drops_the_unfinished_round_and_counts_the_rest_again(folder, monkeypatch):
    _save(RunnerStatus.FAILED)
    commands = []

    class Process:
        pid, returncode = 1, 0

        def __init__(self, command, **_):
            commands.append(command)

        def poll(self):
            return 0

    monkeypatch.setattr(simulation_runner.subprocess, "Popen", Process)
    state = SimulationRunner.start_simulation("sim_1", resume=True)
    SimulationRunner._monitor_threads.get("sim_1") and SimulationRunner._monitor_threads["sim_1"].join(10)

    assert (folder / "reddit" / "actions.jsonl").read_text() == ROUND_1
    assert (state.current_round, state.total_rounds, state.turns, state.reddit_actions_count) == (1, 40, 2, 1)
    assert commands[0][0] == sys.executable
    assert commands[0][-5:] == ["--max-rounds", "40", "--usage-offset", "7", "--resume"]


def test_there_must_be_a_finished_round(folder):
    _save(RunnerStatus.FAILED)
    (folder / "checkpoint_reddit.json").unlink()

    with pytest.raises(ValueError):
        SimulationRunner.start_simulation("sim_1", resume=True)


def test_starting_over_deletes_the_checkpoints(folder):
    (folder / "checkpoint_reddit_1.db").write_text("")
    SimulationRunner.cleanup_simulation_logs("sim_1")

    assert not list(folder.glob("checkpoint_*"))
