# `inspect_self` (`src/kernel/experts/orchestrator.py`)

# `inspect_self` Design Note: Orchestrator Self-Awareness

## 1. Purpose & First Principles
**Core Mission:** To provide the orchestrator with a deterministic, real-time "state snapshot" of its own cognitive infrastructure without external intervention.

**Architectural Rationale:**
*   **Closed-Loop Optimization:** The system cannot optimize what it cannot measure. `inspect_self` aggregates telemetry from three distinct layers (Persistent State, Runtime Metrics, and Code Context) into a single canonical view. This enables the orchestrator to dynamically adjust expert selection strategies based on current load, recent performance, and codebase coverage.
*   **Decoupled Observability:** By querying Postgres (training state), FalkorDB (runtime benchmarks), and the Graph DB (code context) within a single transactional scope, we ensure consistency across distributed systems while avoiding external API calls that introduce latency or coupling.
*   **Self-Healing Baseline:** The function serves as the ground truth for health checks. If `net_influence` drops or `indexed_files` stagnates, the orchestrator can trigger retraining or indexing workflows autonomously.

## 2. Data & State Flow

### Inputs
*   **Implicit Context:** Relies on `self.pg` (Postgres connection), `self.gs` (Graph Service client), and internal state (`KernelManifest`). No external arguments required.

### Execution Pipeline
1.  **Persistent State Query (Postgres):**
    *   Aggregates expert metadata (`level`, `model`, `version`) with training statistics (`sample_count`, `net_influence`).
    *   Filters for active samples only (`s.is_active = TRUE`).
    *   Orders by hierarchy (`level` ASC) to ensure deterministic ordering of the expert roster.
2.  **Runtime Telemetry Query (Postgres):**
    *   Fetches the last 6 benchmark runs per expert.
    *   Captures immediate performance signals (`passed`, `score`) to inform short-term decision making.
3.  **Code Context Query (FalkorDB):**
    *   Executes a Cypher pattern match to quantify codebase coverage:
        *   `f`: Total indexed files.
        *   `m`: Total indexed methods.
        *   `b`: Total documentation bridges (methods linked to docs).
    *   Handles empty result sets gracefully via fallback logic.

### Return Contract
Returns a unified `dict` structured for immediate consumption by downstream agents or monitoring dashboards:
```python
{
    "manifest": KernelManifest.to_dict(),          # System configuration snapshot
    "graph_telemetry": {                           # Codebase coverage metrics
        "indexed_files": int,
        "indexed_methods": int,
        "code_doc_bridges": int
    },
    "experts": [                                  # Aggregated expert roster
        {
            "expert_id": str,
            "level": int,
            "name": str,
            "model": str,
            "version": int,
            "training_samples": int,
            "net_influence": float  # Normalized to 4 decimals
        }, ...
    ],
    "recent_benchmarks": [                        # Recent performance history
        {
            "benchmark": str,
            "expert": str,
            "passed": bool,
            "score": float
        }, ...
    ]
}
```

## 3. Failure Modes & Invariants

### Critical Edge Cases
*   **Empty Expert Roster:** If no experts exist in Postgres, `exp_rows` is empty. The function returns an empty list for `"experts"`. Downstream logic must handle `len(experts) == 0` to prevent infinite loops or null-pointer exceptions during routing.
*   **Graph Service Unavailability:** If `self.gs.code_graph.query` fails (network partition), the code currently assumes a successful result set.
    *   *Invariant:* The fallback `[0, 0, 0]` ensures the function never crashes, but it silently reports zero coverage. This is acceptable for telemetry but dangerous if used for hard gating decisions.
*   **Data Type Mismatch:** `int(r[4])` assumes `version` is stored as a numeric type in Postgres. If a version string (e.g., "v1.2") is present, this will raise a `ValueError`.

### System Constraints
*   **Transaction Scope:** The function opens and closes a single Postgres connection (`with self.pg.engine.connect()`). It does not support long-running transactions; all queries must complete within the DB's timeout window (typically < 5s for these aggregations).
*   **Read-Only Semantics:** This function is strictly observational. It does not mutate state. Any action taken based on its output (e.g., triggering a retrain) must be explicit in the caller.
*   **Precision Loss:** `net_influence` is rounded to 4 decimal places. While sufficient for ranking, extreme precision requirements should be handled at the aggregation layer, not here.
