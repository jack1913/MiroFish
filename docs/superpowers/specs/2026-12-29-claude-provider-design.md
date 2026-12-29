# Claude as an LLM provider

**Why:** let MiroFish run on Claude models with an Anthropic API key.

**How it is switched on:** configuration only, like any other provider.

```env
LLM_API_KEY=<Anthropic API key>
LLM_BASE_URL=https://api.anthropic.com/v1/
LLM_MODEL_NAME=claude-opus-5-6
```

## Approaches

1. **Anthropic's OpenAI-compatible endpoint (chosen).** No new dependency and a
   small diff. Anthropic describes the layer as mainly for testing, and it has no
   prompt caching.
2. **Native `anthropic` SDK for the Flask app, CAMEL's Anthropic backend for the
   simulation.** Full API features, but a new dependency, a `LLM_PROVIDER` switch
   and a response adapter. The pinned CAMEL uses the compatible endpoint anyway.

## Facts the design rests on

Source: https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk

- `response_format` of `json_object` returns a 400.
- On Claude 4.7 and later, `temperature` below 1 returns a 400.
- Thinking is on by default on Claude 5 and later, and counts toward `max_tokens`.

CAMEL 0.2.78 sends neither `temperature` nor `response_format` with this repo's
`create_model` (checked by capturing its requests), so the simulation scripts
need no change.

## Design

- `create_chat_completion` recognises Claude models next to the GPT-5 check. For
  them it omits `temperature` and `response_format`, raises any `max_tokens` below
  16000 to 16000, and sends 32000 when the caller set no limit.
- Prompts already ask for JSON. The profile and simulation config generators strip
  Markdown fences before parsing, with the cleaner `LLMClient` already uses.
- `.env.example` and both READMEs show the Claude settings.

## Not included

Native SDK, prompt caching, Claude subscription sign-in, a provider picker in the UI.
