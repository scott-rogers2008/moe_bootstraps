# `fetch_expert_bkt_report` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `fetch_expert_bkt_report`

## 1. Purpose & First Principles
This function serves as the **observability bridge** for the `inspect_self()` capability within the agent's meta-cognitive loop. 

*   **Core Principle**: An autonomous system must maintain an explicit, queryable record of its own competency distribution to make informed decisions about task delegation or skill acquisition.
*   **Architectural Role**: It abstracts the raw Neo4j graph traversal into a normalized list-of-dicts contract, enabling higher-level components (e.g., planning modules) to consume expert capabilities without coupling directly to the graph schema.

## 2. Data & State Flow
*   **Input**: Stateless. Relies entirely on `self.graph` (the active Neo4j driver instance).
*   **Execution Logic**:
    1.  Executes a Cypher query targeting the `MicroExpert` node and its outgoing `HAS_SKILL` relationship to `ExpertSkill`.
    2.  Retrieves five specific attributes: ID, Skill Name, Probability of Mastery ($p_{mastery}$), Attempt Count, and Status.
    3.  **Ordering**: Results are sorted by $p_{mastery}$ (ascending) then `expert_id` to ensure deterministic output for identical mastery levels.
*   **Return Contract**: Returns a `list[dict]`. Each dictionary represents a single skill instance with typed fields:
    *   `expert_id`: `str` (cleaned of quotes)
    *   `skill`: `str` (cleaned of quotes)
    *   `p_mastery`: `float`
    *   `attempts`: `int`
    *   `status`: `str` (cleaned of quotes)

## 3. Failure Modes & Invariants
*   **Data Integrity**: Assumes the graph schema strictly enforces the `HAS_SKILL` relationship type and property names (`p_mastery`, `attempts`). A schema drift will cause a Cypher error or type mismatch during unpacking.
*   **Type Safety**: The function performs manual string cleaning (`.strip('"`) on ID, Skill, and Status fields. This is brittle; if the database returns NULLs or unexpected formatting, this may raise exceptions or produce malformed strings.
*   **Performance**: Performs a full graph scan of all `MicroExpert` nodes. In environments with millions of experts/skills, this lacks pagination or filtering, potentially causing latency spikes during `inspect_self()` calls.
*   **Determinism**: The `ORDER BY` clause ensures consistent ordering across runs, which is critical for diffing state changes in the expert matrix.
