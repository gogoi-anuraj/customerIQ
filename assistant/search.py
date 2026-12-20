"""Find the project documents that fit a question.

Build or rebuild the index from the project folder:  python -m assistant.search
The first run downloads a small language model (about 80 MB).
"""

import hashlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from etl.config import PROJECT_DIR

DOCS_DIR = Path(__file__).resolve().parent / "docs"
INDEX_DIR = PROJECT_DIR / "data" / "chroma"
EXAMPLES = "query_examples"

# Almost every question about customers depends on this definition, so it is always given.
ALWAYS_GIVEN = ("data_notes", "What counts as an order")


@dataclass(frozen=True)
class Passage:
    """One section of one document."""

    document: str  # file name without .md
    heading: str
    text: str


def read_passages() -> list[Passage]:
    """Split every document at its ## headings."""
    passages = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        for section in path.read_text(encoding="utf-8").split("\n## ")[1:]:
            heading, _, text = section.partition("\n")
            passages.append(Passage(path.stem, heading.strip(), text.strip()))
    return passages


def title(passage: Passage) -> str:
    """churn_definition -> Churn definition"""
    return passage.document.replace("_", " ").capitalize()


def make_embedder():
    """Turns text into numbers, so that similar meanings get similar numbers."""
    return DefaultEmbeddingFunction()  # all-MiniLM-L6-v2, which runs on your own computer


@lru_cache
def get_index():
    """Open the saved index, or build it if the documents have changed."""
    passages = read_passages()
    indexed = [(title(p), p) for p in passages]
    fingerprint = hashlib.sha256(repr(indexed).encode()).hexdigest()[:16]
    client = chromadb.PersistentClient(str(INDEX_DIR), Settings(anonymized_telemetry=False))
    name = f"docs_{fingerprint}"

    existing = {collection.name for collection in client.list_collections()}
    index = client.get_or_create_collection(
        name, embedding_function=make_embedder(), configuration={"hnsw": {"space": "cosine"}}
    )
    if name not in existing or index.count() != len(passages):
        index.upsert(
            ids=[f"{p.document}:{p.heading}" for p in passages],
            # The document's title helps search tell similar passages apart.
            documents=[f"{title(p)}: {p.heading}\n{p.text}" for p in passages],
            metadatas=[{"document": p.document, "heading": p.heading, "text": p.text,
                        "is_example": p.document == EXAMPLES} for p in passages],
        )
        for old in existing - {name}:
            client.delete_collection(old)
    return index


def search(question: str, count: int, examples: bool = False) -> list[Passage]:
    """The closest passages, best first."""
    found = get_index().query(
        query_texts=[question], n_results=count, where={"is_example": examples}
    )
    return [Passage(m["document"], m["heading"], m["text"]) for m in found["metadatas"][0]]


def find_passages(question: str, count: int) -> list[Passage]:
    """The passages to show Gemini: the one that is always given, then the closest ones."""
    fixed = [p for p in read_passages() if (p.document, p.heading) == ALWAYS_GIVEN]
    return fixed + [p for p in search(question, count) if p not in fixed]


def main() -> None:
    print(f"Indexed {get_index().count()} passages")
    for passage in search("What counts as an order?", 3):
        print(f"  {passage.document}: {passage.heading}")


if __name__ == "__main__":
    main()
