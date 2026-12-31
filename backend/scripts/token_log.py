"""Records the tokens the simulator uses, in the file read by app/utils/token_usage.py."""

import json
import os

# "discussion" while the rounds run; afterwards each command names its own step.
step = "discussion"
# Where this run begins in the file, which also holds earlier runs.
first_byte = 0


def limit_reached(limit, folder: str) -> bool:
    """Whether this run, including what the app wrote to the graph, used up its limit."""
    path = os.path.join(folder, "token_usage.jsonl")
    if not limit or not os.path.exists(path):
        return False
    with open(path, encoding="utf-8") as f:
        f.seek(first_byte)
        calls = [json.loads(line) for line in f]
    return sum(
        (call["input"] or 0) + (call["output"] or 0)
        for call in calls if call["step"] in ("discussion", "graph")
    ) >= limit


def log_tokens(model, folder: str):
    """Make a CAMEL model append one line for each of its answers."""
    ask = model.arun

    async def ask_and_log(*args, **kwargs):
        response = await ask(*args, **kwargs)
        usage = getattr(response, "usage", None)
        line = json.dumps({
            "step": step, "model": str(model.model_type),
            "input": getattr(usage, "prompt_tokens", None),
            "output": getattr(usage, "completion_tokens", None),
        })
        with open(os.path.join(folder, "token_usage.jsonl"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
        return response

    model.arun = ask_and_log
    return model
