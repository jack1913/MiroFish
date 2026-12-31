"""Keeps what an account remembers short, so that long discussions stay affordable.

OASIS shows each account five posts with all their comments in every turn, and the
account carries every one of those feeds along. By round 10 most of its prompt was
the same posts again, and the cost of a turn grew with every round. An old feed is
replaced by one line for each post and comment that the account had not seen yet.
"""

import json

FEED_MARK = "Here is your social media environment:"
POSTS_MARK = "After refreshing, you see some posts "
SEEN_MARK = "Earlier in the discussion you read:"
MAX_LINE_CHARS = 300


def _line(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= MAX_LINE_CHARS else text[:MAX_LINE_CHARS] + "…"


def _lines(feed: str) -> list:
    if POSTS_MARK not in feed:
        return []
    posts, _ = json.JSONDecoder().raw_decode(feed.split(POSTS_MARK, 1)[1])
    lines = []
    for post in posts:
        lines.append(f"- {post['author']}: {_line(post['content'])}")
        lines += [
            f"- {comment['author']}, answering {post['author']}: {_line(comment['content'])}"
            for comment in post["comments"]
        ]
    return lines


def shorten_old_feeds(agent) -> None:
    """Summarise every feed in the account's memory except the latest one."""
    # load() returns copies, so the records are changed where they are stored.
    records = agent.memory._chat_history_block.storage.memory_list
    feeds = [
        record for record in records
        if record["role_at_backend"] == "user" and FEED_MARK in record["message"]["content"]
    ]
    seen = {
        line for record in records
        if (record["message"]["content"] or "").startswith(SEEN_MARK)
        for line in record["message"]["content"].splitlines()
    }
    for record in feeds[:-1]:
        lines = [
            line for line in dict.fromkeys(_lines(record["message"]["content"]))
            if line not in seen
        ]
        seen.update(lines)
        record["message"]["content"] = "\n".join([SEEN_MARK, *(lines or ["- nothing new"])])


def limit_memory(agent_class) -> None:
    """Shorten an account's memory after each of its turns."""
    act = agent_class.perform_action_by_llm

    async def act_and_shorten(self):
        result = await act(self)
        shorten_old_feeds(self)
        return result

    agent_class.perform_action_by_llm = act_and_shorten
