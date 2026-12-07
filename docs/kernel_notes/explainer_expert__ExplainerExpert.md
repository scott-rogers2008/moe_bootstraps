# `ExplainerExpert` (`src/kernel/experts/explainer_expert.py`)

# `ExplainerExpert` Design Note

## Overview
`ExplainerExpert` serves as the **Level 0 Code-to-Docs Architect** within the FalkorDB-driven knowledge graph ecosystem. Its primary mandate is to bridge raw Python implementation with high-signal architectural documentation, effectively growing the system's self-awareness by generating and indexing living Markdown docs for undocumented methods.

## Core Responsibilities
1.  **Traversal**: Queries the `code_graph` subgraph in FalkorDB to locate specific methods and their associated code chunks.
2.  **Synthesis**: Invokes the `qwen3.5:9b` model to synthesize first-principles explanations, focusing on purpose, data flow, and failure modes.
3.  **Persistence**: Writes generated notes to `docs/kernel_notes/` and indexes them into the RAG graph via `document_and_link_method()`.

## Data & State Flow

### Input Contract
*   `method_name`: Target Python method identifier (e.g., `"calculate_trajectory"`).
*   `file_path` (Optional): Specific file path to constrain search scope. If omitted, searches globally across all files containing the method name.

### Execution Pipeline
1.  **Graph Query**: Executes a Cypher query against `self.gs.code_graph`:
    *   Matches `(File)-[:CONTAINS]->(Method)`.
    *   Optionally matches `(Method)-[:HAS_CHUNK]->(Chunk)` to retrieve actual code text.
    *   Limits results to the top 2 chunks to ensure conciseness.
2.  **Sanitization**:
    *   Extracts file path and strips JSON-style quotes.
    *   Joins retrieved code chunks into a single snippet (truncated at 2500 chars).
    *   Handles `NOT_FOUND` cases by returning early with status `"NOT_FOUND"`.
3.  **LLM Synthesis**: Constructs a structured prompt enforcing the persona of a "Principal AI Systems Architect." The prompt explicitly requests:
    *   Purpose & First Principles.
    *   Data & State Flow (inputs, mutations, returns).
    *   Failure Modes & Invariants.
4.  **Persistence**:
    *   Generates Markdown via `self.generate()`.
    *   Writes output to `docs/kernel_notes/{method_name}.md`.
    *   *(Implicit)* Calls `link_code_and_docs()` to update the RAG graph with the new document vector/relationship.

## Failure Modes & Invariants

| Scenario | Behavior / Constraint |
| :--- | :--- |
| **Method Not Found** | If no `(Method)` node exists with the specified name, returns `{"status": "NOT_FOUND", ...}` immediately without LLM invocation. |
| **No Code Chunks** | If a method exists but has no `HAS_CHUNK` relationships, `code_snippet` becomes empty. The LLM may hallucinate or produce generic output; the system relies on the graph topology to ensure chunks exist before calling this function. |
| **Snippet Truncation** | Input code is hard-limited to 2500 characters. Complex methods with extensive logic beyond this limit will be truncated, potentially losing context for the LLM. |
| **File Path Ambiguity** | If `file_path` is provided but no matching File node exists, the query returns empty, triggering the `NOT_FOUND` state. |

## Architectural Trade-offs
*   **Pros**: Automates documentation growth; ensures docs are derived directly from current code state (reducing drift); enforces a consistent "Principal Architect" voice.
*   **Cons**: Relies on pre-existing chunking (`HAS_CHUNK`); truncation limits deep-dive analysis for massive methods; assumes `qwen3.5:9b` availability and connectivity.
