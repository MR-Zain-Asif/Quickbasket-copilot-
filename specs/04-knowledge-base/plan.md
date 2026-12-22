# Plan: Help Center Knowledge Base (RAG)

- Spec: specs/04-knowledge-base/spec.md

## 1. Approach
Implement `copilot/knowledge.py` using `langchain_text_splitters.RecursiveCharacterTextSplitter` for heading/size chunking, `langchain_weaviate.WeaviateVectorStore` (with `weaviate` client) for real Weaviate Cloud indexing/search, and seamless support for `FakeWeaviateClient` from `tests/fakes.py` so all unit tests run offline. Add `rebuild-index` to `copilot/cli.py`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/knowledge.py` | new | `load_help_pages`, `split_pages`, `build_index`, `HelpSearch` |
| `copilot/cli.py` | changed | Add `rebuild-index` subcommand |
| `tests/fakes.py` | changed | Ensure `FakeWeaviateClient` supports collection create/delete/insert/search |
| `tests/test_knowledge.py` | new | Offline unit tests for K1-K8 (minimum 8 tests) |

## 3. Data
Chunk metadata: `{"file": "07-refund-policy.md", "title": "Refund policy", "heading": "Fresh items", "source": "Refund policy › Fresh items"}`.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `load_help_pages(folder="data/help")` | folder path | `list[Document]` | K1 |
| `split_pages(pages, max_chars=800)` | `list[Document]`, int | `list[Document]` | K2 |
| `build_index(client, embeddings, collection="QuickBasketHelp", folder="data/help")` | client, embeddings, collection, folder | `{"pages": int, "chunks": int}` | K3, K4, K5 |
| `HelpSearch.search(query)` | `str` | `{"found": bool, "results": list[dict], "error": str \| None}` | K6, K7, K8 |

## 5. Screens
CLI: `uv run python -m copilot.cli rebuild-index`.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_K1_load_help_pages_metadata` | K1-a | `tests/test_knowledge.py` |
| `test_K2_split_pages_headings_and_max_chars` | K2-a | `tests/test_knowledge.py` |
| `test_K2_split_pages_no_subheadings` | K2 edge | `tests/test_knowledge.py` |
| `test_K5_build_index_no_duplicates_on_rebuild` | K5-a | `tests/test_knowledge.py` |
| `test_K6_search_returns_top_3_ordered` | K6-a | `tests/test_knowledge.py` |
| `test_K7_search_below_min_score_returns_not_found` | K7-a | `tests/test_knowledge.py` |
| `test_K8_search_handles_client_error_gracefully` | K8-a | `tests/test_knowledge.py` |
| `test_K8_search_empty_query_returns_not_found` | K8 edge | `tests/test_knowledge.py` |

## 7. Risks
- Weaviate Cloud cosine distance vs similarity score: Weaviate returns `distance` (0 = identical) or `score` depending on method; convert cleanly to similarity `score = 1.0 - distance` (clamped `[0.0, 1.0]`) so `min_score=0.6` works consistently across real Weaviate and `FakeWeaviateClient`.
