# `search_code_graph` (`src/kernel/experts/code_expert.py`)

# `search_code_graph` Design Note

## 1. Purpose & First Principles
**Goal**: Retrieve relevant code snippets (chunks) from the knowledge graph based on a natural language query, prioritizing semantic similarity over exact keyword matching.

**Architectural Rationale**:
- **Hybrid Retrieval Strategy**: The function implements a "Keyword + Vector" fallback pattern. It first attempts to match explicit symbol names (methods/classes) via symbolic search. If this yields no results or is insufficient, it falls back to dense vector retrieval using an LLM embedding model (`OLLAMA_CLIENT`).
- **Graph as Source of Truth**: The underlying data structure is a property graph (likely Neo4j). The function leverages Cypher queries to traverse relationships (`CONTAINS`, `HAS_CHUNK`) to reconstruct context from raw storage.
- **Context Reconstruction**: Raw chunks may be truncated or incomplete. The function attempts to infer full source code for symbols if the chunk text is empty, ensuring the returned payload is usable for downstream LLM reasoning.

## 2. Data & State Flow

### Inputs
- `query_text`: Natural language string.
- `limit`: Maximum number of results (default: 4).

### Execution Pipeline
1. **Symbolic Pre-processing**:
   - Tokenizes input, stripping non-alphanumeric characters.
   - Filters tokens shorter than 4 characters (noise reduction).
2. **Symbolic Search (Priority 1)**:
   - Executes Cypher to find `File` -> `Method` matches where `Method.name` equals a token.
   - Retrieves up to 2 chunks per matching method.
   - **Enrichment**: If a retrieved chunk is empty, calls `_extract_symbol_source(fp, mn)` to fetch the full method body from disk/DB.
   - Appends results with a hardcoded `score: 1.0`.
3. **Vector Search (Fallback/Priority 2)**:
   - Generates embedding vector for the original `query_text` using `CODE_EMBED_MODEL`.
   - Executes Cypher to query the `Chunk` node index by vector similarity (`db.idx.vector.queryNodes`).
   - Joins back to `File` and `Method` nodes to reconstruct context.
   - Appends results with normalized float scores (rounded to 4 decimals).
4. **Error Handling**:
   - Catches exceptions during the vector search phase and appends a single error object to the output list, preserving the symbolic results if they succeeded.

### Return Contract
- Returns `list[dict]`.
- Each item contains:
  - `file_path`: String path to source file.
  - `method_name`: String name of the containing method.
  - `code_chunk`: String content (either raw chunk or full symbol source).
  - `score`: Float relevance score (1.0 for symbolic hits, <1.0 for vector hits) OR `"error"` string if vector search failed.

## 3. Failure Modes & Invariants

| Scenario | Behavior | Mitigation/Constraint |
| :--- | :--- | :--- |
| **Empty Query** | Returns empty list (tokens filtered out). | No crash; silent failure. |
| **No Symbol Matches** | Skips symbolic loop, proceeds to vector search. | Relies on semantic fallback. |
| **Vector Service Down** | Catches exception, appends `{"error": ...}`. | System continues with whatever symbolic results were found (if any). |
| **Truncated Chunks** | If `c_text` is empty/null, triggers `_extract_symbol_source`. | Ensures returned code is complete enough for LLM consumption. |
| **Short Tokens** | Tokens < 4 chars are ignored in symbolic search. | Prevents false positives on common words (e.g., "if", "for"). |
| **Score Ambiguity** | Symbolic hits have `score: 1.0`; Vector hits have dynamic scores. | Downstream logic must distinguish between exact symbol matches and approximate semantic matches based on the score value or type. |

### Critical Invariants
- **Graph Integrity**: Assumes the `Chunk` index exists and is populated with embeddings. If the index is missing, the vector query fails entirely.
- **Data Consistency**: The `_extract_symbol_source` function must return valid code if called; otherwise, the enrichment step produces empty strings which are filtered out by the `if body:` check.
- **Determinism**: Symbolic search order depends on token iteration and Cypher `ORDER BY`. Vector search order depends on embedding model determinism and index configuration.
