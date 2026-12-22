# Spec: Phase 2 Setup (Change Request)

- Feature: 00 Phase 2 Setup
- Status: Done

## 1. Goal
Prepare the existing Phase 1 QuickBasket Support Copilot repository for Phase 2 (Customer Assistant with RAG, SQLite persistence, FastAPI, and Weaviate Cloud) without breaking any Phase 1 functionality or tests.

## 2. User stories
- As a developer, I want Phase 2 data, evals, environment settings, packages, embedding/vector client factories, and offline test fakes set up so Features 4 to 8 can be built cleanly.

## 3. Rules
- P1: Install Phase 2 packages (`weaviate-client`, `langchain-weaviate`, `langchain-text-splitters`, `httpx`). Never use `langchain-community`.
- P2: Add Phase 2 settings to `.env.example` (including `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `WEAVIATE_URL`, `WEAVIATE_API_KEY`, `WEAVIATE_COLLECTION`, `MIN_SCORE`, `DB_PATH`, `FRONTEND_ORIGIN`, `MAX_MESSAGES_PER_10_MIN`).
- P3: Add `get_embeddings()` and `get_vector_client()` to `copilot/config.py`, plus `python -m copilot.config rag` check.
- P4: Add offline fake helpers `fake_embeddings()` and `memory_weaviate()` to `tests/fakes.py`.
- P5: Add `db/` to `.gitignore` and copy Phase 2 `data/help/`, `data/customers.json`, and `evals/` files into the workspace.
- P6: Add at least 3 new setup tests that pass offline with no `.env` or internet.
- P7: All existing Phase 1 tests must continue to pass.

## 4. Acceptance criteria
- P1-a: Required Phase 2 packages (`weaviate`, `langchain_weaviate`, `langchain_text_splitters`, `httpx`) are importable.
- P3-a: `get_embeddings()` returns `GoogleGenerativeAIEmbeddings` configured from `EMBEDDING_MODEL` and `EMBEDDING_DIM` (no `task_type`), and raises a clear `ValueError` if `GOOGLE_API_KEY` or `EMBEDDING_MODEL` is missing.
- P3-b: `get_vector_client()` connects to Weaviate Cloud using `WEAVIATE_URL` and `WEAVIATE_API_KEY` and raises a clear `ValueError` if missing.
- P4-a: `fake_embeddings()` returns `DeterministicFakeEmbedding(size=64)` and `memory_weaviate()` returns an in-memory fake vector client that works offline.
- P5-a: `data/customers.json` and 20 help pages in `data/help/` exist and load cleanly.
- P7-a: All Phase 1 tests pass (`uv run pytest`).

## 5. Edge cases
- Missing `GOOGLE_API_KEY`, `WEAVIATE_URL`, or `WEAVIATE_API_KEY` raises `ValueError` with a clear message instead of crashing cryptically.
- Invalid `EMBEDDING_DIM` (non-integer or `<= 0`) raises `ValueError`.

## 6. Not included
- Help center indexing (`copilot/knowledge.py`) — Feature 4.
- Customer agent & API endpoints — Feature 5.
- Ticket desk — Feature 6.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Which vector database should we use? | Weaviate Cloud (`weaviate.cloud` cluster endpoint and API key) instead of Qdrant. |
| Does Phase 2 go into the existing `copilot/` repo? | Yes, Phase 2 is built inside the existing `copilot/` project alongside Phase 1. |

## 8. Change log
- v1 (2026-12-21): initial Phase 2 setup spec with Weaviate Cloud.
