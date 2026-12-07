# `grade_active_quiz` (`src/kernel/experts/teacher_expert.py`)

# Design Note: `grade_active_quiz` (Teacher Expert)

## 1. Purpose & First Principles
**Core Function:** Acts as the automated evaluator within the Socratic learning loop, bridging student output with verified domain knowledge.

**First Principles:**
*   **Verification over Generation:** Unlike a generative tutor that creates content, this function strictly evaluates against `[VERIFIED CONTEXT]` to prevent hallucination propagation.
*   **Pedagogical Granularity:** Implements a nuanced scoring rubric (0.90–1.0 for deep understanding) that rewards valid domain reasoning beyond verbatim snippets, distinguishing between "rote memorization" and "conceptual mastery."
*   **Immutable Audit Trail:** Every assessment generates a cryptographic hash (`SHA-256`) of the context-feedback pair to ensure the integrity of the learning record in FalkorDB.

## 2. Data & State Flow

### Input Contract
*   `student_answer` (str): Raw text output from the student agent.
*   **Prerequisite:** `self.active_quiz` must be populated; otherwise, returns an early failure state.

### Processing Pipeline
1.  **Context Assembly:** Constructs a prompt injecting:
    *   System persona (`profile['system_prompt']`).
    *   Verified ground truth (`q_data['context']`).
    *   Specific question and student answer.
2.  **Inference:** Calls `self.generate` with `temperature=0.1` to enforce deterministic, strict evaluation logic.
3.  **Extraction:** Parses the LLM output into a JSON block containing:
    *   `score`: Float (normalized).
    *   `feedback`: String explanation.
4.  **Graph Mutation (FalkorDB):**
    *   **Performance Record:** Creates a node linked to the Goal via `RECORDED_PERFORMANCE`.
    *   **Audit Certificate:** Generates an immutable certificate node containing:
        *   `verification_hash`: Cryptographic fingerprint of context + feedback.
        *   `pedagogical_rationale`: Truncated feedback.
        *   `source_citation`: Link to the specific knowledge chunk.

### Output Contract
Returns a `dict` with:
*   `has_active_quiz`: bool (if no quiz exists).
*   `output`: dict containing `score` and `feedback` (if quiz exists).

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **State Integrity** | No active quiz (`self.active_quiz` is None). | Early return with explicit error message; prevents null-pointer logic downstream. |
| **Parsing Failure** | LLM fails to output valid JSON in `raw`. | Fallback mechanism: `extract_json` failure defaults score to `0.5` and uses raw text as feedback to prevent system hang. |
| **Data Truncation** | Feedback exceeds storage limits in Graph DB. | Hard cap at 500 chars (`feedback[:500]`) before hashing and graph insertion. |
| **Scoring Drift** | LLM scoring bias over time. | Fixed `temperature=0.1` ensures deterministic behavior; cryptographic hash allows future re-verification of the specific grading instance. |
| **Concept Evidence** | Score threshold logic for bucket updates. | Uses strict `>= 0.75` threshold to trigger `observe_concept_evidence`, ensuring only "demonstrated" mastery updates the knowledge graph buckets. |

### Architectural Invariants
*   **Determinism:** Grading must be reproducible given the same context and answer (enforced by low temperature).
*   **Immutability:** The `verification_hash` ensures that if the underlying context or feedback changes, the audit certificate becomes invalid, preserving the integrity of the performance record.
