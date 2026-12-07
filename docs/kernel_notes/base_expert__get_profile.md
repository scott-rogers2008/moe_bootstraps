# `get_profile` (`src/kernel/experts/base_expert.py`)

# Design Note: `get_profile` (`src/kernel/experts/base_expert.py`)

## 1. Purpose & First Principles
This function serves as the **canonical source of truth** for an expert's configuration within the Mixture-of-Experts (MoE) kernel. 

*   **Singleton Consistency**: It enforces that every `Expert` instance maps to exactly one immutable record in the `moe_experts` table, preventing runtime drift between object state and database reality.
*   **Configuration Aggregation**: It abstracts raw SQL retrieval into a typed Python dictionary, ensuring all required fields (`level`, `adapter_path`, `system_prompt`) are present before the expert is instantiated or invoked.
*   **Fail-Fast Safety**: By raising an exception immediately upon missing records, it prevents "silent failures" where an expert object exists but lacks critical runtime parameters (e.g., a missing `adapter_path`).

## 2. Data & State Flow
*   **Input**: Relies on the instance attribute `self.expert_id` (assumed to be set during initialization). No external arguments are required.
*   **Database Interaction**:
    *   Executes a parameterized `SELECT` against the `moe_experts` table via SQLAlchemy (`sa_text`).
    *   Uses an explicit connection context manager (`with self.pg.engine.connect()`) to ensure transaction isolation and resource cleanup.
    *   Filters strictly by `expert_id = :eid`.
*   **Return Contract**: Returns a `dict` with the following schema:
    ```python
    {
        "expert_id": int,
        "level": int,          # Critical for routing logic
        "display_name": str,
        "model_name": str,
        "description": str,
        "system_prompt": str,  # Injected into LLM context
        "adapter_path": str,   # Path to LoRA/Adapter weights
        "version": int         # Schema versioning for compatibility checks
    }
    ```

## 3. Failure Modes & Invariants
*   **Invariant Violation**: If `row` is `None`, the function raises `ValueError`. This indicates a logical inconsistency: an `Expert` object was created without a corresponding database entry.
    *   *Mitigation*: Ensure `__init__` validates DB existence before instantiating the object, or treat this as a fatal initialization error rather than a runtime lookup failure.
*   **Type Safety**: The function explicitly casts `level` and `version` to `int`. If the database schema changes to store these as strings or floats, this will raise a `TypeError`, breaking downstream routing logic that expects integer types for gating calculations.
*   **Missing Columns**: If the SQL query returns fewer than 8 columns (or the column order shifts), the indexing (`row[0]`...`row[7]`) will fail with an `IndexError`. This is a brittle dependency on the exact schema definition of `moe_experts`.
