# `start_quiz` (`src/kernel/experts/teacher_expert.py`)

# Design Note: `start_quiz` (Teacher Expert)

## 1. Purpose & First Principles
**Goal:** Instantiate a single, rigorous assessment item that bridges verified knowledge with active recall.

**Architectural Rationale:**
*   **Grounding over Generation:** Unlike free-form tutoring, this function enforces strict adherence to provided context (`context_text`) via `citation_id`. This prevents hallucinations and ensures the quiz tests *retrieval of specific facts* rather than general knowledge.
*   **Stateful Session Initiation:** It acts as the entry point for a state machine transition from "Learning" to "Assessment," initializing `self.active_quiz` to track the current turn in the interaction loop.
*   **Deterministic Difficulty:** By constraining temperature (`0.2`) and limiting output to exactly one question, we ensure consistent difficulty and format across all student interactions.

## 2. Data & State Flow

### Inputs
| Parameter | Type | Role |
| :--- | :--- | :--- |
| `topic` | `str` | The domain or sub-domain being assessed. |
| `context_text` | `str` | The verified source material (RAG chunk) containing the answer key. |
| `citation_id` | `str` | Unique identifier linking the context to its provenance (e.g., DB ID, URL hash). |

### Internal Processing
1.  **Profile Retrieval:** Fetches the system prompt defining the "Teacher" persona.
2.  **Prompt Construction:** Injects context and topic into a structured template emphasizing *rigor* and *grounding*.
3.  **Inference:** Calls `self.generate()` with low temperature to minimize variance in question quality.
4.  **State Mutation:** Updates the instance variable `self.active_quiz` (in-memory state) to persist the current quiz context for subsequent grading steps.

### Return Contract
*   **Type:** `str`
*   **Format:**
    ```text
    <Generated Question>

    ---
    🛡️ *Source Grounding: `{citation_id}` — Reply with your answer to be graded.*
    ```
*   **Semantics:** The string contains the prompt for the student and a directive indicating where to send their response.

## 3. Failure Modes & Invariants

### Critical Invariants
1.  **Single Output Constraint:** The LLM must generate exactly **one** question. Multiple questions break the state machine logic expecting a single turn.
2.  **Answer Suppression:** The generated text must **never** include the solution or reasoning behind the answer; only the question and the call-to-action are permitted.
3.  **Context Dependency:** The question must be solvable *only* using `context_text`. If the context is insufficient, the function fails its primary purpose (testing retrieval).

### Edge Cases & Mitigations
| Failure Mode | Symptom | Mitigation Strategy |
| :--- | :--- | :--- |
| **Context Mismatch** | Question asks about X, but `context_text` discusses Y. | Rely on the system prompt's instruction: "strictly grounded in the context above." If this fails, the upstream RAG retrieval logic is flawed, not this function. |
| **Leakage** | The model accidentally outputs the answer or hints at it. | Post-processing regex filter could strip answers before returning to the student, though prompt engineering (temperature=0.2) is the primary defense. |
| **State Desync** | `self.active_quiz` is updated but not returned correctly. | Ensure `self.active_quiz` is treated as volatile session state; it should be cleared or overwritten on every new `start_quiz` call to prevent stale context leakage. |
