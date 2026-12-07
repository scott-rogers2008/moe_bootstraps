# `record_turn_score` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `record_turn_score`

## 1. Purpose & First Principles
**Core Function**: Aggregates performance telemetry into a persistent, queryable graph structure to enable longitudinal analysis of goal achievement.

**Architectural Rationale**:
*   **Identity Normalization**: Enforces a canonical key space (`clean_id`) to prevent fragmentation caused by user input variance (whitespace, casing). This ensures the system treats "Goal A" and "goal a" as the same entity.
*   **Temporal Anchoring**: Captures `timestamp` at ingestion time to support trend analysis over time without relying on mutable local state.
*   **Graph Topology**: Leverages Neo4j's `MERGE` pattern to create the `Goal` node if missing (auto-initializing with `ACTIVE` status) and establishes a directed relationship (`RECORDED_PERFORMANCE`) linking the entity to its specific performance event. This decouples the *goal definition* from the *performance record*, allowing multiple records per goal.

## 2. Data & State Flow
**Inputs**:
*   `goal_id`: Raw string identifier (normalized internally).
*   `score`: Numeric value (cast to `float`).
*   `complexity`: Difficulty weight (cast to `float`).
*   `feedback`: Textual context (truncated to 500 chars).

**Database Mutations**:
1.  **Node Creation/Merge**: `MERGE (g:Goal {id: $gid})`. If the node exists, it is reused; if not, it is created with `description` and `status='ACTIVE'`.
2.  **Event Creation**: `CREATE (e:PerformanceRecord {...})`. Instantiates a new record node containing the temporal and metric data.
3.  **Relationship Binding**: `CREATE (g)-[:RECORDED_PERFORMANCE]->(e)`. Links the goal to the specific turn's outcome.

**Return Contract**:
*   Returns `None` (void). The function is an imperative side-effect operation designed to persist state rather than return data.

## 3. Failure Modes & Invariants
| Constraint | Risk / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Input Sanitization** | Malformed IDs causing duplicate nodes or query failures. | `strip().lower().replace(" ", "_")` ensures deterministic keys. |
| **Data Integrity** | Truncation loss in `feedback`. | Hard limit of 500 chars prevents massive payloads but may lose nuance; acceptable for indexing speed. |
| **Type Safety** | Non-numeric `score` or `complexity`. | Explicit `float()` casting will raise `ValueError` if input is invalid, failing fast. |
| **Concurrency** | Race conditions on `MERGE`. | Neo4j's `MERGE` is atomic; however, concurrent writes to the same ID may result in duplicate *relationships* if logic isn't idempotent at the application layer (though the node itself is unique). |
| **State Drift** | Existing goals created outside this function lack standard fields. | The `ON CREATE SET` clause only initializes missing nodes; existing nodes retain their original schema unless explicitly updated elsewhere. |
