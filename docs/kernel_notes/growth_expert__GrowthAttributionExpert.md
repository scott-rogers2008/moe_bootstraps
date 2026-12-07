# `GrowthAttributionExpert` (`src/kernel/experts/growth_expert.py`)

# `GrowthAttributionExpert` Design Note

## 1. Purpose & First Principles
The `GrowthAttributionExpert` serves as the **Level 0 Meta-Learner** responsible for curating high-signal training data and orchestrating system evolution. Its core mandate is to transition from raw interaction logs to verified, influential training samples.

*   **First Principle**: Not all data improves a model; only data with positive influence on the loss landscape should be retained.
*   **Mechanism**: It ingests `(prompt, target)` pairs, computes attribution scores (LiSSA Inverse-Hessian Influence + TracIn Grad-Dot), and prunes negatively influential samples before spawning new Level 1+ Micro-Experts.
*   **Architecture Role**: Acts as the bridge between raw user interactions (`interactive_lab`) and the formalized knowledge graph of trained experts, ensuring data quality via deterministic verification.

## 2. Data & State Flow

### Inputs
*   `expert_id`: Identifier for the target expert being trained.
*   `prompt_text`, `target_text`: The input-output pair defining the learning signal.
*   `source_uri` (Optional): Origin of the sample (default: `"interactive_lab"`).

### Processing Pipeline (`add_training_sample`)
1.  **Deterministic ID Generation**: Creates a unique `sample_id` via SHA-256 hash of `(expert_id, prompt, target)`. This ensures idempotency; re-ingesting identical data updates the record rather than creating duplicates.
2.  **Embedding Extraction**: Converts the text pair into a vector embedding using `embed_doc_text`, formatted as a string list for storage.
3.  **PostgreSQL Mutation**:
    *   Inserts/Updates `expert_training_samples` table.
    *   Stores raw text and vectorized representation.
    *   Sets `is_active = TRUE` on conflict to ensure the latest version is prioritized.
4.  **Neo4j Graph Mutation**:
    *   Merges `MicroExpert` and `TrainingSample` nodes.
    *   Establishes a directed relationship: `[:TRAINED_ON]`.
    *   Captures metadata (`preview`, `source_uri`, `updated_at`).

### Return Contract
*   Returns the generated `sample_id` (12-char hex prefix), enabling downstream tracking and reference.

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Idempotency** | Re-ingesting the exact same `(expert, prompt, target)` tuple. | Relies on `sample_id` uniqueness and `ON CONFLICT ... DO UPDATE`. Prevents database bloat and ensures state consistency. |
| **Data Integrity** | Corrupted embeddings or malformed text causing vector storage errors. | Embedding generation happens pre-transaction; if it fails, the DB transaction is never touched (atomicity). |
| **Attribution Logic** | `compute_attribution` (incomplete in source) relies on external math verification. | Must strictly adhere to `DeterministicVerifier.verify_influence_math()` before any pruning occurs to avoid false positives/negatives in sample selection. |
| **Graph Consistency** | Mismatch between PG vector storage and Neo4j node properties. | The `MERGE` clause ensures graph topology aligns with DB records; `preview` truncation (`[:120]`) prevents property size limits in the graph. |
| **Temporal Drift** | Stale samples overwriting newer, better versions of the same interaction. | `ON CONFLICT ... DO UPDATE` explicitly prioritizes the incoming data as the "current truth" for that specific sample ID. |

> **Note**: The provided snippet cuts off at `def compute_attribution`. Implementation must ensure this method returns a boolean or score threshold to drive the pruning logic described in the docstring before any expert spawning occurs.
