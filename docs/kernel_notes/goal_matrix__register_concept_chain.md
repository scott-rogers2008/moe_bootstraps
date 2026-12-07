# `register_concept_chain` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `register_concept_chain`

## 1. Purpose & First Principles
This function operationalizes the **Curriculum Graph** within the Universal Life Matrix. It transforms a flat list of atomic learning concepts into a structured, directed acyclic graph (DAG) representing pedagogical prerequisites.

*   **Architectural Role**: Bridges high-level topics with low-level BKT (Bayesian Knowledge Tracing) states.
*   **First Principle**: Learning is sequential and cumulative. A student cannot master Concept B without demonstrating proficiency in Concept A. This function enforces that temporal/causal ordering explicitly in the graph schema.
*   **System Impact**: Enables the Socratic engine to generate logically sound hints (based on `PREREQUISITE_FOR` edges) and allows BKT to model mastery progression step-by-step rather than globally.

## 2. Data & State Flow

### Inputs
*   `topic` (str): The high-level domain (e.g., "Calculus"). Normalized to snake_case (`calculus`).
*   `concepts` (list[dict]): Ordered sequence of atomic units containing:
    *   `id`: Unique identifier.
    *   `title`, `rubric`: Content metadata.
    *   `evidence_path`: Pointer to proof-of-work artifacts.

### Execution Logic
1.  **Normalization**: Converts the topic to a unique namespace (`clean_topic`) to prevent ID collisions across different domains.
2.  **Node Creation/Merge**: Iterates through concepts, generating a composite ID (`topic__concept_id`).
    *   Uses Cypher `MERGE` to ensure idempotency (re-running registration updates existing nodes without duplication).
    *   **State Initialization**: Sets default priors (`p_mastery = 0.25`) and resets attempts if the node is new.
    *   **Status Derivation**: Dynamically calculates `status` ('MASTERED' vs 'LEARNING') based on current mastery probability.
3.  **Edge Construction**: For every concept $N > 0$, establishes a directed edge `PREREQUISITE_FOR` from Concept($N-1$) $\to$ Concept($N$). This encodes the curriculum flow.

### Return Contract
*   Returns a confirmation string: `"Registered {count} BKT concept nodes for topic `{topic}`."`
*   **Side Effect**: Mutates `self.graph` (Neo4j/Graph DB) with new nodes and edges. No return value is used for programmatic logic; the return string is purely for logging/audit trails.

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Data Integrity** | **Duplicate Topics**: If `topic` strings differ only by casing or spacing, they map to the same namespace. | Input normalization (`strip().lower().replace(" ", "_")`) ensures deterministic keying. |
| **Logic Flow** | **Broken Chain**: If `concepts` is empty or contains nulls, the loop skips edge creation, resulting in isolated nodes. | Caller must ensure `concepts` is a non-empty list of valid dicts. The function assumes a linear sequence. |
| **State Consistency** | **Race Conditions**: Concurrent updates to `p_mastery` might cause the `status` calculation (`CASE WHEN`) to lag behind actual state if not refreshed immediately after BKT update. | The `MERGE ... SET` clause recalculates status on every registration, but this function is a *setup* routine, not a real-time inference step. Status should be re-evaluated during the BKT update loop separately. |
| **Graph Schema** | **Cyclic Dependencies**: If the input list implies a cycle (e.g., A requires B, B requires A), the `PREREQUISITE_FOR` chain creates a cycle. | The linear iteration (`idx + 1`) prevents cycles *within* this specific call, but relies on the caller to provide a topologically sorted list. |
| **Performance** | **Large Chains**: Iterating and executing individual Cypher queries per concept in a tight loop can incur latency overhead for massive curricula. | For production scale with thousands of concepts, consider batching `MERGE` operations or using parameterized multi-statement transactions. |

### Architectural Warning
This function assumes the input list is **topologically sorted**. If the caller provides `[Concept B, Concept A]` where A is a prerequisite for B, the resulting graph will incorrectly link B $\to$ A, breaking the Socratic hinting logic. The responsibility of ordering lies with the curriculum designer/caller.
