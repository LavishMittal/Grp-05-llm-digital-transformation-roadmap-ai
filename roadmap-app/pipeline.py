"""Connect the multi-agent roadmap pipeline to the existing local RAG system."""

import json
import sys
from pathlib import Path

# Make the project root importable when this file is run from roadmap-app/.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents import (
    PlannerAgent,
    RetrievalAgent,
    CanvasAnalysisAgent,
    StrategistAgent,
    RoadmapGeneratorAgent,
    EvaluatorAgent,
)

from retrieval.retriever import retrieve


def retrieve_context(query: str, k: int = 5) -> dict:
    """
    Adapter between the multi-agent system and the existing RAG retriever.

    Returns the shape expected by RetrievalAgent:
    {
        "context": [...],
        "sources": [...]
    }
    """
    results = retrieve(query, k=k)

    context = []
    sources = []
    seen_sources = set()

    for chunk in results:
        context.append({
            "text": chunk.get("text", ""),
            "source": chunk.get("source"),
            "page": chunk.get("page"),
            "framework_tag": chunk.get("framework_tag"),
            "score": chunk.get("score"),
        })

        source_name = chunk.get("source")
        if source_name and source_name not in seen_sources:
            seen_sources.add(source_name)
            sources.append({
                "document": source_name,
            })

    return {
        "context": context,
        "sources": sources,
        "retrieval_status": "completed" if context else "no_relevant_evidence",
    }


def _stage(name: str, result: dict) -> dict:
    """Convert an agent response into the API's stage format."""
    data = result.get("result", {})
    if isinstance(data, dict):
        summary = (
            data.get("summary")
            or data.get("strategic_direction")
            or data.get("retrieval_status")
            or data.get("why")
            or f"{name} completed."
        )
        if name == "Canvas Analysis" and isinstance(data.get("dimensions"), list):
            summary = f"Analyzed {len(data['dimensions'])} canvas dimensions."
        elif isinstance(data.get("approved"), bool):
            decision = "Approved" if data["approved"] else "Not approved"
            score = data.get("score")
            summary = f"{decision} (score: {score})." if score is not None else decision
    else:
        summary = str(data)

    return {
        "name": name,
        "model": result.get("model", "unknown"),
        "summary": str(summary),
    }


def _source_list(retrieval_result: dict) -> list:
    """Return unique source records from retrieved chunks."""
    sources = {}
    for source in retrieval_result.get("sources", []):
        if isinstance(source, dict):
            name = source.get("document") or source.get("source")
            if name:
                sources[name] = {"document": name}
        elif isinstance(source, str):
            sources[source] = {"document": source}

    # Also collect source names directly from the retrieved context.
    for chunk in retrieval_result.get("context", []):
        if isinstance(chunk, dict) and chunk.get("source"):
            name = chunk["source"]
            sources[name] = {"document": name}

    return list(sources.values())


def generate_roadmap(company_case: str) -> dict:
    """Run the agents in sequence and return the roadmap API response."""
    if not isinstance(company_case, str) or not company_case.strip():
        raise ValueError("company_case must be a non-empty string.")

    stages = []

    # 1. Planner
    planner = PlannerAgent().run(company_case)
    planner_data = planner["result"]
    stages.append(_stage("Planner", planner))

    # 2. Retrieval / framework grounding
    retrieval = RetrievalAgent().run(
        planner_data,
        retriever=retrieve_context,
    )
    retrieval_data = retrieval["result"]
    stages.append(_stage("Retrieval", retrieval))

    # 3. Digital Transformation Canvas analysis
    canvas = CanvasAnalysisAgent().run(
        planner_data,
        retrieval_data,
    )
    canvas_data = canvas["result"]
    stages.append(_stage("Canvas Analysis", canvas))

    # 4. Strategy
    strategist = StrategistAgent().run(
        planner_data,
        canvas_data,
        retrieval_data,
    )
    strategy_data = strategist["result"]
    stages.append(_stage("Strategist", strategist))

    # 5. Roadmap generation
    generator = RoadmapGeneratorAgent().run(
        planner_data,
        canvas_data,
        strategy_data,
        retrieval_data,
    )
    roadmap_data = generator["result"]
    stages.append(_stage("Roadmap Generator", generator))

    if not isinstance(roadmap_data, dict):
        raise ValueError("Roadmap Generator did not return a JSON object.")

    # 6. Evaluation
    evaluator = EvaluatorAgent()
    evaluation = evaluator.run(roadmap_data, company_case)
    evaluation_data = evaluation["result"]
    stages.append(_stage("Evaluator", evaluation))

    # If rejected, request one revision and evaluate the revised roadmap.
    if evaluation_data.get("approved") is False:
        revision_prompt = {
            "original_roadmap": roadmap_data,
            "evaluation": evaluation_data,
            "instruction": (
                "Revise the roadmap to address the evaluator's weaknesses "
                "and recommendations. Return JSON with summary and initiatives."
            ),
        }

        revised = generator_agent_revision(
            revision_prompt,
            planner_data,
            canvas_data,
            strategy_data,
            retrieval_data,
        )
        roadmap_data = revised["result"]
        stages.append(_stage("Roadmap Revision", revised))

        re_evaluation = evaluator.run(roadmap_data, company_case)
        evaluation_data = re_evaluation["result"]
        stages.append(_stage("Re-evaluation", re_evaluation))

    # Ensure the output follows the application's expected contract.
    initiatives = roadmap_data.get("initiatives", [])
    if not isinstance(initiatives, list):
        raise ValueError("Roadmap Generator must return an initiatives list.")

    return {
        "summary": roadmap_data.get("summary", "Digital transformation roadmap"),
        "initiatives": initiatives,
        "sources": _source_list(retrieval_data),
        "stages": stages,
        "evaluation": evaluation_data,
    }


def generator_agent_revision(
    revision_prompt,
    planner_data,
    canvas_data,
    strategy_data,
    retrieval_data,
):
    """Ask the existing roadmap generator agent to produce a revised roadmap."""
    from agents import RoadmapGeneratorAgent

    # The existing agent accepts these four inputs. Pass the evaluator's
    # feedback as part of the strategy context so it can act on it.
    revised_strategy = {
        **strategy_data,
        "evaluator_feedback": revision_prompt,
    }

    return RoadmapGeneratorAgent().run(
        planner_data,
        canvas_data,
        revised_strategy,
        retrieval_data,
    )


def generate(company_case: str) -> dict:
    """Public entry point for the API."""
    result = generate_roadmap(company_case)

    required = {"summary", "initiatives", "sources", "stages"}
    missing = required.difference(result.keys())
    if missing:
        raise ValueError(f"Pipeline output is missing required keys: {sorted(missing)}")

    # Confirm the response can be serialized by the API.
    json.dumps(result, ensure_ascii=False)
    return result
