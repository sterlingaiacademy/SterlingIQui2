# Connecting the AI: notes for the AI developer

The new features (My Syllabus, References, Rubric Builder, and the Google-style query bar) already
call the AI through the app's existing key setup. **You need no new keys and no new code** to switch
them on. Set one key and restart the app.

## 1. Turning it on

Put **one** of these in the environment, or in `.env` (read by `load_dotenv()` in `app.py`):

| Variable | Provider | Model used |
|---|---|---|
| `OPENAI_API_KEY` | OpenAI | `gpt-4o-mini` |
| `GEMINI_API_KEY` | Google Gemini | `gemini-2.5-flash` |
| `ANTHROPIC_API_KEY` | Anthropic | `claude-sonnet-4-20250514` |

If more than one is set, the app uses the first one present, in the order OpenAI, Gemini,
Anthropic. This logic lives in `platform_core/llm_client.resolve_platform_ai_config`.

> **Watch out:** `load_dotenv()` does **not** override variables already set in the system
> environment. On this Windows machine a system-level `GEMINI_API_KEY` exists and is invalid, so it
> beats any `.env` value. Remove it, or replace it:
> `setx GEMINI_API_KEY "<new key>"`, then open a new terminal.

Check the setup: the home page banner shows **"AI ready"** when a key is found.

## 2. The one door: `features/ai.py`

Every new feature talks to the AI only through this module, so you can change providers, models,
retries or logging in one place.

| Function | What it does |
|---|---|
| `ask_ai(system, messages, temperature=0.3) -> str` | Plain chat call. Wraps `call_llm`. |
| `ask_ai_json(system, messages, temperature=0.2)` | The same call, with the reply parsed as JSON. Code fences and surrounding prose are tolerated. |
| `ask_ai_with_web(system, prompt) -> {reply, sources:[{title,url}], web}` | Answers using the provider's own web search: Gemini `google_search`, OpenAI Responses `web_search_preview`, or Anthropic `web_search_20250305`. If the key or model can't search, it falls back to a plain answer with `web: False`. |
| `ai_status() -> {configured, provider}` | Used by pages to show "AI ready" or a calm "not set up" note. |
| `optional_ai(fn, *a)` | Runs an AI step and returns `None` instead of raising when the AI is unavailable. Use it for "nice to have" steps that have a non-AI fallback. |
| `AINotReady(code, message)` | The one error type. `code` is one of `not_configured`, `provider_error`, `network`, `bad_request`. |
| `ai_error_response(exc)` | Turns `AINotReady` into JSON `{error, aiStatus}` with status 503 (not configured), 502 (provider error), 504 (network) or 400. Pages show `error` to the teacher as written, so keep it plain English. |

The model names in `features/ai.py` (`OPENAI_MODEL`, `GEMINI_MODEL`, `ANTHROPIC_MODEL`) match the
ones in `platform_core/llm_client.py`. If you change a model in one file, change it in the other.

## 3. Where each prompt lives

| Feature | Route(s) | Prompt | Without AI |
|---|---|---|---|
| Read a syllabus | `POST /api/syllabi/read` | `features/syllabus_parse.py` → `build_instruction()`, `ai_parse()` | A heuristic parser (`heuristic_parse`) reads units, topics, hours, COs and books. |
| Web overview in References | `POST /api/references/web` | `features/references_service.py` → `WEB_SYSTEM`, `web_overview()` | The Papers (OpenAlex) and Background (Wikipedia) tabs work with no key. Only "Web overview" needs the AI. |
| Rubric generate and refine | `POST /api/rubric/generate`, `/api/rubric/refine` | `features/rubric.py` → `SYSTEM`, `_ai_prompt()` | Generate returns a sensible starter rubric. Refine can still add a criterion by name; other changes show the "AI not set up" message. |
| Query bar understanding | `POST /api/ask/parse` | `features/ask.py` → `AI_PARSE_SYSTEM`, `_ai_parse()`, `merge_ai()` | The rule-based parser (`parse_query`) runs first and is used alone when there is no AI. The AI only fills in gaps. Calls time out after 6 s, and after a failure the AI is not tried again for 60 s. |

The existing tools (Question Paper, Slides, Class Pack, Feedback, Evaluator, and so on) still use
`call_llm` exactly as before. Nothing about them changed.

## 4. Optional: scholarly search

References uses the free OpenAlex API. When OpenAlex is busy (it rate-limits anonymous searches under load), paper search falls back to Crossref automatically. Two optional settings give faster and more reliable results:

- `OPENALEX_API_KEY`: an OpenAlex premium or API key, if you have one.
- `OPENALEX_MAILTO`: a contact email for OpenAlex's "polite pool".

## 5. Testing without a key

The tests stub the AI, so you can run them with no key:

```
.venv/Scripts/python -m unittest discover -s tests
```

`tests/test_syllabus.py`, `test_references_rubric.py`, `test_ask.py` and `test_branding.py` cover
the new features, including the not-configured and provider-error paths.
