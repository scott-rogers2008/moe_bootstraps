# `update_routing_centroid` (`src/kernel/experts/growth_expert.py`)

# Design Note: `update_routing_centroid`

## 1. Purpose & First Principles
This function implements the **online adaptation mechanism** for the Growth Expert within the MoE (Mixture of Experts) routing layer. Its primary goal is to minimize routing latency and improve match quality by dynamically shifting an expert's semantic anchor point toward recently verified user queries.

*   **Core Principle**: Instead of retraining the entire model or maintaining a static centroid, we apply **Exponential Moving Average (EMA)** updates. This allows the system to "learn" from positive interactions in real-time while retaining historical context (preventing overfitting to noisy single queries).
*   **Architectural Role**: It bridges the gap between inference-time routing decisions and long-term model specialization. By updating the `routing_centroid` in the vector index, subsequent queries are more likely to be routed to this expert if they share semantic similarity with the verified query.

## 2. Data & State Flow

### Inputs
*   `expert_id`: Unique identifier for the target MoE expert.
*   `query_text`: The raw text string representing a verified positive interaction.
*   `lr` (Learning Rate): Step size for the EMA update (default: `0.15`). Controls the trade-off between new information and historical stability.

### Processing Pipeline
1.  **Embedding & Normalization**:
    *   Converts `query_text` to a 1024D dense vector via `embed_doc_text`.
    *   Performs L2 normalization ($\vec{q} \leftarrow \vec{q} / \|\vec{q}\|$) to ensure the update direction is purely semantic, magnitude-independent.
2.  **State Retrieval**:
    *   Fetches the current `routing_centroid` (stored as a PostgreSQL `vector` type) from `moe_experts`.
3.  **EMA Blending**:
    *   Computes the new centroid: $\vec{c}_{new} = (1 - lr)\vec{c}_{old} + lr\vec{q}$.
    *   Re-normalizes the result to maintain unit length consistency in the vector space.
4.  **Persistence**:
    *   Serializes the updated NumPy array into a PostgreSQL `vector` literal string format (`[v1,v2,...]`).
    *   Executes an atomic `UPDATE` on `moe_experts`, incrementing the `version` column for optimistic concurrency control.

### Return Contract
Returns a dictionary indicating the outcome:
*   `status`: One of `"EXPERT_NOT_FOUND"`, `"EMPTY_CENTROID"`, or `"CENTROID_UPDATED"`.
*   `expert_id`: The ID of the processed expert.
*   `learning_rate`: Echoed back for observability (optional).

## 3. Failure Modes & Invariants

| Edge Case / Constraint | Behavior | Mitigation Strategy |
| :--- | :--- | :--- |
| **Missing Expert** | Returns `"EXPERT_NOT_FOUND"`. No DB mutation occurs. | Caller must handle this to avoid routing failures or silent drops. |
| **Empty Centroid** | Returns `"EMPTY_CENTROID"`. No update performed. | Implies the expert has never been initialized or was corrupted. Requires initialization logic elsewhere. |
| **Zero-Norm Query** | Skips normalization if query vector is zero-length. | Prevents division-by-zero errors; assumes embedding model handles empty strings gracefully. |
| **Vector Dimension Mismatch** | *Implicit Risk*: If `embed_doc_text` returns a dimension $\neq$ 1024, the math holds but semantic meaning breaks. | **Invariant**: The embedding model output dimension must strictly match the expected 1024D space. |
| **Concurrency Collisions** | Multiple updates may race. | Relies on `version = version + 1` for conflict detection (last-write-wins semantics). If versions mismatch, caller should retry or log drift. |
| **Precision Loss** | Converting float64 to string and back to vector literal. | PostgreSQL's `vector` type handles high precision; however, extreme edge cases near zero might lose bits during string serialization. Generally safe for 1024D floats. |
