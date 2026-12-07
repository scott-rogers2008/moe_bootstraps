# `get_progress_card` (`src/kernel/experts/teacher_expert.py`)

# Design Note: `get_progress_card` (`src/kernel/experts/teacher_expert.py`)

## 1. Purpose & First Principles
This function serves as the **observability bridge** between the persistent knowledge graph and the user-facing learning interface. 

*   **Architectural Role**: It abstracts raw Neo4j traversal logic into a standardized, human-readable summary string. By decoupling data retrieval from presentation formatting, it allows the `TeacherExpert` to dynamically adapt its output based on the current state of the `Goal` graph without hardcoding UI logic.
*   **First Principle**: *Learning is measurable only if performance data is aggregated and contextualized.* The function enforces a "Mastery vs. Volume" trade-off by calculating average scores alongside attempt counts, preventing users from mistaking high volume for high proficiency.

## 2. Data & State Flow
The function operates as a **read-only query transformer** with no side effects on the database state.

*   **Input**: `self` (Instance of `TeacherExpert`, containing `self.gs.matrix_graph`).
*   **Database Interaction**:
    *   Executes a Cypher query against the `matrix_graph`.
    *   **Filtering**: Isolates only `Goal` nodes with status `'ACTIVE'`.
    *   **Aggregation**: Joins `PerformanceRecord` nodes via `RECORDED_PERFORMANCE` to compute `avg_score` and `attempts` per goal.
*   **Return Contract**: Returns a single `str` formatted as Markdown (`### ...` header + `-` list items). This string is designed to be rendered directly in chat interfaces or documentation views.

## 3. Failure Modes & Invariants
*   **Empty State Handling**: If no active goals exist, the function returns a specific fallback string (`"No active study milestones registered yet."`) rather than an empty string or crashing. This ensures the UI always has a defined state.
*   **Null Safety in Aggregation**: The query uses `avg(p.score)`. If a goal exists but has no recorded performance records, `avg_score` returns `NULL`. The code explicitly checks `if r[2] is not None` to prevent float conversion errors, defaulting the display to `"untested"`.
*   **Deterministic Ordering**: Results are strictly ordered by `g.id`. This invariant ensures that if the same data is queried twice, the output string remains identical, which is critical for diff-based UI updates or caching strategies.
*   **Precision Constraint**: Scores are truncated to one decimal place (`:.1f`). While sufficient for general feedback, this may obscure fine-grained differences between scores like 94.5% and 94.6%.
