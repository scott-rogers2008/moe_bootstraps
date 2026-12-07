# `format_concept_bkt_report` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `format_concept_bkt_report`

## 1. Purpose & First Principles
This function serves as the **human-readable interface layer** for the Bayesian Knowledge Tracing (BKT) engine's internal state. Its primary objective is to translate raw probabilistic mastery estimates from the property graph into a structured, actionable report for the user agent.

*   **Architectural Role**: Bridges the gap between low-level graph storage (`c.p_mastery`, `c.attempts`) and high-level cognitive feedback loops.
*   **First Principle**: *Cognitive Transparency*. The system must expose the learner's current probability of mastery to drive study decisions (e.g., "I am 85% ready; I need more practice"). It enforces a deterministic ordering (`topic ASC`, `step_order ASC`) to ensure reproducible learning paths.

## 2. Data & State Flow
*   **Input**: Self-referential state (`self.graph`). No external arguments required.
*   **Database Interaction**: Executes a Cypher query against the Neo4j graph:
    *   **Pattern**: `MATCH (c:Concept)` targets nodes labeled `Concept`.
    *   **Projection**: Retrieves `topic`, `title`, `p_mastery` (float), `attempts` (int), and `status` (string).
    *   **Ordering**: Enforces strict topological sorting by topic and step sequence.
*   **Transformation Logic**:
    1.  **Sanitization**: Strips GraphQL/Cypher quoting artifacts (`"`) from string fields.
    2.  **Formatting**: Converts `p_mastery` to a percentage string with one decimal place.
    3.  **Conditional Rendering**: Maps the `status` field to an emoji badge (`✅` for "MASTERED", `📈` otherwise).
*   **Return Contract**: Returns a single multi-line Markdown string ready for immediate rendering in the UI or log output.

## 3. Failure Modes & Invariants
| Category | Condition | Behavior / Constraint |
| :--- | :--- | :--- |
| **Empty State** | `res.result_set` is empty (no concepts registered). | Returns a specific "No BKT concept chains" message with a call-to-action (`study <topic>`). Prevents rendering an empty list. |
| **Data Integrity** | `status` field contains unexpected values. | Only `"MASTERED"` triggers the success badge; all other statuses default to the progress indicator (`📈`). |
| **Type Safety** | `p_mastery` is not a float or `att` is not an int. | Relies on implicit Python type coercion during string formatting; may result in unexpected precision loss if input types are malformed. |
| **Encoding** | Non-ASCII characters in `topic` or `title`. | Handled gracefully via standard string stripping, but relies on the database returning UTF-8 compatible strings. |
