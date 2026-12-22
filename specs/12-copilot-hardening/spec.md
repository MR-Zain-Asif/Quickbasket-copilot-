# Copilot hardening
Protect customer sessions, staff operations and order data while reducing avoidable work.
- ISO1. Confine order lookups and memory to the authenticated customer. Reject invalid credentials.
- SAFE1. Enforce the same input, output, approval and logging behavior for streamed and regular conversations.
- REF1. Share eligibility rules, reject bad dates and duplicates, recheck decisions and record each issuance once.
- ORD1. Advance orders in sequence, preserving delivery dates. Distinguish dispatch from delivery.
- DB1. Checkout succeeds or rolls back as a unit. Persist portal records independently and report storage failures.
- PERF1. Measure latency, avoid repeated public lookups and redundant UI work, retain safety checks.
- QA1. Expand offline regression coverage and report evaluation gaps.
