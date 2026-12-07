# `get_global_frontier` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `get_global_frontier`

## 1. Purpose & First Principles
**Goal**: Identify the single highest-priority learning opportunity for a user who has not yet reached mastery across their entire curriculum.

**First Principles**:
*   **Global Optimization**: Unlike topic-specific strategies, this function treats the knowledge graph as a unified system. It ignores topic silos to find the absolute "bottleneck" concept blocking global progress.
*   **Prerequisite Integrity**: A concept is only valid as a next step if *all* its prerequisites are already mastered (≥ 0.85). This prevents the system from suggesting concepts that would cause cognitive overload or logical gaps.
*   **Mastery Thresholding**: The system enforces a hard ceiling of `0.85`. Anything below this is considered "unlocked" and eligible for study; anything above is treated as complete.

## 2. Data & State Flow

### Inputs
*   **Self (`self`)**: Access to the `GoalMatrix` instance, which holds the Neo4j graph connection and current user state context.

### Execution Logic (Cypher Query)
The function executes a single optimized Cypher query against the knowledge graph:
1.  **Candidate Selection**: Matches all `Concept` nodes where `p_mastery < 0.85`.
2.  **Prerequisite Aggregation**: Uses `OPTIONAL MATCH` to gather all prerequisite concepts (`pre`) for each candidate.
3.  **Constraint Filtering**: Applies `WHERE ALL(s IN pre_scores WHERE s >= 0.85)` to filter out any candidate that has even one unmastered prerequisite.
4.  **Prioritization**: Orders results by:
    *   `p_mastery ASC` (Lowest mastery first).
    *   `step_order ASC` (Sequential progression within the same mastery level).
5.  **Limiting**: Returns exactly `1` result to ensure deterministic, single-object output.

### Return Contract
Returns a Python dictionary representing the optimal next concept, or `None`:
```python
{
    "id": str,          # Unique identifier (stripped of quotes)
    "topic": str,       # Topic classification
    "title": str,       # Human-readable title
    "rubric": str,      # Assessment criteria
    "evidence_path": str, # Path to supporting evidence/assets
    "p_mastery": float, # Current mastery score (< 0.85)
    "attempts": int     # Number of previous attempts
}
```

## 3. Failure Modes & Invariants

| Scenario | Behavior | Mitigation/Invariant |
| :--- | :--- | :--- |
| **No Unlocked Concepts** | Returns `None`. | Indicates the user has mastered all concepts in the graph (or all are ≥ 0.85). The system should trigger a "Course Complete" or "Review Mode" state. |
| **Unmet Prerequisites** | Concept is excluded from results. | Ensures the returned concept is immediately actionable without blocking errors. If *no* concepts meet the prerequisite threshold, returns `None`. |
| **Graph Inconsistency** | Query fails or returns malformed data. | Relies on upstream data hygiene; if `p_mastery` or `step_order` is missing/null, the query logic may fail silently or return unexpected types. |
| **Tie-Breaking Ambiguity** | Multiple concepts share identical mastery/step order. | The `LIMIT 1` ensures deterministic behavior based on database row ordering (stable sort), though this relies on consistent DB indexing. |

### Architectural Note
This function is **read-only** regarding the graph state. It does not update scores or log attempts; it purely derives state from existing data to drive the *next* action in the learning loop.
