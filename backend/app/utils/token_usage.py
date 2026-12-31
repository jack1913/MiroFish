"""How many tokens the language model calls of each step used.

The caller names a folder and a step once; every call made on its behalf appends
one line there. Each project and each simulation has its own file. The simulator
runs in another process and appends to the same file (``scripts/token_log.py``).
"""

import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Dict, Iterator, List, Optional, Tuple

from .logger import get_logger

logger = get_logger("mirofish.token_usage")

FILENAME = "token_usage.jsonl"

# A context variable also reaches the graph store's event loop, because asyncio
# copies the caller's context. Thread pools need copy_context().run.
_destination: ContextVar[Optional[Tuple[str, str]]] = ContextVar("token_usage", default=None)


@contextmanager
def count_tokens(folder: "str | os.PathLike[str]", step: str) -> Iterator[None]:
    token = _destination.set((str(folder), step))
    try:
        yield
    finally:
        _destination.reset(token)


def current_step(default: str) -> str:
    destination = _destination.get()
    return destination[1] if destination else default


def record(model: str, input_tokens: Optional[int], output_tokens: Optional[int]) -> None:
    """Count one call; None means that the provider did not report its use."""
    destination = _destination.get()
    if destination is None:
        return
    folder, step = destination
    line = json.dumps({"step": step, "model": model, "input": input_tokens, "output": output_tokens})
    try:
        with open(os.path.join(folder, FILENAME), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as error:
        # The call is already paid for; its answer must not get lost over a count.
        logger.warning("Token use not recorded: %s", error)


def record_response(model: str, response: Any) -> None:
    """Count one answer in the format of OpenAI or Anthropic."""
    usage = getattr(response, "usage", None)
    record(
        model,
        getattr(usage, "prompt_tokens", getattr(usage, "input_tokens", None)),
        getattr(usage, "completion_tokens", getattr(usage, "output_tokens", None)),
    )


def usage_size(folder: "str | os.PathLike[str]") -> int:
    """Where the next call will be written: the starting point for one run."""
    path = os.path.join(folder, FILENAME)
    return os.path.getsize(path) if os.path.exists(path) else 0


def read_usage(folder: "str | os.PathLike[str]", start: int = 0) -> List[Dict[str, Any]]:
    """Totals per step and model, in the order in which they were first used."""
    path = os.path.join(folder, FILENAME)
    if not os.path.exists(path):
        return []
    totals: Dict[Tuple[str, str], Dict[str, Any]] = {}
    with open(path, encoding="utf-8") as f:
        f.seek(start)
        for line in f:
            call = json.loads(line)
            row = totals.setdefault((call["step"], call["model"]), {
                "step": call["step"], "model": call["model"],
                "calls": 0, "input": 0, "output": 0, "unknown": 0,
            })
            row["calls"] += 1
            if call["input"] is None or call["output"] is None:
                row["unknown"] += 1
            row["input"] += call["input"] or 0
            row["output"] += call["output"] or 0
    return list(totals.values())
