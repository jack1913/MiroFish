"""讨论开始前估计 token 用量

轮到账号发言的次数按模拟脚本的规则计算；每次的用量取自以前的讨论，没有时使用实测值。
"""

import statistics
from typing import Any, Dict, List

from ..utils.token_usage import read_usage
from .simulation_manager import SimulationManager
from .simulation_runner import SimulationRunner

# 见 scripts/simulation_turns.py
DEFAULT_START_HOUR = 10
# 实测（claude-haiku-5-5，6 个人物，10 轮）
TOKENS_PER_TURN = {"discussion": 8000, "graph": 26000}
TOKENS_PER_POLL_ANSWER = 3000
TOKENS_PER_REPORT = 270000
# 次数太少的讨论不能说明平均用量
MIN_TURNS = 15


def expected_turns(config: Dict[str, Any], rounds: int, excluded: List[int], platforms: int) -> float:
    """与 run_parallel_simulation.get_active_agents_for_round 相同的规则，取平均值"""
    time_config = config.get("time_config", {})
    people = [agent for agent in config.get("agent_configs", []) if agent["agent_id"] not in excluded]
    average = (time_config.get("agents_per_hour_min", 5) + time_config.get("agents_per_hour_max", 20)) / 2
    turns = 0.0
    for round_num in range(rounds):
        minutes = time_config.get("start_hour", DEFAULT_START_HOUR) * 60
        hour = (minutes + round_num * time_config.get("minutes_per_round", 30)) // 60 % 24
        if hour in time_config.get("peak_hours", []):
            multiplier = time_config.get("peak_activity_multiplier", 1.5)
        elif hour in time_config.get("off_peak_hours", []):
            multiplier = time_config.get("off_peak_activity_multiplier", 0.3)
        else:
            multiplier = 1.0
        willing = sum(
            min(agent.get("activity_level", 0.5), 1) for agent in people
            if hour in agent.get("active_hours", range(8, 23))
        )
        turns += min(average * multiplier, willing)
    return turns * platforms


def _measured(step: str) -> List[float]:
    """以前每次讨论中，每次发言平均使用的 token"""
    manager = SimulationManager()
    result = []
    for simulation in manager.list_simulations():
        run = SimulationRunner.get_run_state(simulation.simulation_id)
        if run is None or run.usage_offset is None or run.turns < MIN_TURNS:
            continue
        used = sum(
            row["input"] + row["output"]
            for row in read_usage(manager._get_simulation_dir(simulation.simulation_id), run.usage_offset)
            if row["step"] == step and not row["unknown"]
        )
        if used:
            result.append(used / run.turns)
    return result


def estimate(simulation_id: str, rounds: int, excluded: List[int], poll: bool, add_to_graph: bool) -> Dict[str, Any]:
    manager = SimulationManager()
    config = manager.get_simulation_config(simulation_id)
    if config is None:
        raise LookupError(simulation_id)
    state = manager.get_simulation(simulation_id)
    # 与 start_simulation 相同：不会超过计划的长度
    time_config = config.get("time_config", {})
    planned = int(
        time_config.get("total_simulation_hours", 72) * 60 / time_config.get("minutes_per_round", 30)
    )
    rounds = max(0, min(rounds, planned))
    turns = expected_turns(config, rounds, excluded, state.enable_twitter + state.enable_reddit)
    history = {step: _measured(step) for step in TOKENS_PER_TURN}
    per_turn = {
        step: statistics.median(history[step]) if history[step] else default
        for step, default in TOKENS_PER_TURN.items()
    }
    people = len(config.get("agent_configs", [])) - len(excluded)
    return {
        "discussion": round(turns * per_turn["discussion"] + (2 * people * TOKENS_PER_POLL_ANSWER if poll else 0)),
        "graph": round(turns * per_turn["graph"]) if add_to_graph else 0,
        "report": TOKENS_PER_REPORT,
        "earlier_runs": len(history["discussion"]),
    }
