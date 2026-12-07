# `initialize_schema` (`src/kernel/memory/postgres_store.py`)

# Design Note: `initialize_schema` (`src/kernel/memory/postgres_store.py`)

## 1. Purpose & First Principles
**Purpose**: Establishes the foundational relational schema required for the Mixture-of-Experts (MoE) reasoning engine's persistence layer.

**First Principles**:
*   **Declarative Persistence**: The system relies on PostgreSQL as a source of truth for expert configurations, training data, and attribution logs. This function enforces the "schema-first" contract before any runtime logic executes.
*   **Vector Native Storage**: By explicitly enabling the `vector` extension and defining `vector(1024)` columns, the schema leverages PostgreSQL's native vector capabilities for efficient similarity search (routing) without external dependencies like pgvector libraries or separate embedding stores.
*   **Referential Integrity**: The design enforces strict foreign key constraints (`ON DELETE CASCADE`) to ensure that deleting an expert automatically purges associated training samples and attribution traces, preventing orphaned data states.

## 2. Data & State Flow
*   **Inputs**: None (Self-contained configuration).
*   **Database Mutations**:
    *   Executes a sequence of `CREATE TABLE IF NOT EXISTS` statements.
    *   Creates the `vector` extension if missing.
    *   Initializes four core tables:
        1.  `moe_experts`: Stores expert metadata and routing centroids (vectors).
        2.  `expert_training_samples`: Holds raw prompt/target pairs and their embeddings for fine-tuning.
        3.  `attribution_traces`: Logs reasoning paths, Lissa/Tracin scores, and methodological notes.
        4.  `benchmark_runs`: Tracks evaluation metrics (JSONB details) per expert.
*   **Return Contract**: Implicit success via transaction commit. If the function completes without raising an exception, the database is considered initialized. No explicit return value is provided; side effects are the contract.

## 3. Failure Modes & Invariants
*   **Extension Availability**: Fails if the PostgreSQL instance does not support the `vector` extension (e.g., older versions <15 or non-standard distributions). *Mitigation: Ensure target DB version supports native vector types.*
*   **Transaction Atomicity**: The loop executes within a single transaction (`self.engine.begin()`). If any statement fails, the entire schema initialization rolls back, leaving the database in its pre-initialization state.
*   **Concurrency Safety**: Uses `CREATE TABLE IF NOT EXISTS`, making it idempotent. Safe to call multiple times (e.g., during container restarts) without race conditions or duplicate table errors.
*   **Constraint Violations**: If a foreign key reference is malformed in the DDL string, the transaction aborts. The schema will not be partially created.
*   **Invariants**:
    *   All vector columns must match `vector(1024)` dimensionality; mixing dimensions across tables is prohibited by the DDL.
    *   Primary keys are strictly TEXT-based (`expert_id`, `sample_id`, etc.), implying a reliance on string uniqueness rather than auto-incrementing integers.
