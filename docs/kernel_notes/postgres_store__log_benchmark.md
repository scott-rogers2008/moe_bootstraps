# `log_benchmark` (`src/kernel/memory/postgres_store.py`)

# Design Note: `log_benchmark` (`src/kernel/memory/postgres_store.py`)

## 1. Purpose & First Principles
**Purpose**: Immutable audit logging of expert evaluation results against defined benchmarks.  
**First Principles**:  
- **Observability as a Contract**: Evaluation outcomes must be persisted atomically to enable retrospective analysis, regression tracking, and model comparison without relying on ephemeral state.  
- **Decoupled Storage**: The function abstracts the persistence layer (PostgreSQL), allowing the benchmarking engine to remain agnostic of the underlying storage schema while ensuring data durability.

## 2. Data & State Flow
### Inputs
- `expert_id`: String identifier for the model/expert being evaluated.
- `benchmark_name`: String identifier for the specific test suite.
- `passed`: Boolean result of the evaluation.
- `score`: Float metric (normalized or raw) representing performance magnitude.
- `details`: Dictionary containing arbitrary metadata (e.g., latency, token count, error logs).

### Execution Flow
1. **ID Generation**: Generates a unique, short-lived identifier (`bench_<uuid>`) to correlate this specific run with future queries or logs.
2. **Atomic Persistence**: Executes a single SQL `INSERT` within a database transaction context (`with self.engine.begin()`).
   - Converts Python `details` dict to JSON string via `json.dumps()`.
   - Casts the JSON string to PostgreSQL's `jsonb` type for efficient querying and indexing.
3. **Return Contract**: Returns the generated `run_id` string, enabling callers to reference this specific record in downstream workflows (e.g., reporting dashboards or retry logic).

## 3. Failure Modes & Invariants
| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Data Integrity** | `score` is not a valid float. | Explicit cast to `float(score)` in the bind params; raises `ValueError` if conversion fails. |
| **Serialization** | `details` contains non-serializable objects (e.g., sets, custom classes). | Relies on standard `json.dumps()` behavior; will raise `TypeError` if serialization fails. |
| **Concurrency** | Two simultaneous calls generate identical `run_id`s (unlikely due to UUID v4). | UUID generation is probabilistically unique; collisions are statistically negligible for this use case. |
| **Durability** | Database crash during transaction commit. | The `with` block ensures atomicity; if the DB fails, the entire operation rolls back, preserving consistency. |
| **Schema Dependency** | `jsonb` column type mismatch in DB. | Hard dependency on PostgreSQL `jsonb` support; will raise `psycopg2` error if schema is incorrect. |

> **Architectural Note**: This function assumes a "fire-and-forget" logging pattern where the primary goal is persistence, not immediate retrieval. The return value (`run_id`) is the sole handle for subsequent access.
