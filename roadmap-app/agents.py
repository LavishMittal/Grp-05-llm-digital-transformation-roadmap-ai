
import json
import re
import time

from litellm import completion
from model_router import router


def call_llm(
    prompt,
    task="general",
    complexity="medium",
    criticality="normal",
):
    """
    Model fallback order:
    1. Selected Gemini model
    2. Other Gemini model
    3. Local Ollama model, if enabled

    Returns:
        (JSON result, selected model)
    """

    primary_model = router.select_model(
        task=task,
        complexity=complexity,
        criticality=criticality,
    )

    cloud_models = [
        router.fast_model,
        router.powerful_model,
    ]

    # Put the selected model first.
    cloud_models = list(dict.fromkeys(
        [primary_model] + cloud_models
    ))

    # Add local model as the final fallback.
    models_to_try = cloud_models.copy()

    if router.enable_local:
        models_to_try.append(router.local_model)

    # Remove duplicates while preserving order.
    models_to_try = list(dict.fromkeys(models_to_try))

    last_error = None

    for model in models_to_try:

        is_local = model.startswith("ollama/")

        # Retry cloud models; local model gets one initial attempt
        # and one retry for temporary failures.
        max_attempts = 3 if not is_local else 2

        for attempt in range(max_attempts):

            try:
                print(
                    f"\n[LLM ROUTER] Task: {task}"
                    f"\n[LLM ROUTER] Complexity: {complexity}"
                    f"\n[LLM ROUTER] Model: {model}"
                    f"\n[LLM ROUTER] Attempt: {attempt + 1}/{max_attempts}"
                )

                kwargs = {}

                if is_local:
                    kwargs["api_base"] = "http://localhost:11434"

                response = completion(
                    model=model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are an expert digital transformation "
                                "consultant. Follow the user's instructions. "
                                "Return valid JSON only, without Markdown "
                                "code fences or explanatory text."
                            ),
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    drop_params=True,
                    **kwargs,
                )

                content = response.choices[0].message.content

                if not content:
                    raise ValueError("Empty response from model.")

                content = content.strip()

                # Remove Markdown code fences.
                content = re.sub(
                    r"^```(?:json)?\s*",
                    "",
                    content,
                    flags=re.IGNORECASE,
                )
                content = re.sub(r"\s*```$", "", content)

                # Parse JSON.
                try:
                    result = json.loads(content)
                except json.JSONDecodeError:
                    # Extract JSON object if the model added text around it.
                    match = re.search(
                        r"\{.*\}",
                        content,
                        flags=re.DOTALL,
                    )

                    if not match:
                        raise ValueError(
                            f"{model} did not return valid JSON: {content[:300]}"
                        )

                    result = json.loads(match.group(0))

                if not isinstance(result, dict):
                    raise ValueError(
                        f"{model} returned JSON that is not an object."
                    )

                print(f"[LLM SUCCESS] Model used: {model}")

                return result, model

            except Exception as error:
                last_error = error

                print(f"[LLM ERROR] {model}: {error}")

                # Retry temporary availability, rate-limit and connection
                # errors. For other errors, move to the next model.
                error_text = str(error).lower()

                transient = any(term in error_text for term in [
                    "503",
                    "429",
                    "404",
                    "unavailable",
                    "high demand",
                    "rate limit",
                    "timeout",
                    "connection",
                    "temporarily",
                    "not found",
                ])

                if transient and attempt < max_attempts - 1:
                    wait = 2 ** attempt
                    print(f"[LLM RETRY] Waiting {wait} seconds...")
                    time.sleep(wait)
                    continue

                # Do not retry invalid JSON or other non-transient errors.
                break

        if model != models_to_try[-1]:
            print(f"[LLM FALLBACK] Moving to next model...")

    raise RuntimeError(
        "All configured models failed. "
        f"Last error: {last_error}"
    ) from last_error


class BaseAgent:

    def run(self, prompt, task, complexity="medium",
            criticality="normal"):

        result, model = call_llm(
            prompt,
            task,
            complexity,
            criticality
        )

        return {
            "result": result,
            "model": model
        }


# -------------------------------------------------
# 1. PLANNER AGENT
# -------------------------------------------------

class PlannerAgent(BaseAgent):

    def run(self, company_case):

        prompt = f"""
        Analyze this company case:

        {company_case}

        Extract:
        - Company context
        - Main challenges
        - Business objectives
        - Constraints
        - Opportunities

        Structure the transformation analysis around:

        WHY: Why does the company need transformation?
        WHAT: What should be transformed?
        HOW: How should transformation happen?

        Return JSON with:
        company_context, challenges, objectives,
        constraints, opportunities, why, what, how.
        """

        return super().run(
            prompt,
            task="extraction",
            complexity="medium"
        )


# -------------------------------------------------
# 2. RETRIEVAL / FRAMEWORK AGENT
# -------------------------------------------------

class RetrievalAgent:

    def run(self, planner_result, retriever=None):

        if retriever is None:
            return {
                "result": {
                    "context": [],
                    "sources": [],
                    "retrieval_status": "not_configured"
                },
                "model": "none"
            }

        # Connect this callback to Clémence's RAG
        retrieved = retriever(
            json.dumps(planner_result)
        )

        if isinstance(retrieved, dict):
            context = retrieved.get("context", [])
            sources = retrieved.get("sources", [])
            retrieval_status = retrieved.get(
                "retrieval_status",
                "completed" if context else "no_relevant_evidence",
            )
        else:
            context = retrieved
            sources = []
            retrieval_status = "completed" if context else "no_relevant_evidence"

        return {
            "result": {
                "context": context,
                "sources": sources,
                "retrieval_status": retrieval_status,
            },
            "model": "retrieval_component"
        }


# -------------------------------------------------
# 3. CANVAS ANALYSIS AGENT
# -------------------------------------------------

class CanvasAnalysisAgent(BaseAgent):

    def run(self, planner_result, retrieval_result):

        prompt = f"""
        Analyze the company using the Digital
        Transformation Canvas.

        Business analysis:
        {json.dumps(planner_result)}

        Retrieved documentary context:
        {json.dumps(retrieval_result)}

        Analyze all seven dimensions:

        1. Customer Centricity
        2. New Technologies
        3. Cloud and Data
        4. Digital Business Development
        5. Process Engineering
        6. Digital Leadership & Culture
        7. Digital Marketing

        For each dimension identify:
        - Current challenges
        - Opportunities
        - Recommended improvements

        Base documentary claims on retrieved context.

        Return JSON with a "dimensions" array.
        """

        return super().run(
            prompt,
            task="canvas_analysis",
            complexity="high"
        )


# -------------------------------------------------
# 4. STRATEGIST AGENT
# -------------------------------------------------

class StrategistAgent(BaseAgent):

    def run(self, planner_result, canvas_result,
            retrieval_result):

        prompt = f"""
        Develop a digital transformation strategy.

        Business analysis:
        {json.dumps(planner_result)}

        Canvas analysis:
        {json.dumps(canvas_result)}

        Retrieved context:
        {json.dumps(retrieval_result)}

        Integrate the Elia et al. framework:

        Strategy: Purpose
        Operational pillars: Process, People,
        Platform, Partners, Project
        Value: Product, Performance, Planet
        Pitfalls: Protection, Privacy

        Define:
        - Strategic direction
        - Transformation priorities
        - Expected business value
        - Risks and dependencies

        Return JSON with:
        strategic_direction, priorities, expected_value,
        risks, dependencies.
        """

        return super().run(
            prompt,
            task="strategic_analysis",
            complexity="high",
            criticality="high"
        )


# -------------------------------------------------
# 5. ROADMAP GENERATOR AGENT
# -------------------------------------------------

class RoadmapGeneratorAgent(BaseAgent):

    def run(self, planner_result, canvas_result,
            strategy_result, retrieval_result):

        prompt = f"""
        Generate an actionable digital transformation
        roadmap for the company.

        Business analysis:
        {json.dumps(planner_result)}

        Canvas analysis:
        {json.dumps(canvas_result)}

        Strategy:
        {json.dumps(strategy_result)}

        Documentary context:
        {json.dumps(retrieval_result)}

        Generate concrete initiatives.

        Each initiative must contain:
        - id
        - name
        - description
        - objective
        - priority (High, Medium, Low)
        - timeline
        - owner
        - estimated_effort
        - kpis
        - risks
        - sources

        Prioritize quick wins and realistic implementation.

        Do not invent source references or company facts.

        Return JSON with:
        summary and initiatives.
        """

        return super().run(
            prompt,
            task="roadmap_generation",
            complexity="high",
            criticality="high"
        )


# -------------------------------------------------
# 6. EVALUATOR AGENT
# -------------------------------------------------

class EvaluatorAgent(BaseAgent):

    def run(self, roadmap, company_case):

        prompt = f"""
        Evaluate this digital transformation roadmap.

        Original company case:
        {company_case}

        Generated roadmap:
        {json.dumps(roadmap)}

        Check:
        - Relevance to business objectives
        - Consistency of initiatives
        - Missing transformation dimensions
        - Unrealistic timelines
        - Missing KPIs
        - Unsupported claims
        - Risks and dependencies

        Return JSON with:
        score, strengths, weaknesses,
        recommendations, approved.

        approved must be true or false.
        """

        return super().run(
            prompt,
            task="evaluation",
            complexity="medium"
        )
