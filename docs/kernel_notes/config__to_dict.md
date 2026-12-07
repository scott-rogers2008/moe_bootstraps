# `to_dict` (`src/kernel/config.py`)

# Design Note: `to_dict` in `src/kernel/config.py`

## 1. Purpose & First Principles
**Goal:** Serialize the kernel's runtime configuration into a portable, JSON-serializable dictionary for external consumption (e.g., API responses, logging, or orchestration frameworks).

**First Principles:**
*   **Decoupling:** Separates internal object state from external representation. The `Config` object holds complex types and defaults; `to_dict` flattens this into a flat key-value structure suitable for transmission.
*   **Determinism via Defaults:** Explicitly resolves optional fields (e.g., `expert_models`) against system constants (`EXPERT_MODEL_MAP`) to ensure consistent behavior regardless of user input, preventing `None` propagation in downstream consumers.
*   **Environment Abstraction:** Encapsulates environment-specific details (hostnames, ports) into composite strings (URIs), shielding the caller from parsing logic while maintaining a canonical format.

## 2. Data & State Flow
*   **Inputs:** Reads instance attributes (`self.version`, `self.repo_root`, etc.) and static constants defined at module level.
*   **State Mutations:** **None.** This is a pure read operation. It does not trigger database queries, graph mutations, or side effects.
*   **Return Contract:** Returns a `dict` with the following schema:
    *   `version`: String (Kernel version).
    *   `repo_root`: Path string.
    *   `postgres`: URI string (`host:port/db`).
    *   `falkordb`: URI string (`host:port`).
    *   `ollama_host`: Host string.
    *   `expert_models`: List of strings (User override or fallback to global map).
    *   `embeddings`: Nested dict specifying model names and dimensions for distinct use cases (`code` vs `docs_and_attribution`).

## 3. Failure Modes & Invariants
*   **Invariant:** The function must never return `None`. If `self.expert_models` is falsy, it strictly defaults to `EXPERT_MODEL_MAP`; it does not propagate `None`.
*   **Edge Case - Missing Attributes:** Relies on the caller ensuring the `Config` instance is fully initialized. Accessing an uninitialized attribute (e.g., if `postgres_db` was never set) will raise an `AttributeError`, which is appropriate for a misconfigured state.
*   **Type Safety:** Assumes all string attributes are valid strings. No runtime validation of URI formats or model name existence occurs here; validation should happen upstream during object construction or downstream upon usage.
