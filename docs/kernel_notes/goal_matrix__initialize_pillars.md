# `initialize_pillars` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `initialize_pillars`

## 1. Purpose & First Principles
**Goal:** Establish the foundational semantic layer of the system's goal hierarchy within the graph database.

**First Principles:**
*   **Schema Agnosticism:** The function enforces a consistent logical schema (`Pillar`) without requiring explicit Cypher `CREATE` statements for node definitions, relying instead on the database's existing topology or implicit creation via `MERGE`.
*   **Idempotency:** By using `MERGE`, the operation is safe to run repeatedly. It ensures that pillar metadata (name/description) is always up-to-date with the source configuration (`self.PILLARS`) without duplicating nodes or causing race conditions.
*   **Semantic Normalization:** Raw internal IDs (e.g., `strategic_goal_1`) are transformed into human-readable labels (e.g., `Strategic Goal 1`) at ingestion, ensuring consistency between code identifiers and graph traversal queries.

## 2. Data & State Flow
**Inputs:**
*   `self.PILLARS`: A dictionary mapping internal IDs (`pid`) to descriptions (`desc`).
*   Implicitly assumes `self.graph` is a valid Neo4j driver instance with write permissions.

**Execution Logic:**
1.  **Iteration:** Loops through each key-value pair in `self.PILLARS`.
2.  **Transformation:** Converts the internal ID into a display name using `.replace("_", " ").title()`.
3.  **Mutation:** Executes a parameterized Cypher query:
    *   `MERGE (p:Pillar {id: $pid})`: Locates or creates the node based on the unique `id` property.
    *   `SET p.name = $name, p.description = $desc`: Updates properties. If the node is new, these are created; if existing, they are overwritten.

**Return Contract:**
*   **Void:** The function performs side effects only (database mutation). It returns `None`.
*   **Side Effect Guarantee:** Upon completion, the graph state contains exactly one `Pillar` node per entry in `self.PILLARS`, with normalized names and descriptions.

## 3. Failure Modes & Invariants
**Critical Constraints:**
*   **Unique ID Invariant:** The `id` property within `self.PILLARS` must be globally unique across the system. Duplicate IDs will silently overwrite existing pillar data, potentially corrupting the goal hierarchy.
*   **Driver Availability:** Fails immediately if `self.graph` is not initialized or lacks write connectivity. No error handling exists for connection timeouts; this should be managed by an outer orchestration layer.
*   **Property Existence:** The query assumes the database schema supports `Pillar` labels and `id`, `name`, `description` properties. If the DB version differs significantly, a `Neo4jError` will propagate up uncaught.

**Edge Cases:**
*   **Empty Config:** If `self.PILLARS` is empty, the function executes successfully but leaves the graph state unchanged regarding pillars.
*   **Name Collision:** If two different PIDs map to the same generated name (e.g., via bad input data), the last processed entry wins due to the `SET` clause overwriting properties on an existing node match.
