import json

from app.services.simulation_runner import SimulationRunner, SimulationRunState


def test_failed_turns_of_both_platforms_reach_the_page(monkeypatch, tmp_path):
    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", str(tmp_path))
    monkeypatch.setattr(SimulationRunner, "_run_states", {})
    state = SimulationRunState(simulation_id="sim-1")
    for platform, failed in (("twitter", 3), ("reddit", 1)):
        log = tmp_path / f"{platform}.jsonl"
        log.write_text("\n".join(json.dumps(entry) for entry in [
            # Logs written before turns were counted have no such fields.
            {"event_type": "round_end", "round": 0, "actions_count": 2},
            {"event_type": "round_end", "round": 1, "actions_count": 1, "turns": 4,
             "failed_turns": failed, "idle_turns": 0, "last_error": "credit too low"},
        ]) + "\n")
        SimulationRunner._read_action_log(str(log), 0, state, platform)

    SimulationRunner._save_run_state(state)
    SimulationRunner._run_states.clear()
    status = SimulationRunner.get_run_state("sim-1").to_dict()

    assert (status["turns"], status["failed_turns"]) == (8, 4)
    assert status["last_turn_error"] == "credit too low"
