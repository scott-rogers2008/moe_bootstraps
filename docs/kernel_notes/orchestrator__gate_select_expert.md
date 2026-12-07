# `gate_select_expert` (`src/kernel/experts/orchestrator.py`)

# Design Note: `gate_select_expert` (Hybrid Routing Gate)

## 1. Purpose & First Principles
**Objective:** Dynamically select the optimal Mixture-of-Experts (MoE) expert for a given user objective by fusing **geometric proximity** (vector similarity) with **semantic context** (stored exemplars).

**Architectural Rationale:**
Pure vector search often fails on nuanced intent or domain-specific jargon where training data distribution is sparse. Conversely, static exemplar matching lacks scalability. This function implements a **Data-Driven Hybrid Gate**:
1.  **Geometric Layer:** Uses `pgvector` centroids to find experts statistically closest to the query embedding (global coverage).
2.  **Semantic Layer:** Retrieves high-confidence human-curated routing examples and boosts scores for experts appearing in those contexts (local precision).

This dual-path approach ensures robustness against distribution shifts while maintaining high accuracy on known patterns.

## 2. Data & State Flow

### Inputs
*   `objective` (`str`): The raw user prompt or query text.

### Processing Pipeline
1.  **Embedding Generation:**
    *   Converts `objective` into a dense vector representation via `embed_doc_text()`.
    *   Formats as a string for PostgreSQL compatibility: `[v1,v2,...]`.

2.  **Vector Search (PostgreSQL):**
    *   Executes a raw SQL query against the `moe_experts` table.
    *   **Metric:** Cosine similarity inverted (`1 - distance`) to maximize scores.
    *   **Filter:** Excludes the `'orchestrator'` expert itself.
    *   **Ordering:** Returns results ordered by vector distance (nearest first).

3.  **Exemplar Augmentation:**
    *   Calls `fetch_relevant_exemplars(objective, limit=4)` to retrieve top semantic matches from a separate exemplar store.
    *   **Threshold Logic:** Only processes exemplars with `similarity >= 0.72`.
    *   **Vote Accumulation:** Aggregates votes per expert ID (`target_eid`).
        *   Formula: `vote = vote + (0.15 * similarity)`.
        *   *Note:* The weight `0.15` acts as a dampener to prevent exemplar noise from overwhelming the vector score.

4.  **Score Fusion & Normalization:**
    *   Iterates through database rows, adding the accumulated exemplar votes (`ex_votes`) to the base vector score.
    *   Rounds final scores to 4 decimal places for consistency.

5.  **Ranking & Output:**
    *   Sorts candidates by `gate_score` (descending).
    *   Returns a list of dictionaries containing expert metadata and the fused score.

### Return Contract
*   **Type:** `List[Dict]`
*   **Schema:**
    ```python
    {
        "expert_id": str,
        "level": int,
        "display_name": str,
        "model_name": str,
        "description": str,
        "gate_score": float  # [0.0, 1.0] range expected
    }
    ```

## 3. Failure Modes & Invariants

| Category | Risk / Constraint | Mitigation Strategy |
| :--- | :--- | :--- |
| **Data Integrity** | **Empty Result Set:** If no experts exist in `moe_experts` or the vector DB is disconnected, `rows` will be empty. | Caller must handle `len(scored) == 0`. System should fallback to a default heuristic or error state. |
| **Threshold Sensitivity** | **Exemplar Noise:** Low-quality exemplars with `similarity < 0.72` are ignored, but if *all* retrieved exemplars fall below this threshold, the semantic boost is zero. | The `0.72` cutoff is a hard invariant; lowering it risks hallucinated routing. Monitor distribution of exemplar similarities in production logs. |
| **Weight Imbalance** | **Score Dominance:** If an expert appears in many high-similarity exemplars, the `0.15 * similarity` term could theoretically exceed the vector score if the query is very far from the centroid but matches many examples. | The `0.15` multiplier limits max boost to `0.15 * 1.0 = 0.15`. Since vector scores are typically near `1.0` for close matches, this prevents exemplars from flipping the primary geometric ranking unless the vector match is poor. |
| **Resource Usage** | **Connection Pooling:** The function opens a new DB connection (`with self.pg.engine.connect()`). In high-concurrency scenarios, this may exhaust pool limits if not managed by an upstream thread pool. | Ensure `self.pg.engine` is configured with adequate `pool_size` and `max_overflow`. Consider async execution if latency becomes critical. |
| **Determinism** | **Tie-Breaking:** If two experts have identical fused scores, the sort order is unstable (depends on DB row insertion order). | For production stability, add a secondary sort key: `expert_id` (alphabetical) in case of ties. |
