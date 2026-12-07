# `seed_level0_experts` (`src/kernel/memory/postgres_store.py`)

# Design Note: `seed_level0_experts`

## 1. Purpose & First Principles
**Core Mission:** Initialize the foundational "Level 0" cognitive layer required for all subsequent system operations.

This function embodies the **Gating First Principle**. Before any user query can be processed, the system must establish a stable set of specialized agents (Experts) to perform intent classification and routing. Without this seed:
*   The foreign key relationships between `experts` and `models` remain null, breaking the join logic in the RAG pipeline.
*   The router has no candidates to evaluate, causing immediate failure on the first inference request.

It transforms the database from a schema definition into an **active runtime environment**, ensuring that the "Orchestrator" can immediately begin inspecting objectives and dispatching tasks to specialized domains (Code, Explanation, Pedagogy, Growth).

## 2. Data & State Flow

### Input Contract
*   **Self (`self`)**: Access to the `PostgresStore` instance containing configuration maps (e.g., `EXPERT_MODEL_MAP`) and database connection context.
*   **No External Args**: Relies on internal state/configuration for model mapping.

### Execution Logic
1.  **Configuration Resolution**: Maps static `expert_id` strings to dynamic LLM identifiers via `EXPERT_MODEL_MAP`. This decouples the logical role from the specific backend model implementation.
2.  **State Construction**: Builds a list of dictionaries defining the expert's identity, display name, description, and system prompt.
3.  **Database Mutation (Implicit)**: While the snippet shows data construction, in the full context of `PostgresStore`, this list is immediately consumed by an insertion transaction to populate the `experts` table with primary keys and foreign key references to the LLM provider tables.

### Return Contract
*   **Type**: `list[str]`
    *   *Note*: The function constructs a list of dicts but returns a list of strings. This implies the caller expects an array of `expert_id` identifiers (e.g., `["orchestrator", "code_expert"]`) to be used for indexing or batch processing, rather than the full configuration objects.

## 3. Failure Modes & Invariants

### Critical Invariants
*   **Completeness**: The list must contain exactly 5 entries. Missing an expert (e.g., `growth_expert`) creates a blind spot in the system's capability map (specifically regarding meta-learning and attribution).
*   **Identity Consistency**: The `expert_id` returned must match the key used in `EXPERT_MODEL_MAP`. A mismatch here causes a `KeyError` during model initialization, halting the entire agent swarm.
*   **Foreign Key Integrity**: The inserted rows must successfully establish foreign keys to valid `model_name` entries. If a model is missing from the registry, the seed fails silently or throws an integrity constraint violation.

### Edge Cases & Constraints
*   **Truncation Risk**: The source code snippet cuts off mid-string for `growth_expert`. In production, ensure the full system prompt and description are present; truncation leads to undefined behavior in the "Data Attribution" logic (e.g., LiSSA attribution failing due to missing context).
*   **Static vs. Dynamic**: This function is currently static. If new experts need to be added later, the code requires a schema migration or a manual update to this list, violating the Open/Closed Principle. Ideally, this should be driven by a configuration file or a dynamic registration pattern rather than hard-coded literals.
*   **Idempotency**: If called multiple times without transaction control, it may attempt to insert duplicate rows, triggering database constraint errors unless wrapped in an `INSERT ... ON CONFLICT` strategy.
