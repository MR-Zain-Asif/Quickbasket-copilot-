# Plan: Store tools and privacy

- Spec: specs/01-store-tools/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Implement PII masking in `copilot/safety.py` (`mask_pii`) using compiled regular expressions ordered from most specific (CNIC, email, 16-digit card, +92/03XX phone) to avoid partial overlaps. Implement `normalize_order_id` and `Store` in `copilot/store.py` loading `orders.json` and `products.json` into instance attributes (no module-level mutable state) and enforcing all refund and ticket rules in plain Python.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/safety.py` | New | `mask_pii(text)` for R5 |
| `copilot/store.py` | New | `normalize_order_id(text)` and `Store` class for R1–R18 |
| `tests/test_store.py` | New | Unit tests covering R1–R18 acceptance criteria |

## 3. Data
`Store` loads:
- `orders.json` -> dict keyed by `order_id`
- `products.json` -> dict keyed by uppercase `sku`
- Per-instance lists: `_refunds: list[dict]`, `_tickets: list[dict]`

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `mask_pii(text)` | `str` | `str` | R5 |
| `normalize_order_id(text)` | `str` | `str \| None` | R1 |
| `Store.get_order(order_id)` | `str` | `dict \| None` | R1–R4 |
| `Store.find_products(query)` | `str` | `list[dict]` | R6 |
| `Store.check_refund(order_id, sku, reason)` | `str, str, str` | `dict` | R7–R13 |
| `Store.issue_refund(order_id, sku, reason)` | `str, str, str` | `dict` | R14 |
| `Store.create_ticket(summary, category, priority, order_id=None)` | `str, str, str, str \| None` | `dict` | R15–R17 |
| `Store.list_tickets()` | none | `list[dict]` | R18 |
| `Store.list_refunds()` | none | `list[dict]` | R18 |

## 5. Screens
None (plain Python library module).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_R1a_normalize_valid_order_ids` | R1a | `tests/test_store.py` |
| `test_R1b_reject_invalid_order_ids` | R1b | `tests/test_store.py` |
| `test_R2a_get_order_returns_full_details` | R2a | `tests/test_store.py` |
| `test_R2b_get_order_unknown_returns_none` | R2b | `tests/test_store.py` |
| `test_R3a_order_phone_is_masked` | R3a | `tests/test_store.py` |
| `test_R4a_delivery_note_pii_is_masked` | R4a | `tests/test_store.py` |
| `test_R5a_mask_pii_labels_and_preserves_other_text` | R5a | `tests/test_store.py` |
| `test_R6a_find_products_by_name_and_sku_limit_5` | R6a | `tests/test_store.py` |
| `test_R6b_find_products_empty_query` | R6b | `tests/test_store.py` |
| `test_R7a_refund_requires_delivered_order` | R7a | `tests/test_store.py` |
| `test_R8a_refund_requires_sku_in_order` | R8a | `tests/test_store.py` |
| `test_R9a_refund_reason_normalization_and_invalid` | R9a | `tests/test_store.py` |
| `test_R10a_refund_category_reason_matrix` | R10a | `tests/test_store.py` |
| `test_R11a_fresh_refund_day_1_ok_day_2_too_late` | R11a | `tests/test_store.py` |
| `test_R11b_day_8_is_too_late` | R11b | `tests/test_store.py` |
| `test_R12a_refund_amount_excludes_delivery_fee` | R12a | `tests/test_store.py` |
| `test_R13a_no_double_refund_for_same_item_line` | R13a | `tests/test_store.py` |
| `test_R14a_issue_refund_numbering_and_recheck` | R14a | `tests/test_store.py` |
| `test_R15a_create_ticket_validation_and_numbering` | R15a | `tests/test_store.py` |
| `test_R18a_store_instances_are_isolated` | R18a | `tests/test_store.py` |

## 7. Risks
- Regex order in `mask_pii` could misclassify a CNIC or card as a phone if phone regex is too broad; mitigate by matching CNIC, email, and 16-digit card before phone, and requiring word boundaries / `03` or `+92` prefix.
- `orders.json` items lack `name`/`category`; mitigate by joining with `products.json` on SKU.
