# Spec: Help Center Knowledge Base (RAG)

- Feature: 04 Knowledge Base
- Status: Done

## 1. Goal
Index QuickBasket's Markdown help pages (`data/help/`) into Weaviate Cloud (using Voyage AI embeddings) so the customer assistant can search and cite accurate help articles with a minimum relevance cutoff.

## 2. User stories
- As a customer, I want my help questions answered from official help pages with clear source citations, or told "not found" if no relevant page exists.
- As staff/developer, I want a `rebuild-index` command that cleanly refreshes the vector index without duplicates.

## 3. Rules
- K1: The help pages in `data/help/` are the only source for help answers. Each page is a Markdown file with a `# ` title and `## ` sections.
- K2: Pages are split into chunks at `## ` headings. Long sections are split into chunks of at most 800 characters with a small overlap. Each chunk remembers `file`, `title`, `heading`, and `source` (`"Title › Heading"`).
- K3: Every chunk is embedded with the embedding model from settings; searches use the same model.
- K4: Chunks and embeddings are stored in the Weaviate collection named in settings.
- K5: Rebuilding deletes the collection if it exists, creates it again, and stores every chunk. Running it twice gives the exact same page and chunk counts (no duplicates).
- K6: Searching returns at most 3 results, best score first, each with `text`, `source`, `file`, and `score`.
- K7: If the best score is below `min_score` (from settings), `found` is `False` and `results` is empty.
- K8: If Weaviate or embeddings cannot be reached, `search` returns `found=False`, `results=[]`, and a clear `error` string without crashing.

## 4. Acceptance criteria
- K1-a: `load_help_pages("data/help")` loads all 20 `.md` files with `file` and `title` metadata.
- K2-a: `split_pages` splits at `## ` headings, sets `source = "Title › Heading"`, and keeps every chunk `<= max_chars`.
- K5-a: `build_index` returns `{"pages": 20, "chunks": N}` and running it twice produces the same chunk count without duplicates.
- K6-a: `HelpSearch.search` returns at most 3 results ordered by descending `score`, each with `text`, `source`, `file`, `score`.
- K7-a: When best score is `< min_score`, `search` returns `{"found": False, "results": [], "error": None}`.
- K8-a: When the vector client raises an exception, `search` returns `{"found": False, "results": [], "error": "..."}` and does not crash.

## 5. Edge cases
- Empty query string returns `{"found": False, "results": [], "error": None}` without crashing.
- A page with no `## ` headings uses `title` as `source` and `heading=""`.
- Searching an empty or non-existent collection returns `found=False` cleanly.

## 6. Not included
- Customer agent tools (`search_help` tool) — Feature 5.
- Hybrid keyword search — Bonus.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Which vector DB? | Weaviate Cloud (`WEAVIATE_URL`, `WEAVIATE_API_KEY`, `WEAVIATE_COLLECTION`). |

## 8. Change log
- v1 (2026-12-21): initial spec for Feature 4 with Weaviate Cloud.
