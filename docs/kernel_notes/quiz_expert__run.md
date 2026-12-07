# `run` (`src/kernel/experts/quiz_expert.py`)

# Design Note: `QuizExpert.run`

## 1. Purpose & First Principles
**Purpose**: Orchestrates the retrieval-augmented generation (RAG) pipeline for a specific user objective, triggering an interactive quiz session grounded in verified knowledge sources.

**First Principles**:
*   **Grounding over Hallucination**: The system must never generate answers without explicit evidence. It enforces a strict "retrieve-then-generate" flow where the LLM's context is limited to retrieved chunks or curated exemplars.
*   **Stateless Execution**: The function treats `objective` as an immutable trigger. It does not maintain long-term state; instead, it queries the current graph state (`active_quiz`) and returns a snapshot of the result.
*   **Fallback Hierarchy**: Implements a three-tier retrieval strategy to maximize recall while minimizing latency:
    1.  **Exact/Keyword Match** (Low latency, high precision).
    2.  **Vector Semantic Search** (High recall, handles nuance).
    3.  **Curated Exemplars** (Domain-specific fallback when no direct text exists).

## 2. Data & State Flow

### Inputs
*   `objective` (`str`): The user's query or topic to be turned into a quiz question.

### Execution Logic
1.  **State Check**: Verifies if an active quiz session exists (`self.active_quiz`). If true, it grades the existing attempt and returns immediately.
2.  **Tier 1: Keyword Graph Query**:
    *   Queries `document_rag_graph` for exact or substring matches against the first 80 characters of the objective.
    *   *Constraint*: Limits results to 1 match to ensure determinism in this tier.
3.  **Tier 2: Vector Semantic Search**:
    *   Triggered only if Tier 1 yields no results.
    *   Embeds the `objective` and performs a nearest-neighbor search on the `Chunk` node index (`embedding`).
    *   *Threshold*: Filters for scores $\ge$ 0.55 to ensure semantic relevance.
4.  **Tier 3: Exemplar Fallback**:
    *   Triggered if both graph tiers fail.
    *   Fetches up to 2 relevant training exemplars (few-shot prompts) based on the objective.
    *   Constructs a context string from these examples.

### Return Contract
Returns a standardized `dict` adhering to the system's agent protocol:
```python
{
    "expert_id": str,          # Unique identifier for this expert instance
    "output": str,             # The generated quiz message or graded result
    "citations": List[str],    # List of source paths or sample IDs grounding the output
    "verification": {"passed": bool} # Explicit pass/fail flag (always True unless system error)
}
```

## 3. Failure Modes & Invariants

### Critical Edge Cases
*   **Empty Graph State**: If `document_rag_graph` is empty or unindexed, Tier 1 and 2 will fail silently, forcing reliance on Tier 3 (exemplars).
*   **Vector Index Corruption**: The `try...except` block around the vector query catches index errors. If the embedding index is missing or corrupted, the system degrades gracefully to keyword search or exemplars.
*   **Threshold Miss**: If no vector matches exceed the `0.55` similarity threshold, the system treats this as a "no match" and proceeds to Tier 3.

### Invariants
*   **Grounding Requirement**: A valid response (`output`) must always be accompanied by a non-empty `citations` list derived from the retrieval step. The function never returns an empty citation list for a generated quiz.
*   **Context Truncation**: Source context passed to `start_quiz` is strictly capped at 1500 characters (`chunk_text[:1500]`) to prevent token overflow in the LLM context window.
*   **Deterministic Fallback**: The system guarantees a response even on total failure (Tier 4), providing a clear error message instructing the user to run `sync` or `research`. This prevents silent failures where the agent returns nothing.
