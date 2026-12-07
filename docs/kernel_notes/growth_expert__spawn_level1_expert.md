# `spawn_level1_expert` (`src/kernel/experts/growth_expert.py`)

# Design Note: `spawn_level1_expert`

## 1. Purpose & First Principles
**Goal:** Instantly bootstrap a new domain-specific "Micro-Expert" into the Orchestrator's routing graph without manual intervention.

**First Principles:**
*   **Zero-Latency Onboarding:** The system must support dynamic expansion of capabilities. A new expert should be available for routing immediately after definition, bypassing long training pipelines.
*   **Scaffolding Strategy:** Level 1 experts are "Micro-Experts"—lightweight, foundational nodes designed to handle specific sub-domains before being promoted or aggregated into higher-level reasoning chains.
*   **Dual-Store Consistency:** The system relies on a hybrid persistence model:
    *   **PostgreSQL (Relational):** Stores the canonical definition and configuration (the "source of truth").
    *   **FalkorDB (Graph):** Maintains the topological structure required for the Orchestrator to traverse and route queries efficiently.

## 2. Data & State Flow

### Inputs
*   `expert_id`: Unique identifier (normalized via `.strip().lower().replace(" ", "_")`).
*   `display_name` / `description`: Human-readable metadata.
*   `system_prompt`: The core instruction set defining the expert's behavior.
*   `model_tier`: Determines the underlying LLM (`small` vs default).

### Execution Logic
1.  **Model Resolution**: Maps the requested `model_tier` to a concrete model name using `EXPERT_MODEL_MAP`.
    *   `"small"` → `code_expert`
    *   Else → `explainer_expert`
2.  **Relational Persistence (PostgreSQL)**:
    *   Calls `self.pg.upsert_expert(...)` with `overwrite=True`.
    *   Ensures the expert definition exists in the SQL schema regardless of prior state.
3.  **Graph Topology Update (FalkorDB)**:
    *   Executes a `MERGE` operation on the `MicroExpert` node.
    *   Forces `level = 1` and updates attributes (`name`, `model`, `description`, `created_at`).
    *   *Note:* Uses `$today` to capture ingestion timestamp for auditability.

### Return Contract
*   Returns a formatted string: `"🌱 {msg}"`.
*   **Signal:** The seedling emoji (🌱) explicitly indicates a newly instantiated, low-level component ready for integration.

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **ID Hygiene** | Input IDs containing spaces or mixed case (e.g., `My Expert`). | Normalization logic (`strip`, `lower`, `replace`) ensures unique, slug-safe keys for both DB and Graph. |
| **Model Mapping** | `model_tier` value not present in `EXPERT_MODEL_MAP`. | Relies on the map's completeness; if a key is missing, `KeyError` will propagate (requires upstream validation). |
| **Consistency** | PostgreSQL upsert succeeds but Graph merge fails. | Current implementation lacks explicit transaction wrapping between SQL and NoSQL. <br>*Risk:* Orchestrator sees no expert in graph while SQL holds the record. |
| **Overwrite Safety** | `overwrite=True` allows accidental clobbering of existing experts with different prompts. | Intentional for "scaffolding," but requires operational discipline to prevent prompt drift on active experts. |
| **Graph Schema** | FalkorDB property names mismatch (e.g., `model` vs `model_name`). | The code explicitly maps SQL fields (`model_name`) to Graph properties (`model`). Must ensure schema alignment remains stable. |
