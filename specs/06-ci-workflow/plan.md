# Plan: GitHub Actions test check (Bonus S8)

- Spec: specs/06-ci-workflow/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Add `.github/workflows/test.yml` using `actions/checkout@v4` and `astral-sh/setup-uv@v5` to install dependencies (`uv sync --frozen`) and run `uv run pytest -v`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `.github/workflows/test.yml` | New | CI workflow running offline pytest suite |
| `README.md` | Changed | Mark GitHub test check complete |

## 3. Data
None.

## 4. Functions
None.

## 5. Screens
GitHub Actions workflow run status.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `uv run pytest -v` (offline) | S8a | All `tests/test_*.py` |

## 7. Risks
- Lockfile mismatch; mitigate by running `uv sync --frozen` after `uv.lock` is up to date.
