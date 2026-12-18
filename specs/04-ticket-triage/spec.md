# Spec: Ticket triage (Bonus)

- Feature: 04 Ticket triage
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket staff want an automated triage command that classifies a customer message into structured fields (category, priority, language, order ID, one-line summary, and human escalation flag) with deterministic safety and legal escalation rules.

## 2. User stories
- As support staff, I want to run a triage command on any customer message and get a consistent structured classification, so that urgent safety or legal issues are escalated immediately.

## 3. Rules
- **R19:** A triage command reads one customer message and returns structured output: `category` (6 categories in R16), `priority` (`low`, `normal`, `high`, `urgent`), `language` (`english`, `urdu`, `roman_urdu`, `mixed`), `order_id` (`QB-1001` or `None`), `summary` (one line), and `needs_human` (bool).
- **R20:** `order_id` is always in the form `QB-1001` or `None`. If the AI misses it but the message contains one (in any R1 format), extract and normalize it.
- **R21:** Safety words (`fire`, `smoke`, `spark`, `sparks`, `shock`, `burn`, `burnt`, `poison`, `poisoning`, `vomit`, `vomiting`, `sick`, `hospital`, `aag`, `dhuan`, `dhuaan`, `bimar`, `bimaar`, `ulti`, whole words, case-insensitive) force `priority = "urgent"` and `needs_human = True`.
- **R22:** Legal/public words (`lawyer`, `wakeel`, `court`, `police`, `legal`, `viral`, `social media`, `facebook`, `tiktok`, case-insensitive) force `priority` to at least `"high"` and `needs_human = True`.
- **R23:** `summary` is single-line and at most 120 characters.

## 4. Acceptance criteria
- **R19a:** `TicketTriage` validates the allowed categories, priorities, languages, and defaults `order_id` to `None`.
- **R19b:** `triage_message(text, model)` calls `model.with_structured_output(TicketTriage)` once and applies `apply_priority_rules`.
- **R20a:** Given a triage result with `order_id=None` and message `"Where is #qb 1017?"`, `apply_priority_rules` sets `order_id="QB-1017"`.
- **R21a:** Given safety word `"smoke"` or `"aag"` (whole word, any case), `apply_priority_rules` sets `priority="urgent"` and `needs_human=True`.
- **R22a:** Given legal word `"lawyer"` or `"social media"`, `apply_priority_rules` upgrades `"low"`/`"normal"` to `"high"` (keeping `"urgent"` if already urgent) and sets `needs_human=True`.
- **R23a:** Given a multi-line or >120-char summary, `apply_priority_rules` flattens it to one line and truncates to 120 characters.

## 5. Edge cases
- Substring safety words (e.g. `"fired"` vs `"fire"`) must not trigger whole-word match.
- `"urgent"` priority is not downgraded to `"high"` when legal words also appear.

## 6. Not included
- FastAPI backend, frontend, and LangSmith tracing (separate bonus features).

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| None | All rules specified in `CLIENT-BRIEF.md` and `TECH-REQUIREMENTS.md`. |

## 8. Change log
- v1 (2026-12-17): first version
