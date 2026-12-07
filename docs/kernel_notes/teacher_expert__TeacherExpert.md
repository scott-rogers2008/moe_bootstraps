# `TeacherExpert` (`src/kernel/experts/teacher_expert.py`)

# Design Note: `TeacherExpert` (Pedagogical Engine)

## 1. Purpose & First Principles
**Core Mission:** To act as the system's Level 0 pedagogical anchor, bridging raw knowledge retrieval with structured learning outcomes. Unlike generic RAG agents, `TeacherExpert` enforces **grounded pedagogy**: it does not hallucinate curriculum but constructs quizzes and tracks mastery strictly against verified sources (`FalkorDB universal_life_matrix`).

**Architectural Role:**
*   **Stateful Pedagogy:** Maintains active learning sessions (`active_quiz`, `active_study`) to ensure continuity between question generation, student response, and grading.
*   **Objective Assessment:** Decouples content generation from evaluation by leveraging a dedicated `verifier` component, ensuring grades are data-driven rather than subjective.
*   **Spaced Repetition Foundation:** Provides the "measurement" layer for spaced repetition by recording performance metrics (`PerformanceRecord`) linked to specific goals.

## 2. Data & State Flow

### Initialization
*   **Inputs:** `pg_store` (PostgreSQL), `graph_store` (FalkorDB), `verifier`.
*   **State Setup:** Initializes transient session state (`active_quiz`, `active_study`) and goal references.

### Key Operations

#### A. Milestone Registration (`register_milestone`)
*   **Input:** `milestone_id`, `description`, `target_metric`.
*   **Mutation (Graph):** Executes a Cypher `MERGE` on FalkorDB to create/update a `Goal` node.
    *   Sets status to `'ACTIVE'` and timestamps the update.
    *   Normalizes IDs (lowercase, underscore-separated) for consistency.
*   **Return:** Confirmation string with normalized ID.

#### B. Progress Visualization (`get_progress_card`)
*   **Input:** None (reads current state).
*   **Query (Graph):** Matches `Goal` nodes with status `'ACTIVE'`, optionally joining `PerformanceRecord` via `RECORDED_PERFORMANCE`.
*   **Aggregation:** Calculates average score and attempt count per goal.
*   **Output Contract:** Returns a Markdown-formatted summary table including:
    *   Goal ID & Description.
    *   Calculated Mastery % (derived from avg score).
    *   Total attempts logged.

#### C. Quiz Generation (`start_quiz`)
*   **Input:** `topic`, `context_text` (verified source), `citation_id`.
*   **Logic Chain:**
    1.  Retrieves system profile/prompt.
    2.  Constructs a strict prompt template enforcing:
        *   Grounding in provided `context_text`.
        *   Single-question output (no multi-turn dialogue).
        *   Concealed answer (student-facing only).
    3.  Invokes LLM (`self.generate`) with low temperature (`0.2`) to minimize variance.
*   **State Mutation:** Updates `self.active_quiz` dictionary with the generated question and metadata.
*   **Return:** The generated question string (Note: Code snippet cuts off at assignment; expected return is the question string).

## 3. Failure Modes & Invariants

| Category | Risk Scenario | Mitigation / Constraint |
| :--- | :--- | :--- |
| **Data Integrity** | `register_milestone` called with malformed ID (e.g., spaces, special chars). | **Invariant:** IDs are sanitized via `.strip().lower().replace(" ", "_")` before DB insertion. |
| **State Consistency** | `start_quiz` executes but `active_quiz` is not populated due to LLM timeout or error. | **Constraint:** The code snippet shows an incomplete assignment (`q` vs `question`). Production logic must ensure `self.active_quiz['question'] = question` before returning. |
| **Grounding Failure** | Generated quiz relies on external knowledge not present in `context_text`. | **Invariant:** Prompt explicitly restricts generation to "strictly grounded in the context above." If context is insufficient, the agent should return an error or empty string rather than hallucinating. |
| **Empty State** | `get_progress_card` called with no active goals. | **Handled:** Returns a specific fallback message ("No active study milestones registered yet.") instead of crashing or returning null. |
| **Metric Drift** | `target_metric` in DB does not match expected scoring scale (e.g., 0-1 vs 0-100). | **Risk:** `avg_score` calculation assumes a compatible numeric range. Validation logic is required before displaying mastery percentages. |
