# `register_milestone` (`src/kernel/experts/teacher_expert.py`)

# Design Note: `register_milestone` (`src/kernel/experts/teacher_expert.py`)

## 1. Purpose & First Principles
This function operationalizes the **Goal-Setting Principle** within the Teacher Expert's planning loop. It transforms abstract strategic objectives into concrete, trackable entities within the system's state graph.

*   **Architectural Role**: Acts as the bridge between high-level intent (provided by the user or upstream planner) and the persistent execution graph (`gs.matrix_graph`).
*   **Core Logic**: Ensures every milestone has a unique, normalized identifier and establishes an "ACTIVE" status with a defined success metric, enabling downstream agents to query progress and trigger completion events.

## 2. Data & State Flow

### Inputs
| Parameter | Type | Role |
| :--- | :--- | :--- |
| `milestone_id` | `str` | Unique identifier (subject to normalization). |
| `description` | `str` | Human-readable definition of the goal. |
| `target_metric` | `str` | The specific KPI or condition defining success. |

### Processing Pipeline
1.  **Normalization**: The input ID is sanitized (`strip`, `lower`, `replace(" ", "_")`) to enforce a canonical key format, preventing duplicate goals due to whitespace or casing variations.
2.  **Graph Mutation**: Executes a Cypher query against the Neo4j graph:
    *   `MERGE`: Idempotently creates or updates the node based on the normalized ID.
    *   `SET`: Overwrites properties (`description`, `target_metric`, `status`, `updated_at`) to ensure the latest intent is always reflected.
    *   **State Transition**: Explicitly sets `status = 'ACTIVE'`, signaling readiness for execution tracking.

### Return Contract
*   **Output**: `str` (Confirmation message).
*   **Format**: `Milestone [{clean_id}] active.`
*   **Semantics**: Indicates successful registration; does not guarantee logical validity of the metric, only database persistence.

## 3. Failure Modes & Invariants

### Critical Constraints
*   **Idempotency**: The use of `MERGE` ensures that calling this function multiple times with the same ID is safe; it will not create duplicate nodes or throw errors on re-registration.
*   **Status Overwrite**: The function forces `status = 'ACTIVE'`. If a milestone was previously marked as `COMPLETED` or `FAILED`, this call silently reverts it to `ACTIVE`. This assumes the caller intends to reset or re-initiate the goal.

### Edge Cases & Risks
1.  **Metric Ambiguity**: The function accepts any string for `target_metric`. If a non-quantifiable metric is passed, downstream evaluation logic may fail when attempting to measure progress.
    *   *Mitigation*: Validation should ideally occur upstream in the planner, not here.
2.  **ID Collisions via Normalization**: Distinct goals like `"Goal A"` and `"goal a"` or `"My Goal"` and `"my_goal"` will collide after normalization.
    *   *Invariant*: The caller must ensure semantic uniqueness before invoking this function.
3.  **Graph Connectivity**: Relies on `gs.matrix_graph` being available and connected. If the graph is down, the entire planning loop halts at this step.
4.  **Timestamp Drift**: Uses `date.today().isoformat()`. In distributed systems spanning multiple timezones or long-running sessions, "today" may drift relative to other system clocks if not synchronized via a global clock source.
