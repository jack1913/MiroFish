import json
import subprocess
import sys
import time

import pytest

from app.services import simulation_runner as runner_module
from app.services.simulation_runner import (
    RunnerStatus,
    SimulationRunner,
    SimulationRunState,
)

SIMULATION_ID = "sim-live-env"
END_EVENT = json.dumps(
    {"event_type": "simulation_end", "total_rounds": 1, "total_actions": 0}
)


@pytest.fixture
def run(monkeypatch, tmp_path):
    """A monitored simulation whose process stays alive, as in interview mode."""

    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", str(tmp_path))
    monkeypatch.setattr(
        SimulationRunner,
        "_sync_simulation_status",
        classmethod(lambda _cls, *_args, **_kwargs: None),
    )
    real_sleep = time.sleep
    monkeypatch.setattr(
        runner_module.time, "sleep", lambda seconds: real_sleep(min(seconds, 0.02))
    )
    process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        start_new_session=True,
    )
    state = SimulationRunState(
        simulation_id=SIMULATION_ID,
        runner_status=RunnerStatus.RUNNING,
        twitter_running=True,
        reddit_running=True,
    )
    SimulationRunner._run_states[SIMULATION_ID] = state
    SimulationRunner._processes[SIMULATION_ID] = process

    class Run:
        pass

    result = Run()
    result.state = state
    result.process = process

    def finish(platform):
        log = tmp_path / SIMULATION_ID / platform / "actions.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(END_EVENT + "\n", encoding="utf-8")

    def start_monitor():
        monitor = runner_module.threading.Thread(
            target=SimulationRunner._monitor_simulation,
            args=(SIMULATION_ID,),
            daemon=True,
        )
        SimulationRunner._monitor_threads[SIMULATION_ID] = monitor
        monitor.start()
        result.monitor = monitor

    def wait_for(status):
        deadline = time.monotonic() + 5
        while state.runner_status != status and time.monotonic() < deadline:
            real_sleep(0.01)
        assert state.runner_status == status

    result.finish = finish
    result.start_monitor = start_monitor
    result.wait_for = wait_for
    result.pause = real_sleep
    yield result

    if process.poll() is None:
        process.kill()
    process.wait(timeout=5)
    if hasattr(result, "monitor"):
        result.monitor.join(timeout=5)
    SimulationRunner._run_states.pop(SIMULATION_ID, None)
    SimulationRunner._processes.pop(SIMULATION_ID, None)
    SimulationRunner._monitor_threads.pop(SIMULATION_ID, None)
    SimulationRunner._graph_memory_enabled.pop(SIMULATION_ID, None)


def test_completion_is_published_after_drain_while_env_stays_alive(run, monkeypatch):
    status_during_drain = []
    monkeypatch.setattr(
        runner_module.ZepGraphMemoryManager,
        "stop_updater",
        classmethod(
            lambda _cls, _id: status_during_drain.append(run.state.runner_status)
        ),
    )
    SimulationRunner._graph_memory_enabled[SIMULATION_ID] = True
    run.finish("twitter")
    run.finish("reddit")

    run.start_monitor()
    run.wait_for(RunnerStatus.COMPLETED)

    assert run.process.poll() is None
    assert status_during_drain == [RunnerStatus.STOPPING]
    assert run.state.completed_at

    completed_at = run.state.completed_at
    run.process.kill()
    run.monitor.join(timeout=5)
    assert run.state.runner_status == RunnerStatus.COMPLETED
    assert run.state.completed_at == completed_at
    assert status_during_drain == [RunnerStatus.STOPPING]


def test_one_finished_platform_does_not_complete_the_run(run):
    # Reddit has not created its action log yet.
    run.finish("twitter")

    run.start_monitor()
    run.pause(0.2)
    assert run.state.twitter_completed is True
    assert run.state.runner_status == RunnerStatus.RUNNING

    run.finish("reddit")
    run.wait_for(RunnerStatus.COMPLETED)


def test_drain_failure_is_reported_as_failed(run, monkeypatch):
    def fail(_cls, _id):
        raise RuntimeError("ingestion incomplete")

    monkeypatch.setattr(
        runner_module.ZepGraphMemoryManager, "stop_updater", classmethod(fail)
    )
    SimulationRunner._graph_memory_enabled[SIMULATION_ID] = True
    run.finish("twitter")
    run.finish("reddit")

    run.start_monitor()
    run.wait_for(RunnerStatus.FAILED)

    assert "ingestion incomplete" in run.state.error


def test_stop_closes_the_idle_env_and_keeps_the_completed_result(run):
    run.finish("twitter")
    run.finish("reddit")
    run.start_monitor()
    run.wait_for(RunnerStatus.COMPLETED)

    stopped = SimulationRunner.stop_simulation(SIMULATION_ID)

    assert stopped.runner_status == RunnerStatus.COMPLETED
    assert run.process.poll() is not None
    assert not run.monitor.is_alive()
    assert SIMULATION_ID not in SimulationRunner._processes


def test_start_closes_the_previous_idle_env_first(run, monkeypatch, tmp_path):
    run.finish("twitter")
    run.finish("reddit")
    run.start_monitor()
    run.wait_for(RunnerStatus.COMPLETED)
    (tmp_path / SIMULATION_ID / "simulation_config.json").write_text("{}")
    old_env_closed = []

    def refuse_launch(*_args, **_kwargs):
        old_env_closed.append(
            run.process.poll() is not None and not run.monitor.is_alive()
        )
        raise OSError("launch refused")

    monkeypatch.setattr(runner_module.subprocess, "Popen", refuse_launch)

    with pytest.raises(OSError, match="launch refused"):
        SimulationRunner.start_simulation(SIMULATION_ID)

    assert old_env_closed == [True]
