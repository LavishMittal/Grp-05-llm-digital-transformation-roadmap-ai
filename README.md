# llm-digital-transformation-roadmap-ai
Multi-agent AI system that uses document retrieval and multiple language models to generate digital transformation roadmaps from business cases. Strategy generation considers protection and privacy risks, and an evaluator checks roadmap consistency.

## Generate a roadmap from plain text

Build the local document index once from the project root:

```bash
python build_index.py
```

Change into `roadmap-app/`, then call the pipeline (with the configured LiteLLM provider credentials available):

```python
from pipeline import generate

roadmap = generate(
    "A mid-sized retailer wants to improve customer experience, automate "
    "manual workflows, and connect customer data within a limited budget."
)
```

`generate()` returns a Python dictionary containing `summary`, `initiatives`,
`sources`, `stages`, and `evaluation`. Each stage records its `name`, selected
`model` (or `retrieval_component` for local retrieval), and a short `summary`.
An empty retrieval is surfaced as `no_relevant_evidence` in the Retrieval stage.
