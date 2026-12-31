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

    def run(resume=False, no_rounds=False, **changes):
        config.update(changes)
        logger = runner.PlatformActionLogger("reddit", str(tmp_path))

        async def simulate():
            result = await runner.run_reddit_simulation(config, str(tmp_path), logger, resume=resume, no_rounds=no_rounds)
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


def _posts(entries):
    return [(entry["round"], entry["agent_name"], entry["action_args"]["content"])
            for entry in entries if entry.get("action_type") == "CREATE_POST"]


def test_an_event_is_published_in_its_round_even_when_nobody_is_active(simulation):
    entries = simulation(event_config={
        "initial_posts": [{"content": "First post", "poster_agent_id": 0}],
        "scheduled_events": [{"round": 2, "poster_agent_id": 1, "content": "A rival cuts its price"}],
    }, time_config={
        "total_simulation_hours": 3, "minutes_per_round": 60, "agents_per_hour_min": 0,
        "agents_per_hour_max": 0,
    })

    assert _posts(entries) == [
        (0, "Anna Nowak", "First post"), (2, "Ewa Lis", "A rival cuts its price")]


def test_an_account_that_was_left_out_neither_posts_nor_acts(simulation):
    entries = simulation(agent_configs=[
        {"agent_id": 0, "entity_name": "Anna Nowak", "activity_level": 1.1,
         "active_hours": list(range(24)), "excluded": True},
        {"agent_id": 1, "entity_name": "Ewa Lis", "activity_level": 1.1,
         "active_hours": list(range(24))},
    ])

    assert _posts(entries) == []
    assert {entry["turns"] for entry in entries
            if entry.get("event_type") == "round_end" and entry["round"] > 0} == {1}


def test_everyone_is_asked_before_the_first_post_and_after_the_last_round(simulation, tmp_path):
    entries = simulation(poll={"platform": "reddit", "prompts": [
        {"agent_id": 0, "prompt": "Would you pay?"}, {"agent_id": 1, "prompt": "Would you pay?"}]})

    for moment in ("before", "after"):
        answers = json.loads((tmp_path / f"poll_{moment}.json").read_text())
        assert answers == {"0": "Lorem Ipsum", "1": "Lorem Ipsum"}
    # A question is not something that happened in the discussion.
    assert not any(entry.get("action_type") == "INTERVIEW" for entry in entries)


def test_one_failed_answer_does_not_cancel_the_others(runner):
    class Agent:
        def __init__(self, answer):
            self.answer = answer

        async def perform_interview(self, _prompt):
            if self.answer is None:
                raise RuntimeError("overloaded")
            return {"content": self.answer}

    agents = {0: Agent("Yes"), 1: Agent(None), 2: Agent("No")}

    class Env:
        async def _perform_interview_action(self, agent, prompt):
            return await agent.perform_interview(prompt)

    answers = asyncio.run(runner.ask_accounts(
        Env(), type("Graph", (), {"get_agent": staticmethod(agents.__getitem__)}),
        [{"agent_id": index, "prompt": "?"} for index in (0, 1, 2, 99)]))

    assert answers == {0: "Yes", 1: None, 2: "No", 99: None}  # 99 does not exist


@pytest.mark.parametrize("interviews", [[{"agent_id": [1], "prompt": "?"}], [{"prompt": "?"}], ["?"]])
def test_a_broken_command_is_refused_and_the_next_one_still_works(runner, tmp_path, interviews):
    handler = runner.ParallelIPCHandler(str(tmp_path), reddit_env=object(), reddit_agent_graph=object())
    replies = []
    handler.send_response = lambda _id, status, result=None, error=None: replies.append((status, bool(error)))
    handler.poll_command = lambda: {
        "command_id": "1", "command_type": "batch_interview", "args": {"interviews": interviews}}

    assert asyncio.run(handler.process_commands()) is True
    assert replies == [("failed", True)]


def test_a_feed_names_the_people_who_wrote_in_it(runner, tmp_path):
    import oasis_fixes
    from oasis.social_platform.platform_utils import PlatformUtils

    connection = sqlite3.connect(tmp_path / "feed.db")
    connection.executescript("""
        CREATE TABLE post (post_id, user_id, original_post_id, content, quote_content, num_reports);
        CREATE TABLE comment (comment_id, post_id, user_id, content, created_at, num_likes, num_dislikes);
        INSERT INTO post VALUES (1, 0, NULL, 'Is it worth it?', NULL, 0), (2, 1, 1, 'Is it worth it?', 'No', 0);
        INSERT INTO comment VALUES (1, 1, 1, 'Not for me', '', 0, 0);
    """)
    utilities = PlatformUtils(connection, connection.cursor(), None, None, True, "reddit")
    oasis_fixes.set_account_names({0: "Anna Nowak", 1: "Ewa Lis"})

    first, second = utilities._add_comments_to_posts([
        (1, 0, None, "Is it worth it?", None, "", 0, 0, 0),
        (2, 1, 1, "Is it worth it?", "No", "", 0, 0, 0)])

    assert first["author"] == "Anna Nowak"
    assert first["comments"][0]["author"] == "Ewa Lis"
    assert second["content"].startswith("Ewa Lis quoted a post from Anna Nowak.")


# ----- cost -----

def _feed(*posts):
    from account_memory import FEED_MARK, POSTS_MARK

    return f"Please act. {FEED_MARK} No groups.\n{POSTS_MARK}{json.dumps(list(posts), indent=4)}\npick one"


def _post(author, content, *comments):
    return {"post_id": 1, "author": author, "content": content, "score": 3,
            "comments": [{"author": name, "content": text} for name, text in comments]}


def test_old_feeds_shrink_to_what_was_new_in_them(runner):
    from types import SimpleNamespace

    from account_memory import shorten_old_feeds

    def record(role, content):
        return {"role_at_backend": role, "message": {"content": content}}

    first, last = _post("Anna Nowak", "Is it worth 49?"), _post("Ewa Lis", "No")
    grown = _post("Anna Nowak", "Is it worth 49?", ("Ewa Lis", "Not for me"))
    records = [record("system", "You are Piotr"), record("user", _feed(first)), record("assistant", "I like it"),
               record("user", _feed(grown)), record("user", _feed(last))]
    agent = SimpleNamespace(memory=SimpleNamespace(_chat_history_block=SimpleNamespace(
        storage=SimpleNamespace(memory_list=records))))

    shorten_old_feeds(agent)
    shorten_old_feeds(agent)  # a second pass changes nothing

    contents = [item["message"]["content"] for item in records]
    assert contents[1].splitlines()[1:] == ["- Anna Nowak: Is it worth 49?"]
    assert contents[3].splitlines()[1:] == ["- Ewa Lis, answering Anna Nowak: Not for me"]
    assert contents[0] == "You are Piotr" and contents[2] == "I like it"
    assert contents[4] == _feed(last)


def test_a_real_account_remembers_only_its_latest_feed_in_full(simulation, runner, monkeypatch):
    import account_memory

    sizes = []
    shorten = account_memory.shorten_old_feeds

    def watch(agent):
        shorten(agent)
        contents = [r["message"]["content"] for r in agent.memory._chat_history_block.storage.memory_list]
        sizes.append((sum(account_memory.POSTS_MARK in c for c in contents),
                      sum(c.startswith(account_memory.SEEN_MARK) for c in contents)))

    monkeypatch.setattr(account_memory, "shorten_old_feeds", watch)
    simulation()

    assert sizes[-1] == (1, 1)  # two rounds: one summary, one full feed


def test_the_discussion_stops_after_the_round_that_reaches_the_limit(simulation, tmp_path):
    import token_log

    (tmp_path / "token_usage.jsonl").write_text(json.dumps({"step": "graph", "model": "m", "input": 90, "output": 10}))
    token_log.first_byte = 0
    entries = simulation(token_limit=100)

    ends = [entry for entry in entries if entry.get("event_type") == "simulation_end"]
    assert max(entry["round"] for entry in entries if "round" in entry) == 0
    assert ends[0]["token_limit_reached"] is True


def test_earlier_runs_do_not_count_towards_the_limit(simulation, tmp_path):
    import token_log

    line = json.dumps({"step": "graph", "model": "m", "input": 90, "output": 10}) + "\n"
    (tmp_path / "token_usage.jsonl").write_text(line)
    token_log.first_byte = len(line)
    entries = simulation(token_limit=100)

    assert max(entry["round"] for entry in entries if "round" in entry) == 2
    assert "token_limit_reached" not in entries[-1]


# ----- resuming -----

LONGER = {"total_simulation_hours": 4, "minutes_per_round": 60, "agents_per_hour_min": 2,
          "agents_per_hour_max": 2, "peak_hours": [], "off_peak_hours": []}


def test_an_interrupted_discussion_goes_on_with_its_posts_and_memories(simulation, runner, tmp_path, monkeypatch):
    import checkpoint

    simulation(poll={"platform": "reddit", "prompts": [{"agent_id": 0, "prompt": "Would you pay?"}]})
    before = json.loads((tmp_path / "checkpoint_reddit.json").read_text())
    restored = {}
    restore = checkpoint.restore

    def watch(env, saved):
        restore(env, saved)
        restored.update({agent_id: len(agent.memory._chat_history_block.storage.memory_list)
                         for agent_id, agent in env.agent_graph.get_agents()})

    monkeypatch.setattr(checkpoint, "restore", watch)
    entries = simulation(resume=True, time_config=LONGER)

    rounds = [entry["round"] for entry in entries if entry.get("event_type") == "round_start"]
    assert rounds == [0, 1, 2, 3, 4]
    assert [content for _, _, content in _posts(entries)] == ["First post", "Second post"]
    assert before["round"] == 2
    assert restored == {int(key): len(value) for key, value in before["memories"].items()}
    with sqlite3.connect(tmp_path / "reddit_simulation.db") as database:
        assert database.execute("SELECT count(*) FROM post").fetchone() == (2,)
        assert database.execute("SELECT count(*) FROM user").fetchone() == (2,)


def test_only_the_latest_copy_of_the_database_is_kept(simulation, tmp_path):
    simulation()

    assert [path.name for path in tmp_path.glob("checkpoint_reddit_*.db")] == ["checkpoint_reddit_2.db"]


def test_a_platform_that_finished_no_round_starts_again(simulation, tmp_path):
    entries = simulation(resume=True)

    assert [entry["round"] for entry in entries if entry.get("event_type") == "round_start"] == [0, 1, 2]


POLL = {"platform": "reddit", "prompts": [{"agent_id": 0, "prompt": "Would you pay?"}]}


def test_people_are_invited_back_without_new_rounds_or_answers(simulation, tmp_path):
    simulation(poll=POLL)
    (tmp_path / "poll_after.json").write_text('{"0": "My own answer"}')
    entries = simulation(resume=True, no_rounds=True, time_config=LONGER)

    assert max(entry["round"] for entry in entries if "round" in entry) == 2
    assert "My own answer" in (tmp_path / "poll_after.json").read_text()


def test_earlier_answers_are_kept_when_people_are_invited_back(simulation, tmp_path):
    simulation(poll=POLL)

    def answers():
        with sqlite3.connect(tmp_path / "reddit_simulation.db") as database:
            return database.execute("SELECT count(*) FROM trace WHERE action = 'interview'").fetchone()

    assert answers() == (2,)  # before and after
    simulation(resume=True, no_rounds=True)

    assert answers() == (2,)


def test_everyone_is_asked_again_after_more_rounds(simulation, tmp_path):
    simulation(poll=POLL)
    (tmp_path / "poll_after.json").write_text('{"0": "Halfway"}')
    simulation(resume=True, time_config=LONGER)

    assert "Halfway" not in (tmp_path / "poll_after.json").read_text()


def test_twitter_recommendations_keep_the_earlier_posts(runner, tmp_path):
    from types import SimpleNamespace

    import checkpoint
    from oasis.social_platform import recsys

    recsys.reset_globals()
    recsys.t_items.update({1: "First", 2: "Second"})
    recsys.u_items.update({0: 3})
    recsys.date_score.extend([0.5, 0.4])
    recsys.user_previous_post_all.update({0: ["First", "Second"]})
    recsys.user_previous_post.update({0: "Second"})
    recsys.user_profiles.append("Runs a salon")
    env = SimpleNamespace(
        platform=SimpleNamespace(db=sqlite3.connect(":memory:"), sandbox_clock=SimpleNamespace(time_step=4)),
        agent_graph=SimpleNamespace(get_agents=lambda: []))
    checkpoint.save(str(tmp_path), "twitter", env, None, round=2, last_rowid=0, total_actions=0)
    before = [dict(recsys.t_items), dict(recsys.u_items), list(recsys.date_score),
              dict(recsys.user_previous_post_all), dict(recsys.user_previous_post), list(recsys.user_profiles)]
    recsys.reset_globals()
    try:
        checkpoint.restore(env, checkpoint.load(str(tmp_path), "twitter", str(tmp_path / "live.db")))

        assert before == [recsys.t_items, recsys.u_items, recsys.date_score,
                          recsys.user_previous_post_all, recsys.user_previous_post, recsys.user_profiles]
    finally:
        recsys.reset_globals()


def test_a_report_does_not_use_up_the_limit_of_the_discussion(runner, tmp_path, monkeypatch):
    import token_log

    monkeypatch.setattr(token_log, "first_byte", 0)
    (tmp_path / "token_usage.jsonl").write_text("".join(
        json.dumps({"step": step, "model": "m", "input": 60, "output": 0}) + "\n"
        for step in ("discussion", "report", "questions", "comparison")))

    assert not token_log.limit_reached(100, str(tmp_path))
    assert token_log.limit_reached(60, str(tmp_path))


def test_people_who_know_each_other_follow_each_other_from_the_start(simulation, tmp_path):
    entries = simulation(relationships=[{"accounts": [0, 1], "fact": "Ewa buys from Anna"}])

    with sqlite3.connect(tmp_path / "reddit_simulation.db") as database:
        assert sorted(database.execute("SELECT follower_id, followee_id FROM follow")) == [(0, 1), (1, 0)]
        assert set(database.execute("SELECT num_followers, num_followings FROM user")) == {(1, 1)}
    assert not any(entry.get("action_type") == "FOLLOW" for entry in entries)
