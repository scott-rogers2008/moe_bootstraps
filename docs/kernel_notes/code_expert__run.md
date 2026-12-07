# `run` (`src/kernel/experts/code_expert.py`)

# Design Note: `CodeExpert.run`

## 1. Purpose & First Principles
**Purpose**: Executes a specific coding objective by grounding the LLM's reasoning in verified, retrieved code snippets from the local graph (`codebase_guru`).

**First Principles**:
*   **Grounded Generation**: Prevents hallucination by strictly constraining the model to provided context windows rather than relying on parametric memory.
*   **Retrieval-Augmented Reasoning**: Decouples *search* (finding relevant code) from *generation* (writing code), ensuring the solution is derived from existing assets.
*   **Safety via Constraint**: Enforces a "No External Libraries" invariant to maintain compatibility with the current environment and prevent security risks from unknown dependencies.

## 2. Data & State Flow

### Inputs
*   `objective` (`str`): The user's high-level coding request or task description.

### Processing Pipeline
1.  **Profile Retrieval**: Fetches system instructions/prompt templates (`self.get_profile()`).
2.  **Graph Search**: Queries the code graph for relevant nodes based on the objective (`self.search_code_graph(..., limit=3)`).
3.  **Sanitization (Filter)**: Filters out empty or null `code_chunk` results to ensure only valid, non-empty snippets proceed.
4.  **Context Construction**: Joins up to 3 top matches into a structured prompt section:
    *   Format: `[File :: Method (sim=X)]\n```python\n[Snippet]\n```"
    *   Truncation: Snippets are capped at 1400 chars to fit context windows.
5.  **Generation**: Invokes the underlying LLM (`self.generate`) with the constructed prompt and system constraints.
6.  **Citation Extraction**: Derives a unique list of source identifiers (`file_path::method_name`) from the top 3 matches, preserving order of appearance.

### Return Contract
Returns a standardized `dict` containing:
*   `expert_id`: Identifier of the executing expert.
*   `output`: The generated code/text response.
*   `citations`: List of source references used to support the output.
*   `verification`: Status object (`passed: bool`).

## 3. Failure Modes & Invariants

| Scenario | Behavior / Guardrail |
| :--- | :--- |
| **Empty Graph** | If no grounded code chunks exist after filtering, returns an immediate error response instructing the user to run `sync` first. Prevents silent hallucination on empty context. |
| **Truncation Loss** | Code snippets are hard-limited to 1400 chars. Complex logic deeper than this limit may be truncated, potentially breaking the LLM's ability to understand full function scope. |
| **Search Limit** | Hard limit of `limit=3` in retrieval. If the objective requires synthesizing more than 3 distinct concepts, the context window becomes insufficient, leading to incomplete solutions. |
| **Citation Integrity** | Citations are derived strictly from the *retrieved* matches (`grounded[:3]`), not the generated text. This ensures traceability but assumes the LLM will adhere to the "Answer ONLY using..." constraint. |

### Critical Invariant
> **No External Knowledge**: The system explicitly forbids inventing libraries or hypothetical implementations. If the objective requires a feature absent from `codebase_guru`, the output must reflect this limitation rather than hallucinating a solution.
