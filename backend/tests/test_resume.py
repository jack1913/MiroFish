"""A discussion that stopped can go on from its last complete round."""

import json
import os
import subprocess
import sys
import time

import psutil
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


@pytest.fixture
def survivor():
    """A simulator that outlived the server which started it."""
    process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)", "sim_1"], start_new_session=True)
    # For a moment after Popen returns, the process still shows the command line of its parent.
    deadline = time.monotonic() + 5
    while "sim_1" not in psutil.Process(process.pid).cmdline() and time.monotonic() < deadline:
        time.sleep(0.01)
    yield process
    process.kill()
    process.wait()


def test_a_discussion_that_still_runs_is_left_alone_until_it_ends(folder, survivor):
    _save(RunnerStatus.RUNNING, pid=survivor.pid)

    assert SimulationRunner.get_run_state("sim_1").runner_status == RunnerStatus.RUNNING
    assert not SimulationRunner.can_resume("sim_1")

    survivor.kill()
    survivor.wait()
    assert SimulationRunner.get_run_state("sim_1").runner_status == RunnerStatus.FAILED


def test_stopping_ends_a_simulator_that_outlived_its_server(folder, survivor):
    _save(RunnerStatus.RUNNING, pid=survivor.pid)

    state = SimulationRunner.stop_simulation("sim_1")

    assert state.runner_status == RunnerStatus.STOPPED
    assert survivor.wait(timeout=10) is not None


def test_a_new_run_first_closes_the_old_interview_environment(folder, survivor):
    _save(RunnerStatus.COMPLETED, pid=survivor.pid)
    SimulationRunner.close_idle_environment("sim_1")

    assert survivor.wait(timeout=10) is not None


def test_a_process_number_used_by_another_program_is_not_touched(folder):
    _save(RunnerStatus.RUNNING, pid=os.getpid())  # this test does not simulate sim_1

    assert SimulationRunner.get_run_state("sim_1").runner_status == RunnerStatus.FAILED


def test_resuming_drops_the_unfinished_round_and_counts_the_rest_again(folder, monkeypatch):
    _save(RunnerStatus.FAILED)
    commands = _record_commands(monkeypatch)
    state = SimulationRunner.start_simulation("sim_1", resume=True)
    _wait()

    assert (folder / "reddit" / "actions.jsonl").read_text() == ROUND_1
    assert (state.current_round, state.total_rounds, state.turns, state.reddit_actions_count) == (1, 40, 2, 1)
    assert commands[0][0] == sys.executable
    assert commands[0][-5:] == ["--max-rounds", "40", "--usage-offset", "7", "--resume"]


def _wait():
    monitor = SimulationRunner._monitor_threads.get("sim_1")
    if monitor:
        monitor.join(10)


def _record_commands(monkeypatch):
    commands = []

    class Process:
        pid, returncode = 1, 0

        def __init__(self, command, **_):
            commands.append(command)

        def poll(self):
            return 0

    monkeypatch.setattr(simulation_runner.subprocess, "Popen", Process)
    return commands


def test_inviting_people_back_never_starts_a_round(folder, monkeypatch):
    _save(RunnerStatus.COMPLETED)
    SimulationRunner._load_run_state("sim_1")
    commands = _record_commands(monkeypatch)
    previous = SimulationRunner.get_run_state("sim_1")
    previous.token_limit_reached = True

    state = SimulationRunner.start_simulation("sim_1", resume=True, only_questions=True)
    _wait()

    assert commands[0][-2:] == ["--resume", "--no-rounds"]
    assert state.token_limit_reached and state.total_rounds == 40


def test_posts_that_never_reached_the_graph_are_sent_when_resuming(folder, monkeypatch):
    from app.services.zep_graph_memory_updater import ZepGraphMemoryManager, ZepGraphMemoryUpdater

    entry = json.loads(ROUND_1.splitlines()[1])
    lost = {**entry, "timestamp": "2026-01-01T10:00:09", "action_args": {"content": "Lost"}}
    log = ROUND_1 + _line(**lost)
    (folder / "reddit" / "actions.jsonl").write_text(log)
    (folder / "checkpoint_reddit.json").write_text(json.dumps({"round": 1, "log_size": len(log)}))
    texts = []

    class Store:
        def add_texts(self, _graph_id, batch, **_):
            texts.extend(batch)

    monkeypatch.setattr("app.services.zep_graph_memory_updater.get_graph_store", Store)
    first = ZepGraphMemoryUpdater("graph", "sim_1")
    first.start()
    first.add_activity_from_dict(entry, "reddit")
    first.stop()
    assert len(texts) == 1

    _save(RunnerStatus.FAILED)
    _record_commands(monkeypatch)
    SimulationRunner.start_simulation(
        "sim_1", resume=True, enable_graph_memory_update=True, graph_id="graph")
    _wait()
    ZepGraphMemoryManager.stop_updater("sim_1")

    assert len(texts) == 2 and "Lost" in texts[1] and "One" not in texts[1]


def test_there_must_be_a_finished_round(folder):
    _save(RunnerStatus.FAILED)
    (folder / "checkpoint_reddit.json").unlink()

    with pytest.raises(ValueError):
        SimulationRunner.start_simulation("sim_1", resume=True)


def test_starting_over_deletes_the_checkpoints_and_the_check_of_the_old_discussion(folder):
    (folder / "checkpoint_reddit_1.db").write_text("")
    (folder / "known_result.json").write_text("{}")
    SimulationRunner.cleanup_simulation_logs("sim_1")

    assert not list(folder.glob("checkpoint_*"))
    assert not (folder / "known_result.json").exists()
