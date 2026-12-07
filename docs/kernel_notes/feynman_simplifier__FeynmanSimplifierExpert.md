# `FeynmanSimplifierExpert` (`src/kernel/experts/feynman_simplifier.py`)

# `FeynmanSimplifierExpert` Design Note

## 1. Purpose & First Principles
**Role:** Level 1 Intuitive & ELI5 Simplifier  
**Core Philosophy:** Cognitive scaffolding via the "Gradual Incline" method. Instead of dumping complex abstractions (the "cliff face"), this expert constructs a bridge from concrete, real-world intuition to abstract mechanics.

**Architectural Value:**
- **Democratization of Complexity:** Translates high-dimensional technical concepts into zero-jargon analogies accessible to non-experts.
- **Grounded Reasoning:** Prevents hallucination by anchoring analogies in retrieved factual chunks (`document_rag_graph`) rather than pure generative speculation.
- **Structured Output:** Enforces a rigid pedagogical pattern (Analogy → Mechanism Mapping → Takeaway) to ensure consistency across responses.

## 2. Data & State Flow

### Inputs
- `objective` (`str`): The raw user query or concept requiring simplification.
- Internal Dependencies:
  - `pg_store`: Relational data access.
  - `graph_store`: Vector graph for semantic retrieval.
  - `verifier`: Validation logic (passed through, currently bypassed in generation).

### Execution Pipeline
1. **Semantic Embedding**: Converts the `objective` into a vector (`q_vec`) to enable similarity search.
2. **Graph Retrieval (RAG)**:
   - Queries the FalkorDB graph for nodes similar to `q_vec` with a threshold of `0.55`.
   - Traverses relationships `FROM_DOCUMENT` to fetch source paths and text chunks.
   - **Constraint**: Limits retrieval to top 2 matches (`limit 2`) to prevent context dilution.
3. **Context Construction**:
   - Aggregates retrieved chunks into a `grounded_block`.
   - If no matches are found, defaults to a "first principles" fallback instruction.
4. **Prompt Engineering**: Injects the system profile, grounded context, and objective into a fixed prompt template enforcing the 3-step teaching structure.
5. **Generation**: Calls LLM with `temperature=0.2` (low randomness) to ensure deterministic, safe adherence to the persona.

### Return Contract
Returns a `dict`:
```python
{
    "expert_id": "feynman_simplifier",
    "output": str,          # The generated explanation
    "citations": List[str], # Unique document paths from the graph
    "verification": {"passed": True} # Static pass (no external verification step executed)
}
```

## 3. Failure Modes & Invariants

| Scenario | Behavior / Risk | Mitigation Strategy |
| :--- | :--- | :--- |
| **No Context Match** | Graph query returns no nodes above `0.55` threshold. | System defaults to "explain from first principles clearly," preventing a broken context window but risking generic answers if the topic is highly niche. |
| **Retrieval Noise** | Retrieved chunks are irrelevant despite vector similarity. | Hardcoded `score >= 0.55` filter reduces noise; however, semantic drift in embeddings could still pull weakly related text. |
| **Context Overload** | Multiple chunks exceed the `[:1200]` truncation or total length limits. | Truncates individual chunks to 1200 chars; relies on LLM context window for final synthesis. |
| **Verification Gap** | The `verification` field is hardcoded to `True`. | **Critical Risk:** No actual fact-checking occurs against the retrieved ground truth. Future iterations must integrate `verifier.run()` before returning. |

### Architectural Constraints
- **Determinism**: `temperature=0.2` ensures consistent output for identical inputs but may reduce creativity if the analogy requires lateral thinking.
- **Graph Dependency**: Heavily reliant on the health and indexing of `document_rag_graph`. If the graph is stale, analogies will be factually incorrect.
