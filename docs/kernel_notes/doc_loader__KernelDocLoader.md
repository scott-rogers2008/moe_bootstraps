# `KernelDocLoader` (`src/kernel/memory/doc_loader.py`)

# `KernelDocLoader` Design Note

## 1. Purpose & First Principles
**Core Mission:** Bridge the gap between static project documentation (Markdown) and dynamic code execution (Python AST) within the FalkorDB RAG graph.

**Architectural Rationale:**
*   **Semantic Granularity over Syntactic Splitting:** Unlike naive line-based chunking, this loader uses `bge-m3` embeddings to split text based on *semantic similarity drops*. This ensures chunks represent coherent concepts rather than arbitrary sentence boundaries, preserving context for downstream retrieval.
*   **Noise Reduction:** Explicitly strips image embeds and table dividers before embedding computation to prevent vector space pollution from non-textual artifacts.
*   **Graph-First Indexing:** Designed as a "Level 0" loader that populates the `document_rag_graph` first, enabling subsequent Python AST methods to query semantic context via `graph_store.link_code_and_docs()`.

## 2. Data & State Flow

### Inputs
*   **Configuration:** `min_chars` (400), `max_chars` (2000) defining chunk size constraints.
*   **Raw Text:** Large blocks of Markdown content (derived from `docs/`, `books/`, etc.).

### Processing Pipeline
1.  **Pre-cleaning (`_clean_text`):**
    *   Removes image syntax: `![alt](url)`.
    *   Removes table row delimiters: `|---|---|`.
    *   Normalizes whitespace.
2.  **Vectorization:**
    *   Splits input into paragraphs (`\n\n`).
    *   Generates 1024D vectors via `embed_doc_text` using the cleaned text.
3.  **Dynamic Thresholding:**
    *   Computes cosine similarity between adjacent paragraph vectors.
    *   Calculates a dynamic threshold: $\mu_{sims} - (\sigma_{sims} \times sensitivity)$.
    *   *Logic:* A new chunk starts if the drop in semantic similarity exceeds this threshold OR if the current chunk hits `max_chars`.
4.  **Graph Mutation:**
    *   *(Implicit/External)* The resulting list of strings is passed to `graph_store.link_code_and_docs()` to create nodes in the FalkorDB graph linked to specific code ASTs.

### Return Contract
*   **Type:** `List[str]`
*   **Content:** A list of semantically coherent text chunks, each bounded by `[min_chars, max_chars]`.

## 3. Failure Modes & Invariants

| Edge Case / Constraint | Behavior / Mitigation |
| :--- | :--- |
| **Empty Input** | Returns `[]` immediately if no paragraphs exist after splitting. |
| **Single Paragraph** | If the input is a single paragraph, it returns that paragraph as a single chunk regardless of length (unless manually truncated elsewhere). |
| **Zero Norm Vectors** | If embedding vectors have zero magnitude (rare but possible with empty strings), cosine similarity defaults to `0.0` to prevent division-by-zero errors. |
| **No Valid Similarities** | If all adjacent pairs result in invalid similarities (e.g., all zeros), the threshold defaults to `0.5`. |
| **Chunk Overflow** | If a semantic boundary does not exist before hitting `max_chars`, the chunk is forced at `max_chars` limit, potentially cutting mid-sentence. |
| **Underflow** | If a paragraph is shorter than `min_chars` but semantically connected to the previous one, it remains attached until the threshold or max length is hit. |

### Critical Invariant
> **Semantic Continuity:** A chunk must represent a single logical concept. The algorithm guarantees that any split occurs only where semantic similarity drops significantly below the mean minus standard deviation, ensuring retrieval queries match complete ideas rather than fragmented sentences.
