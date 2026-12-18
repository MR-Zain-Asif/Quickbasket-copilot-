# Backend

FastAPI backend entry point for **QuickBasket Support Copilot**.

- `main.py` exposes `app` and `create_app` from `copilot.api`.
- Core business logic, guardrails, tools, and routes live in `copilot/` at the repository root as required by `TECH-REQUIREMENTS.md` (S2) and `AGENTS.md`.

## Run locally

```bash
uv run uvicorn backend.main:app --reload
```
