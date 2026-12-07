# `run` (`src/kernel/experts/feynman_simplifier.py`)

# Design Note: `run` in `src/kernel/experts/feynman_simplifier.py`

## 1. Purpose & First Principles
The `run` method acts as the **execution engine** for the "Feynman" expert persona within the kernel. Its primary architectural responsibility is to bridge raw user queries with pedagogical output by enforcing a specific cognitive constraint: **explainability via analogy**.

*   **First Principle**: Complex technical concepts must be grounded in intuitive, zero-jargon analogies before abstract mechanisms are introduced.
*   **System Role**: It transforms the LLM from a generic information retriever into a structured teacher. It does not just fetch facts; it curates context to force the model into a specific "patient teacher" mode, ensuring outputs are accessible to non-experts while maintaining factual grounding.

## 2. Data & State Flow

### Inputs
*   `objective` (`str`): The user's query or concept to be explained.
*   `self`: Contains the expert configuration (`expert_id`, `profile`) and the graph database client (`gs`).

### Processing Pipeline
1.  **Contextual Embedding**:
    *   Converts the `objective` into a vector representation (`q_vec`) using `embed_doc_text`. This enables semantic search over the knowledge base.
2.  **Graph Retrieval (Vector Index)**:
    *   Executes a Cypher query against the Neo4j graph index (`db.idx.vector.queryNodes`).
    *   **Query Logic**: Finds nodes in the `Chunk` index with embeddings similar to `q_vec` (threshold score $\ge$ 0.55).
    *   **Path Traversal**: Matches these chunks back to their source `Document` nodes to extract provenance (`d.path`).
    *   **Content Extraction**: Retrieves up to 1200 characters of text per matching chunk.
3.  **Context Construction**:
    *   Aggregates results into `grounded_block`.
    *   **Fallback Logic**: If no chunks meet the score threshold (or retrieval fails), defaults to a "first principles" instruction set rather than hallucinating from empty context.
4.  **Prompt Synthesis**:
    *   Injects the system profile, retrieved context, and the objective into a rigid prompt template.
    *   The template enforces a strict 3-step output structure: *Analogy → Mechanism Mapping → Takeaway*.
5.  **Inference**:
    *   Calls `self.generate` with conservative parameters (`temperature=0.2`, `think=False`) to ensure deterministic, concise adherence to the prompt constraints.

### Return Contract
Returns a standardized dictionary:
```python
{
    "expert_id": str,       # Identifies which expert persona generated this
    "output": str,          # The final pedagogical explanation
    "citations": List[str], # Unique list of document paths (preserving order)
    "verification": {"passed": True} # Static flag indicating successful execution
}
```

## 3. Failure Modes & Invariants

### Critical Edge Cases
*   **Empty Retrieval**: If the vector search yields no results above the `0.55` threshold, the system gracefully degrades to a "first principles" explanation mode. This prevents the model from hallucinating context or returning an empty string.
*   **Graph Query Failure**: The entire retrieval block is wrapped in a broad `try...except`. If the graph connection drops or the Cypher syntax fails, the code silently ignores the error and proceeds with the fallback "No local notes matched" path.
    *   *Risk*: Silent failure masking might hide infrastructure issues (e.g., DB downtime).
*   **Truncation Artifacts**: The `[:1200]` character limit on chunks risks cutting off sentences mid-stream. While mitigated by the fallback logic, it may still result in incomplete context if a crucial definition is split.

### Architectural Invariants
*   **Determinism**: By setting `temperature=0.2`, the function guarantees consistent output for identical inputs, which is critical for evaluation pipelines.
*   **Provenance Integrity**: Citations are deduplicated via `dict.fromkeys` while preserving insertion order, ensuring the user sees unique sources without repetition.
*   **Safety Boundary**: The explicit instruction "NOT a cliff face" acts as a guardrail against overly dense or jargon-heavy responses, enforcing the core design constraint of accessibility.
