import json
import os
import threading

import pytest
from graphiti_core.errors import GroupIdValidationError
from graphiti_core.llm_client.anthropic_client import AnthropicClient
from graphiti_core.llm_client.openai_generic_client import OpenAIGenericClient

from app.services.ontology_generator import _to_pascal_case
from app.utils import graph_store as graph_store_module
from app.utils.graph_store import GraphNotFoundError, GraphStore
from graph_fakes import HashEmbedder, ScriptedLLM

ONTOLOGY = {
    "entity_types": [
        {
            "name": "Person",
            "description": "A named person.",
            # "summary" and "labels" are fields Graphiti keeps for itself.
            "attributes": [
                {"name": "role", "description": "Job"},
                {"name": "summary", "description": "Bio"},
                {"name": "labels", "description": "Tags"},
            ],
        },
        {"name": "Organization", "description": "A group.", "attributes": []},
    ],
    "edge_types": [
        {
            "name": "CRITICIZES",
            "description": "Public criticism.",
            "source_targets": [{"source": "Person", "target": "Organization"}],
            "attributes": [],
        }
    ],
}


def open_store(path, **llm_options):
    return GraphStore(
        path,
        llm=(ScriptedLLM(**llm_options), "scripted"),
        embedder=HashEmbedder(),
    )


# Closing the embedded database takes seconds, so tests share one store and use
# their own graph IDs.
@pytest.fixture(scope="module")
def store(tmp_path_factory):
    opened = open_store(tmp_path_factory.mktemp("graph"))
    yield opened
    opened.close()


def add(store, graph_id, *texts, **kwargs):
    store.add_texts(graph_id, list(texts), **{
        "source_description": "document",
        "language_instruction": "Please respond in English.",
        **kwargs,
    })


def test_stores_typed_entities_and_facts(store):
    store.set_ontology("t1-g1", ONTOLOGY)
    progress = []

    add(
        store,
        "t1-g1",
        *["Person:Anna CRITICIZES Organization:Council."] * 11,
        progress_callback=lambda done, total: progress.append((done, total)),
    )

    nodes = {node.name: node for node in store.get_nodes("t1-g1")}
    assert set(nodes) == {"Anna", "Council"}
    assert "Person" in nodes["Anna"].labels
    assert "Organization" in nodes["Council"].labels
    edges = store.get_edges("t1-g1")
    assert {edge.name for edge in edges} == {"CRITICIZES"}
    assert edges[0].source_node_uuid == nodes["Anna"].uuid
    assert progress == [(10, 11), (11, 11)]


def test_search_returns_edges_and_nodes_by_scope(store):
    store.set_ontology("t2-g1", ONTOLOGY)
    add(store, "t2-g1", "Person:Anna CRITICIZES Organization:Council.")

    facts = store.search("t2-g1", "who criticizes the council", limit=5, scope="edges")
    nodes = store.search("t2-g1", "Anna", limit=5, scope="nodes")

    assert [edge.fact for edge in facts.edges] == ["Anna criticizes Council"]
    assert "Anna" in [node.name for node in nodes.nodes]


def test_graphs_written_at_the_same_time_stay_separate(store):
    names = {"t3-g1": "Anna", "t3-g2": "Marek", "t3-g3": "Zofia"}
    for graph_id in names:
        store.set_ontology(graph_id, ONTOLOGY)
    errors = []

    def write(graph_id, name):
        try:
            for index in range(3):
                add(store, graph_id, f"Person:{name} CRITICIZES Organization:Org{index}.")
        except Exception as error:
            errors.append(error)

    threads = [
        threading.Thread(target=write, args=item) for item in names.items()
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    for graph_id, name in names.items():
        assert {node.name for node in store.get_nodes(graph_id)} == {
            name, "Org0", "Org1", "Org2",
        }


def test_graph_and_ontology_survive_a_restart(tmp_path):
    first = open_store(tmp_path)
    first.set_ontology("g1", ONTOLOGY)
    add(first, "g1", "Person:Anna CRITICIZES Organization:Council.")
    first.close()

    second = open_store(tmp_path)
    try:
        add(second, "g1", "Person:Marek CRITICIZES Organization:Council.")
        labels = {node.name: node.labels for node in second.get_nodes("g1")}
        assert set(labels) == {"Anna", "Marek", "Council"}
        assert "Person" in labels["Marek"]
    finally:
        second.close()


def test_language_instruction_reaches_extraction(tmp_path):
    store = open_store(tmp_path)
    try:
        store.set_ontology("g1", ONTOLOGY)
        add(
            store, "g1", "Person:Anna CRITICIZES Organization:Council.",
            language_instruction="Odpowiadaj po polsku.",
        )
        prompts = store._runtime.client.prompts
        # Everything that writes text; dates and duplicates have no language.
        for purpose in (
            "long-term memory",
            "fact attribute extraction",
            "entity attribute extraction",
            "entity summaries",
        ):
            matching = [prompt for prompt in prompts if purpose in prompt[:200]]
            assert matching, purpose
            assert all("Odpowiadaj po polsku." in prompt for prompt in matching)
    finally:
        store.close()


def test_failed_extraction_is_raised(tmp_path):
    store = open_store(tmp_path, fail_on="Broken")
    try:
        store.set_ontology("g1", ONTOLOGY)
        with pytest.raises(RuntimeError, match="extraction failed"):
            add(store, "g1", "Person:Broken CRITICIZES Organization:Council.")
    finally:
        store.close()


def test_missing_graph_and_missing_node(store):
    store.set_ontology("t6-g1", ONTOLOGY)

    assert store.get_nodes("t6-g1") == []
    assert store.get_node("t6-g1", "no-such-node") is None
    for call in (
        lambda: store.get_nodes("absent"),
        lambda: store.search("absent", "query"),
        lambda: add(store, "absent", "text"),
        lambda: store.delete_graph("absent"),
    ):
        with pytest.raises(GraphNotFoundError):
            call()


def test_deleted_graph_is_gone_and_others_stay(store):
    for graph_id in ("t7-g1", "t7-g2"):
        store.set_ontology(graph_id, ONTOLOGY)
        add(store, graph_id, "Person:Anna CRITICIZES Organization:Council.")

    store.delete_graph("t7-g1")

    with pytest.raises(GraphNotFoundError):
        store.get_nodes("t7-g1")
    assert len(store.get_nodes("t7-g2")) == 2
    store.set_ontology("t7-g1", ONTOLOGY)
    assert store.get_nodes("t7-g1") == []


def test_graph_id_cannot_leave_the_data_directory(store):
    with pytest.raises(GroupIdValidationError):
        store.get_nodes("../../etc/passwd")


@pytest.mark.parametrize(
    ("base_url", "llm_model", "graph_model", "client_type", "model"),
    [
        ("https://api.anthropic.com/v1/", "claude-opus-5-6", None,
         AnthropicClient, "claude-haiku-5-5"),
        ("https://api.anthropic.com/v1/", "claude-opus-5-6", "claude-sonnet-5",
         AnthropicClient, "claude-sonnet-5"),
        ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus", None,
         OpenAIGenericClient, "qwen-plus"),
    ],
)
def test_extraction_model_follows_the_provider(
    monkeypatch, base_url, llm_model, graph_model, client_type, model
):
    monkeypatch.setattr(graph_store_module.Config, "LLM_API_KEY", "key")
    monkeypatch.setattr(graph_store_module.Config, "LLM_BASE_URL", base_url)
    monkeypatch.setattr(graph_store_module.Config, "LLM_MODEL_NAME", llm_model)
    monkeypatch.setattr(
        graph_store_module.Config, "GRAPH_LLM_MODEL_NAME", graph_model
    )

    client, selected = graph_store_module._build_llm()

    assert isinstance(client, client_type)
    assert selected == model


def test_automatic_saves_are_off_so_explicit_saves_cannot_collide(store):
    store.set_ontology("saves", ONTOLOGY)
    store.get_nodes("saves")

    assert store._db.client._sync_client.config_get("save") == {"save": ""}


def test_failed_index_build_is_retried(store, monkeypatch):
    store.set_ontology("indices", ONTOLOGY)
    build = graph_store_module.FalkorDriver.build_indices_and_constraints

    async def fail(_self, *_args, **_kwargs):
        raise ConnectionError("transient")

    monkeypatch.setattr(
        graph_store_module.FalkorDriver, "build_indices_and_constraints", fail
    )
    with pytest.raises(ConnectionError):
        store.get_nodes("indices")

    monkeypatch.setattr(
        graph_store_module.FalkorDriver, "build_indices_and_constraints", build
    )
    assert store.get_nodes("indices") == []


def test_registration_of_a_dead_server_is_discarded(tmp_path):
    settings = tmp_path / "graphs.db.settings"
    pidfile = tmp_path / "redis.pid"
    # A living process has the ID the dead server had.
    pidfile.write_text(str(os.getpid()))
    settings.write_text(json.dumps({
        "pidfile": str(pidfile),
        "unixsocket": str(tmp_path / "gone.socket"),
        "dbdir": str(tmp_path),
        "dbfilename": "graphs.db",
    }))
    store = open_store(tmp_path)
    try:
        store.set_ontology("g1", ONTOLOGY)
        assert store.get_nodes("g1") == []
    finally:
        store.close()


@pytest.mark.parametrize("name", ["_hidden", "__", "model_config", "model_dump", "copy"])
def test_unusual_attribute_names_are_accepted(name):
    arguments = graph_store_module._ontology_arguments(
        {"entity_types": [{"name": "Person", "attributes": [name]}]}
    )
    assert len(arguments["entity_types"]["Person"].model_fields) == 1


def test_entity_type_names_never_start_with_a_digit():
    assert _to_pascal_case("5g provider") == "Type5gProvider"


def test_a_copied_graph_grows_without_changing_the_original(store):
    store.set_ontology("copy-seed", ONTOLOGY)
    add(store, "copy-seed", "Person:Anna CRITICIZES Organization:Council.")

    store.copy_graph("copy-seed", "copy-run")
    add(store, "copy-run", "Person:Ewa CRITICIZES Organization:Council.")

    assert {node.name for node in store.get_nodes("copy-seed")} == {"Anna", "Council"}
    assert {node.name for node in store.get_nodes("copy-run")} == {"Anna", "Ewa", "Council"}
    assert len(store.search("copy-run", "Anna").edges) > 0


def test_copying_again_starts_from_the_original(store):
    store.set_ontology("again-seed", ONTOLOGY)
    add(store, "again-seed", "Person:Anna CRITICIZES Organization:Council.")
    store.copy_graph("again-seed", "again-run")
    add(store, "again-run", "Person:Ewa CRITICIZES Organization:Council.")

    store.copy_graph("again-seed", "again-run")

    assert {node.name for node in store.get_nodes("again-run")} == {"Anna", "Council"}


def test_copying_needs_an_existing_graph(store):
    with pytest.raises(GraphNotFoundError):
        store.copy_graph("missing", "missing-run")
    with pytest.raises(GraphNotFoundError):
        store.get_nodes("missing-run")


def test_a_fact_leads_to_the_texts_it_came_from(store):
    store.set_ontology("source-seed", ONTOLOGY)
    add(store, "source-seed", "Person:Anna CRITICIZES Organization:Council.")
    store.copy_graph("source-seed", "source-run")
    add(store, "source-run", "Person:Ewa CRITICIZES Organization:Council.",
        source_description="reddit simulation activity")

    sources = store.get_episode_sources("source-run")
    origins = {
        edge.fact: {sources[episode] for episode in edge.episodes}
        for edge in store.get_edges("source-run")
    }

    assert sorted(map(sorted, origins.values())) == [["document"], ["reddit simulation activity"]]
