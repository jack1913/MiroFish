"""
OpenAI Chat Completions compatibility helpers.

This module keeps existing behavior for legacy models/providers while
gracefully adapting request parameters for GPT-5 family and Claude models.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .token_usage import record_response


# Claude counts thinking toward max_tokens, so small caps can leave no room for
# the answer.
CLAUDE_MIN_MAX_TOKENS = 16000
CLAUDE_DEFAULT_MAX_TOKENS = 32000


def is_gpt5_family(model: Optional[str]) -> bool:
    """Return True when model belongs to GPT-5 family aliases/snapshots."""
    if not model:
        return False
    return model.strip().lower().startswith("gpt-5")


def is_claude_model(model: Optional[str]) -> bool:
    """Return True for Claude model IDs, with or without a gateway prefix."""
    if not model:
        return False
    return model.strip().lower().rsplit("/", 1)[-1].startswith("claude-")


def _create_and_count(client: Any, kwargs: Dict[str, Any]) -> Any:
    response = client.chat.completions.create(**kwargs)
    record_response(kwargs["model"], response)
    return response


def create_chat_completion(
    client: Any,
    *,
    model: str,
    messages: List[Dict[str, Any]],
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    response_format: Optional[Dict[str, Any]] = None,
) -> Any:
    """
    Create a chat completion with model-specific request parameters.

    Compatibility strategy:
    - For GPT-5 family, avoid sending temperature by default.
    - For token limit, use `max_completion_tokens` on GPT-5, `max_tokens` otherwise.
    - For Claude, omit temperature and response_format: Anthropic's
      OpenAI-compatible endpoint rejects the values used here with a 400.
      Always send max_tokens, with room for thinking.
    - Preserve the legacy request shape for every other model/provider.
    - Propagate provider errors unchanged instead of guessing from message text.
    """
    kwargs: Dict[str, Any] = {
        "model": model,
        "messages": messages,
    }

    if is_claude_model(model):
        if max_tokens is None:
            kwargs["max_tokens"] = CLAUDE_DEFAULT_MAX_TOKENS
        else:
            kwargs["max_tokens"] = max(max_tokens, CLAUDE_MIN_MAX_TOKENS)
        return _create_and_count(client, kwargs)

    if response_format is not None:
        kwargs["response_format"] = response_format

    gpt5_family = is_gpt5_family(model)

    if temperature is not None and not gpt5_family:
        kwargs["temperature"] = temperature

    if max_tokens is not None:
        if gpt5_family:
            kwargs["max_completion_tokens"] = max_tokens
        else:
            kwargs["max_tokens"] = max_tokens

    return _create_and_count(client, kwargs)


def extract_chat_completion_text(response: Any) -> str:
    """Extract plain text from chat completion response across SDK content shapes."""
    choices = getattr(response, "choices", None) or []
    if not choices:
        return ""

    message = getattr(choices[0], "message", None)
    if message is None:
        return ""

    content = getattr(message, "content", "")

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        chunks: List[str] = []
        for item in content:
            if isinstance(item, dict):
                text_obj = item.get("text")
                if isinstance(text_obj, dict):
                    text_obj = text_obj.get("value")
                if isinstance(text_obj, str):
                    chunks.append(text_obj)
                elif isinstance(item.get("content"), str):
                    chunks.append(item["content"])
                continue

            text_obj = getattr(item, "text", None)
            if isinstance(text_obj, dict):
                text_obj = text_obj.get("value")
            if isinstance(text_obj, str):
                chunks.append(text_obj)
                continue

            content_obj = getattr(item, "content", None)
            if isinstance(content_obj, str):
                chunks.append(content_obj)

        return "".join(chunks).strip()

    return str(content or "")
