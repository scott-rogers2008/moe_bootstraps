# `KernelOrchestrator` (`src/kernel/experts/orchestrator.py`)

# Design Note: `KernelOrchestrator` (Level 0 Master Gating)

## 1. Purpose & First Principles
The `KernelOrchestrator` serves as the **Level 0 System Brain**, acting as the single point of truth for dynamic query routing and system introspection. Its primary mandate is to decouple user intent from static model selection, enabling a hybrid architecture where:
*   **Static Experts**: Pre-defined capabilities (Code, Explanation, Teaching) are always available.
*   **Dynamic Experts**: New Level 1+ specialists (e.g., `Research Librarian`, `Feynman Simplifier`) are instantiated on-demand based on semantic similarity and intent gating.

**First Principles:**
*   **Intent-Aware Routing**: Instead of hard-coding model choices, the orchestrator uses PostgreSQL vector similarity + LLM-based intent classification to match queries to the most appropriate expert profile.
*   **Self-Reflective State**: It exposes `inspect_self()` to provide a complete, runtime-aware snapshot of its own codebase, documentation, and benchmark status, enabling recursive self-analysis without external tooling.
*   **Attribution by Design**: Every turn triggers automatic post-turn analysis via `GrowthAttributionExpert` to measure performance drift and justify future expert growth.

## 2. Data & State Flow

### Initialization (`__init__`)
1.  **Schema & Seeding**: Initializes `PostgresKernelStore`, creates the vector schema, and seeds initial Level 0 experts.
2.  **Dynamic Expert Injection**: Programmatically registers Level 1+ experts (Research Librarian, Feynman Simplifier) with specific system prompts and model bindings (`qwen2.5-coder:3b`, `qwen3.5:9b`).
3.  **State Assembly**:
    *   Instantiates core sub-experts (`CodeExpert`, `ExplainerExpert`, etc.).
    *   Initializes the `GraphKernelStore` for knowledge graph traversal.
    *   Sets up the `AppleSiliconLoRATrainer` for on-the-fly fine-tuning.
    *   Prepares `KernelDocLoader` and `KernelGoalMatrix` for context grounding.

### Runtime Execution Loop
*   **Input**: Raw user query string.
*   **Processing**:
    1.  **Intent Gating**: Analyzes query against stored expert embeddings (pgvector) and LLM intent classifiers.
    2.  **Selection**: Dynamically selects the optimal subset of experts (Level 0 + relevant Level 1+).
    3.  **Execution**: Delegates to selected experts via the base `BaseMicroExpert` mechanism.
*   **Post-Turn Mutation**: Automatically invokes `GrowthAttributionExpert` to log performance metrics and update the growth matrix in the database/graph store.
*   **Output**: Structured response containing the answer, citation sources (if applicable), and attribution metadata.

### Return Contract
Returns a unified object containing:
*   `response`: The synthesized answer.
*   `selected_experts`: List of expert IDs used for this turn.
*   `attribution`: Data provenance and growth metrics from the post-turn analysis.
*   `self_inspect`: (Optional) Runtime state dump if triggered via `inspect_self()`.

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Routing Ambiguity** | Query matches multiple experts with similar vector scores (e.g., "Explain code" vs "Teach code"). | Prioritize Level 0 experts; use LLM intent gating as a tie-breaker to select the most semantically precise match. |
| **Resource Contention** | Simultaneous spawning of heavy models (e.g., `qwen3.5:9b`) causing latency spikes. | Limit concurrent expert instances; cache frequent queries in FalkorDB before re-evaluating routing. |
| **Hallucinated Attribution** | `GrowthAttributionExpert` incorrectly flags a successful turn as "failed," triggering unnecessary retraining. | Implement confidence thresholds on attribution scores; require human-in-the-loop validation for low-confidence growth signals. |
| **Schema Drift** | New experts added via `upsert_expert` without corresponding vector index updates. | Enforce transactional integrity in `PostgresKernelStore`; ensure `initialize_schema()` runs atomically with expert registration. |
| **Self-Inspection Loop** | Recursive calls to `inspect_self()` causing infinite recursion or stack overflow. | Enforce a maximum depth limit on introspection; flag recursive states as "analysis pending" rather than executing immediately. |

### Critical Invariant
> **The Orchestrator must never execute without a valid `PostgresKernelStore` connection.** All routing decisions depend on the existence of vector embeddings in the database. If the DB is empty or disconnected, the system defaults to a safe-fail mode (returning only Level 0 experts with degraded confidence).
