from types import SimpleNamespace

import pytest

from app.services.graph_builder import GraphBuilderService
from app.services.oasis_profile_generator import OasisProfileGenerator
from app.services.zep_entity_reader import EntityNode, ZepEntityReader
from app.services.zep_tools import ZepToolsService


def node(uuid, name, label, summary=""):
    return SimpleNamespace(
        uuid=uuid, name=name, labels=["Entity", label], summary=summary,
        attributes={}, created_at=None,
    )


def edge(uuid, name, source, target):
    return SimpleNamespace(
        uuid=uuid, name=name, fact=f"{source} {name} {target}",
        source_node_uuid=source, target_node_uuid=target, attributes={},
        created_at=None, valid_at=None, invalid_at=None, expired_at=None,
        episodes=["episode"],
    )


NODES = [
    node("alice", "Alice", "Person", "Engineer"),
    node("acme", "Acme", "Company"),
    node("product", "Product", "Product"),
]
EDGES = [
    edge("in", "WORKS_AT", "alice", "acme"),
    edge("out", "BUILDS", "acme", "product"),
    edge("other", "LOCATED_IN", "elsewhere", "paris"),
]


class FakeStore:
    def get_episode_sources(self, _graph_id):
        return {"episode": "MiroFish source document chunk"}

    def __init__(self):
        self.calls = []

    def get_nodes(self, graph_id):
        return NODES

    def get_edges(self, graph_id):
        return EDGES

    def get_node(self, graph_id, node_uuid):
        return next((item for item in NODES if item.uuid == node_uuid), None)

    def search(self, graph_id, query, *, limit, scope):
        self.calls.append((graph_id, query, limit, scope))
        return SimpleNamespace(
            edges=EDGES[:2] if scope == "edges" else [],
            nodes=NODES[:2] if scope == "nodes" else [],
        )

    def set_ontology(self, graph_id, ontology):
        self.calls.append(("ontology", graph_id, ontology))

    def add_texts(self, graph_id, texts, *, language_instruction, progress_callback, **_kwargs):
        assert language_instruction
        self.calls.append(("texts", graph_id, texts))
        progress_callback(len(texts), len(texts))


def service(cls, **attributes):
    instance = object.__new__(cls)
    instance.store = FakeStore()
    for name, value in attributes.items():
        setattr(instance, name, value)
    return instance


def test_entity_context_includes_incoming_and_outgoing_edges():
    entity = service(ZepEntityReader).get_entity_with_context("graph", "acme")

    assert {(item["edge_name"], item["direction"]) for item in entity.related_edges} == {
        ("WORKS_AT", "incoming"), ("BUILDS", "outgoing"),
    }
    assert {item["name"] for item in entity.related_nodes} == {"Alice", "Product"}


def test_missing_entity_is_none():
    assert service(ZepEntityReader).get_entity_with_context("graph", "nobody") is None
    assert service(ZepToolsService).get_node_detail("graph", "nobody") is None


def test_storage_failure_is_not_reported_as_missing_data():
    def fail(*_args, **_kwargs):
        raise ConnectionError("database is down")

    reader = service(ZepEntityReader)
    tools = service(ZepToolsService)
    for instance in (reader, tools):
        instance.store = SimpleNamespace(
            get_node=fail, get_nodes=fail, get_edges=fail, search=fail
        )

    for call in (
        lambda: reader.get_entity_with_context("graph", "acme"),
        lambda: tools.get_node_detail("graph", "acme"),
        lambda: tools.get_node_edges("graph", "acme"),
        lambda: tools.search_graph("graph", "query"),
    ):
        with pytest.raises(ConnectionError):
            call()


def test_report_search_returns_facts_and_node_summaries():
    tools = service(ZepToolsService)

    edges = tools.search_graph("graph", "who works where", limit=7)
    nodes = tools.search_graph("graph", "who works where", scope="nodes")

    assert edges.facts == [
        "[document] alice WORKS_AT acme", "[document] acme BUILDS product"]
    assert edges.edges[0]["uuid"] == "in"
    assert nodes.facts == ["[Alice]: Engineer"]
    assert [item["name"] for item in nodes.nodes] == ["Alice", "Acme"]
    assert tools.store.calls[0] == ("graph", "who works where", 7, "edges")


def test_profile_search_collects_facts_and_related_entities():
    generator = object.__new__(OasisProfileGenerator)
    generator.graph_id = "graph"
    generator.graph_store = FakeStore()
    entity = EntityNode(
        uuid="alice", name="Alice", labels=["Person"], summary="", attributes={}
    )

    results = generator._search_graph_for_entity(entity)

    assert results["facts"] == ["alice WORKS_AT acme", "acme BUILDS product"]
    assert results["node_summaries"] == ["Engineer", "相关实体: Acme"]
    assert {call[3] for call in generator.graph_store.calls} == {"edges", "nodes"}


def test_builder_shares_the_id_before_creating_the_graph():
    builder = service(GraphBuilderService)
    shared = []

    graph_id = builder.create_graph(
        {"entity_types": []},
        graph_id_callback=lambda value: shared.append((value, list(builder.store.calls))),
    )

    assert shared == [(graph_id, [])]
    assert builder.store.calls == [("ontology", graph_id, {"entity_types": []})]


def test_builder_reports_progress_and_rejects_empty_documents():
    builder = service(GraphBuilderService)
    progress = []

    builder.add_chunks("graph", ["one", "two"], lambda _msg, ratio: progress.append(ratio))

    assert builder.store.calls == [("texts", "graph", ["one", "two"])]
    assert progress == [0, 1]
    with pytest.raises(ValueError):
        builder.add_chunks("graph", [])


def test_graph_data_lists_named_edges():
    data = service(GraphBuilderService).get_graph_data("graph")

    assert (data["node_count"], data["edge_count"]) == (3, 3)
    assert data["edges"][0]["source_node_name"] == "Alice"
    assert data["edges"][0]["episodes"] == ["episode"]
