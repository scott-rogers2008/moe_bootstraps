# `run` (`src/kernel/experts/explainer_expert.py`)

# Design Note: `run` in `src/kernel/experts/explainer_expert.py`

## 1. Purpose & First Principles
The `run` method serves as the **grounding engine** for the Codebase Guru explainer expert. Its primary architectural responsibility is to enforce **evidence-based reasoning** by strictly coupling LLM generation with verified code and documentation retrieved from the FalkorDB graph (`codebase_guru` / `document_rag_graph`).

*   **Core Principle**: The system must never hallucinate definitions or structural details not explicitly present in the user's repository.
*   **Mechanism**: It acts as a hybrid retriever, combining two orthogonal search strategies:
    1.  **Symbolic Lookup**: Precise retrieval of specific symbols (classes, functions) if provided.
    2.  **Semantic Retrieval**: Vector-based nearest-neighbor search to find relevant documentation chunks based on the user's objective query.

## 2. Data & State Flow

### Inputs
*   `objective` (`str`): The high-level question or task (e.g., "Explain how the auth flow works").
*   `target_symbol` (`str`, optional): A specific identifier to ground the explanation on (e.g., `UserManager`).

### Execution Pipeline
1.  **Context Initialization**: Fetches the expert's system profile and initializes empty containers for citations and joint context.
2.  **Symbolic Retrieval** (Conditional):
    *   If `target_symbol` exists, queries the graph for that specific symbol.
    *   Constructs a structured context string including file paths and linked documentation text.
3.  **Semantic Retrieval** (Always Executed):
    *   Embeds the `objective` into a vector (`q_vec`).
    *   Executes a Cypher query against the FalkorDB `Chunk` node index to find top-3 semantic matches.
    *   Aggregates results into truncated text snippets with similarity scores.
4.  **Context Assembly**: Merges symbolic and semantic findings into a single `[JOINT CODE & DOCUMENTATION CONTEXT]` block.
5.  **Generation**: Invokes `self.generate()` with a strict system prompt enforcing "NO GUESSING" based on the assembled context.

### Return Contract
Returns a standardized dictionary:
```python
{
    "expert_id": str,          # Unique identifier for this expert instance
    "output": str,             # The LLM-generated explanation
    "citations": List[str],    # De-duplicated list of source paths (e.g., "src/file.py::Symbol")
    "verification": Dict       # Status of grounding (passed/failed) + specific issues
}
```

## 3. Failure Modes & Invariants

### Critical Edge Cases
*   **Empty Knowledge Graph**: If no citations are found after both symbolic and semantic lookups, the function returns an immediate error state (`verification.passed = False`) instructing the user to run `sync`. This prevents the LLM from hallucinating on a blank slate.
*   **Graph Query Failure**: The vector query is wrapped in a `try...except` block. If the FalkorDB connection drops or the index is corrupted, the exception is silently swallowed (`pass`), defaulting to an empty context state which triggers the "sync required" fallback.

### Architectural Invariants
*   **Grounding Requirement**: The `output` field must be derivable *only* from `joint_ctx`. The system prompt explicitly forbids external knowledge injection.
*   **Citation Integrity**: Citations are deduplicated using `dict.fromkeys()` to ensure the return object contains unique source references without redundancy.
*   **Determinism**: Temperature is locked at `0.2` to minimize variance in explanations while maintaining enough creativity for natural language flow.
