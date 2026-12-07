# `run` (`src/kernel/experts/research_librarian.py`)

# Design Note: `ResearchLibrarian.run`

## 1. Purpose & First Principles
**Core Mission:** Transform raw external knowledge into actionable, verified learning artifacts within the agent's local context window.

This function embodies the **Curator Principle**: The system does not merely retrieve data; it actively synthesizes and validates it before ingestion. It acts as a gatekeeper between unstructured external APIs and the internal reasoning loop, ensuring that only high-signal, indexed content influences subsequent decision-making. By enforcing a strict "fetch → index → summarize" pipeline, it prevents hallucination drift and ensures every claim in the agent's output is traceable to a specific source.

## 2. Data & State Flow
**Inputs:**
*   `objective` (str): The user query or research topic triggering the retrieval.

**Processing Pipeline:**
1.  **Profile Retrieval**: Fetches the current expert persona configuration (`self.get_profile()`).
2.  **External Fetching**: Calls `fetch_and_index(objective)` to locate and store relevant external documents.
    *   *State Mutation*: Implicitly updates the local vector/graph index with new references.
3.  **Local Ingestion**: Reads the raw text from the resolved file path (`REPO_ROOT + ref_path`).
4.  **Synthesis**: Constructs a prompt injecting the system persona and a truncated snippet of the reference (max 3000 chars), then generates a summary via LLM (`generate`).

**Return Contract:**
Returns a standardized `dict` adhering to the global agent response schema:
*   `expert_id`: Identifier for auditability.
*   `output`: Human-readable string containing status indicators and synthesized insights.
*   `citations`: List of source paths (enables traceability).
*   `verification`: Boolean flag indicating successful indexing/processing.

## 3. Failure Modes & Invariants
**Critical Edge Cases:**
*   **Network/API Latency**: If `fetch_and_index` fails or returns a non-"INDEXED" status, the function short-circuits immediately. It returns a specific error state with `verification.passed = False` to prevent the agent from hallucinating sources that don't exist.
*   **Truncation Artifacts**: The reference text is capped at 3000 characters (`ref_text[:3000]`). If the source document exceeds this limit, the summary may miss critical context or nuance located in the tail of the file. *Invariant*: Sources must be sufficiently dense that a 3k-char prefix captures the core argument.
*   **Path Resolution**: Relies on `REPO_ROOT` being correctly configured; if `fetched["ref_path"]` is malformed, `os.path.join` will fail or point to an invalid location.

**System Invariants:**
*   **Atomicity**: The function either fully indexes and summarizes the reference or returns a clean failure state; it never returns partial data without verification.
*   **Traceability**: Every successful output includes the exact file path in `citations`, ensuring the "grounding" of the agent's knowledge is always auditable.
