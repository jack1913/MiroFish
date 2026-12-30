"""When a round takes place, and what became of the turns taken in it."""

from typing import Any, Dict, Tuple

# Rounds used to start at midnight, so a short discussion fell in the hours when
# nobody is active. From 10:00, ten rounds reach daytime and evening accounts.
DEFAULT_START_HOUR = 10


def simulated_time(time_config: Dict[str, Any], round_num: int) -> Tuple[int, int]:
    """Return the day (from 1) and the hour in which a round (from 0) takes place."""
    start_hour = time_config.get("start_hour", DEFAULT_START_HOUR)
    minutes = start_hour * 60 + round_num * time_config.get("minutes_per_round", 30)
    return minutes // (24 * 60) + 1, minutes // 60 % 24


class TurnCounter:
    """Counts turns that ended without an action.

    OASIS returns a failed model call as a value and drops it, so an account
    whose calls all fail looks the same as one that prefers to stay silent.
    """

    def __init__(self, agent_graph) -> None:
        self._reset()
        for _, agent in agent_graph.get_agents():
            self._watch(agent)

    def _reset(self) -> None:
        self._turns = self._failed = self._idle = 0
        self._last_error = None

    def _watch(self, agent) -> None:
        perform = agent.perform_action_by_llm

        async def perform_and_count():
            result = await perform()
            self._turns += 1
            if isinstance(result, Exception):
                self._failed += 1
                self._last_error = str(result)[:500]
            elif result is None:
                self._idle += 1
            return result

        agent.perform_action_by_llm = perform_and_count

    def take(self) -> Dict[str, Any]:
        """Return the counts since the last call and start again from zero."""
        counts = {
            "turns": self._turns,
            "failed_turns": self._failed,
            "idle_turns": self._idle,
        }
        if self._last_error is not None:
            counts["last_error"] = self._last_error
        self._reset()
        return counts
