# `start_study` (`src/kernel/experts/teacher_expert.py`)

# Design Note: `TeacherExpert.start_study`

## 1. Purpose & First Principles
**Core Mission**: Orchestrates the "Probe" phase of a Socratic tutoring loop, adhering strictly to the **Socratic Method**. The system must never lecture or reveal answers; it must only generate a single, diagnostic question that forces the student to retrieve and apply knowledge.

**Architectural Rationale**:
*   **Dynamic Curriculum Generation**: Instead of static lesson plans, the function dynamically identifies the "frontier"—the weakest unmastered concept on the user's learning path—ensuring personalized, just-in-time education.
*   **Grounding via Evidence**: It bridges abstract concepts with concrete reality by fetching `ground_truth` from the knowledge graph before prompting the LLM, ensuring questions are factually anchored rather than hallucinated.
*   **Stateless Interaction Loop**: By returning a formatted string and updating local state (`self.active_study`), it decouples the generation logic from the rendering logic, allowing the UI layer to handle the conversational flow while the kernel manages the pedagogical state.

## 2. Data & State Flow

### Inputs
*   `topic` (str): Optional user-provided concept. If empty, defaults to the global frontier.

### Execution Logic
1.  **Pre-flight Check**: Validates that a `KernelGoalMatrix` is attached. Fails fast if missing.
2.  **Frontier Resolution**:
    *   Prioritizes the specific `topic` provided by the user.
    *   Falls back to `get_global_frontier()` (weakest concept overall) if no topic is given.
    *   **Bootstrap Handling**: If a specific topic exists but has no existing node in the graph, `_bootstrap_concept_chain` creates a new chain; the frontier is then re-fetched for this new node.
3.  **Ground Truth Retrieval**: Fetches evidence context (`ground_truth`) based on the concept's `evidence_path`. This ensures the LLM knows *what* to ask about without revealing it in the prompt output.
4.  **LLM Generation**: Invokes `self.generate` with a strict system instruction:
    *   Constraint: Output **ONLY** one Socratic question.
    *   Temperature: `0.2` (low variance for diagnostic precision).
    *   Context: Includes concept title, rubric, and truncated ground truth (limit 1500 chars).
5.  **State Mutation**: Updates `self.active_study` dictionary to track the current session context (`topic`, `concept`, `stage="PROBE"`).

### Return Contract
Returns a Markdown-formatted string containing:
*   Header with concept title and mastery percentage.
*   The generated Socratic question.
*   Instruction footer prompting user reasoning or exit command (`stop study`).

## 3. Failure Modes & Invariants

| Scenario | Behavior / Guardrail |
| :--- | :--- |
| **No Goals Attached** | Returns early error: `⚠️ KernelGoalMatrix is not attached...`. Prevents undefined behavior. |
| **Topic Not Found & No Global Frontier** | Returns informative error suggesting `sync` or providing a specific topic. Indicates the student has mastered all tracked concepts (`P(L) >= 0.85`). |
| **Bootstrap Failure** | If `_bootstrap_concept_chain` returns `False`, the function treats it as "no frontier found" and triggers the "All concepts mastered" error path. |
| **LLM Hallucination** | The prompt explicitly forbids lecturing/explaining. However, if the model violates this (e.g., answers the question), the UI layer must parse/strip non-question text or re-prompt with stricter constraints. |
| **Ground Truth Truncation** | `ground_truth[:1500]` limits context window usage. If evidence is massive, critical nuance may be lost; this is a trade-off for token efficiency in the probe phase. |

### Critical Invariants
*   **Single Output**: The LLM output must be exactly one question. Any deviation breaks the conversational loop state.
*   **No Leakage**: The `ground_truth` provided to the LLM must never appear verbatim in the final returned string (the prompt explicitly says "DO NOT REVEAL").
*   **Mastery Threshold**: The system assumes mastery if `p_mastery >= 0.85`. This threshold is a hard stop for further study on that specific concept.
