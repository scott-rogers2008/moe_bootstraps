# `run` (`src/kernel/experts/growth_expert.py`)

# Design Note: `run` in `src/kernel/experts/growth_expert.py`

## 1. Purpose & First Principles
**Core Function**: Orchestrates the **Growth Expert's reasoning loop** to bridge theoretical attribution mechanics with actionable experimentation.

**First Principles**:
*   **Context-Aware Reasoning**: The expert cannot operate in a vacuum; it requires grounding in *actual* system behavior (exemplars) rather than generic knowledge.
*   **Influence-Weighted Learning**: By filtering exemplars based on `cumulative_influence`, the system prioritizes high-leverage data points, ensuring the expert's advice is derived from statistically significant cases.
*   **Closed-Loop Optimization**: The output isn't just an explanation; it is a hypothesis generator ("concrete next experiment") designed to feed back into the training pipeline, driving iterative model improvement.

## 2. Data & State Flow

### Inputs
*   `objective` (`str`): The specific user query or research goal (e.g., "Why did this sample fail?").
*   `self.profile`: Pre-fetched system instructions and persona constraints.

### Processing Pipeline
1.  **Retrieval**: Fetches top-3 relevant exemplars via `fetch_relevant_exemplars`.
    *   *Filtering Logic*: Implicitly ranks by relevance to the objective, likely using semantic similarity or influence score thresholds.
2.  **Context Construction**: Formats retrieved data into a structured text block (`ex_txt`).
    *   Includes metadata: Sample ID, Cumulative Influence score, and Input/Output pairs.
    *   Fallback: Handles empty retrieval gracefully with a "No attribution training samples seeded yet" message.
3.  **Prompt Engineering**: Injects context, objective, and persona into a fixed template to constrain the LLM's output to **Mathematical Mechanics** + **Actionable Experimentation**.
4.  **Generation**: Executes inference via `self.generate` with low temperature (`0.15`) to enforce deterministic, logical reasoning over creative exploration.

### Return Contract
Returns a standardized dictionary suitable for downstream logging or orchestration:
```python
{
    "expert_id": str,       # Traceability
    "output": str,          # The expert's response (Explanation + Experiment)
    "citations": List[str], # References to specific sample IDs used in reasoning
    "verification": {"passed": bool} # Static pass flag (implies no runtime validation step here)
}
```

## 3. Failure Modes & Invariants

| Category | Risk Scenario | Mitigation / Constraint |
| :--- | :--- | :--- |
| **Data Scarcity** | `fetch_relevant_exemplars` returns an empty list (cold start). | Handled via the `or` fallback string in `ex_txt`, preventing prompt injection of empty blocks. |
| **Hallucinated Citations** | LLM invents sample IDs or influence scores not present in `exemplars`. | Mitigated by `temperature=0.15` (low randomness) and strict formatting constraints in the prompt template. |
| **Logic Drift** | Expert provides generic advice instead of specific mathematical mechanics. | Enforced by the explicit instruction: *"Explain the mathematical Data Attribution / Influence Function mechanics clearly"*. |
| **State Consistency** | `self.get_profile()` returns stale or corrupted system instructions. | Relies on upstream integrity; if `profile` is missing keys, prompt formatting will likely crash (requires upstream validation). |

### Architectural Invariants
*   **Determinism**: Low temperature ensures consistent behavior for the same input/objective pair across runs.
*   **Traceability**: Every output must be linkable to specific `sample_id`s via the `citations` field.
*   **Actionability**: The response *must* contain a "concrete next experiment"; purely theoretical answers are architecturally discouraged by the prompt template.
