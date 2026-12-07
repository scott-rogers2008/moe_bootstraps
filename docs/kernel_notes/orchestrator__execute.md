# `execute` (`src/kernel/experts/orchestrator.py`)

# Design Note: `Orchestrator.execute`

## 1. Purpose & First Principles
The `execute` function serves as the **central dispatch mechanism** for the Kernel's expert system. Its primary architectural role is to resolve user intent into specific expert workflows without requiring explicit routing logic in the client layer.

*   **Socratic Interception**: It prioritizes active pedagogical states (quizzes/study sessions) over general queries, ensuring the "Teacher Expert" maintains context continuity unless explicitly bypassed via the `ask <question>` prefix.
*   **Self-Reflection Loop**: It provides a direct interface for the system to inspect its own state (`inspect_self`), synchronize internal knowledge graphs (`sync`), and generate documentation (`doc <method>`), enabling autonomous growth and debugging.
*   **Intent-Based Routing**: It maps natural language prefixes (e.g., `research`, `simplify`, `eli5`) to specialized experts, abstracting the complexity of the underlying expert registry from the user.

## 2. Data & State Flow

### Input Contract
*   **Type**: `str` (`user_input`)
*   **Preprocessing**: Strips whitespace and normalizes casing for command detection.
*   **Bypass Logic**: Detects `ask <question>` prefix to disable active quiz/study intercepts, allowing free-form interaction during learning sessions.

### Execution Pathways
1.  **Pedagogical Intercepts (Highest Priority)**:
    *   Checks `teacher_expert.active_quiz` or `active_study`.
    *   If active and not bypassed: Delegates to `run()` or `step_study()`.
    *   *State Impact*: Consumes the current turn within an existing session context.

2.  **System Administration & Reflection**:
    *   **Self-Inspection** (`inspect`, `self`, `status`): Clears `pending_clarification` and returns a JSON dump of the kernel's internal state via `inspect_self()`.
    *   **Synchronization** (`sync`): Triggers `code_expert.sync_codebase("src/kernel")` and `doc_loader.sync_markdown_trees()`. Returns aggregated status.
    *   **Documentation** (`doc <method>`): Delegates to `explainer_expert` to document specific methods, linking them back to the codebase.

3.  **Domain-Specific Workflows**:
    *   **Quiz Generation** (`quiz <topic>`): Defaults to "Influence Functions & Kernel Architecture" if no topic provided; delegates to `teacher_expert`.
    *   **Research** (`research <topic>`): Delegates to `research_librarian`, extracting citations for the response.
    *   **Simplification** (`simplify` / `eli5`): Delegates to `feynman_simplifier`, parsing the topic argument and including citation metadata if available.

### Return Contract
*   **Type**: `str`
*   **Format**: Markdown with optional JSON code blocks for structured data (state dumps, sync results, citations).
*   **Consistency**: All responses are formatted as plain text strings ready for immediate rendering in the UI.

## 3. Failure Modes & Invariants

### Critical Edge Cases
*   **Ambiguous Prefixes**: Commands like `doc` or `quiz` without arguments rely on defaults (e.g., "Influence Functions..."). If the default topic is stale, the generated content may be irrelevant to current user needs.
*   **Missing Arguments**: The `simplify` and `eli5` branches use `split(maxsplit=1)`. If a user types just `simplify`, `topic` becomes an empty string, potentially causing downstream experts to fail or generate generic output.
*   **State Race Conditions**: The `bypass_lock` logic assumes atomicity between the check for `active_quiz` and the execution of `run()`. In a multi-threaded environment where state updates are not thread-safe, a user might interrupt a quiz mid-turn if the bypass flag is toggled incorrectly.

### Architectural Invariants
*   **Single Responsibility**: The orchestrator does not contain business logic for *how* to research or teach; it strictly manages *which* expert handles the request.
*   **State Mutability**: Only `pending_clarification` is mutated directly within this function (cleared on self-inspection). All other state changes are delegated to experts, preserving the separation of concerns.
*   **Deterministic Routing**: Given the same input and system state, the routing path must be deterministic. The order of `if` statements defines the priority hierarchy (Pedagogy > Admin > Domain).
