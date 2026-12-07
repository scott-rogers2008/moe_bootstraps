# `add_training_sample` (`src/kernel/experts/growth_expert.py`)

# Design Note: `add_training_sample` (`src/kernel/experts/growth_expert.py`)

## 1. Purpose & First Principles
This function serves as the **ingestion primitive** for the Expert Growth Loop. Its primary architectural role is to transform raw interaction data (prompt/target pairs) into persistent, vectorized training assets linked to a specific `MicroExpert`.

*   **Deterministic Deduplication**: By hashing inputs to generate a unique `sample_id`, the system enforces idempotency. Re-training on identical data does not create redundant records or corrupt the graph structure.
*   **Semantic Indexing**: The function immediately converts text into a dense vector embedding (`embed_doc_text`). This enables efficient semantic retrieval later, allowing the expert to generalize beyond exact string matches during inference.
*   **Dual-Store Consistency**: It maintains consistency between the relational store (structured metadata) and the graph store (topological relationships), ensuring the expert's knowledge base is both queryable and traversable.

## 2. Data & State Flow

### Inputs
*   `expert_id`: The unique identifier of the target micro-expert.
*   `prompt_text` / `target_text`: The raw interaction pair to be stored.
*   `source_uri`: Provenance tag (default: `"interactive_lab"`).

### Processing Pipeline
1.  **ID Generation**: Computes a SHA-256 hash of the content tuple, truncated to 12 chars. This acts as the primary key for deduplication.
2.  **Vectorization**: Concatenates prompt and target into a single context string and generates a dense embedding vector.
3.  **Relational Mutation (PostgreSQL)**:
    *   Inserts/Updates `expert_training_samples`.
    *   Uses `ON CONFLICT ... DO UPDATE` to refresh the sample if it exists, ensuring `is_active = TRUE` and updating embeddings/text.
4.  **Graph Mutation (Neo4j)**:
    *   Merges `MicroExpert` and `TrainingSample` nodes.
    *   Updates node properties (`preview`, `source_uri`, `updated_at`).
    *   Creates/Updates the `[:TRAINED_ON]` relationship, establishing the provenance link.

### Return Contract
*   Returns the generated `sample_id` (string). This ID is the canonical reference for any subsequent retrieval or deletion operations involving this specific training instance.

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Idempotency** | Duplicate calls with identical content. | Relies on `sample_id` hash + DB `ON CONFLICT`. Safe to retry; updates state rather than duplicating. |
| **Data Integrity** | Malformed input causing embedding failure. | *Risk*: If `embed_doc_text` fails, the transaction rolls back (due to `with ... begin()`). No partial state is written. |
| **Graph Consistency** | Mismatch between DB and Graph states. | Both operations occur within the same logical flow. If the DB insert succeeds but the graph merge fails, the caller receives no return value (or exception), preventing orphaned samples. |
| **Storage Limits** | Vector string length exceeding DB limits. | `vec_str` is formatted as a list of floats. Ensure the underlying vector dimension and float precision fit within PostgreSQL's `vector` type constraints. |
| **Provenance** | Loss of source context. | `source_uri` is explicitly stored in both DB and Graph, ensuring auditability even if the raw text is truncated to 120 chars for preview. |

### Architectural Warning
The function assumes `embed_doc_text` is synchronous and blocking. In high-throughput scenarios, this becomes a bottleneck. Future iterations should consider asynchronous embedding pipelines with eventual consistency for non-critical ingestion paths.
