# `store_episode` (`src/kernel/memory/postgres_store.py`)

# Design Note: `store_episode` (PostgreSQL Episodic Memory)

## 1. Purpose & First Principles
This function implements the **write path for episodic memory**, serving as the canonical ingestion point for distilled conversational summaries. Its primary architectural role is to bridge transient session context with persistent, vector-searchable long-term memory.

*   **Deterministic Identity**: By deriving `episode_id` via SHA-256 hashing of `{session_id}:{summary_text}`, we enforce a strict invariant: identical content always maps to the same ID. This enables idempotent writes and prevents duplicate storage without requiring application-level deduplication logic.
*   **Semantic Indexing**: The function transforms unstructured text into a high-dimensional vector space (`episode_embedding`) immediately upon ingestion, enabling efficient semantic retrieval later rather than relying on keyword matching.
*   **Idempotency Guarantee**: The `ON CONFLICT ... DO NOTHING` clause ensures that re-ingesting the same summary (e.g., due to retries or multi-turn refinement loops) is a no-op, preserving data integrity and preventing bloat.

## 2. Data & State Flow

### Inputs
*   `session_id`: Unique identifier for the user conversation session.
*   `summary_text`: The distilled textual representation of the episode's content.
*   `topic_hint` (Optional): A keyword or label to constrain retrieval scope; truncated to 120 chars to prevent SQL injection or length errors.

### Processing Pipeline
1.  **ID Generation**: Constructs a 12-character hex suffix from the SHA-256 hash of the session and text combination.
2.  **Vectorization**: Calls `embed_doc_text` to generate a dense vector embedding, prepending the `topic_hint` to preserve semantic context within the vector space.
3.  **Serialization**: Converts the NumPy/PyTorch tensor into a string representation (`[v1,v2,...]`) compatible with PostgreSQL's native `vector` type casting.

### Database Mutation
*   **Target**: `conversation_episodes` table in PostgreSQL 18.
*   **Operation**: `INSERT ... ON CONFLICT (episode_id) DO NOTHING`.
*   **Payload Mapping**:
    *   `eid`: The generated deterministic ID.
    *   `sid`: Session identifier.
    *   `topic`: Truncated hint.
    *   `txt`: Raw summary text.
    *   `vec`: Serialized vector cast to PostgreSQL's `vector` type.

### Return Contract
*   Returns the generated `ep_id` (string). This ID is the primary key used for subsequent retrieval operations (`retrieve_episode`, `delete_episode`).

## 3. Failure Modes & Invariants

| Category | Risk / Constraint | Mitigation Strategy |
| :--- | :--- | :--- |
| **Data Integrity** | **Truncation Loss**: `topic_hint` is strictly truncated to 120 chars. | Ensure upstream summarization logic respects this limit or accepts that long hints lose specificity. |
| **Storage Format** | **Vector Serialization**: Relies on string representation of floats (`[v1,v2,...]`). | Verify PostgreSQL version supports native `vector` type casting; ensure float precision in the string format matches DB expectations to avoid rounding drift. |
| **Idempotency** | **Hash Collisions**: Extremely low probability with SHA-256, but theoretically possible if input encoding changes. | Treat `session_id` and `summary_text` as immutable inputs during the hashing window; do not modify them post-generation. |
| **Transaction Safety** | **Partial Writes**: If the DB connection drops mid-execution inside `with self.engine.begin()`. | The context manager ensures atomicity; either the full row is inserted or nothing happens. No partial state leakage. |
| **Performance** | **Embedding Latency**: Vectorization occurs synchronously before DB write. | This is a blocking operation. If latency becomes critical, consider an async queue pattern where `store_episode` returns immediately and triggers embedding in the background (requires schema change to handle pending vectors). |

### Architectural Warning
The current implementation assumes **PostgreSQL 15+** with native vector support enabled (`pgvector`). The `CAST(:vec AS vector)` syntax will fail on older versions or if the extension is not loaded. Ensure the deployment environment explicitly loads the `pgvector` extension before initializing the engine.
