# `fetch_relevant_exemplars` (`src/kernel/experts/base_expert.py`)

# Design Note: `fetch_relevant_exemplars`

## 1. Purpose & First Principles
This function implements the **retrieval core** for the Expert System's few-shot prompting strategy. It operationalizes the principle of *contextual relevance*: before an expert generates a response, it must first identify its own historical training data that semantically aligns with the current user query.

By leveraging `pgvector`'s L2 distance metric (`<=>`) within the database engine, we offload computationally expensive vector similarity calculations to the storage layer, ensuring low-latency retrieval of the top-$k$ most relevant "active" training samples. This enables dynamic, data-driven prompt construction rather than static template filling.

## 2. Data & State Flow
*   **Input**: `query_text` (string) and `limit` (int, default 3).
*   **Embedding Phase**: The input text is converted into a dense vector representation via `embed_doc_text`. This transforms semantic meaning into a numerical space compatible with the database index.
*   **Database Interaction**:
    *   **Scope**: Restricted to `expert_training_samples` where `expert_id` matches the current instance and `is_active = TRUE`.
    *   **Metric**: Calculates cosine similarity (approximated via L2 distance inversion: $1 - \text{distance}$) against the query vector.
    *   **Sorting**: Results are ordered by ascending distance (descending similarity).
*   **Output Contract**: Returns a list of dictionaries containing:
    *   `sample_id`: Unique identifier for the training row.
    *   `prompt_text` / `target_text`: The actual input/output pair used for few-shot context.
    *   `cumulative_influence`: Weighted score indicating the sample's importance (rounded to 4dp).
    *   `similarity`: Cosine similarity score between query and sample (rounded to 4dp).

## 3. Failure Modes & Invariants
*   **Empty Result Set**: If no active samples exist for an expert, the function returns an empty list `[]`. The caller must handle this gracefully to avoid generating prompts with zero few-shot examples, which may degrade performance on niche tasks.
*   **Vector Mismatch**: Relies strictly on `embed_doc_text` producing a vector of identical dimensionality and normalization properties as those stored in `expert_training_samples`. Any drift in the embedding model version will break similarity calculations.
*   **Precision Loss**: The explicit rounding of `cumulative_influence` and `similarity` to 4 decimal places is a trade-off for readability vs. precision; extremely subtle differences in influence scores may be lost, potentially affecting weighted sampling logic downstream.
*   **Active State Dependency**: The `is_active = TRUE` filter is critical. Retrieving inactive samples would pollute the context with outdated or deprecated knowledge, violating the invariant that experts only use current training data.
