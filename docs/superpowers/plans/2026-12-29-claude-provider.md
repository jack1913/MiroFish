# Claude Provider Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** MiroFish runs on Claude models through Anthropic's OpenAI-compatible endpoint.

**Architecture:** The request differences live in `create_chat_completion`, beside the GPT-5 handling. Generators reuse the existing text cleaner before parsing JSON.

**Tech Stack:** Python 3.11-3.12, `openai` SDK, pytest

**Spec:** `docs/superpowers/specs/2026-12-29-claude-provider-design.md`

## Global Constraints

- No new dependencies.
- Requests for non-Claude models keep their exact shape.
- Work on `main`.

## Review Focus

- Prefixed IDs (`anthropic/claude-opus-5-6`) from gateways are handled as Claude (Task 1).
- Names that only mention Claude (`my-claude-proxy`) are not (Task 1).
- Small caps such as `max_tokens=800` leave room for thinking (Task 1).
- JSON wrapped in Markdown fences parses on the first attempt, unaltered (Task 2).

### Task 1: Request shape for Claude

**Files:** `backend/app/utils/openai_chat_compat.py`, `backend/tests/test_openai_chat_compat.py`

**Produces:** `is_claude_model(model: Optional[str]) -> bool`, `CLAUDE_MIN_MAX_TOKENS = 16000`, `CLAUDE_DEFAULT_MAX_TOKENS = 32000`

- [ ] Add failing tests: detection; no `temperature` or `response_format`; `max_tokens` 800 -> 16000, 20000 -> 20000, None -> 32000
- [ ] Implement; run `uv run pytest -q tests/test_openai_chat_compat.py`; expect all pass
- [ ] Commit

### Task 2: Fenced JSON in the generators

**Files:** `backend/app/services/oasis_profile_generator.py`, `backend/app/services/simulation_config_generator.py`, `backend/tests/test_generator_fenced_json.py`

**Consumes:** `_clean_chat_text(content: str) -> str` from `app/utils/llm_client.py`

- [ ] Add failing tests: a fenced reply returns the parsed object without calling `_try_fix_json` / `_try_fix_config_json`
- [ ] Clean the extracted text in both generators; run the tests; expect all pass
- [ ] Commit

### Task 3: Configuration docs

**Files:** `.env.example`, `README.md`, `README-ZH.md`

- [ ] Add the Claude settings as a commented example
- [ ] Run the full backend suite; expect all pass
- [ ] Commit
