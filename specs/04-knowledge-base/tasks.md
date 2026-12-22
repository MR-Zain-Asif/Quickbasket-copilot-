# Tasks: Help Center Knowledge Base (RAG)

- Plan: specs/04-knowledge-base/plan.md

- [x] 1 (K1-K8): Commit spec, plan, and tasks on `feature/04-knowledge-base` | Files: `specs/04-knowledge-base/*` | Done when: committed
- [x] 2 (K1-K8): Write failing tests in `tests/test_knowledge.py` | Files: `tests/test_knowledge.py` | Done when: `uv run pytest tests/test_knowledge.py` fails (red)
- [x] 3 (K1-K8): Implement `copilot/knowledge.py`, update `tests/fakes.py` `FakeWeaviateClient` if needed, and add `rebuild-index` to `copilot/cli.py` | Files: `copilot/knowledge.py`, `tests/fakes.py`, `copilot/cli.py` | Done when: `uv run pytest` passes (green)
- [x] 4 (K5): Try `uv run python -m copilot.cli rebuild-index` against Weaviate Cloud | Done when: prints pages and chunks cleanly
- [x] Last: run `uv run pytest`, set spec status to Done, commit on `feature/04-knowledge-base` | Done when: all tests are green
