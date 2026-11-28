"""Retrieval evaluation for the report: compares chunk sizes on 10 test questions.

Run from the project root:  python eval_retrieval.py
Builds temporary in-memory indexes (your real chroma_db/ is not touched).
"""
import numpy as np
import pymupdf
from sentence_transformers import SentenceTransformer

from build_index import chunk_text, CORPUS_DIR
from retrieval.retriever import EMBED_MODEL
from retrieval.tagging import tag_all

TOP_K = 5
CONFIGS = [(2400, 300), (1200, 150), (600, 75)]   # (chunk chars, overlap chars)

# (question, expected framework, expected tag or None)
TEST_SET = [
    ("Why should a company transform digitally? What are the main drivers?", "why_what_how", "Why"),
    ("What are the three guiding questions of the IMD/Cisco framework?", "why_what_how", None),
    ("How do customer expectations and competitors push companies to change?", "why_what_how", None),
    ("What are the 7 action fields of the digital transformation canvas?", "canvas_7_fields", None),
    ("How can a company use cloud and smart data?", "canvas_7_fields", "Cloud and Data"),
    ("How should digital marketing and social media be used?", "canvas_7_fields", "Digital Marketing"),
    ("What leadership and culture change does digital transformation need?", "canvas_7_fields", "Digital Leadership & Culture"),
    ("Which privacy and data protection risks must be considered?", "elia_11_elements", "Privacy"),
    ("How does the transformation affect sustainability and the environment?", "elia_11_elements", "Planet"),
    ("How do partners and platforms support the transformation?", "elia_11_elements", None),
]


def build_index(size, overlap, model):
    docs, metas = [], []
    for pdf in sorted(CORPUS_DIR.rglob("*.pdf")):
        with pymupdf.open(pdf) as d:
            for page_num, page in enumerate(d, start=1):
                for ch in chunk_text(page.get_text(), size, overlap):
                    docs.append(ch)
                    metas.append({"source": pdf.name, "page": page_num})
    for m, t in zip(metas, tag_all([(d, m["source"]) for d, m in zip(docs, metas)])):
        m.update(t)
    keep = [i for i, m in enumerate(metas) if m["framework"] != "business_input"]
    docs, metas = [docs[i] for i in keep], [metas[i] for i in keep]
    emb = np.asarray(model.encode(docs, normalize_embeddings=True))
    return docs, metas, emb


def evaluate(size, overlap, model):
    docs, metas, emb = build_index(size, overlap, model)
    fw_top1, fw_prec, tag_hits, tag_total, chars, misses = 0, 0.0, 0, 0, 0, []
    for question, exp_fw, exp_tag in TEST_SET:
        q = np.asarray(model.encode(question, normalize_embeddings=True))
        top = np.argsort(-(emb @ q))[:TOP_K]
        got = [metas[i] for i in top]
        fw_top1 += got[0]["framework"] == exp_fw
        fw_prec += sum(m["framework"] == exp_fw for m in got) / TOP_K
        chars += sum(len(docs[i]) for i in top)
        if exp_tag:
            tag_total += 1
            ok = any(m["framework_tag"] == exp_tag for m in got)
            tag_hits += ok
            if not ok:
                misses.append(f"    tag miss ({size}): '{question[:55]}...' expected {exp_tag}, "
                              f"got {[m['framework_tag'] for m in got]}")
        if got[0]["framework"] != exp_fw:
            misses.append(f"    top-1 miss ({size}): '{question[:55]}...' expected {exp_fw}, got {got[0]['framework']}")
    n = len(TEST_SET)
    return {"size": size, "overlap": overlap, "chunks": len(docs), "top1": fw_top1 / n,
            "prec": fw_prec / n, "tag": tag_hits / max(tag_total, 1),
            "ctx": chars // n, "misses": misses}


def main():
    print(f"Loading embedding model {EMBED_MODEL} ...")
    model = SentenceTransformer(EMBED_MODEL)
    rows = [evaluate(s, o, model) for s, o in CONFIGS]

    print(f"\n{len(TEST_SET)} test questions, top-{TOP_K} retrieval (business input excluded)\n")
    print("| Chunk size (chars) | Overlap | Chunks | Right framework at rank 1 | Right framework in top-5 (avg) "
          "| Right tag in top-5 | Avg context sent (chars) |")
    print("|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['size']} | {r['overlap']} | {r['chunks']} | {r['top1']:.0%} | {r['prec']:.0%} "
              f"| {r['tag']:.0%} | {r['ctx']} |")
    print("\nMisses (useful for the discussion in the report):")
    any_miss = False
    for r in rows:
        for line in r["misses"]:
            print(line)
            any_miss = True
    if not any_miss:
        print("    none")


if __name__ == "__main__":
    main()
