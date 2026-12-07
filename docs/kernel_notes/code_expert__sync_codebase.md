# `sync_codebase` (`src/kernel/experts/code_expert.py`)

# Design Note: `sync_codebase` (`src/kernel/experts/code_expert.py`)

## 1. Purpose & First Principles
**Core Mission:** Maintain a **source-of-truth vector index** for FalkorDB's codebase by synchronizing the local filesystem with the Neo4j graph database.

**Architectural Rationale:**
*   **Deterministic Grounding:** Ensures the LLM's context window reflects the *actual* committed state of the repository, not stale cached data.
*   **Incremental Efficiency:** Leverages SHA-256 hashing to detect changes at the file and symbol level, avoiding full re-indexing on every run.
*   **Semantic Continuity:** Uses `ast.unparse` (or source segments) to generate hashes for function/class bodies, enabling fine-grained delta detection even if line numbers shift but logic remains identical.

## 2. Data & State Flow

### Inputs
*   `target_subdir`: Root path for scanning (default: `"src/kernel"`).
*   **External Dependencies:**
    *   `self.gs.code_graph`: Neo4j driver instance.
    *   `REPO_ROOT`: Absolute filesystem root.
    *   `IGNORE_DIRS`: Configured exclusion list.

### Execution Pipeline
1.  **Index Initialization**: Attempts to create a HNSW vector index on the `Chunk` label (cosine distance). Silently ignores failures (`pass`) to prevent blocking sync logic if indexing is deferred or failed.
2.  **State Snapshot**: Queries Neo4j for existing `File` nodes to build a dictionary of `path -> hash`.
3.  **File System Traversal**:
    *   Walks `target_subdir`, filtering out non-Python files and ignored directories.
    *   Computes relative paths normalized to forward slashes (`/`).
4.  **Delta Detection Loop** (Per File):
    *   **Read & Hash:** Loads file content, computes SHA-256 of the raw bytes.
    *   **Skip Logic**: If `live_hash` matches `existing_hashes`, the file is untouched (idempotent).
    *   **Graph Mutation (Delete)**: If changed, executes a Cypher query to `DETACH DELETE` any existing `File`, `Method`, or `Chunk` nodes associated with that path. This prevents orphaned chunks from previous versions.
    *   **Graph Mutation (Insert)**: Executes `MERGE` to create/update the `File` node with the new hash.
    *   **AST Parsing & Symbol Extraction**:
        *   Parses source into an AST. Skips files with syntax errors.
        *   Iterates over `FunctionDef`, `AsyncFunctionDef`, and `ClassDef`.
        *   Extracts body text via `ast.get_source_segment` (preferred) or fallback to `ast.unparse`.
        *   *(Note: Code snippet cuts off here; logic implies computing a hash for the symbol body to create/update `Chunk` nodes).*

### Return Contract
*   **Type:** `dict`
*   **Content:** Expected to contain metrics (e.g., `{ "synced_files": int, "synced_symbols": int }`) tracking the operation's scope.

## 3. Failure Modes & Invariants

| Category | Risk / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Syntax Errors** | Files with invalid Python syntax crash `ast.parse`. | Wrapped in `try/except SyntaxError`; file is skipped, but the parent directory traversal continues. |
| **Encoding Issues** | Binary files or non-UTF8 text cause read failures. | Uses `errors="replace"` during file read to prevent crashes; binary noise results in a hash that differs from any valid Python code, triggering a full re-index of that file. |
| **Graph Consistency** | Partial updates if DB connection drops mid-loop. | The `DETACH DELETE` + `MERGE` pattern ensures atomicity *per file*. If the DB fails after delete but before merge, the file is temporarily missing in the graph until the next sync run (which will re-insert). |
| **Path Drift** | Files moved between directories change `rel_path`. | The `DETACH DELETE` query uses `$p` (the new path), ensuring old nodes at the *old* path are cleaned up before creating the node at the *new* path. |
| **Index Latency** | Vector index creation fails due to DB constraints. | Explicitly caught and ignored (`pass`). The sync proceeds; the vector search capability is degraded until a separate indexing job runs successfully. |

### Critical Invariant
> **Graph Integrity:** For every `File` node in the graph, there must be no orphaned `Chunk` or `Method` nodes referencing it unless explicitly linked via the `CONTAINS` relationship. The `DETACH DELETE` ensures this invariant holds before any new data is written.
