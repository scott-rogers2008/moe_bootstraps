# `grade_active_quiz` (`src/kernel/experts/quiz_expert.py`)

# Design Note: `grade_active_quiz` (`src/kernel/experts/quiz_expert.py`)

## 1. Purpose & First Principles
This function operationalizes the **Assessment Loop** within the adaptive learning kernel. Its primary responsibility is to transition a student from *uncertainty* (active quiz state) to *calibrated knowledge* via rigorous, context-grounded evaluation.

*   **First Principle**: Assessment must be deterministic in scoring but probabilistic in mastery inference. The function enforces strict adherence to provided context (`[VERIFIED CONTEXT]`) to prevent hallucination, while using Bayesian Knowledge Tracing (BKT) to update the student's latent mastery probability based on performance evidence.
*   **Architectural Role**: It acts as the bridge between the LLM's generative capability and the deterministic graph database, ensuring that every interaction leaves an immutable audit trail (`AuditCertificate`) and updates the pedagogical model (`Background BKT`).

## 2. Data & State Flow

### Input Contract
*   `student_answer` (`str`): The raw text output from the student agent.
*   **Prerequisite**: `self.active_quiz` must be populated with a valid quiz object containing `context`, `question`, and `topic`.

### Execution Pipeline
1.  **Guard Check**: Immediately returns early if no active quiz exists, preventing state corruption.
2.  **Prompt Engineering**: Constructs a system prompt enforcing:
    *   Role: "Rigorous Assessment & Audit Specialist".
    *   Constraint: Strict JSON output (`{"score", "passed", "feedback"}`).
    *   Grounding: Mandatory comparison against `[VERIFIED CONTEXT]`.
3.  **Inference**: Calls `self.generate` with low temperature (`0.1`) to minimize variance, enabling deterministic parsing of the score/feedback.
4.  **Normalization**: Clamps the extracted float score between `0.0` and `1.0` to handle edge cases in LLM output.
5.  **Graph Mutation (Neo4j)**: Executes a Cypher transaction to persist results:
    *   Creates/Updates `Goal` node (status: 'ACTIVE').
    *   Creates `PerformanceRecord` node (timestamped score).
    *   Creates `AuditCertificate` node with a SHA-256 hash of `(context || feedback)` for integrity verification.
6.  **Pedagogical Update**: Triggers `self.goals.observe_concept_evidence()`:
    *   If `score >= 0.75`, marks concept as demonstrated.
    *   Calculates prior/posterior mastery shifts.
    *   Generates a human-readable summary of BKT updates (`bkt_note`).
7.  **State Reset**: Clears `self.active_quiz` to signal the end of the current assessment cycle.

### Return Contract
Returns a `dict` containing:
*   `has_active_quiz`: `True` (indicates successful completion).
*   `score`: Normalized float `[0.0, 1.0]`.
*   `citation_id`: Source identifier from the quiz data.
*   *(Note: The provided snippet cuts off; full contract likely includes `feedback`, `passed`, and `bkt_note`).*

## 3. Failure Modes & Invariants

| Category | Risk / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Parsing** | LLM fails to return valid JSON (e.g., markdown code blocks, trailing text). | `self.extract_json(raw)` handles extraction; fallback to raw string if parsing fails. Score clamping prevents NaN/Inf errors. |
| **Integrity** | Context drift or hash collision in audit trail. | `v_hash` is derived strictly from `context` and `feedback`. Any change in context invalidates the certificate, ensuring reproducible audits. |
| **State** | Concurrent quiz attempts or stale state. | Explicit nullification of `self.active_quiz` at the end prevents re-grading the same turn twice. |
| **Pedagogical** | Incorrect BKT transition probabilities causing mastery inflation. | Hardcoded threshold (`0.75`) and fixed transition probability (`p_transit=0.25`) ensure consistent Bayesian updates across sessions. |
| **Truncation** | Feedback exceeds storage limits or readability. | Feedback is truncated to 500 chars before graph insertion; raw feedback preserved in return dict if needed for UI display. |

### Critical Invariant
> **Audit Immutability**: The `verification_hash` stored in the `AuditCertificate` node must match the hash of the *exact* context and feedback used during grading. This ensures that future re-evaluations can deterministically verify the student's performance against the specific version of the source material they were tested on.
