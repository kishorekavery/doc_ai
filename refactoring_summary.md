# Refactoring Summary

**Date:** 2026-07-03
**Baseline:** checkpoint commit `cb1b22e` ("chore: checkpoint before refactor")
**Net effect:** 42 files changed, **850 insertions, 3,625 deletions** (~2,775 lines removed)
**Verification:** full test suite green after every step (`5 passed`, 0 warnings); import/compile sweep of all live packages clean.

---

## 1. Goals

1. Remove dead code, unused imports, and commented-out blocks.
2. Encapsulate loose module-level globals and helper functions into cohesive classes.
3. **Strictly preserve** all business logic, environment-variable lookups, data transformations, tracing spans, and streaming behavior.
4. Keep every existing import path working (`from src.config import TOP_K`, `from src.services import process_query`, etc.).

---

## 2. High-Level Architecture (after)

```
run.sh
 ├── FastAPI  src/web/api.py          SessionMemoryStore ── ChatMemory (pgvector)
 │      └── /query  ──────────────►  src/services/chat/service.py
 │                                     ChatService
 │                                       ├── tracing.py  (configure_tracing → OTel/Phoenix)
 │                                       ├── PromptFactory / IntentClassification  (src/services/llm)
 │                                       ├── LLMService  (OpenAI + Bedrock)
 │                                       ├── S3DocumentStore  (src/services/chat/utils.py)
 │                                       └── RetrieverService  (src/services/retriever/service.py)
 │                                             ├── BGERerankerAdapter (reranker.py)
 │                                             └── Database  (src/db/postgres.py)
 └── Streamlit  src/web/ui.py  ──HTTP──►  /query

Configuration: src/config/settings.py → Settings class (singleton `settings`)
```

---

## 3. New Class Architectures

### 3.1 `Settings` — `src/config/settings.py`
All environment lookups (previously ~30 loose module constants) are grouped into a
`Settings` class instantiated once as a module-level `settings` singleton.
- Identical env-var names, defaults, `int()`/`float()` conversions, and the
  `AWS_ACCESS_KEY_ID or AWS_ACCESS_KEY` fallback chain.
- `ERROR_CODES` kept as a class attribute.
- A PEP 562 module `__getattr__` re-exposes every attribute as a module constant, so
  **both** `from src.config.settings import TOP_K` and `from src.config import TOP_K`
  work exactly as before. `src/config/__init__.py` shrank from 79 → 9 lines.

### 3.2 `Database` — `src/db/postgres.py`
The global `_pool` and two loose functions became a `Database` class (`database` singleton):
- `get_pool()` — lazy asyncpg pool (`min_size=1, max_size=10`, same log lines).
- `connect(db_name=None)` — dedicated connection, same `ERROR_CODES` warning and
  "return `None` on failure" contract.
- The previously duplicated connection-params dict is now one `_connection_params()` helper.
- `get_db_pool()` / `get_postgres_connection()` remain as thin module-level wrappers.

### 3.3 `RetrieverService` — `src/services/retriever/service.py`
The module globals `QUERIES`, `llm`, `reranker` became constructor-injected state:
- `RetrieverService(llm=None, reranker=None, rerank_enabled=None)` — defaults reproduce
  the old import-time behavior exactly (a `retriever_service` singleton is created at import).
- `search_vector_store()` and `search_and_unpack_results()` are methods; module-level
  wrapper functions with the same names/signatures keep `chat/service.py` and package
  exports working.
- `get_insert_query` (misnamed — it builds the retrieval query) became the private
  `_retrieval_query()` method.
- Query building, parameter ordering, `TOP_K * 3` over-retrieval for reranking, score
  reassignment, and the result-unpacking dict are **verbatim**.

### 3.4 `ChatService` + `S3DocumentStore` + `configure_tracing()` — `src/services/chat/`
- **`tracing.py` (new):** the ~55 lines of OpenTelemetry/Phoenix bootstrap moved into
  `configure_tracing()`. The `OTEL_*` env vars are still set before any OpenTelemetry
  import; `service.py` calls it as its first statement, so side-effect ordering is
  identical. The tracer is still created in `service.py` (`trace.get_tracer(__name__)`),
  so the instrumentation-scope name in Phoenix traces is unchanged.
- **`ChatService`:** wraps the globals `llm`, `prompt_factory`, `s3_client` with
  constructor injection. `generate_response_with_text()` and the async-generator
  `process_query()` are methods; all spans, attribute names (including the pre-existing
  `chat.llm_reponse` key, kept deliberately for dashboard compatibility), the
  intent-classification fallback, and the `finally: root_span.end()` ordering are verbatim.
- **`S3DocumentStore`** (`utils.py`): encapsulates the boto3 client plus
  `get_docs()` (ex `get_docs_from_s3`) and `download_image()`
  (ex `download_s3_image_to_local`) and the `/tmp/chatbot_images` cache dir.
  The `s3client()` factory (with its env validation) is retained.
- Module-level wrappers preserve the public names: `process_query`,
  `generate_response_with_text`, `get_docs_from_s3`, `download_s3_image_to_local`.

### 3.5 `SessionMemoryStore` — `src/web/api.py`
The `memory_store = {}` dict + `get_memory()` function became a small class with the
same lazy per-session `ChatMemory` creation. The deprecated `@app.on_event("startup")`
was migrated to the FastAPI `lifespan` pattern (same table setup runs once before serving).

### 3.6 Already class-based (tidied only)
`LLMService`, `PromptFactory`, `IntentClassification`, `ChatMemory`, `MemoryManager`,
`AsyncPGVectorStore`, `AsyncPostgresChatMessageHistory`, `GuardrailsManager`,
`RerankerAdapter`/`BGERerankerAdapter`, `PromptRegistry`.

---

## 4. Dead Code Removed

### Directories / files deleted (21 files, ~2,300 lines)
| Path | Reason |
|---|---|
| `src/services/llm/_deprecated/` (3 files + Readme) | superseded by `LLMService` |
| `src/services/chat/experimental/` (4 files + Readme) | old pipeline versions, unreferenced |
| `src/services/retriever/_deprecated/db_queries.py` | replaced by `db_queries.yml` |
| `src/services/retriever/experimental/reranker.py` | replaced by live `reranker.py` |
| `src/config/experimental/log_ui.py` | unreferenced |
| `src/notebooks/test_memory.py` | scratch test |
| `scratch/` (7 ad-hoc DB scripts) | one-off diagnostics |
| `verify_logging.py` | one-off diagnostic |

### Dead code removed inside live files
- `src/db/postgres.py`: a `get_postgres_connection` definition that was immediately
  shadowed by a second definition of the same name (never callable).
- `src/services/chat/utils.py`: 80-line commented-out `ChatbotResponseHandler`.
- `src/services/chat/service.py`: 28-line commented-out `query_handler`, commented
  else-branch, duplicate `BatchSpanProcessor` import.
- `src/web/ui.py`: 14-line commented-out legacy streaming block; unused `s3client` import.
- `src/web/api.py`: unreachable `/get-log` guard (`if not log_file` on a hardcoded
  constant), duplicate `ChatMemory` import.
- `src/config`: unused `DB_CONFIG`/`AWS_CONFIG`/`MODEL_CONFIG`/`EMBEDDING_MODEL_CONFIG`/
  `LLM_MODEL_CONFIG` dicts and unused `CHATGPT_MODEL`, `GEMINI_MODEL`,
  `COLLECTOR_API_KEY`, `COLLECTOR_ENDPOINT_LOCAL` constants. Also fixed the latent
  `__all__` bug exporting the nonexistent name `LLAMA2_MODEL`.
- Unused imports across `retriever/service.py` (`tabulate`, `trace`, `SpanKind`, …),
  `chat_memory.py` (`numpy`, `json`), `memory_manager.py` (`asyncpg`, `json`),
  `guardrails/wrapper.py` (`asyncio` + commented example), `reranker.py` (`os`),
  `tests/test_llm_service.py` (`builtins`, `asyncio`, duplicate `import sys`).

### Kept deliberately (per scope decision)
`memory_manager.py` (LangChain-compatible memory, currently unused), `guardrails/`,
`get_docs_from_s3`, the unused async `LLMService` wrappers, `src/scripts/`, and
`AWS_EMBEDDING_MODEL` (used by `src/scripts/diagnostic/llm_api_test.py`).

---

## 5. Approved Behavior-Adjacent Changes

These were explicitly approved as deviations from byte-identical output:

1. **Debug prints → logging** (retriever + ui): `print("DEBUG: …")` statements became
   `logger.debug(…)`; error prints became `logger.error(…)` (the
   `print` + `traceback.print_exc()` pair folded into `logger.error(..., exc_info=True)`).
   Message content is unchanged; output moves from stdout to the logging pipeline.
2. **Pydantic V1 → V2 validators** (`prompt_factory.py`): `@validator` →
   `@field_validator` + `@classmethod`. Default "after" mode matches V1 semantics —
   verified at runtime (type coercion to `non_domain`, confidence clamped to `[0,1]`,
   garbage JSON → safe fallback).
3. **FastAPI startup hook** (`api.py`): `@app.on_event("startup")` → `lifespan`.
   Same table setup runs once before serving.

---

## 6. How Logic Flow Was Preserved

- **Import compatibility:** every public name kept its import path. New classes are
  *additive*; old entry points delegate to singletons created at module import — the
  same moment the old globals were created (S3 env validation, PromptFactory YAML load,
  and tracing registration all still fire at the same point in the import sequence).
- **Env lookups:** every `os.getenv` call kept its variable name and default.
- **Tracing:** identical span names, kinds, attribute keys, and status transitions;
  the OpenAI instrumentation still registers before any LangChain/OpenAI client import.
- **Streaming contract:** `process_query` remains an async generator
  (asserted in verification); the API still streams `text/plain` chunks and writes
  user/assistant turns to memory only after the stream completes.
- **Verification after every step:** import checks of all packages, route inspection
  of the FastAPI app, `pytest` (5/5 green), `compileall` sweep, plus a runtime check
  of the migrated validators.

### Files modified (live code)
`src/config/settings.py`, `src/config/__init__.py`, `src/db/postgres.py`,
`src/db/__init__.py`, `src/services/__init__.py`, `src/services/retriever/service.py`,
`src/services/retriever/reranker.py`, `src/services/retriever/__init__.py`,
`src/services/llm/llm_service.py`, `src/services/llm/prompt_factory.py`,
`src/services/chat/service.py`, `src/services/chat/utils.py`,
`src/services/chat/tracing.py` (new), `src/services/chat/__init__.py`,
`src/utils/experimental_memory/chat_memory.py`,
`src/utils/experimental_memory/memory_manager.py`, `src/utils/guardrails/wrapper.py`,
`src/web/api.py`, `src/web/ui.py`, `tests/test_retriever.py`, `tests/test_llm_service.py`.

---

## 7. Known Issues Left Untouched (by request)

- `src/scripts/evaluation/evaluate.py` is pre-existing work-in-progress and does not
  parse (empty `rag_res()` body at line 45). It is not imported by the application.
- `src/notebooks/` still contains untracked `.ipynb` files on disk; they are gitignored
  and **not** recoverable from git history, so they were not deleted.
- `src/utils/experimental_memory/` keeps its name despite being live code
  (renaming would change import paths).
