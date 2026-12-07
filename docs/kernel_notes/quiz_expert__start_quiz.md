# `start_quiz` (`src/kernel/experts/quiz_expert.py`)

# Design Note: `start_quiz` (`src/kernel/experts/quiz_expert.py`)

## 1. Purpose & First Principles
**Core Mission:** Initialize a stateful, verifiable assessment loop by generating a single, context-grounded query without revealing the solution.

**Architectural Rationale:**
*   **Grounding over Generativity:** Unlike standard chat flows, this function prioritizes *faithfulness* to provided evidence (`source_context`) over creative exploration. It enforces a "rigorous audit" persona to prevent hallucinated questions that cannot be verified against the knowledge base.
*   **State Transition Trigger:** This is the entry point for the `active_quiz` state machine. It transitions the system from passive Q&A to an active evaluation mode, locking in the specific topic and evidence trail required for grading.
*   **Deferred Resolution:** By explicitly forbidding answer revelation (`Do NOT reveal the answer yet`), it enforces a strict separation of concerns: generation vs. verification.

## 2. Data & State Flow

### Inputs
| Parameter | Type | Role |
| :--- | :--- | :--- |
| `topic` | `str` | The conceptual domain or specific code module being assessed. |
| `source_context` | `str` | The raw text snippet (from RAG/vector store) containing the ground truth. |
| `citation_id` | `str` | Unique identifier linking the context to its origin in the knowledge graph/database. |

### State Mutations (`self.active_quiz`)
Upon invocation, the instance maintains a transient state dictionary:
```python
self.active_quiz = {
    "topic": topic,
    "context": source_context,
    "citation_id": citation_id,
    "question": question,  # The generated prompt for the student
}
```
*Note: This state persists until `grade_answer` or `end_quiz` is called.*

### Return Contract
Returns a formatted string containing:
1.  **The Question:** The AI-generated query.
2.  **Delimiters:** Clear separation (`\n\n---\n`).
3.  **Instructional Footer:** Explicitly instructs the user to reply with their answer, citing the `citation_id` for grading verification.

## 3. Failure Modes & Invariants

### Critical Invariants
*   **Single Output Constraint:** The LLM must generate exactly **one** question. Multiple questions break the linear state flow of the current quiz session.
*   **Answer Suppression:** The generated text must strictly exclude the solution, hints, or intermediate reasoning steps that would allow a user to bypass the assessment.
*   **Context Dependency:** The question must be logically derivable *only* from `source_context`. If the context is insufficient for the requested `topic`, the generation fails (or produces hallucinations).

### Edge Cases & Mitigations
| Failure Mode | Symptom | Mitigation Strategy |
| :--- | :--- | :--- |
| **Context Insufficiency** | LLM generates a generic question unrelated to `source_context`. | Enforce strict prompt engineering ("strictly grounded in the context below") and potentially filter via regex post-generation if the citation ID is missing. |
| **Leakage of Answers** | The generated question accidentally includes the answer or solution code. | Implement a post-processing sanitizer to detect keywords like "Answer:", "Solution:", or code blocks containing expected outputs before returning to the user. |
| **Temperature Drift** | `temperature=0.2` yields too much variance, leading to inconsistent difficulty. | Lock temperature strictly; do not allow dynamic adjustment based on topic complexity in this specific function. |
| **Empty Context** | `source_context` is empty or malformed. | The prompt structure may collapse, causing the LLM to hallucinate context. Requires upstream validation of RAG retrieval results before calling this function. |
