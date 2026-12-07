# `BaseMicroExpert` (`src/kernel/experts/base_expert.py`)

# Design Note: `BaseMicroExpert`

## 1. Purpose & First Principles
`BaseMicroExpert` serves as the **canonical interface** for all Level 0 and Level 1+ Micro-Experts within the Mixture-of-Experts (MoE) kernel. Its primary architectural role is to enforce a **schema-first, runtime-configurable expert model**.

Instead of hardcoding expert configurations or relying on static Python classes, this base class mandates that every expert's definition (tier, prompt, adapter path) and behavioral context (training exemplars) be persisted in PostgreSQL 18. This ensures:
*   **Dynamic Scalability**: New experts can be added via SQL migration without code deployment.
*   **Version Control**: Expert definitions are immutable artifacts tracked in the database schema.
*   **Semantic Retrieval**: Training data is indexed via `pgvector`, enabling nearest-neighbor retrieval for few-shot prompting based on semantic similarity rather than keyword matching.

## 2. Data & State Flow

### Inputs
*   **Constructor (`__init__`)**:
    *   `expert_id`: Unique string identifier.
    *   `pg_store`: PostgreSQL connection pool/engine (provides vector search capabilities).
    *   `graph_store`: Graph database instance (likely for dependency or lineage tracking).
    *   `verifier`: Validation hook for generated outputs.
*   **`get_profile()`**:
    *   Input: `expert_id`.
    *   Action: Queries `moe_experts` table.
    *   Output: Typed `dict` containing metadata (`level`, `model_name`, `system_prompt`) and configuration (`adapter_path`, `version`).
*   **`fetch_relevant_exemplars()`**:
    *   Input: `query_text` (string), `limit` (int, default 3).
    *   Action:
        1.  Embeds input text using `embed_doc_text`.
        2.  Constructs a raw vector string for `pgvector` compatibility (`[x,y,z]`).
        3.  Executes a SQL query on `expert_training_samples` filtering by `expert_id` and `is_active=TRUE`.
        4.  Orders results by cosine distance (ascending).
    *   Output: List of dicts containing `sample_id`, `prompt_text`, `target_text`, `cumulative_influence`, and calculated `similarity`.

### Return Contract
*   **Profile**: Returns a dictionary with strict keys: `expert_id`, `level` (int), `display_name`, `model_name`, `description`, `system_prompt`, `adapter_path`, `version`.
*   **Exemplars**: Returns a list of dictionaries. Each item maps raw DB tuples to semantic fields, rounding floating-point values (`cumulative_influence`, `similarity`) to 4 decimal places for consistency.

## 3. Failure Modes & Invariants

| Scenario | Consequence | Mitigation / Constraint |
| :--- | :--- | :--- |
| **Missing Expert** | `ValueError` raised if `expert_id` not found in `moe_experts`. | Caller must ensure valid IDs; this acts as a gatekeeper for invalid configurations. |
| **Inactive Data** | Query filters out rows where `is_active = FALSE`. | Ensures only current, validated training data influences generation; historical or deprecated samples are ignored. |
| **Vector Mismatch** | If `embed_doc_text` output format differs from DB schema expectations, SQL cast fails. | Relies on strict adherence to the embedding dimension defined in the DB schema. |
| **Empty Result Set** | Returns an empty list `[]`. | Valid state; indicates no relevant exemplars exist for the query within the expert's scope. Caller must handle this gracefully (e.g., fallback to zero-shot). |
| **Concurrency** | Potential race conditions if multiple instances modify `expert_training_samples` simultaneously. | Assumes external transaction management or optimistic locking on the DB side; `BaseMicroExpert` is read-heavy. |

### Key Invariants
1.  **Immutability of Definition**: Once an expert is registered in PostgreSQL, its `level`, `model_name`, and `system_prompt` cannot change without a schema migration or row update.
2.  **Vector Consistency**: The embedding function used at runtime (`embed_doc_text`) must produce vectors compatible with the dimensionality stored in `sample_embedding`.
3.  **Active State Semantics**: `is_active = TRUE` is the sole gate for training data inclusion; false positives from inactive samples are structurally prevented by the SQL `WHERE` clause.
