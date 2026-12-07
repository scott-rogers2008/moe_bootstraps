# `ResearchLibrarianExpert` (`src/kernel/experts/research_librarian.py`)

# Design Note: `ResearchLibrarianExpert`

## 1. Purpose & First Principles
**Core Mission:** Bridge the gap between static local context and dynamic external knowledge.  
**First Principle:** *Local context is ephemeral; external truth is distributed.* When the system's internal knowledge base (`pg_store`) lacks sufficient depth for a specific `research <topic>`, this expert acts as an autonomous retrieval agent to fetch authoritative sources (Wikipedia for definitions, arXiv for cutting-edge research) and synthesize them into a persistent, shareable format.

It enforces **Knowledge Consistency** by:
1.  Fetching raw data from trusted APIs.
2.  Normalizing it into structured Markdown (`references/<topic_slug>.md`).
3.  Propagating the graph representation to `FalkorDB` so all downstream experts (e.g., `CodeReviewer`, `SolutionArchitect`) can access the same ground truth without re-fetching.

## 2. Data & State Flow

### Input Contract
*   **Trigger:** Called by the orchestrator when local docs are deemed "thin" or explicitly on a `research` intent.
*   **Inputs:** `topic` (string), optional `doc_loader`.

### Processing Pipeline
1.  **Slugification:** Converts the topic into a filesystem-safe identifier (`_slugify`) for deterministic file paths.
2.  **Parallel Retrieval Strategy:**
    *   **Wikipedia Branch:** Queries Search API → Fetches Page Summary. Returns structured dict `{title, summary, url}` or `None`.
    *   **arXiv Branch:** Queries Atom feed (`all:{topic}`). Returns list of paper metadata dicts.
3.  **Synthesis & Persistence:**
    *   Writes aggregated findings to `references/<topic_slug>.md`.
    *   Mutates the **Graph Store** (`graph_store`) by inserting nodes/edges into `document_rag_graph`, enabling semantic search across these new references later.

### Return Contract
*   Returns a structured object containing:
    *   `wikipedia_summary`: Dict or `None`.
    *   `arxiv_papers`: List of dicts.
    *   `local_path`: Path to the generated `.md` file.
    *   `graph_nodes`: The specific graph entities added to FalkorDB.

## 3. Failure Modes & Invariants

### Critical Edge Cases
*   **API Rate Limits / Downtime:** Both Wikipedia and arXiv have strict rate limits. The code wraps calls in `try/except` returning `None` or empty lists on failure, preventing system-wide halts but risking knowledge gaps if retries aren't handled upstream.
*   **Empty Results:** If a topic yields no Wikipedia titles or no arXiv matches, the expert must gracefully return an empty state rather than hallucinating data.
*   **Malformed URLs:** The `_slugify` function aggressively normalizes text (replacing non-alphanumeric with `_`) to prevent filesystem errors, but extremely long topics (>60 chars) are truncated, potentially causing collisions if two distinct topics share the same prefix.

### System Invariants
1.  **Idempotency of Graph Updates:** The mutation to `document_rag_graph` must be safe against concurrent calls for the same topic (no duplicate nodes).
2.  **File Consistency:** The generated `.md` file must match the content indexed in FalkorDB; a mismatch breaks RAG retrieval accuracy.
3.  **Timeout Discipline:** Network requests are capped at 8s (Wikipedia) and 10s (arXiv). Long-running API calls will be aborted, requiring the caller to handle partial results or retry logic.
