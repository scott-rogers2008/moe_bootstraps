# `recall_episodes` (`src/kernel/memory/postgres_store.py`)

# Design Note: `recall_episodes` (Postgres Vector Store)

## 1. Purpose & First Principles
**Core Function**: Semantic retrieval of historical conversation summaries based on vector similarity to a new query.

**Architectural Rationale**:
*   **Memory Augmentation**: Enables the system to "remember" past contexts without re-running full inference chains, reducing latency and cost for repetitive user intents.
*   **Ground Truth Isolation**: Explicitly filters out episodes with `NULL` embeddings (`WHERE episode_embedding IS NOT NULL`). This ensures the retrieval relies solely on learned semantic representations, preventing noise from un-embedded or raw text-only logs from contaminating the context window.
*   **Thresholded Precision**: Enforces a minimum similarity score (`min_sim`) to discard low-confidence matches, prioritizing high-quality context over quantity.

## 2. Data & State Flow
### Inputs
*   `query_text`: Raw string input representing the current user intent or system state.
*   `limit`: Maximum number of episodes to fetch (default: 2).
*   `min_sim`: Minimum cosine similarity threshold (default: 0.60).

### Processing Pipeline
1.  **Embedding Generation**: Converts `query_text` into a dense vector representation via `embed_doc_text()`.
2.  **Vector Serialization**: Formats the float array into a PostgreSQL-compatible string literal (`"[v1,v2,...]"`) to satisfy the `vector` type casting requirements of the specific DB driver version.
3.  **Vector Search Execution**:
    *   Executes a SQL query leveraging Postgres's native `vector` operator (`<=>`).
    *   Calculates cosine similarity: $1 - \text{distance}$.
    *   Orders results by ascending distance (descending similarity).
4.  **Post-Processing & Filtering**:
    *   Iterates over raw rows.
    *   Converts raw float distances to similarity scores.
    *   Applies the `min_sim` filter.
    *   Normalizes output schema (handles `None` topic hints, rounds similarity to 4 decimals).

### Return Contract
*   **Type**: `list[dict]`
*   **Schema**:
    ```python
    {
        "episode_id": int,
        "topic_hint": str,      # May be empty string if NULL in DB
        "summary_text": str,
        "similarity": float      # Rounded to 4 decimals
    }
    ```

## 3. Failure Modes & Invariants
| Category | Risk / Constraint | Mitigation Strategy |
| :--- | :--- | :--- |
| **Data Integrity** | **Empty Embeddings**: If the database contains rows where `episode_embedding` is NULL, they are silently excluded. | The `WHERE` clause acts as a hard guardrail; no partial data leakage occurs. |
| **Precision Loss** | **Threshold Too High**: Setting `min_sim > 0.95` may return an empty list even for relevant queries if the embedding model drifts. | Default is conservative (0.60). Monitor recall rates if this returns empty frequently. |
| **Type Safety** | **Vector Format Mismatch**: The manual string formatting (`f"[...]"`) assumes a specific float representation. If `embed_doc_text` changes output format, the cast fails. | Ensure `embed_doc_text` output is consistent; consider using a dedicated vector adapter if DB driver versions change. |
| **Performance** | **Indexing Dependency**: The `<=>` operator requires a GiST or HNSW index on `episode_embedding`. Without it, this becomes an $O(N)$ linear scan. | Verify that the Postgres schema includes a vector index on the `episode_embedding` column. |
| **Logic Gap** | **Similarity Calculation**: The query calculates distance and subtracts from 1. If the DB returns distance directly (not similarity), the logic breaks. | The SQL explicitly computes `1 - ...`, ensuring the returned value is already a similarity score (0.0 to 1.0). |
