"""LLM-free framework tagging.

1) Source document -> framework (canvas_7_fields / elia_11_elements / why_what_how / business_input)
2) Keyword scoring per chunk -> specific tag (a canvas field, an Elia element, Why/What/How)

Scoring is two-pass: a generic word like "process" appears in almost every chunk, so a tag whose
keywords match everywhere is down-weighted (inverse of its average score in the document). Rare
but specific tags (Platform, Partners, Cloud and Data...) are therefore no longer drowned out.
"""
import re
from collections import defaultdict

# Source filename (lowercase substring) -> framework. First match wins.
SOURCE_RULES = [
    ("roadmap",                         "business_input"),    # Bikeshop roadmap (input case, not reference)
    ("marc-peter",                      "canvas_7_fields"),   # Peter 2018
    ("for-2024-business",               "elia_11_elements"),  # Elia et al. 2024
    ("digital-business-transformation", "why_what_how"),      # Wade 2015
]


def framework_from_source(filename: str) -> str:
    name = filename.lower()
    for key, fw in SOURCE_RULES:
        if key in name:
            return fw
    return "unknown"


CANVAS = {
    "Customer Centricity": ["customer", "client", "segment", "persona", "user experience",
                            "customer journey", "customer needs"],
    "New Technologies": ["technolog", "artificial intelligence", "internet of things", "iot",
                         "blockchain", "robotics", "5g", "machine learning", "innovation"],
    "Cloud and Data": ["cloud", "big data", "smart data", "data analytics", "data-driven", "data storage",
                       "data management", "data security", "database", "data protection", "analytics",
                       "it system", "it security", "data "],
    "Digital Business Development": ["business model", "business development", "new business",
                                     "digital business", "revenue", "digital product",
                                     "digital service", "value proposition", "start-up", "startup"],
    "Process Engineering": ["process", "automation", "workflow", "efficiency", "streamlin",
                            "digitise", "digitize", "lean "],
    "Digital Leadership & Culture": ["leadership", "culture", "change management", "mindset",
                                     "skills", "employee", "agile", "training", "organisation"],
    "Digital Marketing": ["marketing", "social media", "seo", "content", "online", "e-commerce",
                          "campaign", "website", "brand"],
}

WADE = {
    "Why": ["why transform", "customer expectation", "competitor", "disruption", "driver",
            "pressure", "motivation", "reason", "threat", "opportunit"],
    "What": ["what to transform", "customer engagement", "operational process",
             "business model", "transformation area", "product", "what "],
    "How": ["how to transform", "journey", "roadmap", "governance", "capabilit",
            "implementation", "leadership", "execution"],
}

ELIA = {
    "Purpose": ["purpose", "rationale", "strategic goal", "vision", "objective", "why "],
    "Process": ["process", "workflow", "operations", "operational"],
    "People": ["people", "skills", "talent", "stakeholder", "employee", "culture", "human"],
    "Platform": ["platform", "infrastructure", "architecture", "technology stack", "it system",
                 "information system", "digital technolog"],
    "Partners": ["partner", "ecosystem", "supplier", "alliance", "collaborat", "third part"],
    "Project": ["project", "budget", "timing", "initiative", "portfolio", "milestone"],
    "Product": ["product", "service offering", "value proposition", "offering"],
    "Performance": ["performance", "kpi", "metric", "roi", "indicator", "measure"],
    "Planet": ["planet", "sustainab", "environment", "carbon", "green", "climate", "esg"],
    "Protection": ["protection", "cybersecurity", "security", "risk", "resilience", "threat"],
    "Privacy": ["privacy", "gdpr", "personal data", "data protection", "consent", "confidential"],
}

KEYWORDS = {
    "canvas_7_fields": CANVAS,
    "why_what_how": WADE,
    "elia_11_elements": ELIA,
}

MIN_RAW_SCORE = 2.0   # a chunk needs at least this many keyword hits to get a tag


def raw_scores(text: str, framework: str) -> dict:
    """Keyword hit count per tag for one chunk (a keyword in the first 120 chars counts extra)."""
    rules = KEYWORDS.get(framework)
    if not rules:
        return {}
    low = text.lower()
    head = low[:120]
    scores = {}
    for tag, kws in rules.items():
        s = 0.0
        for kw in kws:
            s += len(re.findall(re.escape(kw), low)) + (2 if kw in head else 0)
        scores[tag] = s
    return scores


def tag_all(items):
    """items: list of (text, source_filename). Returns a list of {'framework', 'framework_tag'}.

    Two passes: (1) raw scores for all chunks, (2) weight each tag by 1 / (1 + its mean score in
    that framework), then pick the best weighted tag for each chunk.
    """
    fws = [framework_from_source(fn) for _, fn in items]
    raws = [raw_scores(text, fw) for (text, _), fw in zip(items, fws)]

    sums, counts = defaultdict(float), defaultdict(int)
    for fw, r in zip(fws, raws):
        for tag, s in r.items():
            sums[(fw, tag)] += s
        if r:
            counts[fw] += 1

    out = []
    for fw, r in zip(fws, raws):
        tag = "None"   # Chroma metadata cannot store Python None
        best, best_w = None, 0.0
        for t, s in r.items():
            if s < MIN_RAW_SCORE:
                continue
            mean = sums[(fw, t)] / max(counts[fw], 1)
            w = s / (1.0 + mean)
            if w > best_w:
                best, best_w = t, w
        if best:
            tag = best
        out.append({"framework": fw, "framework_tag": tag})
    return out
