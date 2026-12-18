# Spec: GitHub Actions test check (Bonus S8)

- Feature: 06 GitHub Actions test check
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Run the offline pytest suite automatically on every push and pull request without requiring any API key.

## 2. User stories
- As a developer, I want CI to verify all tests on every push and PR so regressions are caught early.

## 3. Rules
- **S8:** GitHub Actions workflow runs on `push` and `pull_request`, installs dependencies with `uv`, and runs `uv run pytest -v` without any API key.

## 4. Acceptance criteria
- **S8a:** `.github/workflows/test.yml` triggers on `push` and `pull_request` and runs `uv sync` + `uv run pytest -v`.

## 5. Edge cases
- No `.env` or API key is present in CI.

## 6. Not included
- Live model evals in CI.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| None | Specified in `TECH-REQUIREMENTS.md` S8. |

## 8. Change log
- v1 (2026-12-17): first version
