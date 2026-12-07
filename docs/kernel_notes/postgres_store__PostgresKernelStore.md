# `PostgresKernelStore` (`src/kernel/memory/postgres_store.py`)

# `PostgresKernelStore` Design Note

## 1. Purpose & First Principles
**Core Mission:** Serve as the immutable source of truth for the Mixture-of-Experts (MoE) lifecycle, bridging high-level expert definitions with low-level attribution signals.

**Architectural Rationale:**
*   **Vector-Native Ledger:** By leveraging `pgvector`, we embed semantic similarity directly into the storage layer. This enables efficient retrieval of relevant training samples and routing centroids without external embedding services, reducing latency in the inference loop.
*   **Causal Attribution Grounding:** Unlike standard LLM databases that store only text, this store explicitly models *influence*. It couples `expert_training_samples` with `attribution_traces` (LiSSA/TracIn), allowing the system to answer "Why did Expert X influence Turn Y?" by querying causal scores rather than just token history.
*   **Schema-First Evolution:** The DDL structure enforces strict typing for routing centroids (`vector(1024)`) and causal metrics (`DOUBLE PRECISION`), preventing drift in model dimensions or metric scales that would break the MoE router logic.

## 2. Data & State Flow

### Initialization Contract
*   **Input:** `db_url` (PostgreSQL connection string).
*   **State Mutation:** Executes `initialize_schema()` to materialize four core tables:
    1.  `moe_experts`: Registry of Level 0/1+ experts with embedded routing centroids.
    2.  `expert_training_samples`: Curated prompt/target pairs per expert, pre-embedded.
    3.  `attribution_traces`: Per-turn influence logs linking specific samples to experts via LiSSA/TracIn scores.
    4.  `benchmark_runs`: (Incomplete in source) Intended for objective verifier history.
*   **Return:** None (Side-effect driven). Establishes SQLAlchemy engine and session factory (`SessionLocal`).

### Operational Flow (Implied)
1.  **Registration:** New experts are inserted into `moe_experts` with their `routing_centroid`.
2.  **Curriculum Loading:** Training pairs are bulk-loaded into `expert_training_samples`, pre-computed embeddings stored in the vector column.
3.  **Inference/Training Loop:**
    *   Router queries `moe_experts` using vector similarity against incoming prompts.
    *   Attribution module writes `attribution_traces` linking selected experts to specific `sample_id`s with calculated influence scores.
4.  **Verification:** Benchmark results are logged to track loss trajectories over time.

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Dimensional Drift** | Mismatch between `vector(1024)` in schema and actual model output dimensions. | Enforce strict dimension checks during expert initialization; reject inserts if embedding dim $\neq$ 1024. |
| **Foreign Key Integrity** | Deleting an expert (`moe_experts`) while active traces or training samples exist. | Rely on `ON DELETE CASCADE` defined in DDL to prevent orphaned attribution logs or stale training data. |
| **Concurrency** | Multiple workers writing `attribution_traces` simultaneously for the same turn. | Use PostgreSQL row-level locking or unique constraints on `(turn_id, expert_id)` if duplicate tracing is not allowed. |
| **Schema Evolution** | Adding new experts with different embedding dimensions (e.g., upgrading to 768-dim models). | The current schema locks dimensionality at 1024. Requires a migration strategy or separate table partitioning for mixed-dimension models. |
| **Transaction Safety** | Partial writes during bulk loading of `expert_training_samples`. | Wrap bulk inserts in explicit transactions (`begin`/`commit`) to ensure atomicity; avoid autocommit mode (already configured). |

### Critical Invariant
> **Causal Consistency:** Every entry in `attribution_traces` must reference a valid `sample_id` that belongs to an active `expert_id`. The system assumes the graph of `samples -> experts` is pre-validated before attribution logging occurs.
