# `sync_markdown_trees` (`src/kernel/memory/doc_loader.py`)

# Design Note: `sync_markdown_trees`

## 1. Purpose & First Principles
**Core Mission:** Maintain a consistent, versioned state between the local filesystem (Markdown source trees) and the vector graph database (`document_rag_graph`).

**Architectural Rationale:**
*   **Content-Addressable Integrity:** By using SHA-256 hashes as the primary identity for `Document` nodes, the system treats documents as immutable content-addressable objects. This enables efficient delta computation: if the hash matches the DB, no re-indexing occurs.
*   **Eventual Consistency via Mutation:** The function acts as a "source of truth" reconciler. It does not just read; it actively prunes deleted files and upserts modified ones to ensure the graph reflects the current disk state.
*   **Graph Topology Management:** It enforces the `Document`-to-`Chunk` relationship topology, ensuring that every chunk is explicitly linked to its parent document via the `FROM_DOCUMENT` relationship before vector indexing.

## 2. Data & State Flow

### Inputs
*   `target_folders`: List of local directory paths containing Markdown files (defaults to `DEFAULT_FOLDERS`).
*   `root_files`: List of specific root manifest file paths (defaults to `DEFAULT_ROOT_FILES`).

### Execution Pipeline
1.  **Infrastructure Prep:** Attempts to create a cosine-similarity vector index on the `(Chunk:embedding)` property. Silently ignores failures (likely due to index already existing).
2.  **State Snapshot (Read):** Queries the graph for all existing `Document` nodes to build a local cache (`db_hashes`) mapping `path` → `hash`.
3.  **Target Discovery:** Collects absolute file paths from input folders/manifests into `target_entries`.
4.  **Delta Computation & Mutation Loop:**
    *   Iterates through `target_entries`.
    *   **Hash Comparison:** Reads file content, computes SHA-256 (`live_hash`). If `live_hash == db_hashes[path]`, the loop skips (idempotent).
    *   **Pruning (Delete):** If a path exists in DB but is missing from targets, or if content changed:
        *   Executes Cypher to `DETACH DELETE` the `Document` node and any orphaned `Chunk` nodes.
    *   **Upserting (Create/Update):**
        *   Uses `MERGE` on `(d:Document {path: $p})`.
        *   Sets metadata: `title`, `hash`, `last_update` (ISO date), and `source` (differentiated between "root_project_manifest" vs "authored_workspace_doc").
    *   **Chunking & Embedding:**
        *   Splits content via `semantic_chunk()`.
        *   Generates embeddings via `embed_doc_text()`.
        *   *(Note: The provided snippet cuts off at the chunk iteration loop).*

### Return Contract
*   Returns a `dict` (implementation details of keys/values not fully visible in snippet, likely containing counts or summary stats like `{indexed_docs, created_chunks}`).

## 3. Failure Modes & Invariants

| Category | Scenario | Impact / Mitigation |
| :--- | :--- | :--- |
| **Idempotency** | File content unchanged between runs. | **Invariant:** Function must be safe to call repeatedly without side effects or duplicate chunks. Achieved via `hash` comparison and `MERGE`. |
| **Orphan Cleanup** | A `Document` node exists in DB but the file was deleted locally. | **Risk:** Orphaned nodes remain if logic fails early.<br>**Mitigation:** The `DETACH DELETE` inside the loop handles this, provided the hash mismatch triggers the block. |
| **Encoding Errors** | Source Markdown contains invalid UTF-8 sequences. | **Risk:** `hashlib` or file read crashes.<br>**Mitigation:** File open uses `errors="replace"` to prevent decoding crashes; content is still hashed (including replacement chars). |
| **Index Latency** | Vector index creation fails due to DB constraints. | **Impact:** None. The function silently passes (`pass`) on index creation errors, assuming the index exists or will be created by another process. |
| **Partial Failure** | Embedding generation fails mid-loop for a specific chunk. | **Risk:** Document is upserted with `None` vectors or incomplete chunks.<br>**Mitigation:** The snippet shows `if chunks:` check; robust implementation should wrap the embedding loop in a try/except to prevent total sync failure on one file. |
| **Path Collisions** | Two different files resolve to the same relative path string. | **Risk:** Overwriting metadata of distinct documents.<br>**Invariant:** `_collect_target_files` must ensure unique `rel_path` generation; duplicates should be handled or prevented upstream. |
