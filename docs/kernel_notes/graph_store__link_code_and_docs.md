# `link_code_and_docs` (`src/kernel/memory/graph_store.py`)

# Design Note: `link_code_and_docs`

## 1. Purpose & First Principles
**Goal:** Establish a bidirectional semantic bridge between the **Code Graph** (implementation logic) and the **Document Graph** (explanatory RAG context).

**First Principles:**
*   **Shared Context:** The Code Expert needs documentation to explain *why* code exists; the Explainer Expert needs code references to ground explanations in reality. Without explicit links, these agents operate in silos.
*   **Deterministic Bridging:** Instead of relying on probabilistic embedding similarity alone, we create deterministic edges based on lexical matching (file paths and method names). This ensures that if a user asks about `calculate_total()`, the system can explicitly retrieve both the implementation and its documentation.
*   **Idempotency:** The function uses `MERGE` operations with unique SHA256 bridge IDs, ensuring safe re-execution without duplicate graph clutter.

## 2. Data & State Flow

### Inputs
*   **`self.code_graph`**: Neo4j subgraph containing `(File)` and `(Method)` nodes with indexed bodies.
*   **`self.doc_graph`**: Neo4j subgraph containing `(Chunk)` and `(Document)` nodes representing the RAG corpus.
*   **External Dependencies:** `os.path`, `re`, `hashlib`, `date`.

### Execution Logic
1.  **Code Indexing Phase**:
    *   Queries `code_graph` to retrieve all indexed methods (`File` -> `Method`).
    *   Extracts `file_path`, `method_name`, and `body_hash`.
    *   *Early Exit*: If no code is indexed, returns `{'status': 'NO_CODE_INDEXED', ...}`.

2.  **Document Scanning Phase**:
    *   Iterates through all `(Chunk)` nodes in `doc_graph`.
    *   For each chunk, performs lexical matching against every indexed method:
        *   **File Match**: Checks if `os.path.basename(file_path)` or full path exists in `chunk_text`.
        *   **Method Match**: Uses regex (`\b...\b`) to detect whole-word occurrences of the method name (length > 4 to reduce noise).

3.  **Graph Mutation (The Bridge)**:
    *   If a match is found, generates a deterministic `bridge_id` (SHA256 hash of `path:method->chunk_id`).
    *   Executes a Cypher transaction:
        *   Creates/Merges `(DocReference)` node with the unique bridge ID.
        *   Sets metadata: `doc_path`, `chunk_id`, `match_type` ('METHOD_AND_FILE', 'METHOD', or 'FILE'), and timestamp.
        *   Creates the relationship: `(Method)-[:DOCUMENTED_BY]->(DocReference)`.

### Return Contract
Returns a dictionary containing:
*   `status`: `'SYNCED'` (success) or `'NO_CODE_INDEXED'`.
*   `links_created`: Integer count of new edges established.
*   `indexed_methods`: List of processed method objects (truncated in source snippet).

## 3. Failure Modes & Invariants

### Critical Constraints
*   **Lexical Fragility**: The matching relies on exact string presence.
    *   *Risk*: Typos in documentation (e.g., `calculat_total` vs `calculate_total`) will break the link.
    *   *Mitigation*: Regex uses word boundaries (`\b`), preventing false positives like "calculate" inside "recalculate", but cannot handle semantic synonyms.
*   **Path Sensitivity**: File matching checks both basename and full path. If the documentation references a relative path different from the indexed absolute path, the link fails.

### Edge Cases
*   **Empty Index**: If `code_graph` has no methods, the function short-circuits immediately. This is a valid state if the codebase hasn't been indexed yet.
*   **Duplicate Links**: The `MERGE (b:DocReference {bridge_id: $bid})` ensures that if a method appears in multiple chunks or is re-indexed, only one `(DocReference)` node exists per unique `path:method->chunk` combination.
*   **Regex Overlap**: If a method name is a substring of another (e.g., `save` and `saver`), the regex `\b{re.escape(method_name)}\b` correctly isolates them, preventing cross-contamination.

### Invariants
1.  **Uniqueness**: Every `(DocReference)` node must have a unique `bridge_id`.
2.  **Directionality**: The relationship is strictly `(Method)-[:DOCUMENTED_BY]->(DocReference)`. The reverse direction (from Doc to Code) is implied via the shared graph traversal but not explicitly created here; downstream logic must traverse up from the reference or down from the method.
3.  **Temporal Consistency**: `synced_at` captures the moment of linking, useful for audit trails or incremental sync strategies.
