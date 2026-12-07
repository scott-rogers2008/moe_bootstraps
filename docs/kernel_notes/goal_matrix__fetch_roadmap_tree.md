# `fetch_roadmap_tree` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `fetch_roadmap_tree`

## 1. Purpose & First Principles
This function operationalizes the **Curriculum-Performance Loop**. It bridges the gap between abstract learning goals and concrete execution by retrieving the system's active "Mutual-Growth Curriculum."

*   **First Principle**: Learning is non-linear and state-dependent. The system must not just list goals but present a *hierarchical, status-aware tree* that reflects current mastery levels (via performance records) and completion states.
*   **Architectural Role**: It serves as the primary read-path for the `Goal Matrix`, transforming raw graph topology into a human-readable, actionable curriculum view for the agent or user.

## 2. Data & State Flow

### Inputs
*   **Context**: Implicitly relies on `self.graph` (a Neo4j driver instance) and `self.status` filter logic embedded in the query.
*   **State Dependency**: Requires an existing `Goal` node with status `'ACTIVE'` and associated `PerformanceRecord` nodes if mastery tracking is enabled.

### Database Logic (Graph Query)
The Cypher query executes a multi-phase traversal:
1.  **Root Filtering**: Matches `Goal` nodes where `status = 'ACTIVE'`.
2.  **Parent Exclusion**: Uses `OPTIONAL MATCH` for parents to ensure only root-level goals are returned (preventing duplicate sub-goals).
3.  **Child Aggregation**: Fetches immediate children (`HAS_STEP`) and aggregates them into a list with metadata (`order`, `id`, `desc`, `status`).
4.  **Performance Enrichment**: Joins `PerformanceRecord` nodes to calculate average scores per goal.

### Return Contract
*   **Type**: `str`
*   **Format**: Markdown string containing:
    *   A header defining the section (`### 🗺️ Mutual-Growth Curriculum...`).
    *   Iterated blocks for each active roadmap, displaying:
        *   Goal ID and Description.
        *   Calculated Mastery percentage (derived from `avg(pg.score)`).
        *   Ordered list of steps with status indicators (`✅` for complete, `⏳` for pending).

## 3. Failure Modes & Invariants

| Scenario | Behavior | Mitigation/Invariant |
| :--- | :--- | :--- |
| **No Active Goals** | Returns a specific prompt directing the user to `plan <topic>`. | Prevents hallucination or empty output; guides state initialization. |
| **Missing Performance Data** | Mastery displays as `"new"` instead of a percentage. | Ensures UI stability even before the agent has generated scores for a goal. |
| **Orphaned Steps** | Steps without valid IDs are filtered out via list comprehension. | Prevents rendering broken references or null IDs in the step list. |
| **Unordered Children** | Steps are sorted by `step_order` attribute. | Guarantees logical progression regardless of storage order in the graph. |

### Critical Invariant
> **Root-Only Constraint**: The query explicitly filters for goals where `parent IS NULL`. This enforces a strict tree structure, preventing the same sub-goal from appearing multiple times under different parents or creating circular dependency artifacts in the output.
