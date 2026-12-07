# `fetch_method_with_docs` (`src/kernel/memory/graph_store.py`)

# Design Note: `fetch_method_with_docs`

## 1. Purpose & First Principles
**Goal:** Enable the **Explainer** and **Code Experts** agents to perform grounded reasoning by retrieving a method's implementation context alongside its associated documentation in a single atomic operation.

**Architectural Rationale:**
*   **Context Coupling:** Code logic (`Method`) and explanatory text (`DocReference`) are semantically linked but physically separated. This function bridges that gap, ensuring the agent sees both the *what* (code) and the *why/how* (docs) simultaneously.
*   **Efficiency:** Avoids redundant round-trips to the database by combining AST metadata retrieval with document chunk fetching into one Cypher transaction.
*   **Determinism:** Returns a standardized dictionary structure, decoupling the retrieval logic from the specific agent implementation that consumes it.

## 2. Data & State Flow

### Inputs
*   `method_name` (`str`): The identifier of the method to resolve (e.g., `"calculate_total"`).

### Execution Logic
1.  **Graph Query (Code Graph):**
    *   Targets `src/kernel/memory/graph_store.py`.
    *   **Pattern:** Matches a `File` node containing a `Method` with the specified name.
    *   **Optional Link:** Traverses `[:DOCUMENTED_BY]` to find linked `DocReference` nodes.
    *   **Aggregation:** Collects distinct document references (`doc_path`, `chunk_id`, `match_type`) into a list.

2.  **Conditional Branching:**
    *   If no result set: Returns early with `found: False`.
    *   If result exists: Extracts the first row (assuming single method match per query scope).

3.  **Secondary Query (Doc Graph):**
    *   Iterates through collected document references.
    *   Queries `src/kernel/memory/doc_graph.py` to fetch raw text content for specific `chunk_id`s.
    *   **Truncation:** Limits retrieved text to the first 800 characters to prevent context window overflow while preserving semantic density.

### Return Contract
Returns a `dict` with the following schema:
```python
{
    "found": bool,              # True if method exists
    "file_path": str | None,    # Path to source file (if found)
    "method_name": str,         # Original input name
    "body_hash": str | None,    # Hash of the method body for dedup/versioning
    "linked_docs": list[dict]   # List of {doc_path, chunk_id, text}
}
```

## 3. Failure Modes & Invariants

| Scenario | Behavior | Mitigation/Invariant |
| :--- | :--- | :--- |
| **Method Not Found** | Returns `found: False`. No downstream processing occurs. | Agents must check `found` flag before attempting to parse code or docs. |
| **Orphaned Docs** | If a `DocReference` exists but the linked `Chunk` is missing in `doc_graph`, that specific snippet is silently dropped. | The function assumes referential integrity between `DocReference.chunk_id` and `Chunk.chunk_id`. Missing chunks degrade precision but do not crash. |
| **Multiple Matches** | Query returns only the first row (`result_set[0]`). If multiple methods share the name (e.g., overloads), only one is returned. | **Invariant:** The system assumes unique method names within the queried scope or that the caller handles ambiguity upstream. |
| **Truncation Loss** | Text is cut at 800 chars. Critical logic in the tail of a doc may be lost. | Acceptable trade-off for LLM context limits; assumes most explanatory text fits within this window or is summarized elsewhere. |
