"""Saves a discussion after every round, so that an interrupted one can go on.

A checkpoint is one JSON file per platform and the copy of the database it names.
The JSON file is replaced last, so it always belongs to a complete copy.
"""

import glob
import json
import os
import shutil
import sqlite3
from typing import Any, Dict, Optional


def _path(folder: str, platform: str) -> str:
    return os.path.join(folder, f"checkpoint_{platform}.json")


def save(folder: str, platform: str, env, log_path: Optional[str], **progress) -> None:
    """progress: round, last_rowid and total_actions, returned by load()."""
    database = f"checkpoint_{platform}_{progress['round']}.db"
    copy = sqlite3.connect(os.path.join(folder, database))
    env.platform.db.backup(copy)
    copy.close()
    path = _path(folder, platform)
    with open(f"{path}.tmp", "w", encoding="utf-8") as f:
        json.dump({
            **progress,
            "database": database,
            "time_step": env.platform.sandbox_clock.time_step,
            # Whatever was logged after this belongs to a round that was not finished.
            "log_size": os.path.getsize(log_path) if log_path else 0,
            "memories": {
                agent_id: agent.memory._chat_history_block.storage.memory_list
                for agent_id, agent in env.agent_graph.get_agents()
            },
        }, f, ensure_ascii=False, default=str)
    os.replace(f"{path}.tmp", path)
    for old in glob.glob(os.path.join(folder, f"checkpoint_{platform}_*.db")):
        if os.path.basename(old) != database:
            os.remove(old)


def load(folder: str, platform: str, db_path: str) -> Optional[Dict[str, Any]]:
    """Put the saved database back; None if the platform did not finish a round."""
    if not os.path.exists(_path(folder, platform)):
        return None
    with open(_path(folder, platform), encoding="utf-8") as f:
        saved = json.load(f)
    shutil.copyfile(os.path.join(folder, saved["database"]), db_path)
    return saved


def restore(env, saved: Dict[str, Any]) -> None:
    """Give the accounts back what they remember. Call it after env.reset()."""
    env.platform.sandbox_clock.time_step = saved["time_step"]
    for agent_id, agent in env.agent_graph.get_agents():
        agent.memory._chat_history_block.storage.memory_list[:] = saved["memories"][str(agent_id)]
