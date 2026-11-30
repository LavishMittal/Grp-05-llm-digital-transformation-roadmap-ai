from pathlib import Path
from unittest.mock import patch

import pipeline
from agents import RetrievalAgent
from retrieval import cache as retrieval_cache


COMPANY_CASE = """
A medium-sized retailer wants to improve customer experience,
reduce manual work, and connect customer information across systems.
The transformation must be implemented progressively within a limited budget.
"""


def test_retrieval_cache_is_project_rooted(monkeypatch, tmp_path):
    expected_cache = Path(__file__).resolve().parents[1] / "cache" / "retrieval"
    monkeypatch.chdir(tmp_path)

    assert retrieval_cache.CACHE_DIR == expected_cache


def test_retrieval_agent_preserves_no_evidence_status():
    result = RetrievalAgent().run(
        {"company_context": "A small retailer"},
        retriever=lambda _query: {
            "context": [],
            "sources": [],
            "retrieval_status": "no_relevant_evidence",
        },
    )

    assert result["result"]["retrieval_status"] == "no_relevant_evidence"
    assert result["result"]["context"] == []


def test_retrieve_context_adapter():
    fake_chunks = [
        {
            "text": "Digital transformation should improve customer value.",
            "source": "Digital-Transformation-Canvas-Marc-Peter-English.pdf",
            "page": 4,
            "framework_tag": "Customer Centricity",
            "score": 0.82,
        }
    ]

    with patch("pipeline.retrieve", return_value=fake_chunks):
        result = pipeline.retrieve_context("customer experience")

    assert len(result["context"]) == 1
    assert result["context"][0]["page"] == 4
    assert result["sources"][0]["document"].endswith(".pdf")
    assert result["retrieval_status"] == "completed"


def test_pipeline_output_contract():
    planner = {
        "result": {
            "company_context": "Retail company",
            "challenges": ["Manual processes"],
            "objectives": ["Improve customer experience"],
            "constraints": ["Limited budget"],
            "opportunities": ["Automation"],
            "why": "Improve competitiveness",
            "what": "Customer and operational processes",
            "how": "Progressive implementation",
        },
        "model": "gemini/gemini-2.5-flash",
    }

    retrieval = {
        "result": {
            "context": [
                {
                    "text": "Improve customer value through digital services.",
                    "source": "canvas.pdf",
                    "page": 4,
                }
            ],
            "sources": [{"document": "canvas.pdf"}],
            "retrieval_status": "completed",
        },
        "model": "retrieval_component",
    }

    canvas = {
        "result": {"dimensions": [{"name": "Customer Centricity"}]},
        "model": "gemini/gemini-2.5-pro",
    }

    strategy = {
        "result": {
            "strategic_direction": "Customer-focused transformation",
            "priorities": ["Automate manual processes"],
            "expected_value": ["Faster service"],
            "risks": ["Change resistance"],
            "dependencies": ["Staff training"],
        },
        "model": "gemini/gemini-2.5-pro",
    }

    roadmap = {
        "result": {
            "summary": "A progressive digital transformation roadmap.",
            "initiatives": [
                {
                    "id": "I1",
                    "name": "Customer data integration",
                    "description": "Connect customer information systems.",
                    "objective": "Create a unified customer view.",
                    "priority": "High",
                    "timeline": "0-3 months",
                    "owner": "IT Manager",
                    "estimated_effort": "Medium",
                    "kpis": ["Customer data completeness"],
                    "risks": ["Data migration issues"],
                    "sources": ["canvas.pdf"],
                }
            ],
        },
        "model": "gemini/gemini-2.5-pro",
    }

    evaluation = {
        "result": {
            "score": 85,
            "strengths": ["Clear priorities"],
            "weaknesses": [],
            "recommendations": [],
            "approved": True,
        },
        "model": "gemini/gemini-2.5-flash",
    }

    with (
        patch.object(pipeline, "retrieve_context", return_value={
            "context": retrieval["result"]["context"],
            "sources": retrieval["result"]["sources"],
            "retrieval_status": "completed",
        }),
        patch.object(pipeline.PlannerAgent, "run", return_value=planner),
        patch.object(pipeline.RetrievalAgent, "run", return_value=retrieval),
        patch.object(pipeline.CanvasAnalysisAgent, "run", return_value=canvas),
        patch.object(pipeline.StrategistAgent, "run", return_value=strategy),
        patch.object(pipeline.RoadmapGeneratorAgent, "run", return_value=roadmap),
        patch.object(pipeline.EvaluatorAgent, "run", return_value=evaluation),
    ):
        result = pipeline.generate(COMPANY_CASE)

    assert isinstance(result, dict)
    assert {"summary", "initiatives", "sources", "stages"} <= result.keys()
    assert isinstance(result["initiatives"], list)
    assert isinstance(result["sources"], list)
    assert isinstance(result["stages"], list)

    expected_agents = {
        "Planner",
        "Retrieval",
        "Canvas Analysis",
        "Strategist",
        "Roadmap Generator",
        "Evaluator",
    }
    actual_agents = {stage["name"] for stage in result["stages"]}
    assert expected_agents == actual_agents

    stages_by_name = {stage["name"]: stage for stage in result["stages"]}
    assert stages_by_name["Planner"]["summary"] == "Improve competitiveness"
    assert stages_by_name["Canvas Analysis"]["summary"] == (
        "Analyzed 1 canvas dimensions."
    )
    assert stages_by_name["Evaluator"]["summary"] == "Approved (score: 85)."

    for stage in result["stages"]:
        assert stage["model"]
        assert stage["summary"]

    print("PIPELINE UNIT TESTS PASSED")