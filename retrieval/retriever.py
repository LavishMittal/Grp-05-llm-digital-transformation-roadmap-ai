"""Retriever: semantic search in the persistent Chroma store, with filters, cache and score threshold."""
from functools import lru_cache

import chromadb
from pathlib import Path
from sentence_transformers import SentenceTransformer

from retrieval.cache import make_key, cache_get, cache_set

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHROMA_PATH = str(PROJECT_ROOT / "chroma_db")
COLLECTION_NAME = "dt_corpus"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"   # must be the same at indexing and query time

MIN_SCORE = 0.55   # tuned: nonsense queries top out at ~0.51, relevant ones start at ~0.64
MAX_CHARS = 6000   # total injected context limit (~1500 tokens)


@lru_cache(maxsize=1)
def _model():
    return SentenceTransformer(EMBED_MODEL)


@lru_cache(maxsize=1)
def _collection():
    return chromadb.PersistentClient(path=CHROMA_PATH).get_collection(COLLECTION_NAME)


def retrieve_with_meta(query, k=5, framework=None, tag=None, use_cache=True,
                       min_score=MIN_SCORE, max_chars=MAX_CHARS) -> dict:
    key = make_key(q=query, k=k, fw=framework, tag=tag, ms=min_score, mc=max_chars, m=EMBED_MODEL)
    if use_cache:
        hit = cache_get(key)
        if hit is not None:
            hit["from_cache"] = True
            return hit

    # the business input document is never returned as reference knowledge
    clauses = [{"framework": {"$ne": "business_input"}}]
    if framework:
        clauses.append({"framework": framework})
    if tag:
        clauses.append({"framework_tag": tag})
    where = clauses[0] if len(clauses) == 1 else {"$and": clauses}

    emb = _model().encode(query, normalize_embeddings=True).tolist()
    res = _collection().query(query_embeddings=[emb], n_results=k, where=where,
                              include=["documents", "metadatas", "distances"])

    chunks, total = [], 0
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        score = round(1 - dist, 4)          # cosine distance -> similarity
        if score < min_score:
            continue
        if total + len(doc) > max_chars:
            break
        total += len(doc)
        chunks.append({"text": doc, "source": meta.get("source"), "page": meta.get("page"),
                       "framework_tag": meta.get("framework_tag"), "score": score})

    out = {"chunks": chunks, "low_confidence": len(chunks) == 0, "from_cache": False}
    if use_cache:
        cache_set(key, out)
    return out


def retrieve(query, k=5, framework=None, tag=None, use_cache=True) -> list:
    """Contract function: list of {text, source, page, framework_tag, score}. Empty list = not enough evidence."""
    return retrieve_with_meta(query, k, framework, tag, use_cache)["chunks"]
