# Graph memory without Zep, deployable as one container

**Why:** run MiroFish without Zep, with the same setup locally and on Railway, and
as few moving parts as possible.

## Approaches

1. **Graphiti with FalkorDB embedded in the app (chosen).** One container, one
   volume, one API key. Single instance only.
2. Graphiti with FalkorDB as its own service. Survives app restarts and allows
   replicas, but adds a service and a volume. The store can move to this later.
3. Graphiti with its own embedded database (Relate). Works, but the project was
   eight weeks old on the day of the decision.

## Checked before the decision

- `camel-oasis` pins `neo4j==5.23.0` and Graphiti needs 5.26 or later; a uv
  override resolves it. MiroFish does not use OASIS's Neo4j backend.
- `falkordblite` needs Python 3.12.
- With real Claude Haiku 5.5 calls, Graphiti extracted typed entities and
  relationships, and a Polish query found English facts.
- Graphiti forces a tool call, which Claude Opus 5.6 and Sonnet 5.6 reject.
  Extraction therefore has its own model setting.

## Design

- `app/utils/graph_store.py` is the only module that knows Graphiti. It is
  synchronous for its callers and runs one event loop in a background thread.
- Each graph is its own FalkorDB graph. Its ontology is saved next to the
  database, because Graphiti takes the ontology with every write.
- Data lives in `backend/uploads/graph/`, so one volume at `backend/uploads`
  holds everything.
- Embeddings come from a local multilingual model through
  `sentence-transformers`, which is already a dependency.
- `GRAPH_LLM_MODEL_NAME` defaults to `claude-haiku-5-5` when `LLM_MODEL_NAME` is
  a Claude model, otherwise to `LLM_MODEL_NAME`.
- Writes finish before they return, so Zep's batch polling, reconciliation and
  resume code goes away. A build interrupted by a restart is started again.
- Modules and classes named `zep_*` keep their names, so upstream changes can
  still be merged.
- Production container: the built frontend and the API are served by one
  process on `PORT`. The frontend calls the API on its own origin.
- GitHub Actions publishes the image to GHCR; Railway runs it. Access control is
  Cloudflare Zero Trust in front of the user's domain.

## Not included

Migrating graphs from Zep, more than one instance, login inside the app.
