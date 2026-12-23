"""Help center knowledge base: load, split, index, and search via Weaviate."""

from pathlib import Path
import re
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter


def _extract_title(text: str, fallback: str) -> str:
    """Return the first `# ` Markdown heading or a fallback name."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# ") and not stripped.startswith("## "):
            return stripped[2:].strip()
    return fallback


def load_help_pages(folder: str = "data/help") -> list[Document]:
    """Load every `.md` help page from *folder* as a LangChain Document."""
    base = Path(folder)
    if not base.exists():
        return []

    pages: list[Document] = []
    for path in sorted(base.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        title = _extract_title(content, path.stem)
        pages.append(
            Document(
                page_content=content,
                metadata={"file": path.name, "title": title},
            )
        )
    return pages


def _split_by_h2(text: str) -> list[tuple[str, str]]:
    """Split Markdown text into `(heading, body)` pairs at `## ` headings."""
    parts = re.split(r"(?m)^##\s+", text)
    if len(parts) == 1:
        return [("", text.strip())]

    sections: list[tuple[str, str]] = []
    preamble = parts[0].strip()
    if preamble:
        # Remove top `# title` line if it's the only content in preamble
        lines = [ln for ln in preamble.splitlines() if not ln.strip().startswith("# ")]
        body = "\n".join(lines).strip()
        if body:
            sections.append(("", body))

    for part in parts[1:]:
        lines = part.splitlines()
        heading = lines[0].strip() if lines else ""
        body = "\n".join(lines[1:]).strip()
        if body:
            sections.append((heading, f"## {heading}\n{body}" if heading else body))
        elif heading:
            sections.append((heading, f"## {heading}"))
    return sections


def split_pages(pages: list[Document], max_chars: int = 800) -> list[Document]:
    """Split help pages at `## ` headings and then into chunks of at most *max_chars*."""
    overlap = min(100, max(0, max_chars // 8))
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chars,
        chunk_overlap=overlap,
    )

    chunks: list[Document] = []
    for page in pages:
        file_name = str(page.metadata.get("file", ""))
        title = str(page.metadata.get("title", ""))
        for heading, section_text in _split_by_h2(page.page_content):
            source = f"{title} › {heading}" if heading else title
            sub_docs = splitter.create_documents([section_text])
            for sub in sub_docs:
                text = sub.page_content.strip()
                if not text:
                    continue
                chunks.append(
                    Document(
                        page_content=text,
                        metadata={
                            "file": file_name,
                            "title": title,
                            "heading": heading,
                            "source": source,
                        },
                    )
                )
    return chunks


def build_index(
    client: Any,
    embeddings: Embeddings,
    collection: str = "QuickBasketHelp",
    folder: str = "data/help",
) -> dict[str, int]:
    """Rebuild *collection* in Weaviate with all chunked help pages."""
    pages = load_help_pages(folder)
    chunks = split_pages(pages)
    texts = [c.page_content for c in chunks]
    vectors = embeddings.embed_documents(texts) if texts else []

    if hasattr(client, "upsert_chunks"):
        records = [
            {
                "text": c.page_content,
                "vector": vec,
                "file": c.metadata.get("file", ""),
                "title": c.metadata.get("title", ""),
                "heading": c.metadata.get("heading", ""),
                "source": c.metadata.get("source", ""),
            }
            for c, vec in zip(chunks, vectors)
        ]
        client.upsert_chunks(collection, records)
        return {"pages": len(pages), "chunks": len(chunks)}

    from weaviate.classes.config import Configure, DataType, Property

    if client.collections.exists(collection):
        client.collections.delete(collection)

    col = client.collections.create(
        name=collection,
        vector_config=Configure.Vectors.self_provided(),
        properties=[
            Property(name="text", data_type=DataType.TEXT),
            Property(name="file", data_type=DataType.TEXT),
            Property(name="title", data_type=DataType.TEXT),
            Property(name="heading", data_type=DataType.TEXT),
            Property(name="source", data_type=DataType.TEXT),
        ],
    )

    if chunks:
        with col.batch.dynamic() as batch:
            for c, vec in zip(chunks, vectors):
                batch.add_object(
                    properties={
                        "text": c.page_content,
                        "file": c.metadata.get("file", ""),
                        "title": c.metadata.get("title", ""),
                        "heading": c.metadata.get("heading", ""),
                        "source": c.metadata.get("source", ""),
                    },
                    vector=vec,
                )

    return {"pages": len(pages), "chunks": len(chunks)}


class HelpSearch:
    """Semantic search over the QuickBasket help center collection."""

    def __init__(
        self,
        client: Any,
        embeddings: Embeddings,
        collection: str = "QuickBasketHelp",
        min_score: float = 0.6,
    ) -> None:
        self.client = client
        self.embeddings = embeddings
        self.collection = collection
        self.min_score = min_score
        self._ready = False

    def search(self, query: str) -> dict[str, Any]:
        """Search for up to 3 relevant help chunks above `min_score`."""
        cleaned = (query or "").strip()
        if not cleaned:
            return {"found": False, "results": [], "error": None}

        try:
            if not self._ready and hasattr(self.client, "is_ready") and not self.client.is_ready():
                return {"found": False, "results": [], "error": "Vector store is not ready."}

            query_vec = self.embeddings.embed_query(cleaned)

            if hasattr(self.client, "search"):
                raw_results = self.client.search(self.collection, query_vec, limit=3)
            else:
                from weaviate.classes.query import MetadataQuery

                if not self._ready and not self.client.collections.exists(self.collection):
                    return {"found": False, "results": [], "error": None}

                col = self.client.collections.get(self.collection)
                response = col.query.near_vector(
                    near_vector=query_vec,
                    limit=3,
                    return_metadata=MetadataQuery(distance=True),
                )
                raw_results = []
                for obj in response.objects:
                    dist = obj.metadata.distance if obj.metadata and obj.metadata.distance is not None else 1.0
                    score = max(0.0, min(1.0, 1.0 - float(dist)))
                    props = obj.properties or {}
                    raw_results.append(
                        {
                            "text": str(props.get("text", "")),
                            "source": str(props.get("source", "")),
                            "file": str(props.get("file", "")),
                            "score": round(score, 4),
                        }
                    )

            self._ready = True
            raw_results.sort(key=lambda r: r["score"], reverse=True)
            top = raw_results[:3]
            if not top or top[0]["score"] < self.min_score:
                return {"found": False, "results": [], "error": None}

            return {"found": True, "results": top, "error": None}
        except Exception as exc:
            self._ready = False
            return {"found": False, "results": [], "error": str(exc)}
