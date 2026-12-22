# Plan: Phase 2 Setup (Change Request)

- Spec: specs/00-phase2-setup/spec.md

## 1. Approach
Update project dependencies, `.gitignore`, `.env.example`, and copy Phase 2 data (`data/help/`, `data/customers.json`) and evals (`evals/*_phase2.jsonl`, `evals/help_cases.jsonl`, `evals/handover_cases.jsonl`). Extend `copilot/config.py` with `get_embeddings()` and `get_vector_client()` (Weaviate Cloud) and `python -m copilot.config rag`, and extend `tests/fakes.py` with `fake_embeddings()` and `memory_weaviate()`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `pyproject.toml` / `uv.lock` | changed | Add `weaviate-client`, `langchain-weaviate`, `langchain-text-splitters`, `httpx` |
| `.gitignore` | changed | Ignore `db/` |
| `.env.example` | changed | Add Phase 2 embedding, Weaviate Cloud, DB, and limit settings |
| `data/customers.json`, `data/help/*` | new | Phase 2 customer and help center data |
| `evals/*` | new | Phase 2 eval datasets |
| `copilot/config.py` | changed | Add `get_embeddings()`, `get_vector_client()`, and `rag` CLI check |
| `tests/fakes.py` | changed | Add `fake_embeddings()` and `memory_weaviate()` |
| `tests/test_phase2_setup.py` | new | Offline setup tests for P1-P7 |

## 3. Data
Environment variables in `.env`:
`EMBEDDING_MODEL=gemini-embedding-001`, `EMBEDDING_DIM=768`, `WEAVIATE_URL=...`, `WEAVIATE_API_KEY=...`, `WEAVIATE_COLLECTION=QuickBasketHelp`, `MIN_SCORE=0.6`, `DB_PATH=db/quickbasket.db`, `FRONTEND_ORIGIN=http://localhost:3000`, `MAX_MESSAGES_PER_10_MIN=20`.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `get_embeddings()` | env settings | `GoogleGenerativeAIEmbeddings` | P3 |
| `get_vector_client()` | env settings | `WeaviateClient` | P3 |
| `fake_embeddings()` | none | `DeterministicFakeEmbedding(size=64)` | P4 |
| `memory_weaviate()` | none | `FakeWeaviateClient` | P4 |

## 5. Screens
None (CLI check `uv run python -m copilot.config rag`).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_P5_phase2_data_loads` | P5-a | `tests/test_phase2_setup.py` |
| `test_P3_config_validation_and_missing_keys` | P3-a, P3-b | `tests/test_phase2_setup.py` |
| `test_P4_fake_embeddings_and_memory_weaviate` | P4-a | `tests/test_phase2_setup.py` |

## 7. Risks
- `weaviate-client` v4 connection requires closing (`client.close()`) when done; handle cleanly in `rag` check and knowledge base.
