"""Records the tokens the simulator uses, in the file read by app/utils/token_usage.py."""

import json
import os

# "discussion" while the rounds run; afterwards each command names its own step.
step = "discussion"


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
