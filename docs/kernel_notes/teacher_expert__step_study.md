# `step_study` (`src/kernel/experts/teacher_expert.py`)

# Design Note: `step_study` (Socratic Evaluation Loop)

## 1. Purpose & First Principles
**Purpose**: Acts as the deterministic core of the Socratic tutoring loop, bridging qualitative student input with quantitative mastery tracking. It decides whether a student has truly internalized a concept or requires further guided exploration.

**First Principles**:
*   **Evidence-Based Progression**: Mastery is not assumed; it must be proven via structured comparison against ground truth and rubrics using an LLM as a judge.
*   **Bayesian Updating**: Knowledge state evolves probabilistically (BKT) based on binary evidence (`demonstrated` vs `not demonstrated`), ensuring the system's belief in student competence converges toward reality.
*   **Immutable Auditability**: Every transition to "Mastered" is cryptographically hashed and persisted as an immutable certificate in the graph database, preventing retroactive manipulation of learning records.

## 2. Data & State Flow

### Inputs
*   `student_reply` (`str`): The raw text output from the student agent.
*   `self.active_study`: Contextual state containing `topic`, `concept`, and current study session ID.

### Processing Pipeline
1.  **Guardrails**: Checks for active session existence and explicit exit commands (`stop study`, etc.).
2.  **Ground Truth Retrieval**: Fetches the specific evidence path associated with the current concept to provide context to the evaluator LLM.
3.  **Structured Evaluation (LLM)**:
    *   Constructs a prompt comparing student reply vs. rubric vs. ground truth.
    *   Forces output into a strict JSON schema (`demonstrated`, `what_student_got_right`, `missing_insight`).
    *   Uses `temperature=0.1` to minimize hallucination in the judgment call.
4.  **State Mutation (BKT)**:
    *   Updates the Bayesian Knowledge Tracing model for the specific concept ID.
    *   Calculates prior vs. posterior mastery probabilities.
5.  **Graph Persistence**:
    *   If status transitions to `MASTERED`: Generates a unique audit certificate node in FalkorDB with a SHA-256 hash of the interaction to ensure integrity.

### Return Contract
*   Returns a `str` containing either:
    *   Error message (no active study).
    *   Exit confirmation (session paused, stats saved).
    *   *(Note: The provided snippet cuts off during graph mutation; in production, this would return the generated certificate ID or continue the loop).*

## 3. Failure Modes & Invariants

| Category | Risk / Constraint | Mitigation Strategy |
| :--- | :--- | :--- |
| **LLM Reliability** | Model returns malformed JSON or hallucinates `demonstrated=True` despite weak evidence. | Strict temperature control (`0.1`) + Regex/Parser validation in `extract_json`. Fallback to default rubric if parsing fails. |
| **Data Integrity** | Ground truth retrieval fails or returns truncated data affecting judgment accuracy. | Truncation limit (`[:1800]`) prevents context window overflow; `_fetch_ground_truth` must handle missing paths gracefully. |
| **State Consistency** | BKT update logic diverges from the LLM's binary decision (e.g., updating on `False` when LLM said `True`). | Direct mapping: `demonstrated` boolean drives `update_concept_bkt`. No intermediate fuzzy logic. |
| **Concurrency** | Multiple agents modifying the same concept state simultaneously causing race conditions in BKT. | *Critical Gap*: The snippet shows local state mutation (`self.goals.update...`) without explicit locking. In a multi-agent environment, this requires distributed locks or optimistic concurrency control on the BKT store. |
| **Auditability** | Certificate generation fails mid-process (e.g., DB connection drop). | The hash is computed *before* insertion. If insertion fails, the `verification_hash` exists in memory but not in DB, creating a "phantom" audit trail. Requires transactional wrapping or retry logic. |
