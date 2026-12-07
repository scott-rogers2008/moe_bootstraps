# `register_plan` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `register_plan` (`src/kernel/memory/goal_matrix.py`)

## 1. Purpose & First Principles
**Core Mission:** Transform high-level strategic intent into a structured, queryable execution graph within the Neo4j knowledge base.

This function operationalizes the **Decomposition Principle**: it breaks abstract goals into actionable milestones (steps) and anchors them to specific strategic pillars. By persisting this hierarchy in a Graph Database, the system enables:
*   **Dynamic Traversal:** Instant retrieval of all steps for any goal or pillar.
*   **State Tracking:** Explicit `status` and `step_order` fields allow the kernel to track progress without external state management.
*   **Idempotency:** The use of `MERGE` ensures that re-registering a plan updates existing data rather than creating duplicates, maintaining a single source of truth.

## 2. Data & State Flow

### Input Contract
| Parameter | Type | Semantics |
| :--- | :--- | :--- |
| `plan_id` | `str` | Unique identifier (normalized to snake_case). |
| `pillar` | `str` | Strategic domain (validated against `self.PILLARS`; defaults to "CRAFT"). |
| `description` | `str` | Human-readable summary of the plan. |
| `steps` | `list[str]` | Ordered list of actionable milestones. |

### Execution Logic
1.  **Normalization & Validation**:
    *   `plan_id`: Sanitized (strip, lowercase, space-to-underscore) to ensure graph key consistency.
    *   `pillar`: Validated against allowed set; defaults to `"CRAFT"` if invalid.
2.  **Graph Mutation (Level 1 - The Goal)**:
    *   Creates/Updates a `Goal` node (`g`) with the plan ID as its unique identifier.
    *   Sets metadata: `description`, `status='ACTIVE'`, `updated_at`.
    *   Establishes the strategic link: `Goal` --[:FALLS_UNDER]--> `Pillar`.
3.  **Graph Mutation (Level 2 - The Steps)**:
    *   Iterates through `steps`, generating unique child IDs (`{plan_id}_step_{index}`).
    *   Creates/Updates `Goal` nodes representing individual steps.
    *   Sets metadata: `description`, `status='ACTIVE'`, `type='PLAN_STEP'`.
    *   Establishes the hierarchical link: `Parent Goal` --[:HAS_STEP]--> `Child Step` with sequence ordering.

### Return Contract
*   **Type:** `str`
*   **Format:** Confirmation string containing normalized ID, pillar, and step count (e.g., `✅ Roadmap [deploy_v2] registered under CRAFT with 3 milestones.`).

## 3. Failure Modes & Invariants

### Critical Constraints
*   **Idempotency Safety**: The function relies on `MERGE`. If a plan with the same normalized ID exists, it will be updated, not duplicated. **Invariant:** No duplicate `Goal` nodes should ever exist for the same `plan_id`.
*   **Pillar Integrity**: Invalid pillars are silently corrected to `"CRAFT"`. This prevents schema drift but may hide configuration errors if strict validation is required elsewhere.
*   **Step Ordering**: Order is enforced via the `step_order` property and the loop index. Re-registering with a different step list will overwrite the previous sequence; it does not append or reorder dynamically.

### Edge Cases to Watch
1.  **Empty Steps List**: If `steps` is empty, the function registers a "goal" with zero milestones. This creates an orphaned node that may confuse downstream planners expecting actionable items.
2.  **Special Characters in IDs**: While `.replace(" ", "_")` handles spaces, other special characters (e.g., hyphens, dots) are preserved. Ensure Neo4j property constraints allow these if strict alphanumeric keys are expected elsewhere.
3.  **Transaction Scope**: The code executes two separate Cypher queries. If the first query fails, the second never runs (safe). If the first succeeds and the second fails mid-loop, the graph will contain a `Goal` node without its associated `HAS_STEP` relationships, creating an inconsistent state. *Recommendation: Wrap in a transaction block if atomicity across both steps is required.*
