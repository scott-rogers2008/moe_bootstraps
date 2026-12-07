# `observe_concept_evidence` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `observe_concept_evidence`

## 1. Purpose & First Principles
This function operationalizes the **Bayesian Knowledge Tracing (BKT)** observer within the Goal Matrix architecture. Its primary role is to bridge raw interaction data with latent student state estimation.

*   **Core Principle**: It decouples *evidence ingestion* from *state calculation*. Instead of recalculating mastery probabilities immediately upon every query, it identifies relevant `Concept` nodes and delegates the probabilistic update to a specialized BKT engine (`update_concept_bkt`).
*   **Architectural Value**: Enables scalable, incremental belief updating. By matching evidence against multiple semantic fields (topic, path, title), it ensures robustness against noisy or varied input formats while maintaining strict isolation of state mutation logic.

## 2. Data & State Flow

### Input Contract
*   `topic_or_path` (`str`): The raw evidence string (e.g., user action, log entry). Must be non-empty.
*   `demonstrated` (`bool`): Ground truth indicating if the concept was successfully demonstrated in this step.
*   `p_transit` (`float`, default 0.25): The BKT transition probability parameter governing belief decay/growth.

### Execution Pipeline
1.  **Normalization**: Input is stripped and lowercased to ensure case-insensitive matching across the graph.
2.  **Graph Query (Read)**: Executes a Cypher query against the Neo4j subgraph to locate `Concept` nodes where the normalized input appears in:
    *   `c.topic`
    *   `c.evidence_path`
    *   `c.title`
    *   *Constraint*: Results are limited to the top 2 matches ordered by `step_order`.
3.  **State Mutation (Write)**: For each matched concept ID, invokes `update_concept_bkt`. This triggers the internal BKT algorithm to silently update the posterior mastery probability ($P_{mastery}$) based on the provided evidence and transition parameters.
4.  **Return Contract**: Returns a `list[dict]` containing the specific state updates (posterior probabilities) for each processed concept.

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Empty Input** | If `topic_or_path` is empty or whitespace-only. | Early return `[]` prevents invalid graph queries and unnecessary processing overhead. |
| **Query Limitation** | The Cypher query enforces `LIMIT 2`. | Prevents cascading updates to too many concepts per single evidence event, reducing latency and preventing "belief drift" from noisy matches. If more than 2 concepts match, only the most sequential ones are updated. |
| **Semantic Ambiguity** | Input string matches multiple unrelated concepts (e.g., "apple" in fruit vs. tech). | The `LIMIT 2` combined with `step_order ASC` prioritizes the most recent/sequential context, assuming temporal proximity implies relevance. |
| **State Consistency** | Reliance on `update_concept_bkt` to handle internal BKT math. | Ensures that probability updates remain consistent with the defined $p_{transit}$ and prior distributions without duplicating logic in this layer. |
