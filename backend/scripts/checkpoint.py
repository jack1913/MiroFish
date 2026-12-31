"""Saves a discussion after every round, so that an interrupted one can go on.

A checkpoint is one JSON file per platform and the copy of the database it names.
The JSON file is replaced last, so it always belongs to a complete copy.
"""

import glob
import json
import os
import shutil
import sqlite3
from contextlib import closing
from typing import Any, Dict, Optional

from oasis.social_platform import recsys

# What OASIS's Twitter recommendations remember between rounds. Reddit reads the database.
RECSYS_TABLES = ("t_items", "u_items", "user_previous_post_all", "user_previous_post")
RECSYS_LISTS = ("date_score", "user_profiles")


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
            "recommendations": {
                # As pairs, because JSON would turn the numbers of posts and users into text.
                **{name: list(getattr(recsys, name).items()) for name in RECSYS_TABLES},
                "date_score": [float(score) for score in recsys.date_score],
                "user_profiles": recsys.user_profiles,
            } if platform == "twitter" else None,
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
    """Put the saved database back; None if the platform did not finish a round.

    Answers given after the last round are in the current database only, so they are
    carried over.
    """
    if not os.path.exists(_path(folder, platform)):
        return None
    with open(_path(folder, platform), encoding="utf-8") as f:
        saved = json.load(f)
    interviews = []
    if os.path.exists(db_path):
        with closing(sqlite3.connect(db_path)) as current:
            interviews = current.execute(
                "SELECT user_id, created_at, action, info FROM trace WHERE action = 'interview'").fetchall()
    shutil.copyfile(os.path.join(folder, saved["database"]), db_path)
    if interviews:
        with closing(sqlite3.connect(db_path)) as restored, restored:
            restored.executemany(
                "INSERT OR IGNORE INTO trace (user_id, created_at, action, info) VALUES (?, ?, ?, ?)", interviews)
    return saved


def restore(env, saved: Dict[str, Any]) -> None:
    """Give the accounts back what they remember. Call it after env.reset()."""
    env.platform.sandbox_clock.time_step = saved["time_step"]
    if saved.get("recommendations"):
        for name in RECSYS_TABLES:
            setattr(recsys, name, dict(saved["recommendations"][name]))
        for name in RECSYS_LISTS:
            setattr(recsys, name, list(saved["recommendations"][name]))
    for agent_id, agent in env.agent_graph.get_agents():
        agent.memory._chat_history_block.storage.memory_list[:] = saved["memories"][str(agent_id)]
