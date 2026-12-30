"""Runs the real simulator offline, with a scripted language model."""

import asyncio
import json
import sqlite3
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parents[1] / "scripts"


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import run_parallel_simulation

    monkeypatch.setattr(run_parallel_simulation, "_shutdown_event", None)
    return run_parallel_simulation


@pytest.fixture
def simulation(runner, monkeypatch, tmp_path):
    """Two Reddit accounts; the first one publishes both opening posts."""
    from camel.models import ModelFactory
    from camel.types import ModelPlatformType, ModelType

    model = ModelFactory.create(ModelPlatformType.OPENAI, ModelType.STUB, api_key="unused")
    monkeypatch.setattr(runner, "create_model", lambda *_args, **_kwargs: model)
    (tmp_path / "reddit_profiles.json").write_text(json.dumps([
        {
            "user_id": index, "username": f"user_{index}", "name": name, "bio": name,
            "persona": f"{name} runs a salon.", "age": 40, "gender": "female",
            "mbti": "ISTJ", "country": "Poland",
        }
        for index, name in enumerate(["Anna Nowak", "Ewa Lis"])
    ]))
    config = {
        "time_config": {
            "total_simulation_hours": 2, "minutes_per_round": 60,
            "agents_per_hour_min": 2, "agents_per_hour_max": 2, "peak_hours": [], "off_peak_hours": [],
        },
        "agent_configs": [
            {"agent_id": index, "entity_name": name, "activity_level": 1.1,
             "active_hours": list(range(24))}
            for index, name in enumerate(["Anna Nowak", "Ewa Lis"])
        ],
        "event_config": {"initial_posts": [
            {"content": "First post", "poster_agent_id": 0},
            {"content": "Second post", "poster_agent_id": 0},
        ]},
    }

    def run():
        logger = runner.PlatformActionLogger("reddit", str(tmp_path))

        async def simulate():
            result = await runner.run_reddit_simulation(config, str(tmp_path), logger)
            await result.env.close()

        asyncio.run(simulate())
        lines = (tmp_path / "reddit" / "actions.jsonl").read_text("utf-8").splitlines()
        return [json.loads(line) for line in lines]

    return run


def test_opening_posts_are_logged_once(simulation):
    posts = [entry for entry in simulation() if entry.get("action_type") == "CREATE_POST"]

    assert [(post["round"], post["action_args"]["content"]) for post in posts] == [
        (0, "First post"), (0, "Second post"),
    ]


def test_the_discussion_starts_in_the_morning(simulation):
    hours = [entry["simulated_hour"] for entry in simulation()
             if entry.get("event_type") == "round_start" and entry["round"] > 0]

    assert hours == [10, 11]


def test_turns_without_an_action_are_counted(simulation):
    # The scripted model answers with plain text and never calls a tool.
    rounds = [entry for entry in simulation()
              if entry.get("event_type") == "round_end" and entry["round"] > 0]

    assert [(r["turns"], r["failed_turns"], r["idle_turns"]) for r in rounds] == [
        (2, 0, 2), (2, 0, 2),
    ]


def test_failed_model_calls_are_counted_with_their_reason(runner):
    from simulation_turns import TurnCounter

    class Agent:
        async def perform_action_by_llm(self):
            return RuntimeError("credit balance is too low")

    class Graph:
        agent = Agent()

        def get_agents(self):
            return [(0, self.agent)]

    graph = Graph()
    counter = TurnCounter(graph)
    asyncio.run(graph.agent.perform_action_by_llm())

    assert counter.take() == {
        "turns": 1, "failed_turns": 1, "idle_turns": 0,
        "last_error": "credit balance is too low",
    }
    assert counter.take()["turns"] == 0


def test_midnight_passes_during_a_longer_discussion(runner):
    from simulation_turns import simulated_time

    config = {"minutes_per_round": 60}
    assert simulated_time(config, 0) == (1, 10)
    assert simulated_time(config, 14) == (2, 0)
    assert simulated_time({"minutes_per_round": 30, "start_hour": 20}, 9) == (2, 0)


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "reddit_simulation.db"
    connection = sqlite3.connect(path)
    connection.executescript("""
        CREATE TABLE user (user_id INTEGER, agent_id INTEGER, name TEXT, user_name TEXT);
        CREATE TABLE post (post_id INTEGER, user_id INTEGER, content TEXT,
                           original_post_id INTEGER, quote_content TEXT);
        CREATE TABLE comment (comment_id INTEGER, post_id INTEGER, user_id INTEGER, content TEXT);
        CREATE TABLE trace (user_id INTEGER, created_at TEXT, action TEXT, info TEXT);
        INSERT INTO user VALUES (0, 0, 'Anna', 'anna'), (1, 1, 'Ewa', 'ewa');
        INSERT INTO post VALUES (7, 0, 'New price: 49', NULL, NULL);
        INSERT INTO comment VALUES (3, 7, 1, 'Too much');
    """)
    connection.execute("INSERT INTO trace VALUES (1, '', 'create_comment', ?)",
                       (json.dumps({"content": "Too much", "comment_id": 3}),))
    connection.execute("INSERT INTO trace VALUES (1, '', 'mute', ?)", (json.dumps({"mutee_id": 0}),))
    connection.commit()
    connection.close()
    return str(path)


def test_a_comment_keeps_the_post_it_answers(runner, database):
    actions, _ = runner.fetch_new_actions_from_db(database, 0, {0: "Anna", 1: "Ewa"})

    assert actions[0]["action_args"] == {
        "content": "Too much", "comment_id": 3, "post_id": 7,
        "post_content": "New price: 49", "post_author_name": "Anna",
    }


def test_muting_names_the_muted_account(runner, database):
    actions, _ = runner.fetch_new_actions_from_db(database, 0, {0: "Anna", 1: "Ewa"})

    assert actions[1]["action_args"]["target_user_name"] == "Anna"


def test_a_feed_that_starts_with_a_quote_is_shown(runner, tmp_path):
    import oasis
    from oasis import ActionType, AgentGraph, ManualAction, SocialAgent, UserInfo
    from camel.models import ModelFactory
    from camel.types import ModelPlatformType, ModelType

    model = ModelFactory.create(ModelPlatformType.OPENAI, ModelType.STUB, api_key="unused")
    graph = AgentGraph()
    agents = [
        SocialAgent(agent_id=index, user_info=UserInfo(
            user_name=f"u{index}", name=f"U{index}", description="", profile=None,
            recsys_type="reddit"), agent_graph=graph, model=model)
        for index in range(2)
    ]
    for agent in agents:
        graph.add_agent(agent)

    async def feed():
        env = oasis.make(agent_graph=graph, platform=oasis.DefaultPlatformType.REDDIT,
                         database_path=str(tmp_path / "feed.db"))
        await env.reset()
        await env.step({agents[0]: ManualAction(
            action_type=ActionType.CREATE_POST, action_args={"content": "Original"})})
        await env.step({agents[1]: ManualAction(
            action_type=ActionType.QUOTE_POST,
            action_args={"post_id": 1, "quote_content": "I doubt it"})})
        rows = env.platform.db_cursor.execute(
            "SELECT post_id, user_id, original_post_id, content, quote_content, created_at,"
            " num_likes, num_dislikes, num_shares FROM post WHERE post_id = 2").fetchall()
        posts = env.platform.pl_utils._add_comments_to_posts(rows)
        await env.close()
        return posts

    posts = asyncio.run(feed())
    assert len(posts) == 1
    assert "I doubt it" in posts[0]["content"]


def test_an_interview_asks_for_an_answer_instead_of_an_action(runner):
    from oasis import SocialAgent, UserInfo
    from camel.models import ModelFactory
    from camel.types import ModelPlatformType, ModelType

    model = ModelFactory.create(ModelPlatformType.OPENAI, ModelType.STUB, api_key="unused")
    agent = SocialAgent(agent_id=0, user_info=UserInfo(
        user_name="anna", name="Anna", description="", recsys_type="twitter",
        profile={"other_info": {"user_profile": "Runs a salon in Radom"}}), model=model)
    sent = []

    async def respond(openai_messages, num_tokens):
        sent.extend(openai_messages)
        raise RuntimeError("stop here")

    agent._aget_model_response = respond
    with pytest.raises(RuntimeError, match="stop here"):
        asyncio.run(agent.perform_interview("What do you pay today?"))

    text = "\n".join(str(message["content"]) for message in sent)
    assert "tool calling" not in text
    assert "choose some actions" not in text
    assert text.count("Runs a salon in Radom") == 1
    assert sent[-1]["content"] == "What do you pay today?"
