"""Pre-push check for the RAG layer (person A). Run from the project root:  python verify_rag.py"""
import py_compile
import subprocess
import sys
import uuid
from collections import Counter
from pathlib import Path

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + (f"   -> {detail}" if detail else ""))


def info(msg):
    print("INFO  " + msg)


def run(*args):
    return subprocess.run(list(args), capture_output=True, text=True)


print("\n== 1. Location, branch, files ==")
if not (Path("build_index.py").exists() and Path("retrieval").is_dir()):
    sys.exit("FAIL  Run this from the project root (the folder containing build_index.py).")
check("running from project root", True, str(Path.cwd()))
branch = run("git", "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
check("on branch feature/rag", branch == "feature/rag", branch or "not a git repo")

for f in ["build_index.py", "requirements.txt", ".gitignore", "README.md",
          "retrieval/__init__.py", "retrieval/tagging.py", "retrieval/cache.py",
          "retrieval/retriever.py"]:
    check(f"file exists: {f}", Path(f).exists())

pdfs = sorted(Path("data/corpus").rglob("*.pdf"))
check("4 corpus PDFs in data/corpus", len(pdfs) == 4, f"{len(pdfs)} found")

for f in ["build_index.py", "retrieval/tagging.py", "retrieval/cache.py", "retrieval/retriever.py"]:
    try:
        py_compile.compile(f, doraise=True)
        check(f"compiles: {f}", True)
    except py_compile.PyCompileError as e:
        check(f"compiles: {f}", False, str(e)[:120])

print("\n== 2. Git hygiene ==")
req = Path("requirements.txt").read_text().lower() if Path("requirements.txt").exists() else ""
for p in ["pymupdf", "chromadb", "sentence-transformers"]:
    check(f"requirements.txt lists {p}", p in req)
ign = run("git", "check-ignore", "cache/retrieval/x.json", "chroma_db/x", ".venv/x", ".env").stdout.split()
for p in ["cache/retrieval/x.json", "chroma_db/x", ".venv/x", ".env"]:
    check(f"git ignores {p.split('/')[0]}", p in ign)
tracked = run("git", "ls-files").stdout.splitlines()
bad = [t for t in tracked if t.startswith(("chroma_db/", "cache/", ".venv/")) or t == ".env"
       or "__pycache__" in t]
check("no generated or secret files already tracked", not bad, ", ".join(bad[:3]))
print("      git status (what would be committed):")
for line in run("git", "status", "--short").stdout.splitlines():
    print("        " + line)

print("\n== 3. Index (persistent, tagged) ==")
try:
    import chromadb
    from retrieval.retriever import (retrieve, retrieve_with_meta, CHROMA_PATH, COLLECTION_NAME,
                                     MIN_SCORE, MAX_CHARS)
    col = chromadb.PersistentClient(path=CHROMA_PATH).get_collection(COLLECTION_NAME)
    n = col.count()
    check("index exists on disk and loads", n > 0, f"{n} chunks")
    metas = col.get(include=["metadatas"])["metadatas"]
    check("every chunk has source, page, framework, framework_tag",
          all(all(k in m for k in ("source", "page", "framework", "framework_tag")) for m in metas))
    fw = Counter(m["framework"] for m in metas)
    check("no chunk with framework 'unknown'", "unknown" not in fw, dict(fw))
    for f in ["why_what_how", "canvas_7_fields", "elia_11_elements", "business_input"]:
        check(f"framework present: {f}", f in fw, f"{fw.get(f, 0)} chunks")
    for f in ["canvas_7_fields", "elia_11_elements", "why_what_how"]:
        tags = {m["framework_tag"] for m in metas if m["framework"] == f} - {"None"}
        info(f"{f}: {len(tags)} distinct tags -> {sorted(tags)}")
    r = run(sys.executable, "build_index.py")
    check("second run of build_index.py reloads instead of rebuilding",
          "Loaded existing index" in r.stdout, (r.stderr or r.stdout)[-150:] if r.returncode else "")
except Exception as e:  # noqa: BLE001
    check("index loads", False, f"{type(e).__name__}: {e}")
    print("\nCannot continue: fix the index first (python build_index.py --rebuild).")
    sys.exit(1)

print("\n== 4. Retrieval behaviour ==")
KEYS = {"text", "source", "page", "framework_tag", "score"}
for q in ["how to improve customer experience", "why do companies need digital transformation",
          "privacy and GDPR risks"]:
    res = retrieve(q, use_cache=False)
    check(f"relevant query returns chunks: '{q}'", len(res) > 0,
          f"top score {res[0]['score']}" if res else "empty")
    if res:
        check("   output matches the contract keys", all(set(c) == KEYS for c in res))
for q in ["recipe for chocolate cake", "football world cup results", "capital of France"]:
    m = retrieve_with_meta(q, use_cache=False)
    check(f"nonsense query flagged low_confidence: '{q}'", m["low_confidence"] and m["chunks"] == [])

res = retrieve_with_meta("how to improve customer experience", k=10, use_cache=False)["chunks"]
check(f"context limited to MAX_CHARS ({MAX_CHARS})", sum(len(c["text"]) for c in res) <= MAX_CHARS)
res = retrieve("Alexandra's bikeshop digital roadmap", k=10, use_cache=False)
check("business input document is never returned as reference",
      all("DigitalProf" not in c["source"] for c in res))

print("\n== 5. Filters and cache ==")
res = retrieve("customer needs and digital marketing", framework="canvas_7_fields", use_cache=False)
check("framework filter returns only that framework (canvas)",
      len(res) > 0 and all("Marc-Peter" in c["source"] for c in res), f"{len(res)} chunks")
res = retrieve("privacy and GDPR risks", framework="elia_11_elements", tag="Privacy", use_cache=False)
check("tag filter returns only that tag (Elia / Privacy)",
      len(res) > 0 and all(c["framework_tag"] == "Privacy" for c in res), f"{len(res)} chunks")
q = f"cache test {uuid.uuid4().hex[:8]} digital transformation drivers"
a = retrieve_with_meta(q)
b = retrieve_with_meta(q)
check("cache: first call is a miss, second is a hit", (not a["from_cache"]) and b["from_cache"])
check("cache: cached result identical", a["chunks"] == b["chunks"])

print("\n== Summary ==")
failed = results.count(False)
print(f"{results.count(True)} passed, {failed} failed")
print("ALL GOOD: safe to push." if not failed else "FIX THE FAIL LINES ABOVE BEFORE PUSHING.")
sys.exit(1 if failed else 0)
