
import os
from pathlib import Path
from dotenv import load_dotenv

ENV_FILE = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=ENV_FILE, override=True)


class ModelRouter:
    def __init__(self):
        self.fast_model = os.getenv(
            "FAST_MODEL", "gemini/gemini-2.5-flash"
        )
        self.powerful_model = os.getenv(
            "POWERFUL_MODEL", "gemini/gemini-2.5-pro"
        )
        self.local_model = os.getenv(
            "LOCAL_MODEL", "ollama/llama3.1"
        )

        self.enable_local = (
            os.getenv("ENABLE_LOCAL_MODEL", "false").lower()
            == "true"
        )

    def select_model(self, task, complexity="medium",
                     criticality="normal"):

        # High-criticality or complex tasks need stronger reasoning
        if complexity == "high" or criticality == "high":
            return self.powerful_model

        # Simple tasks use the economical model
        if task in [
            "extraction",
            "summarization",
            "classification",
            "evaluation"
        ]:
            return self.fast_model

        # Local model for repetitive, low-risk tasks
        if task in [
            "framework_classification",
            "repetitive_analysis"
        ] and self.enable_local:
            return self.local_model

        return self.fast_model


router = ModelRouter()