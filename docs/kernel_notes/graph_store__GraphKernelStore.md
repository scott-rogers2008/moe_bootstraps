# `GraphKernelStore` (`src/kernel/memory/graph_store.py`)

# `GraphKernelStore` Design Note

## 1. Purpose & First Principles
**Core Mission:** Unify the semantic graph of code artifacts with the retrieval-augmented generation (RAG) document corpus into a single, traversable knowledge space.

**Architectural Rationale:**
*   **Decoupling vs. Cohesion:** The system maintains separate sub-graphs (`codebase_guru` for code structure, `document_rag_graph` for text chunks) to optimize storage and indexing strategies. However, LLM reasoning requires a unified context window.
*   **The Bridge Pattern:** `GraphKernelStore` acts as the integration layer. It does not store raw text or code; instead, it computes dynamic edges (`:DocReference`) that link specific `Chunk` nodes to `Method` nodes based on lexical presence (file paths and method names).
*   **First Principle:** *Context is connectivity.* An LLM cannot reason about a method if the chunk containing its implementation is disconnected from the node representing that method. This function enforces topological connectivity between the "What" (Code) and the "Where" (Text Chunks).

## 2. Data & State Flow

### Inputs
*   **Configuration:** `host`, `port` (defaults to FalkorDB/Firebird settings).
*   **Pre-requisites:** Two active graph instances:
    *   `code_graph`: Contains `(:File)-[:CONTAINS]->(:Method)` relationships.
    *   `doc_graph`: Contains `(:Chunk)<-[:FROM_DOCUMENT]-(:Document)` relationships.

### Execution Logic
1.  **Code Indexing Phase:**
    *   Queries `code_graph` to extract a canonical list of indexed methods (`file_path`, `method_name`, `body_hash`).
    *   *Optimization:* Returns early if no code is indexed to prevent unnecessary I/O.
2.  **Document Scanning Phase:**
    *   Iterates through all chunks in `doc_graph`.
3.  **Semantic Matching & Mutation:**
    *   For each chunk, performs a fuzzy lexical check against every indexed method:
        *   **File Match:** Checks if `os.path.basename(file_path)` or full path exists in `chunk_text`.
        *   **Method Match:** Uses regex (`\b...\\b`) to detect whole-word occurrences of the method name (length > 4 chars).
    *   **State Mutation:** If a match is found, it generates a deterministic bridge ID (SHA256 hash truncated to 16 chars) and creates a `:DocReference` edge connecting the `Method` node to the `Chunk` node via the `code_graph`.
        *   *Note:* The provided snippet cuts off at `self.code_graph.qu`, implying the final step is executing the `CREATE` or `MERGE` Cypher statement.

### Return Contract
*   **Success:** Returns a dictionary containing:
    *   `status`: String indicating completion (e.g., "LINKS_CREATED").
    *   `links_created`: Integer count of new `:DocReference` edges established.
*   **Failure/Empty State:** Returns `{'status': 'NO_CODE_INDEXED', 'links_created': 0}` if the code graph is empty.

## 3. Failure Modes & Invariants

### Critical Edge Cases
1.  **False Positives in Lexical Matching:**
    *   *Risk:* A method named `run` might match a chunk discussing "running" or a file path containing a substring of another path.
    *   *Mitigation:* The code enforces `len(method_name) > 4` and uses `\b` (word boundary) regex to reduce noise, but remains susceptible to homonyms in technical documentation.
2.  **Hash Collision / ID Uniqueness:**
    *   *Risk:* If the same file/method/chunk combination is processed twice, the truncated SHA256 might collide if not unique enough, causing duplicate edge creation or logic errors.
    *   *Invariant:* The input string `"{file}:{method}->{chunk_id}"` must be globally unique for every triplet.
3.  **Graph Consistency:**
    *   *Risk:* Creating edges in `code_graph` while relying on data from `doc_graph`. If the underlying FalkorDB instance is split-brained or transactions are not atomic across graph selections, the bridge may appear but point to stale data.

### System Constraints
*   **Performance Bottleneck:** The nested loop structure (`for chunk in docs` -> `for method in code`) results in $O(N \times M)$ complexity. This is acceptable for small/medium repos but will degrade linearly with massive codebases or document sets.
*   **Dependency:** Relies on `os.path.basename` and standard library `re`. The regex pattern assumes ASCII-compatible UTF-8 encoding; non-Latin characters may behave unexpectedly depending on the regex flavor used by FalkorDB.
*   **Idempotency:** The function appears to be a "create if missing" operation based on the hash generation, but without an explicit `MERGE` clause in the truncated snippet, there is a risk of duplicate edges if called repeatedly without prior cleanup.
