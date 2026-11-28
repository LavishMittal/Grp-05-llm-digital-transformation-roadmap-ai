"""Adapter for the team's synchronous roadmap generator."""
import json
import os
from importlib import import_module
from pathlib import Path

target = os.environ.get("ROADMAP_GENERATOR")
MODE = "live" if target else "demo"

if target:
    module, separator, function = target.partition(":")
    if not separator or not module or not function:
        raise ValueError("ROADMAP_GENERATOR must use module:function format.")
    generator = getattr(import_module(module), function)
    if not callable(generator):
        raise TypeError("Configured roadmap generator must be callable.")


def generate(business_case):
    """Return a roadmap in the documented dashboard format."""
    if MODE == "demo":
        file = Path(__file__).with_name("sample_roadmap.json")
        roadmap = json.loads(file.read_text(encoding="utf-8-sig"))
    else:
        roadmap = generator(business_case)
    if not isinstance(roadmap, dict):
        raise ValueError("Roadmap generator must return a dictionary.")
    for field in ("summary", "initiatives", "sources", "stages"):
        if field not in roadmap:
            raise ValueError(f"Roadmap is missing {field}.")
    result = {**roadmap, "mode": MODE}
    json.dumps(result, allow_nan=False)
    return result
