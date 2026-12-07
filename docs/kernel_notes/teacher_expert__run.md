# `run` (`src/kernel/experts/teacher_expert.py`)

# Design Note: `TeacherExpert.run`

## 1. Purpose & First Principles
The `run` method orchestrates the **retrieval-augmented generation (RAG)** pipeline for the Teacher Expert agent. Its primary goal is to synthesize a context window (`ctx`) from authoritative sources to answer a specific `objective` (e.g., "quiz LiSSA" or "quiz Chapter 3").

**First Principles:**
*   **Precision over Recall**: Prioritize exact document matches before falling back to semantic similarity to minimize hallucination.
*   **Deterministic Context Construction**: The context is built as a structured string of excerpts, explicitly tagged with their source (`[path]`) and match type (exact vs. semantic), ensuring the downstream LLM knows the provenance of its training data.
*   **Graceful Degradation**: If no external knowledge is found, the system defaults to internal "exemplars" (pre-canned Q&A pairs) to ensure a response is always generated rather than failing silently.

## 2. Data & State Flow

### Inputs
*   `self.active_quiz`: Boolean flag indicating if the agent is currently in an active grading session.
*   `objective` (`str`): The user query or topic (e.g., "quiz LiSSA", "Chapter Title").

### Execution Logic

#### A. Active Quiz Mode (Short-Circuit)
If `self.active_quiz` is true:
1.  Delegates to `grade_active_quiz(objective)` for immediate scoring and citation extraction.
2.  Returns a structured dict containing the expert ID, generated output, citations, and verification score.

#### B. Knowledge Retrieval (Inactive Mode)
If not in quiz mode, the system constructs a context string via a **cascading retrieval strategy**:

1.  **Strategy 1a: Exact Keyword/Path Matching**
    *   **Target**: Topics that are explicit document titles or headings (e.g., `quiz <Chapter Title>`).
    *   **Mechanism**: Cypher query on `document_rag_graph`.
    *   **Logic**: Matches if `$topic` substring exists in `Chunk.text` OR `Document.path`.
    *   **Constraint**: Limits to top 2 chunks ordered by `chunk_order`.
    *   **Output**: Concatenated text prefixed with `[path (exact match)]`.

2.  **Strategy 1b: Semantic Vector Search**
    *   **Trigger**: Only executes if Strategy 1a yields no results (`if not ctx`).
    *   **Target**: Conceptual topics lacking explicit title matches (e.g., `quiz LiSSA`).
    *   **Mechanism**:
        1.  Embeds the `objective` using `embed_doc_text`.
        2.  Executes vector query on `Chunk.embedding` index with a threshold of `0.62`.
        3.  Retrieves top 2 nodes above threshold.
    *   **Output**: Concatenated text prefixed with `[path (sim=X.XXX)]`.

3.  **Strategy 2: Internal Exemplar Fallback**
    *   **Trigger**: Only executes if both graph strategies yield no results (`if not ctx`).
    *   **Mechanism**: Queries PostgreSQL for curated teacher training exemplars matching the objective.
    *   **Output**: Appends formatted exemplar text to `ctx`.

### Return Contract
Returns a `dict` (in inactive mode) containing:
*   `expert_id`: Identifier of the current expert agent.
*   `output`: The synthesized context string (`ctx`).
*   `citations`: List of document paths used.
*   `verification`: Placeholder dict (always `{"passed": True, "score": 0}` in this branch, implying no grading occurred yet).

## 3. Failure Modes & Invariants

| Edge Case / Constraint | Behavior | Architectural Implication |
| :--- | :--- | :--- |
| **Empty Graph Results** | If `exact_res.result_set` or `d_res.result_set` is empty, the loop is skipped; `ctx` remains empty. | The system proceeds to Strategy 2 (Exemplars). If Exemplars also fail, `ctx` will be an empty string, potentially causing the downstream LLM to hallucinate due to lack of context. |
| **Vector Threshold Rigidity** | Vector search strictly enforces `score >= 0.62`. | Low-confidence semantic matches are discarded immediately. This prevents noise but risks missing nuanced concepts if the embedding model drifts or the threshold is too high for specific domains. |
| **Citation Tracking (`cid`)** | The variable `cid` tracks the *first* document path found across all strategies. | If multiple documents contribute to `ctx`, only the first one's path is recorded in `citations`. This may under-report sources if Strategy 1a finds two different chapters. |
| **Exception Swallowing** | All DB queries are wrapped in `try...except: pass`. | Database failures (connection drops, index corruption) result in silent failure and a fallback to the next strategy or an empty context. No error propagation occurs here. |
| **Truncation** | Chunks are sliced at `[:1200]` characters. | Long documents may be truncated mid-sentence, potentially breaking semantic continuity if the relevant answer lies beyond the 1200-char limit of a specific chunk. |
