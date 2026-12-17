#!/usr/bin/env python3
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from poma import PrimeCut, generate_cheatsheets, unpack


load_dotenv()


STORE = Path("store")


#############
# Ingestion #
#############


def ingest(src: str) -> None:
    """Chunk a document and keep the result as a .poma archive in the store."""

    if not os.getenv("POMA_API_KEY"):
        sys.exit("❌  Set POMA_API_KEY in your shell or .env file!")

    src_path = Path(src)
    if not src_path.is_file():
        sys.exit(f"File not found: {src}")

    STORE.mkdir(exist_ok=True)
    archive = f"{src_path.name}.poma"

    print(f"🪄 Chunking {src_path.name} ...")
    try:
        with PrimeCut() as client:  # reads POMA_API_KEY
            result = client.ingest(
                src_path, show_progress=True, download_dir=STORE, filename=archive
            )
    except Exception as exception:
        sys.exit(f"Error processing document: {exception}")

    print(f"✅ Saved to {STORE / archive}")
    print("\n📊 Document Structure Overview:")
    print(f"  • Document: {src_path.name}")
    print(f"  • Chunks: {len(result.chunks)}")
    print(f"  • Chunksets: {len(result.chunksets)}")
    print("  • Ready for retrieval with 'python example.py retrieve <query>'")


#############
# Retrieval #
#############


def _tokenize(text: str) -> set[str]:
    """Simple tokenization for keyword matching."""
    return set(re.findall(r"[\w']+", text.lower()))


def retrieve(query: str, top_k: int = 2) -> None:
    """Find the best chunksets per document and build one cheatsheet for each."""

    archives = sorted(STORE.glob("*.poma"))
    if not archives:
        sys.exit(
            "No documents found in store. Run 'python example.py ingest <file>' first."
        )

    print(f"🔍 Searching for: '{query}'")
    query_tokens = _tokenize(query)
    found = False

    for archive in archives:
        result = unpack(archive)

        # Simple keyword matching (replace with vector search in production)
        scored = [(len(query_tokens & _tokenize(cs.to_embed)), cs) for cs in result.chunksets]
        hits = sorted((s for s in scored if s[0] > 0), key=lambda s: s[0], reverse=True)
        if not hits:
            continue
        found = True

        cheatsheets = generate_cheatsheets(
            relevant_chunksets=[cs for _, cs in hits[:top_k]],
            all_chunks=result.chunks,
        )
        print(f"\n📚 Cheatsheet for '{query}' from document '{archive.stem}'\n{'-' * 80}")
        print(cheatsheets[0]["content"])
        print("-" * 80)

    if not found:
        print("No relevant information found.")
        return

    print("These cheatsheets preserve each document's hierarchical structure,")
    print("making them ideal context for LLM prompts.")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("ingest", "retrieve"):
        sys.exit("Usage: python example.py [ingest <file> | retrieve <query>]")
    if sys.argv[1] == "ingest":
        ingest(sys.argv[2])
    else:
        retrieve(" ".join(sys.argv[2:]))
