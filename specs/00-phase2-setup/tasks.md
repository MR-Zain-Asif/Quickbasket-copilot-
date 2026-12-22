# Tasks: Phase 2 Setup (Change Request)

- Plan: specs/00-phase2-setup/plan.md

- [x] 1 (P1, P2, P5): Commit spec/plan/tasks, install packages (`weaviate-client`, `langchain-weaviate`, `langchain-text-splitters`, `httpx`), copy Phase 2 data/evals, update `.gitignore` and `.env.example` | Files: `pyproject.toml`, `.gitignore`, `.env.example`, `data/`, `evals/` | Done when: packages import, data & evals exist
- [x] 2 (P6): Write failing setup tests in `tests/test_phase2_setup.py` | Files: `tests/test_phase2_setup.py` | Done when: `uv run pytest tests/test_phase2_setup.py` fails (red)
- [x] 3 (P3, P4): Implement `get_embeddings()`, `get_vector_client()`, `rag` check in `copilot/config.py`, and `fake_embeddings()`, `memory_weaviate()` in `tests/fakes.py` | Files: `copilot/config.py`, `tests/fakes.py` | Done when: `uv run pytest` passes (green)
- [x] Last: run `uv run pytest`, set the spec status to Done, commit on `change/phase-2` | Done when: all Phase 1 + Phase 2 setup tests are green
