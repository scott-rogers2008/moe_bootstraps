# `get_frontier_concept` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `get_frontier_concept`

## 1. Purpose & First Principles
**Goal:** Identify the single next actionable learning unit for a user based on their current mastery state.

**First Principle:** *Progression requires prerequisite closure.*
A concept is only "ready" if all its dependencies are satisfied. This function implements a **gatekeeping heuristic**: it filters the universe of unmastered concepts (`p_mastery < 0.85`) to find those where `ALL` prerequisites meet the mastery threshold (`>= 0.85`). It returns exactly one result, prioritizing logical sequence via `step_order`, ensuring the learner never encounters a gap in their knowledge graph traversal.

## 2. Data & State Flow

### Inputs
*   **`topic` (str):** The target concept identifier. Normalized immediately to handle casing and whitespace inconsistencies (`strip().lower().replace(" ", "_")`).

### Execution Logic
1.  **Normalization:** Sanitizes the input key to match Neo4j property constraints.
2.  **Graph Query:** Executes a Cypher query against the `Concept` nodes:
    *   **Filter:** Selects nodes where `p_mastery < 0.85`.
    *   **Dependency Check:** Uses `OPTIONAL MATCH` to traverse incoming `PREREQUISITE_FOR` edges.
    *   **Aggregation & Validation:** Collects prerequisite scores into a list and applies `ALL(s IN pre_scores WHERE s >= 0.85)`. This ensures *every* prerequisite is mastered; if any are missing or unmastered, the candidate is discarded.
    *   **Selection:** Orders by `step_order ASC` (curriculum flow) and limits to `1` result.
3.  **Serialization:** Extracts fields from the result set, stripping JSON-specific quotes and casting types (`float`, `int`) before returning a dictionary.

### Return Contract
*   **Success:** `dict` containing:
    *   `id`: Concept ID (string).
    *   `title`: Human-readable title.
    *   `rubric`: Evaluation criteria.
    *   `evidence_path`: Storage location for proof of mastery.
    *   `p_mastery`: Current proficiency score (`float`).
    *   `attempts`: Number of prior attempts (`int`).
*   **Failure:** `None` (if no unmastered concepts exist or if the specific topic has no valid frontier concept).

## 3. Failure Modes & Invariants

| Scenario | Behavior | Mitigation/Invariant |
| :--- | :--- | :--- |
| **No Prerequisites** | Returns the first unmastered concept (empty `pre_scores` list satisfies `ALL`). | Valid: A root-level concept has no blockers. |
| **Missing Prereq Data** | If a prerequisite node exists but lacks `p_mastery`, it defaults to `NULL`. The `WHERE s >= 0.85` check fails, excluding the candidate. | **Invariant:** All prerequisite nodes must have a numeric `p_mastery` score. Missing scores break progression logic. |
| **Circular Dependencies** | If A requires B and B requires A, neither satisfies the `ALL` condition (assuming both are unmastered). Both are excluded. | **Invariant:** The graph must be a Directed Acyclic Graph (DAG) regarding prerequisites. |
| **Topic Not Found** | Query matches no nodes; returns `None`. | Expected behavior for unknown topics. |
| **All Mastered** | If all concepts for the topic are `>= 0.85`, the initial filter excludes them; returns `None`. | Indicates completion of this topic branch. |

### Architectural Note
This function is **read-only**. It does not mutate state. The caller is responsible for updating `p_mastery` after successful evidence submission, which will subsequently change the output of future calls to this function.
