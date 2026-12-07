# `KernelManifest` (`src/kernel/config.py`)

# `KernelManifest` Design Note

## 1. Purpose & First Principles
**Core Mission:** Decouple infrastructure topology from application logic by providing a single source of truth for the kernel's runtime environment.

*   **Abstraction Layer:** It acts as the "contract" between the static configuration (imports) and the dynamic execution context. By centralizing connection strings, model specs, and versioning here, we prevent hard-coding paths throughout the codebase.
*   **Standardization:** Enforces a canonical output format (`to_dict`) required by downstream components (e.g., database clients, vector stores, LLM orchestrators) to initialize their own configurations without re-parsing environment variables manually.
*   **Determinism:** Ensures that `repo_root`, `postgres_host`, and model dimensions are consistent across dev/staging/prod environments via dependency injection (`REPO_ROOT`, `PSQL_HOST`, etc.), reducing "it works on my machine" scenarios.

## 2. Data & State Flow

### Inputs
*   **Static Imports:** Relies on module-level constants (e.g., `REPO_ROOT`, `EXPERT_MODEL_MAP`) injected at import time.
*   **Instance Attributes:** Optional overrides for `expert_models` (allows runtime swapping of expert models without code changes).

### Processing Logic (`to_dict`)
The method performs a **topological flattening** of the manifest:
1.  **Normalization:** Converts raw host/port/db triples into standard URI-like strings (e.g., `host:port/db`).
2.  **Fallback Resolution:** Applies default expert model mappings if none are provided (`self.expert_models or EXPERT_MODEL_MAP`).
3.  **Structural Assembly:** Groups heterogeneous data types into a flat dictionary keyed by service name (`postgres`, `falkordb`, `ollama_host`) and semantic categories (`embeddings`).

### Return Contract
Returns a `dict` representing the complete runtime topology:
*   **Keys:** Service identifiers (`postgres`, `falkordb`, `ollama_host`, `embeddings`).
*   **Values:** Standardized connection strings or nested config objects (specifically for embeddings, which require both model name and dimensionality).

> **Note on Mutations:** This class is **read-only** regarding state. It does not perform database mutations or graph writes; it merely describes *where* those connections exist.

## 3. Failure Modes & Invariants

### Critical Edge Cases
*   **Missing Embedding Dimensions:** If `CODE_EMBED_DIM` or `DOC_EMBED_DIM` are undefined at import time, the resulting dict will contain `None` values, causing downstream vectorizer initialization to fail immediately.
    *   *Mitigation:* Ensure dimension constants are strictly typed and non-null in `config.py`.
*   **Empty Expert Model Override:** If a caller passes an empty dict `{}` for `expert_models`, the fallback logic (`or EXPERT_MODEL_MAP`) correctly defaults to the standard map. However, if the intent was to explicitly clear experts, this behavior might be ambiguous depending on downstream expectations.
    *   *Invariant:* An empty dict implies "use defaults"; `None` also implies "use defaults".

### Architectural Constraints
*   **Hardcoded Versioning:** The `version` field is currently a class constant (`"0.1.0-level0"`). If the kernel schema evolves, this string must be updated manually in every deployment cycle.
    *   *Recommendation:* Consider making `version` an injectable parameter or deriving it from `__file__`/`__version__` metadata if dynamic versioning is required later.
*   **Falkor Key Naming:** The key `"falkordb"` is a concatenation of the service name and DB type. While descriptive, this couples the manifest to the specific implementation of FalkorDB. If the vector store changes (e.g., to Qdrant), the key name becomes misleading.
    *   *Invariant:* The value format (`host:port`) remains consistent regardless of the underlying storage engine, but the key name assumes a specific topology.
