"""Disk cache for retrieval results (saves time and avoids recomputation)."""
import hashlib
import json
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parents[1] / "cache" / "retrieval"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
STATS = {"hits": 0, "misses": 0}


def make_key(**params) -> str:
    raw = json.dumps(params, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def cache_get(key: str):
    f = CACHE_DIR / f"{key}.json"
    if f.exists():
        STATS["hits"] += 1
        return json.loads(f.read_text(encoding="utf-8"))
    STATS["misses"] += 1
    return None


def cache_set(key: str, value) -> None:
    (CACHE_DIR / f"{key}.json").write_text(
        json.dumps(value, ensure_ascii=False), encoding="utf-8")


def cache_stats() -> dict:
    total = STATS["hits"] + STATS["misses"]
    return {**STATS, "hit_rate": round(STATS["hits"] / total, 2) if total else 0.0}
