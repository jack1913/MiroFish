"""Knowledge graph storage: Graphiti on an embedded FalkorDB.

This is the only module that knows Graphiti. Callers use plain synchronous
methods; Graphiti itself runs on one event loop in a background thread.
"""

from __future__ import annotations

import asyncio
import atexit
import json
import os
import socket
import threading
import time
from collections.abc import Callable, Coroutine
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, TypeVar
from urllib.parse import urlparse

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIMENSIONS = 384

# Graphiti reads both at import time.
os.environ["GRAPHITI_TELEMETRY_ENABLED"] = "false"
os.environ["EMBEDDING_DIM"] = str(EMBEDDING_DIMENSIONS)

from graphiti_core import Graphiti  # noqa: E402
from graphiti_core.cross_encoder.client import CrossEncoderClient  # noqa: E402
from graphiti_core.driver.falkordb_driver import FalkorDriver  # noqa: E402
from graphiti_core.edges import EntityEdge  # noqa: E402
from graphiti_core.embedder.client import EmbedderClient  # noqa: E402
from graphiti_core.errors import NodeNotFoundError  # noqa: E402
from graphiti_core.helpers import require_group_id  # noqa: E402
from graphiti_core.llm_client import (  # noqa: E402
    LLMPromptOverrides,
    LLMRuntime,
    LLMTransport,
)
from graphiti_core.llm_client.client import LLMClient as GraphLLMClient  # noqa: E402
from graphiti_core.llm_client.config import LLMConfig  # noqa: E402
from graphiti_core.llm_client.token_tracker import TokenUsageTracker  # noqa: E402
from graphiti_core.nodes import EntityNode, EpisodeType  # noqa: E402
from graphiti_core.prompts import extract_edges, extract_nodes  # noqa: E402
from graphiti_core.prompts.models import ChatPrompt, Message  # noqa: E402
from graphiti_core.search.search_config import SearchResults  # noqa: E402
from graphiti_core.utils.bulk_utils import RawEpisode  # noqa: E402
from pydantic import BaseModel, Field, create_model  # noqa: E402

from ..config import Config  # noqa: E402
from .logger import get_logger  # noqa: E402
from .ontology import (  # noqa: E402
    MAX_ONTOLOGY_TYPES,
    normalize_ontology_attributes,
    normalize_ontology_source_targets,
)
from .token_usage import record, record_response  # noqa: E402

logger = get_logger("mirofish.graph_store")

T = TypeVar("T")

# How long a simulation's remaining activity may make no progress on its way into
# the graph. One batch takes several LLM calls, and a long backlog many batches.
GRAPH_INGESTION_STALL_TIMEOUT_SECONDS = 900
# Texts extracted together. Larger batches are faster but report progress less
# often.
INGESTION_BATCH_SIZE = 10
LLM_MAX_RETRIES = 5
DEFAULT_CLAUDE_GRAPH_MODEL = "claude-haiku-5-5"

_RESERVED_ATTRIBUTES = frozenset(EntityNode.model_fields) | frozenset(
    EntityEdge.model_fields
)


class GraphNotFoundError(LookupError):
    """The graph was never created or has been deleted."""


class LocalEmbedder(EmbedderClient):
    """Multilingual sentence embeddings computed in this process."""

    def __init__(self) -> None:
        self._model: Any = None
        self._lock = threading.Lock()

    def _encode(self, texts: list[str]) -> list[list[float]]:
        with self._lock:
            if self._model is None:
                from huggingface_hub import snapshot_download
                from sentence_transformers import SentenceTransformer

                # Passing a path keeps sentence-transformers from querying the
                # Hub, and skips the other weight formats of the model.
                path = snapshot_download(
                    EMBEDDING_MODEL,
                    ignore_patterns=[
                        "*.bin", "*.h5", "*.ot", "*.msgpack", "onnx/*", "openvino/*"
                    ],
                )
                self._model = SentenceTransformer(path, device="cpu")
            return self._model.encode(texts, show_progress_bar=False).tolist()

    async def create(self, input_data: Any) -> list[float]:
        texts = [input_data] if isinstance(input_data, str) else list(input_data)
        return (await self.create_batch(texts))[0]

    async def create_batch(self, input_data_list: list[str]) -> list[list[float]]:
        if not input_data_list:
            return []
        return await asyncio.to_thread(self._encode, list(input_data_list))


class _UnusedReranker(CrossEncoderClient):
    """Searches rank with reciprocal rank fusion; Graphiti still needs a client."""

    async def rank(self, query: str, passages: list[str]) -> list[tuple[str, float]]:
        raise NotImplementedError("Cross-encoder reranking is not configured")


# The language of the write in progress. Graphiti applies its custom instructions
# to facts but not to summaries and attributes, so those prompts read it from
# here.
_write_instructions: ContextVar[str] = ContextVar("write_instructions")


def _with_language(
    builder: Callable[[dict[str, Any]], list[Message]],
) -> Callable[[dict[str, Any]], ChatPrompt]:
    def build(context: dict[str, Any]) -> ChatPrompt:
        system, user = builder(context)
        system.content = f"{system.content}\n\n{_write_instructions.get()}"
        return ChatPrompt.from_messages([system, user])

    return build


_PROMPT_OVERRIDES = LLMPromptOverrides(
    extract_nodes=LLMPromptOverrides.ExtractNodes(
        extract_attributes=_with_language(extract_nodes.extract_attributes),
        extract_summaries_batch=_with_language(extract_nodes.extract_summaries_batch),
        extract_entity_summaries_from_episodes=_with_language(
            extract_nodes.extract_entity_summaries_from_episodes
        ),
    ),
    extract_edges=LLMPromptOverrides.ExtractEdges(
        extract_attributes=_with_language(extract_edges.extract_attributes)
    ),
)


class _TokenRecorder(TokenUsageTracker):
    """Passes on what Graphiti counts, to the step the caller is working on."""

    def __init__(self, model: str) -> None:
        super().__init__()
        self._model = model

    def record(self, prompt_name: str | None, input_tokens: int, output_tokens: int) -> None:
        super().record(prompt_name, input_tokens, output_tokens)
        record(self._model, input_tokens, output_tokens)


def _count_generic_client(client: Any, model: str) -> None:
    """Graphiti's client for OpenAI-compatible providers does not count its tokens."""
    completions = client.client.chat.completions
    create = completions.create

    async def create_and_count(**kwargs: Any) -> Any:
        response = await create(**kwargs)
        record_response(model, response)
        return response

    completions.create = create_and_count


def _build_llm() -> tuple[GraphLLMClient, str]:
    if not Config.LLM_API_KEY:
        raise ValueError("LLM_API_KEY 未配置")

    if urlparse(Config.LLM_BASE_URL).hostname == "api.anthropic.com":
        from anthropic import AsyncAnthropic
        from graphiti_core.llm_client.anthropic_client import AnthropicClient

        model = Config.GRAPH_LLM_MODEL_NAME or DEFAULT_CLAUDE_GRAPH_MODEL
        client: GraphLLMClient = AnthropicClient(
            LLMConfig(api_key=Config.LLM_API_KEY, model=model),
            client=AsyncAnthropic(
                api_key=Config.LLM_API_KEY, max_retries=LLM_MAX_RETRIES
            ),
        )
        return client, model

    from graphiti_core.llm_client.openai_generic_client import OpenAIGenericClient

    model = Config.GRAPH_LLM_MODEL_NAME or Config.LLM_MODEL_NAME
    generic_client = OpenAIGenericClient(
        LLMConfig(
            api_key=Config.LLM_API_KEY,
            model=model,
            base_url=Config.LLM_BASE_URL,
        )
    )
    _count_generic_client(generic_client, model)
    return generic_client, model


def _type_model(name: str, definition: dict[str, Any]) -> type[BaseModel]:
    fields: dict[str, Any] = {}
    for attribute in normalize_ontology_attributes(definition.get("attributes", [])):
        # Pydantic rejects leading underscores and names of its own methods.
        field_name = attribute["name"].strip().lstrip("_") or "value"
        if field_name.lower() in _RESERVED_ATTRIBUTES or hasattr(
            BaseModel, field_name
        ):
            field_name = f"entity_{field_name}"
        fields[field_name] = (
            Optional[str],
            Field(default=None, description=attribute["description"]),
        )
    return create_model(
        name, __doc__=definition.get("description") or f"A {name}.", **fields
    )


def _ontology_arguments(ontology: dict[str, Any]) -> dict[str, Any]:
    entity_types = {
        definition["name"]: _type_model(definition["name"], definition)
        for definition in ontology.get("entity_types", [])[:MAX_ONTOLOGY_TYPES]
    }
    edge_types: dict[str, type[BaseModel]] = {}
    edge_type_map: dict[tuple[str, str], list[str]] = {}
    for definition in ontology.get("edge_types", [])[:MAX_ONTOLOGY_TYPES]:
        name = definition["name"]
        targets = normalize_ontology_source_targets(
            definition.get("source_targets", [])
        )
        if not targets:
            continue
        edge_types[name] = _type_model(name, definition)
        for pair in targets:
            edge_type_map.setdefault((pair["source"], pair["target"]), []).append(name)

    arguments: dict[str, Any] = {}
    if entity_types:
        arguments["entity_types"] = entity_types
    if edge_types:
        arguments["edge_types"] = edge_types
        arguments["edge_type_map"] = edge_type_map
    return arguments


class GraphStore:
    """Synchronous access to every knowledge graph in one data directory."""

    def __init__(
        self,
        data_dir: str | os.PathLike[str],
        *,
        llm: tuple[GraphLLMClient, str] | None = None,
        embedder: EmbedderClient | None = None,
    ) -> None:
        self._data_dir = Path(data_dir)
        self._ontology_dir = self._data_dir / "ontologies"
        self._ontology_dir.mkdir(parents=True, exist_ok=True)
        client, model = llm or _build_llm()
        client.token_tracker = _TokenRecorder(model)
        self._runtime = LLMRuntime(
            model=LLMTransport(client, models=[model]).model(model),
            prompt_overrides=_PROMPT_OVERRIDES,
        )
        self._embedder = embedder or LocalEmbedder()
        self._reranker = _UnusedReranker()
        self._graphs: dict[str, Graphiti] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._db: Any = None
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever, daemon=True, name="graph-store"
        )
        self._thread.start()

    # ----- plumbing -----

    def _run(self, coroutine: Coroutine[Any, Any, T]) -> T:
        return asyncio.run_coroutine_threadsafe(coroutine, self._loop).result()

    def _ontology_path(self, graph_id: str) -> Path:
        # Also keeps path separators out of the file name.
        return self._ontology_dir / f"{require_group_id(graph_id)}.json"

    def _require_graph(self, graph_id: str) -> None:
        if not self._ontology_path(graph_id).exists():
            raise GraphNotFoundError(f"Graph not found: {graph_id}")

    def _lock(self, graph_id: str) -> asyncio.Lock:
        return self._locks.setdefault(graph_id, asyncio.Lock())

    def _database(self) -> Any:
        if self._db is None:
            from redislite.async_falkordb_client import AsyncFalkorDB

            path = self._data_dir / "graphs.db"
            self._discard_stale_server(Path(f"{path}.settings"))
            # Every write is followed by an explicit SAVE, which fails while an
            # automatic background save is running. So turn those off.
            self._db = AsyncFalkorDB(
                dbfilename=str(path), serverconfig={"save": '""'}
            )
        return self._db

    @staticmethod
    def _discard_stale_server(settings_path: Path) -> None:
        """Forget a server that did not survive a killed process.

        The library recognizes its running server by process ID alone. After a
        crash another process can have that ID, and then nothing would answer.
        """
        if not settings_path.exists():
            return
        socket_path = json.loads(settings_path.read_text()).get("unixsocket") or ""
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(5)
            try:
                connection.connect(socket_path)
            except OSError:
                logger.warning("Discarding a stale graph database registration")
                settings_path.unlink()

    async def _graph(self, graph_id: str) -> Graphiti:
        # Graphiti rebinds a shared driver when the graph changes, so each graph
        # has its own instance. There is no await between the check and the
        # assignment, so two callers cannot create it twice.
        graph = self._graphs.get(graph_id)
        if graph is None:
            graph = Graphiti(
                graph_driver=FalkorDriver(
                    falkor_db=self._database(), database=graph_id
                ),
                embedder=self._embedder,
                cross_encoder=self._reranker,
                llm_runtime=self._runtime,
            )
            self._graphs[graph_id] = graph
        # The driver starts building its indices when it is created.
        init_task = graph.driver._init_task
        if init_task is not None:
            try:
                await init_task
            except Exception:
                # Build the indices again on the next call.
                if self._graphs.get(graph_id) is graph:
                    del self._graphs[graph_id]
                raise
        return graph

    # ----- graphs -----

    def set_ontology(self, graph_id: str, ontology: dict[str, Any]) -> None:
        """Create the graph if needed and store the ontology used for its writes."""

        _ontology_arguments(ontology)  # reject an unusable ontology now
        path = self._ontology_path(graph_id)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(ontology, ensure_ascii=False), encoding="utf-8"
        )
        temporary.replace(path)

    def delete_graph(self, graph_id: str) -> None:
        self._require_graph(graph_id)

        async def delete() -> None:
            async with self._lock(graph_id):
                database = self._database()
                if graph_id in await database.list_graphs():
                    await database.select_graph(graph_id).delete()
                    await database.client.execute_command("SAVE")
                self._graphs.pop(graph_id, None)

        self._run(delete())
        self._ontology_path(graph_id).unlink(missing_ok=True)

    def copy_graph(self, source_id: str, target_id: str) -> None:
        """Replace the target graph with a copy of the source graph."""

        self._require_graph(source_id)

        async def copy() -> None:
            async with self._lock(source_id), self._lock(target_id):
                database = self._database()
                graphs = await database.list_graphs()
                if target_id in graphs:
                    await database.select_graph(target_id).delete()
                self._graphs.pop(target_id, None)
                if source_id in graphs:
                    await database.select_graph(source_id).copy(target_id)
                    # Graphiti finds nothing under another graph's group ID.
                    target = database.select_graph(target_id)
                    for pattern in ("MATCH (item)", "MATCH ()-[item]->()"):
                        await target.query(
                            f"{pattern} SET item.group_id = $id", {"id": target_id}
                        )
                await database.client.execute_command("SAVE")

        target_path = self._ontology_path(target_id)
        self._run(copy())
        # The ontology file marks the graph as existing, so it comes last.
        target_path.write_bytes(self._ontology_path(source_id).read_bytes())

    # ----- writes -----

    def add_texts(
        self,
        graph_id: str,
        texts: list[str],
        *,
        source_description: str,
        language_instruction: str,
        reference_time: datetime | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> None:
        """Extract entities and facts from the texts and store them.

        ``language_instruction`` decides the language of facts and summaries;
        without one, Graphiti tends to write English whatever the source is.
        Returns once everything is stored on disk. Raises on the first batch
        that fails; earlier batches stay in the graph.
        """

        self._require_graph(graph_id)
        arguments = _ontology_arguments(
            json.loads(self._ontology_path(graph_id).read_text(encoding="utf-8"))
        )
        instructions = (
            f"{language_instruction} This applies to every fact and summary, "
            "whatever language the source text is in. Keep names of people, places "
            "and organizations as written, and keep relation types in English "
            "SCREAMING_SNAKE_CASE."
        )
        when = reference_time or datetime.now(timezone.utc)

        async def add(batch: list[str], offset: int) -> None:
            _write_instructions.set(instructions)
            async with self._lock(graph_id):
                graph = await self._graph(graph_id)
                await graph.add_episode_bulk(
                    [
                        RawEpisode(
                            name=f"{source_description} {offset + index + 1}",
                            content=text,
                            source_description=source_description,
                            source=EpisodeType.text,
                            reference_time=when,
                        )
                        for index, text in enumerate(batch)
                    ],
                    group_id=graph_id,
                    custom_extraction_instructions=instructions,
                    **arguments,
                )
                # Without this, a killed process loses everything since start.
                await self._database().client.execute_command("SAVE")

        for offset in range(0, len(texts), INGESTION_BATCH_SIZE):
            batch = texts[offset : offset + INGESTION_BATCH_SIZE]
            self._run(add(batch, offset))
            if progress_callback:
                progress_callback(offset + len(batch), len(texts))

    # ----- reads -----

    def search(
        self, graph_id: str, query: str, *, limit: int = 10, scope: str = "edges"
    ) -> SearchResults:
        self._require_graph(graph_id)

        async def search() -> SearchResults:
            graph = await self._graph(graph_id)
            return await graph.search(
                query, group_ids=[graph_id], limit=limit, scope=scope
            )

        return self._run(search())

    def get_nodes(self, graph_id: str) -> list[EntityNode]:
        self._require_graph(graph_id)

        async def nodes() -> list[EntityNode]:
            graph = await self._graph(graph_id)
            return await graph.nodes.entity.get_by_group_ids([graph_id])

        return self._run(nodes())

    def get_edges(self, graph_id: str) -> list[EntityEdge]:
        self._require_graph(graph_id)

        async def edges() -> list[EntityEdge]:
            graph = await self._graph(graph_id)
            return await graph.edges.entity.get_by_group_ids([graph_id])

        return self._run(edges())

    def get_episode_sources(self, graph_id: str) -> dict[str, str]:
        """Map each stored text to the source description it was added with."""

        self._require_graph(graph_id)

        async def episodes() -> list[Any]:
            graph = await self._graph(graph_id)
            return await graph.nodes.episode.get_by_group_ids([graph_id])

        return {
            episode.uuid: episode.source_description
            for episode in self._run(episodes())
        }

    def get_node(self, graph_id: str, node_uuid: str) -> EntityNode | None:
        self._require_graph(graph_id)

        async def node() -> EntityNode | None:
            graph = await self._graph(graph_id)
            try:
                return await graph.nodes.entity.get_by_uuid(node_uuid, graph_id)
            except NodeNotFoundError:
                return None

        return self._run(node())

    # ----- lifecycle -----

    def close(self) -> None:
        """Save and stop the embedded database."""

        if self._loop.is_closed():
            return

        try:
            if self._db is not None:
                # The client's own close() does not stop the server at
                # interpreter exit: its thread pool is already gone. Stop the
                # server directly, unless another process is using it.
                client = self._db.client
                self._run(client._client.aclose())
                server = client._sync_client
                # The server needs a moment to notice closed connections.
                deadline = time.monotonic() + 2
                while server._connection_count() > 1 and time.monotonic() < deadline:
                    time.sleep(0.02)
                if server._connection_count() == 1:
                    server.shutdown(save=True, now=True, force=True)
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout=10)
            self._loop.close()


_store: GraphStore | None = None
_store_lock = threading.Lock()


def get_graph_store() -> GraphStore:
    """Return the process-wide store, opening it on first use."""

    global _store
    with _store_lock:
        if _store is None:
            _store = GraphStore(Config.GRAPH_DATA_DIR)
            atexit.register(close_graph_store)
        return _store


def close_graph_store() -> None:
    global _store
    with _store_lock:
        if _store is not None:
            _store.close()
            _store = None
