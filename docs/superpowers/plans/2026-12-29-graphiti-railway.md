# Graphiti and Railway Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** MiroFish runs without Zep, as one container with one volume.

**Architecture:** A synchronous `GraphStore` wraps Graphiti and embedded FalkorDB. Existing services call it instead of the Zep client. One production process serves the API and the built frontend.

**Tech Stack:** Python 3.12, graphiti-core 1.0, falkordblite, sentence-transformers, Flask, Vite

**Spec:** `docs/superpowers/specs/2026-12-29-graphiti-railway-design.md`

## Global Constraints

- Work on `main`; do not push or deploy.
- No Zep package, key or network call remains.
- Graphiti telemetry stays off.

## Review Focus

- Two graphs written at the same time do not mix (Task 1).
- Data and ontology survive a restart (Task 1).
- An ontology attribute with a reserved name does not break ingestion (Task 1).
- A failed write surfaces as a failed build or run, never as success (Task 2).
- A page reload on a frontend route returns the app, and an unknown API path returns 404 (Task 3).

### Task 1: Graph store

**Files:** `backend/pyproject.toml`, `backend/uv.lock`, `backend/app/config.py`, `backend/app/utils/graph_store.py`, `backend/tests/test_graph_store.py`

**Produces:** `get_graph_store() -> GraphStore` with `set_ontology(graph_id, ontology)`, `add_texts(graph_id, texts, source_description, reference_time=None) -> int`, `search(graph_id, query, limit, scope)`, `get_nodes(graph_id)`, `get_edges(graph_id)`, `get_node(graph_id, uuid) -> node | None`, `delete_graph(graph_id)`, `close()`

- [ ] Tests against the real embedded database with scripted extraction; implement; commit

### Task 2: Move services off Zep

**Files:** `graph_builder.py`, `zep_entity_reader.py`, `zep_graph_memory_updater.py`, `zep_tools.py`, `oasis_profile_generator.py`, `simulation_runner.py`, `api/graph.py`, `api/simulation.py`, `models/project.py`, locales; delete `utils/zep.py`, `utils/zep_paging.py`, the Zep validation script and their tests

- [ ] Adapt tests to the store; implement; full suite passes; commit

### Task 3: Production container

**Files:** `Dockerfile`, `backend/app/__init__.py`, `backend/run.py`, `frontend/src/api/index.js`, `docker-compose.yml`, `.github/workflows/docker-image.yml`

- [ ] Tests for frontend serving; implement; build and run the image; commit

### Task 4: Live check and guide

**Files:** `docs/deploy-railway.md`, `README.md`, `README-ZH.md`, `.env.example`

- [ ] Run a small real project end to end; write the guide; commit
