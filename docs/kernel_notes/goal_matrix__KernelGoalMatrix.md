# `KernelGoalMatrix` (`src/kernel/memory/goal_matrix.py`)

# `KernelGoalMatrix` Design Note

## 1. Purpose & First Principles
**Core Function:** The `KernelGoalMatrix` acts as the **Level 0 Curriculum Engine**, translating abstract learning intentions into a structured, persistent graph of actionable milestones. It operationalizes the "Universal Life Matrix" concept by enforcing a triad of growth vectors: **Craft** (technical mastery), **Inner Peace** (mental models), and **Rhythm** (habitual consistency).

**Architectural Rationale:**
*   **Structured Progression:** Unlike flat lists, this matrix enforces hierarchical dependencies via `HAS_STEP` relationships, ensuring complex concepts are broken into atomic, order-dependent units.
*   **Telemetry-Ready State:** By persisting performance metrics (`record_turn_score`) directly on the graph nodes, it enables real-time competency modeling without external state stores.
*   **Self-Healing Schema:** The `MERGE` strategy ensures idempotency; re-registering a plan or pillar does not duplicate data but updates existing topology, critical for long-term agent memory stability.

## 2. Data & State Flow

### Inputs
*   **Graph Store:** A Neo4j-compatible matrix graph instance (`graph_store.matrix_graph`).
*   **Registration Payload:** `plan_id` (unique identifier), `pillar` (growth vector), `description`, and a list of `steps`.
*   **Performance Payload:** `goal_id`, `score` (float), `complexity` (float), and `feedback` (string).

### Database Mutations (Cypher Logic)
1.  **Schema Initialization (`initialize_pillars`):**
    *   Creates or updates three global `Pillar` nodes (`CRAFT`, `INNER_PEACE`, `RHYTHM`).
    *   Sets semantic metadata (name, description) to standardize the ontology.

2.  **Plan Registration (`register_plan`):**
    *   **Normalization:** Sanitizes IDs (lowercase, underscores) and defaults unknown pillars to `CRAFT`.
    *   **Goal Node Creation:** Creates a root `Goal` node linked via `FALLS_UNDER` to the relevant Pillar. Sets initial state to `ACTIVE`.
    *   **Step Expansion:** Iterates through the input list, creating child `Goal` nodes for each step.
        *   Assigns unique IDs (`{plan_id}_step_{index}`).
        *   Establishes directed `HAS_STEP` relationships with explicit `sequence` ordering.

3.  **Performance Recording (`record_turn_score`):**
    *   Locates the target `Goal` node (idempotent).
    *   Updates telemetry fields: `score`, `complexity`, and appends `feedback`.
    *   *Note:* The provided snippet cuts off at `ON CREATE SET g.de`, implying a standard "create or update" pattern for performance logging.

### Return Contract
*   **Registration:** Returns a formatted success string confirming the roadmap ID, assigned pillar, and milestone count.
*   **Scoring:** Returns boolean status (implied) or updated node properties (implementation dependent on the truncated snippet).

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Idempotency** | Re-running `register_plan` with same ID. | Relies on Cypher `MERGE`. If the root Goal exists, it updates metadata; if not, it creates. Prevents schema bloat. |
| **Data Integrity** | Missing or malformed `steps` list. | The loop iterates directly on the input list. An empty list results in a valid plan with 0 steps (valid state), but no child nodes are created. |
| **Pillar Drift** | User assigns a pillar not in `self.PILLARS`. | Enforced via conditional check: `if pillar.upper()... in self.PILLARS else "CRAFT"`. Prevents orphaned goals outside the core growth vectors. |
| **Temporal Consistency** | `updated_at` timestamp generation. | Uses `date.today().isoformat()` at registration time. If the plan is modified later, this field may become stale unless explicitly updated in a subsequent mutation. |
| **Graph Topology** | Broken `HAS_STEP` chains. | The query explicitly sets `child.step_order`. Logic consuming this data must respect the integer sequence to reconstruct the learning path correctly. |

### Architectural Warning
The current implementation assumes the underlying graph store supports parameterized queries (`$pid`, `$gid`) and dynamic property setting. Ensure the `graph_store` abstraction handles transactional commits if multiple steps are registered in a single batch to prevent partial state updates (e.g., Goal created but Steps missing).
