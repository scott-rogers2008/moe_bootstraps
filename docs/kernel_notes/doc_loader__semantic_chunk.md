# `semantic_chunk` (`src/kernel/memory/doc_loader.py`)

# Design Note: `semantic_chunk` (`src/kernel/memory/doc_loader.py`)

## 1. Purpose & First Principles
**Goal:** Transform raw document text into a sequence of semantically coherent chunks optimized for retrieval efficiency and context preservation.

**First Principles:**
*   **Semantic Continuity vs. Structural Boundaries:** Pure structural splitting (e.g., by newline) often breaks logical flow. This function prioritizes semantic similarity drops as the primary delimiter, ensuring each chunk represents a distinct "thought" or topic unit.
*   **Retrieval Optimization:** By aligning chunks with semantic boundaries, we maximize the probability that a query vector finds a relevant chunk without needing excessive context windows to bridge unrelated paragraphs.
*   **Adaptive Thresholding:** Instead of a fixed similarity cutoff, the threshold is dynamically calculated based on the distribution of adjacent paragraph similarities (`mean - sensitivity * std`). This adapts to document complexity: dense technical docs yield higher thresholds, while verbose prose yields lower ones.

## 2. Data & State Flow
**Inputs:**
*   `text`: Raw string input (assumed to be a full document or large excerpt).
*   `sensitivity` (float): Controls the strictness of the split. Higher values (closer to 1.0) result in fewer, larger chunks; lower values result in more, smaller chunks.

**Processing Pipeline:**
1.  **Structural Pre-processing**: Splits input by double newlines (`\n\n`) and strips whitespace. Filters empty paragraphs.
2.  **Vectorization**: Converts cleaned paragraphs into 1024D embeddings using `bge-m3` via `embed_doc_text`.
3.  **Similarity Calculation**: Computes cosine similarity between every adjacent pair of vectors ($v_i, v_{i+1}$).
    *   *Note:* Handles zero-norm edge cases by defaulting to `0.0`.
4.  **Dynamic Threshold Derivation**:
    *   Filters out non-positive similarities (likely noise or orthogonal vectors).
    *   Calculates threshold: $\mu - (\sigma \times \text{sensitivity})$.
5.  **Greedy Chunking Loop**:
    *   Iterates through paragraphs, accumulating them into a `current` buffer.
    *   **Split Condition**: Triggers a split if:
        1.  Current chunk length exceeds `self.max_chars`.
        2.  AND (length is sufficient) AND adjacent similarity drops below the dynamic threshold.

**Return Contract:**
*   Returns `list[str]`: A list of string chunks where each element represents a semantically cohesive unit bounded by either structural limits or significant semantic divergence.

## 3. Failure Modes & Invariants
| Scenario | Risk / Constraint | Mitigation Logic |
| :--- | :--- | :--- |
| **Single Paragraph** | No adjacent pairs exist to calculate similarity. | Returns the single paragraph as a list immediately; skips vectorization/sim logic. |
| **Empty Input** | `text` contains only whitespace or newlines. | Early return of empty list `[]`. |
| **Zero-Norm Vectors** | Embedding model returns zero vectors (rare but possible). | Cosine similarity defaults to `0.0`, ensuring a split occurs if threshold > 0. |
| **No Valid Similarities** | All adjacent pairs have $\le 0$ similarity (e.g., highly disjoint topics). | Falls back to default threshold of `0.5`. If all sims are $\le 0$, splits occur at every boundary. |
| **Length Constraints** | Document is extremely short but has low semantic variance. | The `cur_len >= self.min_chars` guard prevents splitting if the chunk is too small, even if similarity drops slightly. |
| **Memory Pressure** | Very long documents generate massive intermediate lists (`vecs`, `sims`). | *Architectural Note:* Current implementation loads all vectors into RAM. For streaming/very large docs, consider generator-based batching to avoid O(N) memory spike during the similarity pass. |

### Architectural Observations
*   **Determinism:** The function is deterministic given the same input and model state.
*   **Dependency Coupling:** Relies on `self.max_chars`, `self.min_chars`, and external `embed_doc_text`. Ensure these hyperparameters are tuned relative to the target LLM's context window and the specific domain of documents being ingested.
*   **Performance Bottleneck:** The $O(N)$ vectorization and similarity calculation is the critical path. If latency becomes an issue, consider pre-computing embeddings asynchronously or using a sliding window approach for very long contexts.
