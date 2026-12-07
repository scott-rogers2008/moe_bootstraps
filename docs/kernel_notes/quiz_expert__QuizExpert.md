# `QuizExpert` (`src/kernel/experts/quiz_expert.py`)

# Design Note: `QuizExpert` (Active-Recall Assessor)

## 1. Purpose & First Principles
`QuizExpert` operationalizes the **Active Recall** learning principle within a rigorous, auditable framework. Unlike generic Q&A agents, it functions as an **Assessment & Audit Specialist**:
*   **Grounded Generation**: Questions are strictly derived from verified source contexts (`citation_id`) to prevent hallucination and ensure factual alignment.
*   **Rigorous Grading**: Answers are evaluated against hidden ground truth via a secondary LLM pass, outputting structured JSON for deterministic scoring.
*   **Immutable Audit Trail**: Every interaction generates a cryptographic hash (`v_hash`) stored in the graph database (FalkorDB), creating an immutable record of student performance linked to specific content versions.

**Core Loop**: `start_quiz` (Generate) → Human Input → `grade_active_quiz` (Evaluate & Persist).

## 2. Data & State Flow

### Inputs
*   **Initialization**: Requires `pg_store` (Postgres), `graph_store` (FalkorDB), and `verifier`.
*   **Session Start (`start_quiz`)**:
    *   `topic`: Subject matter string.
    *   `source_context`: Raw text from verified chapters/code.
    *   `citation_id`: Unique identifier for the source block.
*   **Grading (`grade_active_quiz`)**:
    *   `student_answer`: String input from the learner.

### State Management
*   **In-Memory**: Maintains `self.active_quiz` (dict) holding the current question state, context, and citation. Must be non-None for grading to proceed.
*   **Graph Mutation (`grade_active_quiz`)**:
    *   Updates the `Goal` node status to `'ACTIVE'`.
    *   Creates a `PerformanceRecord` node with timestamp and score.
    *   **Invariant**: The query creates a unique hash (`v_hash`) based on `context || feedback` to ensure deterministic graph keys for the same logical outcome.

### Return Contract
*   **Start**: Returns a formatted string containing the question and a call-to-action prompt.
*   **Grade**: Returns a `dict`:
    ```python
    {
        "has_active_quiz": bool,
        "score": float (0.0 - 1.0),
        "passed": bool,
        "feedback": str (cited evidence)
    }
    ```

## 3. Failure Modes & Invariants

| Failure Mode | Constraint / Mitigation |
| :--- | :--- |
| **No Active Session** | If `self.active_quiz` is None, grading returns early with `{"has_active_quiz": False}`. No DB mutation occurs. |
| **JSON Parsing Failure** | The LLM grading step may return malformed JSON. The code uses `extract_json(raw)`; if this fails or returns null, defaults to `score=0.0` and raw text as feedback. |
| **Score Overflow** | Explicit clamping: `max(0.0, min(1.0, ...))` ensures scores never exceed valid probability bounds. |
| **Context Drift** | Questions are generated *only* from the provided `source_context`. The system relies on the upstream verifier to ensure `citation_id` points to immutable, verified data. |
| **Graph Query Truncation** | The provided snippet cuts off mid-query (`$sc`). **Critical**: Ensure the final parameter passed to `$sc` is explicitly defined (likely `score`) before execution to avoid runtime errors. |

### Architectural Note on Cryptographic Auditing
The hash generation logic:
```python
v_hash = hashlib.sha256(f"{q_data['context']}||{feedback}".encode("utf-8")).hexdigest()
```
This ensures that if a student gives the same answer to the same question, the graph record is identical. If the feedback changes (even slightly), the hash changes, creating a distinct audit trail for versioning performance records.
