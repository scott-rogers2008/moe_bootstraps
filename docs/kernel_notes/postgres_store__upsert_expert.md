# `upsert_expert` (`src/kernel/memory/postgres_store.py`)

# Design Note: `upsert_expert` (`src/kernel/memory/postgres_store.py`)

## 1. Purpose & First Principles
This function implements the **Registry Pattern** for Mixture-of-Experts (MoE) agents within the persistent storage layer. Its primary architectural role is to maintain a canonical, versioned state of expert configurations while minimizing redundant writes and ensuring data consistency.

*   **Idempotency**: By default, it prevents duplicate registrations (`overwrite=False`), treating existing experts as immutable unless explicitly flagged for update. This protects against race conditions in multi-agent environments where multiple processes might attempt to register the same expert simultaneously.
*   **Semantic Versioning**: The `ON CONFLICT ... DO UPDATE` clause automatically increments the `version` column. This enforces a strict versioning contract, allowing the system to detect configuration drift and trigger re-evaluation of routing logic without manual intervention.
*   **Vector Embedding Normalization**: It abstracts the embedding generation (`embed_doc_text`) into a single entry point, ensuring that the `routing_centroid` used for MoE selection is consistently derived from the expert's identity and description.

## 2. Data & State Flow

### Inputs
| Parameter | Type | Role |
| :--- | :--- | :--- |
| `expert_id` | `str` | Unique primary key; source of truth for existence checks. |
| `display_name`, `model_name`, `description`, `system_prompt` | `str` | Core metadata defining the expert's persona and capabilities. |
| `level` | `int` | Hierarchical priority (default: 0). |
| `adapter_path` | `str \| None` | Optional path to external model weights; ignored if missing on update. |
| `overwrite` | `bool` | Gatekeeper for mutation behavior. |

### Execution Logic
1.  **Pre-processing**: Generates a dense vector embedding (`centroid`) from the concatenation of `display_name` and `description`. This vector is serialized into a PostgreSQL-compatible string format (`[x,y,z...]`).
2.  **Existence Check (Conditional)**:
    *   If `overwrite=False`: Executes a lightweight `SELECT 1` to verify existence.
    *   If found: Returns early with a `SKIPPED` status. No database transaction is committed for this path.
3.  **Transaction & Mutation**:
    *   Opens a DB session (`self.engine.begin()`).
    *   Executes an `INSERT ... ON CONFLICT` statement.
    *   **Insert Path**: Populates all columns, including the computed vector.
    *   **Update Path**: Updates semantic fields (`display_name`, `model`, etc.) and increments `version`. Crucially, it uses `COALESCE` on `adapter_path` to preserve existing paths if the new input is `None`, preventing accidental deletion of valid adapter references during updates.

### Return Contract
Returns a string status message indicating the outcome:
*   `"SKIPPED: '{expert_id}' already exists."` (On conflict without overwrite).
*   `"REGISTERED: '{expert_id}' (Level {level}, model={model_name})"` (On success/insert/update).

## 3. Failure Modes & Invariants

### Critical Constraints
*   **Vector Format Dependency**: The function relies on `embed_doc_text` returning a list of floats that can be safely joined and cast to PostgreSQL's `vector` type. If the embedding dimension changes or the format breaks, the `CAST(:vec AS vector)` will fail with a type error.
*   **Adapter Path Preservation**: The logic `COALESCE(EXCLUDED.adapter_path, moe_experts.adapter_path)` assumes that if an update is triggered but no new adapter path is provided, the *old* one must be kept. If the intent was to clear the adapter, this function fails silently by retaining the old value.
*   **Idempotency Assumption**: The early return on existence (`if exists`) assumes that if an expert exists, its current state is acceptable unless `overwrite=True`. This blocks legitimate updates of metadata (e.g., changing a description) for existing experts unless the caller explicitly sets `overwrite=True`.

### Edge Cases
*   **Concurrent Registration**: If two processes call this with the same ID and `overwrite=False` simultaneously, one will succeed, and the other will hit the early return. The successful write is guaranteed; the failed attempt is a non-fatal "skip."
*   **Empty Inputs**: Passing empty strings for `display_name` or `description` results in an embedding of zeros (or whatever the model outputs for empty input), which may degrade routing accuracy but does not crash the function.
*   **Version Skew**: Since `version` is incremented only on conflict, a manual SQL update that bypasses this function will result in a version mismatch between the DB and the application's expectation of "latest."
