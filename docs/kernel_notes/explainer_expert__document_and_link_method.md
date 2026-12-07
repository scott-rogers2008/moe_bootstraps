# `document_and_link_method` (`src/kernel/experts/explainer_expert.py`)

# `document_and_link_method`: Self-Documentation Growth Loop

## Purpose & First Principles
This function implements an **autonomous documentation generation loop**, embodying the principle that AI systems should evolve their own knowledge base rather than relying on static, manually maintained docs. By querying the code graph for ground-truth context and synthesizing a first-principles explanation via LLM, it ensures documentation remains synchronized with implementation details. It bridges the gap between raw code execution and human-readable architectural intent.

## Data & State Flow
1.  **Input Retrieval**: Accepts `method_name` (and optional `file_path`). Queries the Neo4j-based `code_graph` to locate the method definition and fetch up to 2000 characters of surrounding context chunks.
2.  **Synthesis**: Constructs a prompt for `qwen3.5:9b` instructing it to act as a Principal AI Systems Architect. The model outputs a Markdown note covering purpose, data flow, and failure modes.
3.  **Persistence**:
    *   Writes the synthesized Markdown to `docs/kernel_notes/{module}__{method}.md`.
    *   Computes a SHA256 hash of the full note content (truncated in source snippet).
4.  **Indexing**: Hashes the generated document and indexes it into the `document_rag_graph` (FalkorDB) to enable future retrieval-augmented generation queries.

## Failure Modes & Invariants
*   **Missing Context**: If the method is not found in the graph, returns `{"status": "NOT_FOUND", ...}` immediately without attempting LLM inference.
*   **Truncation Risk**: The code snippet passed to the LLM is limited to 2500 characters. For large methods, this may omit critical logic at the end of the file, potentially degrading explanation quality.
*   **Path Resolution**: Relies on `matched_file` being a valid relative path string; if the graph returns malformed paths, the resulting Markdown filename may be invalid.
