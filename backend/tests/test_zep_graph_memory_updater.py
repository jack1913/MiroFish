from types import SimpleNamespace
import threading
from queue import Queue

import pytest

from app.services import zep_graph_memory_updater as updater_module
from app.services.zep_graph_memory_updater import (
    AgentActivity,
    ZepGraphMemoryManager,
    ZepGraphMemoryUpdater,
)


def _activity(index=1, content="hello"):
    return AgentActivity(
        platform="twitter",
        agent_id=index,
        agent_name=f"Agent {index}",
        action_type="CREATE_POST",
        action_args={"content": content},
        round_num=index,
        timestamp="2026-07-22T12:00:00+08:00",
    )


def _updater(monkeypatch, add_texts, simulation_id="sim-1"):
    store = SimpleNamespace(add_texts=add_texts)
    monkeypatch.setattr(updater_module, "get_graph_store", lambda: store)
    return ZepGraphMemoryUpdater("graph-1", simulation_id=simulation_id)


def _record(writes):
    return lambda graph_id, texts, **kwargs: writes.append(
        {"graph_id": graph_id, "texts": texts, **kwargs}
    )


def test_stop_drains_an_immediately_queued_tail_activity(monkeypatch):
    writes = []
    updater = _updater(monkeypatch, _record(writes))

    updater.start()
    updater.add_activity(_activity())
    updater.stop()

    assert len(writes) == 1
    assert updater.get_stats()["items_sent"] == 1
    assert updater.get_stats()["queue_size"] == 0


def test_network_write_happens_outside_the_buffer_lock(monkeypatch):
    lock_was_available = []
    updater = None

    def add(*_args, **_kwargs):
        acquired = updater._buffer_lock.acquire(blocking=False)
        lock_was_available.append(acquired)
        if acquired:
            updater._buffer_lock.release()

    updater = _updater(monkeypatch, add)
    updater.start()
    for index in range(updater.BATCH_SIZE):
        updater.add_activity(_activity(index))
    updater.stop()

    assert lock_was_available == [True]


def test_activity_text_has_source_time_and_a_safe_size(monkeypatch):
    writes = []
    updater = _updater(monkeypatch, _record(writes))

    updater._send_batch_activities([_activity(content="x" * 20_000)], "twitter")

    assert len(writes) == 1
    write = writes[0]
    assert write["graph_id"] == "graph-1"
    assert len(write["texts"][0]) <= updater.MAX_EPISODE_CHARS
    assert write["reference_time"].isoformat() == "2026-07-22T12:00:00+08:00"
    assert write["source_description"] == "MiroFish twitter simulation activity"


def test_failed_write_is_reported_by_stop(monkeypatch):
    def add(*_args, **_kwargs):
        raise RuntimeError("write failed")

    updater = _updater(monkeypatch, add)
    updater.start()
    updater.add_activity(_activity())

    with pytest.raises(RuntimeError, match="ingestion is incomplete"):
        updater.stop()

    assert updater.get_stats()["failed_count"] == 1


def test_failed_simulation_action_is_not_ingested(monkeypatch):
    updater = _updater(monkeypatch, _record([]))

    updater.add_activity_from_dict(
        {
            "agent_id": 1,
            "agent_name": "Agent",
            "action_type": "CREATE_POST",
            "action_args": {"content": "not actually posted"},
            "success": False,
        },
        "twitter",
    )

    assert updater.get_stats()["queue_size"] == 0
    assert updater.get_stats()["skipped_count"] == 1


def test_stop_cannot_finish_between_acceptance_check_and_enqueue(monkeypatch):
    writes = []
    updater = _updater(monkeypatch, _record(writes))

    put_entered = threading.Event()
    allow_put = threading.Event()

    class BlockingQueue(Queue):
        def put(self, item, block=True, timeout=None):
            put_entered.set()
            assert allow_put.wait(timeout=2)
            return super().put(item, block=block, timeout=timeout)

    updater._activity_queue = BlockingQueue()
    updater.start()
    producer = threading.Thread(target=updater.add_activity, args=(_activity(),))
    producer.start()
    assert put_entered.wait(timeout=1)

    stopper = threading.Thread(target=updater.stop)
    stopper.start()
    stopper.join(timeout=0.1)
    assert stopper.is_alive()

    allow_put.set()
    producer.join(timeout=2)
    stopper.join(timeout=2)

    assert not producer.is_alive()
    assert not stopper.is_alive()
    assert len(writes) == 1


def test_explicit_graph_destruction_can_discard_a_stopped_failed_updater():
    updater = SimpleNamespace(
        graph_id="graph-1",
        _running=False,
        _worker_thread=SimpleNamespace(is_alive=lambda: False),
    )
    ZepGraphMemoryManager._updaters["sim-failed"] = updater
    try:
        assert ZepGraphMemoryManager.discard_inactive_updater("sim-failed") is True
        assert "sim-failed" not in ZepGraphMemoryManager._updaters
    finally:
        ZepGraphMemoryManager._updaters.pop("sim-failed", None)


def test_flush_deadline_keeps_unattempted_platform_for_a_safe_retry(monkeypatch):
    now = [0.0]
    writes = []

    def add(*_args, **kwargs):
        writes.append(kwargs)
        now[0] = 2.0

    updater = _updater(monkeypatch, add)
    updater._platform_buffers["twitter"] = [_activity(1)]
    reddit_activity = _activity(2)
    reddit_activity.platform = "reddit"
    updater._platform_buffers["reddit"] = [reddit_activity]
    monkeypatch.setattr(updater_module.time, "time", lambda: now[0])

    with pytest.raises(TimeoutError, match="deadline"):
        updater._flush_remaining(deadline=1.0)

    assert updater._platform_buffers["twitter"] == []
    assert updater._platform_buffers["reddit"] == [reddit_activity]

    now[0] = 0.0
    updater._flush_remaining(deadline=1.0)
    assert updater._platform_buffers["reddit"] == []
    assert len(writes) == 2


def test_stop_waits_while_batches_finish_and_fails_when_they_do_not(monkeypatch):
    monkeypatch.setattr(updater_module, "GRAPH_INGESTION_STALL_TIMEOUT_SECONDS", 0.3)
    release = threading.Event()

    def add(*_args, **_kwargs):
        # Each batch is faster than the limit, all together are slower.
        release.wait(0.15)

    updater = _updater(monkeypatch, add)
    updater.BATCH_SIZE = 1
    updater.start()
    for index in range(4):
        updater.add_activity(_activity(index))
    updater.stop()
    assert updater.get_stats()["items_sent"] == 4

    stuck = _updater(monkeypatch, lambda *_args, **_kwargs: release.wait(5))
    stuck.BATCH_SIZE = 1
    stuck.start()
    stuck.add_activity(_activity())
    with pytest.raises(TimeoutError, match="no progress"):
        stuck.stop()
    release.set()
