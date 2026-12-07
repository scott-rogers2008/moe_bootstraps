# `CodeExpert` (`src/kernel/experts/code_expert.py`)

# `CodeExpert`: Level 0 Code Cartographer Design Note

## 1. Purpose & First Principles
`CodeExpert` serves as the **Level 0 Code Cartographer**, responsible for establishing a deterministic, self-contained ground truth of the codebase before any LLM reasoning occurs. 

Its core philosophy is **"Verify before Query"**:
- **AST-Aware Indexing**: Unlike naive text search, it leverages FalkorDB's graph structure to index files (`File`) linked to semantic chunks (`Chunk`) and structural methods (`Method`).
- **Delta Efficiency**: It avoids re-indexing unchanged code by comparing SHA-256 hashes of file contents against the persistent store.
- **Deterministic Ground Truth**: By regenerating the vector index on every sync (if missing) and enforcing hash-based identity, it ensures the RAG system always queries a consistent representation of the current repository state.

## 2. Data & State Flow

### Inputs
- `target_subdir` (str): Root directory relative to `REPO_ROOT` to scan (default: `"src/kernel"`).
- Internal State: Access to `graph_store` (`self.gs`) for FalkorDB operations and `pg_store`/`verifier` via parent class.

### Execution Pipeline
1. **Index Initialization**:
   - Ensures a cosine-similarity vector index exists on the `Chunk` label with 768D embeddings. If missing, it creates one (idempotent).
2. **State Snapshot**:
   - Queries FalkorDB to retrieve existing file hashes (`File.hash`) into a local dictionary (`existing_hashes`).
3. **Delta Detection & Mutation**:
   - Walks the filesystem tree, filtering out non-Python files and ignored directories.
   - Computes `SHA-256` of each `.py` file content.
   - **If Hash Mismatched (Code Changed)**:
     1. **Purge Old State**: Executes a Cypher query to `DETACH DELETE` the old `File`, `Method`, and `Chunk` nodes associated with the path. This prevents stale vector embeddings from polluting retrieval.
     2. **Insert New State**: Executes a `MERGE` operation to create/update the `File` node with the new hash.
   - **If Hash Matched (Code Unchanged)**: Skips mutation to save I/O and compute resources.

### Return Contract
- Returns `dict`: Currently populated with `synced_files` and `synced_symbols` counts (implementation detail), but logically represents the success of the synchronization cycle. The primary output is the side-effect mutation of the FalkorDB graph.

## 3. Failure Modes & Invariants

| Category | Risk / Constraint | Mitigation Strategy |
| :--- | :--- | :--- |
| **Encoding Drift** | Binary files or non-UTF8 text causing `UnicodeDecodeError`. | Uses `errors="replace"` when reading files; skips non-.py extensions. |
| **Path Normalization** | OS-specific path separators (`\` vs `/`) breaking graph key matching. | Explicitly replaces backslashes with forward slashes in `rel_path`. |
| **Graph Consistency** | Partial updates if the sync is interrupted mid-walk (leaving orphaned nodes). | The `DETACH DELETE` ensures atomic cleanup of old versions before insertion; however, a crash during the walk leaves *new* files unindexed until next run. |
| **Index Latency** | Creating the vector index on every sync if it doesn't exist. | Wrapped in `try...except` to ignore errors (assumes idempotency or external setup). |
| **Memory Pressure** | Loading large files into memory for hashing. | Files are read line-by-line conceptually (though current impl reads full file); consider streaming hash calculation for massive monoliths. |

### Critical Invariant
> **Hash Identity = Logical Identity**: The system assumes that if `SHA-256(content)` matches the stored hash, the logical state of the code is identical. No semantic drift occurs between runs unless the content bytes change.
