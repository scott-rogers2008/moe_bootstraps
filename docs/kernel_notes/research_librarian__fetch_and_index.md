# `fetch_and_index` (`src/kernel/experts/research_librarian.py`)

# Design Note: `fetch_and_index` (`src/kernel/experts/research_librarian.py`)

## 1. Purpose & First Principles
**Core Mission:** Bridge the gap between unstructured external knowledge (Web/Wikipedia, ArXiv) and the system's internal reasoning graph.

This function operationalizes the **External Knowledge Ingestion** pattern. It acts as a deterministic ETL (Extract-Transform-Load) pipeline:
1.  **Extract**: Query static, high-trust sources (Wikipedia for context, ArXiv for cutting-edge research).
2.  **Transform**: Synthesize raw snippets into a structured Markdown document (`<slug>.md`) with clear provenance and hierarchy.
3.  **Load**: Persist the artifact to local storage and mutate the FalkorDB graph via `doc_loader` to enable semantic retrieval by LLM agents.

**Architectural Rationale:**
*   **Decoupling**: Separates data acquisition from graph mutation, allowing the `doc_loader` to be swapped without changing fetch logic.
*   **Deterministic State**: Produces a canonical file path (`references/<slug>.md`) ensuring consistent references across the system lifecycle.
*   **Graph Hygiene**: Ensures the vector/graph database is updated immediately after ingestion, preventing "knowledge lag" where agents cannot access newly fetched data.

## 2. Data & State Flow

### Input Contract
*   `topic` (`str`): Raw query string. Must be sanitized via `_slugify`.

### Processing Pipeline
1.  **Sanitization**: `clean_topic` is stripped; `slug` is generated for filesystem safety.
2.  **Parallel Fetching**:
    *   `wiki`: Single source of truth for general overview.
    *   `papers`: Top-3 recent academic sources (ArXiv).
3.  **Early Exit Guard**: If both sources return empty, the function aborts early to save I/O and graph mutation costs.
4.  **Document Construction**: Builds a hierarchical Markdown structure:
    *   Header with metadata (timestamp, source agent).
    *   `## Overview`: Wiki summary + URL.
    *   `## Key Research Papers`: Iterative listing of titles, links, and summaries.
5.  **Persistence Layer**:
    *   Creates `references/` directory if missing.
    *   Writes synthesized content to `abs_path`.
6.  **Graph Mutation**:
    *   Triggers `self.doc_loader.sync_markdown_trees`.
    *   Targets: `["references"]`.
    *   Scope: Full tree sync (implied by `root_files=[]`).

### Return Contract
Returns a `dict` with the following schema:
```python
{
    "status": str,           # "INDEXED" or "NO_EXTERNAL_HITS"
    "topic": str,            # Cleaned topic string
    "ref_path": str,         # Relative path to generated .md file
    "has_wiki": bool,        # Boolean flag for downstream logic
    "paper_count": int,      # Count of fetched papers
    "sync_res": dict,        # Raw response from doc_loader (contains graph mutation details)
}
```

## 3. Failure Modes & Invariants

### Critical Edge Cases
*   **Silent Failures**: If `_fetch_wikipedia` or `_fetch_arxiv` raise exceptions, the function crashes. *Invariant*: Fetchers must handle network timeouts gracefully and return `None`/empty lists on failure, not raise uncaught errors.
*   **Empty Input**: If `topic` is empty after stripping, `_slugify` behavior determines if a valid slug is generated. If not, filesystem write may fail or create malformed paths.
*   **Directory Permissions**: `os.makedirs(..., exist_ok=True)` assumes the process has write access to `REPO_ROOT`. Failure here results in an uncaught exception.

### System Invariants
1.  **Atomicity of Graph Sync**: The function assumes `doc_loader.sync_markdown_trees` successfully indexes the *entire* `references` folder. If this fails halfway, the local file exists but the graph is stale.
    *   *Mitigation*: Reliance on `sync_res` to verify success; downstream logic should check `sync_res['status']` if available.
2.  **Path Consistency**: The generated `ref_path` must match exactly what `doc_loader` expects for tree traversal. Mismatches here cause the graph index to miss the new file.
3.  **Idempotency Risk**: If called twice with the same topic, it overwrites the existing `.md` file and re-syncs the entire folder. This is acceptable for a "research librarian" (fresh data preferred) but incurs unnecessary I/O overhead.

### Observability Gaps
*   The function returns `sync_res` as a raw dict. If FalkorDB sync fails, the specific error message is buried inside `sync_res`. Downstream callers must explicitly inspect this nested structure to distinguish between "No Data Found" and "Graph Sync Failed".
