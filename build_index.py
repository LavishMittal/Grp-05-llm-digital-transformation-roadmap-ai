"""Build the persistent Chroma index ONCE, then reuse it.

Usage:  python build_index.py            (builds only if no index exists)
        python build_index.py --rebuild  (wipes and rebuilds)
"""
import shutil
import sys
from collections import Counter
from pathlib import Path

import pymupdf as fitz  # PyMuPDF
import chromadb
from sentence_transformers import SentenceTransformer

from retrieval.tagging import tag_all
from retrieval.retriever import CHROMA_PATH, COLLECTION_NAME, EMBED_MODEL

CORPUS_DIR = Path("data/corpus")
CHUNK_CHARS = 1200   # about 300 tokens
OVERLAP_CHARS = 150   # about 12% overlap


def chunk_text(text: str, size=CHUNK_CHARS, overlap=OVERLAP_CHARS):
    text = " ".join(text.split())
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):                      # try to cut at a sentence end
            cut = text.rfind(". ", start + size // 2, end)
            if cut != -1:
                end = cut + 1
        piece = text[start:end].strip()
        if len(piece) > 100:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def load_chunks():
    ids, docs, metas = [], [], []
    for pdf in sorted(CORPUS_DIR.rglob("*.pdf")):
        with fitz.open(pdf) as doc:
            for page_num, page in enumerate(doc, start=1):
                for i, ch in enumerate(chunk_text(page.get_text())):
                    ids.append(f"{pdf.stem}-p{page_num}-c{i}")
                    docs.append(ch)
                    metas.append({"source": pdf.name, "page": page_num})
    # two-pass tagging needs all chunks of the corpus at once
    tags = tag_all([(d, m["source"]) for d, m in zip(docs, metas)])
    for meta, t in zip(metas, tags):
        meta.update(t)
    return ids, docs, metas


def main():
    if "--rebuild" in sys.argv and Path(CHROMA_PATH).exists():
        shutil.rmtree(CHROMA_PATH)

    client = chromadb.PersistentClient(path=CHROMA_PATH)
    col = client.get_or_create_collection(COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
    if col.count() > 0:
        print(f"Loaded existing index ({col.count()} chunks). Nothing recomputed.")
        return

    ids, docs, metas = load_chunks()
    if not docs:
        sys.exit("No chunks found. Is data/corpus/ filled with PDFs?")
    print(f"{len(docs)} chunks from {len(set(m['source'] for m in metas))} PDFs. Embedding...")

    model = SentenceTransformer(EMBED_MODEL)
    embeddings = model.encode(docs, normalize_embeddings=True, show_progress_bar=True).tolist()
    for i in range(0, len(ids), 500):
        col.add(ids=ids[i:i + 500], documents=docs[i:i + 500],
                metadatas=metas[i:i + 500], embeddings=embeddings[i:i + 500])

    print(f"Index built: {col.count()} chunks saved in '{CHROMA_PATH}'.")
    print("\nChunks per (source, framework, tag):")
    counts = Counter((m["source"], m["framework"], m["framework_tag"]) for m in metas)
    for (src, fw, tag), n in sorted(counts.items()):
        print(f"  {src[:45]:45} {fw:18} {tag:30} {n}")


if __name__ == "__main__":
    main()
