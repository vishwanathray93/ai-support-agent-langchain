"""
vector/ingest.py — Phase 5: RAG with ChromaDB

Run this script to ingest FAQ text or PDF files into ChromaDB.
After ingestion, update tools/shared.py to use search_chroma().

Prerequisites:
    ollama pull nomic-embed-text
    pip install chromadb langchain-community

Usage:
    python vector/ingest.py --store demo_store --file docs/faq.txt
    python vector/ingest.py --store demo_store --file docs/policy.pdf
"""

import argparse
import os

# NOTE: Phase 5 only — ChromaDB imports are guarded so the app
# runs fine in Phase 1-4 without chromadb installed.
try:
    import chromadb
    from chromadb.config import Settings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False


CHROMA_DIR = "./chroma_db"
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50


def get_chroma_client():
    if not CHROMA_AVAILABLE:
        raise RuntimeError("ChromaDB not installed. Run: pip install chromadb")
    return chromadb.PersistentClient(path=CHROMA_DIR)


def get_or_create_collection(client, store_id: str):
    """Each store gets its own ChromaDB collection."""
    collection_name = f"store_{store_id.replace('-', '_')}"
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping chunks."""
    words  = text.split()
    chunks = []
    i = 0
    while i < len(words):
        chunk = " ".join(words[i : i + size])
        chunks.append(chunk)
        i += size - overlap
    return chunks


def ingest_text(store_id: str, text: str, source: str = "manual"):
    """Ingest raw text into ChromaDB for a specific store."""
    client     = get_chroma_client()
    collection = get_or_create_collection(client, store_id)
    chunks     = chunk_text(text)

    ids       = [f"{source}_{i}" for i in range(len(chunks))]
    metadatas = [{"source": source, "chunk": i} for i in range(len(chunks))]

    collection.add(documents=chunks, ids=ids, metadatas=metadatas)
    print(f"✅ Ingested {len(chunks)} chunks from '{source}' into store '{store_id}'")


def search_chroma(question: str, store_id: str, n_results: int = 3) -> str:
    """
    Search ChromaDB for relevant FAQ chunks.
    Called from tools/shared.py in Phase 5.
    """
    if not CHROMA_AVAILABLE:
        return "Vector search not available (ChromaDB not installed)."

    try:
        client     = get_chroma_client()
        collection = get_or_create_collection(client, store_id)

        results = collection.query(
            query_texts=[question],
            n_results=n_results
        )

        docs = results.get("documents", [[]])[0]
        if not docs:
            return f"No relevant information found for: {question}"

        return "\n\n---\n\n".join(docs)

    except Exception as e:
        return f"Search error: {str(e)}"


# ─── CLI ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest documents into ChromaDB")
    parser.add_argument("--store", required=True, help="Store ID (e.g. demo_store)")
    parser.add_argument("--file",  required=True, help="Path to .txt or .pdf file")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"❌ File not found: {args.file}")
        exit(1)

    if args.file.endswith(".pdf"):
        try:
            import pypdf
            reader = pypdf.PdfReader(args.file)
            text   = "\n".join(page.extract_text() for page in reader.pages)
        except ImportError:
            print("Install pypdf: pip install pypdf")
            exit(1)
    else:
        with open(args.file, "r", encoding="utf-8") as f:
            text = f.read()

    ingest_text(store_id=args.store, text=text, source=os.path.basename(args.file))
