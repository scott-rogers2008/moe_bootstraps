# `run_seed_benchmarks` (`src/kernel/verifier.py`)

# Design Note: `run_seed_benchmarks` (`src/kernel/verifier.py`)

## 1. Purpose & First Principles
This function serves as the **Level 0 Health Check** for the AI Expert growth loop. Its primary objective is to establish a deterministic baseline of system capabilities before any training or fine-tuning occurs.

*   **First Principle**: *You cannot measure improvement without a fixed reference point.*
*   **Architecture Role**: It acts as the "ground truth" validator. By running static, known-correct tests against the verifier kernel, we ensure that:
    1.  The syntax parser is functional.
    2.  The vector database query engine handles specific OpenCypher patterns correctly.
    3.  The mathematical verification logic (Hessian-vector product convergence) is sound.
    4.  The graph linking mechanism between code and documentation is operational.

If `run_seed_benchmarks` fails, the entire expert growth pipeline is invalid; no amount of training can fix a broken verifier.

## 2. Data & State Flow

### Inputs
*   `pg_store`: Persistent Graph/Postgres store (used for logging benchmark results).
*   `graph_store`: Local graph database instance (used for linking code/docs).

### Execution Pipeline
The function executes four distinct, independent validation vectors:

1.  **Syntax Gate (`ast_syntax_gate`)**
    *   **Action**: Verifies Python AST parsing on a trivial lambda-like function definition.
    *   **Flow**: `verify_python_syntax` → Returns pass/fail + score.
    *   **State Mutation**: Logs result to `pg_store`.

2.  **Vector Query Gate (`opencypher_vecf32_gate`)**
    *   **Action**: Validates the execution of a specific OpenCypher query involving vector similarity search on the `Chunk` node.
    *   **Flow**: `verify_opencypher_query` → Returns pass/fail + score.
    *   **State Mutation**: Logs result to `pg_store`.

3.  **Mathematical Convergence Gate (`lissa_hvp_convergence`)**
    *   **Action**: Executes a deterministic numerical simulation of the Lissa Hessian-Vector Product algorithm.
    *   **Determinism**: Uses `np.random.default_rng(42)` to ensure reproducible random seeds for `Phi`, `g_test`, and initialization.
    *   **Logic**: Performs 60 iterations of the update rule: $v_{new} = \alpha g + (v - \alpha h v)$.
    *   **Flow**: Generates synthetic data → Runs simulation → `verify_influence_math` → Returns pass/fail + score.
    *   **State Mutation**: Logs result to `pg_store`.

4.  **Graph Integrity Gate (`code_doc_bridge_coverage`)**
    *   **Action**: Triggers the linking of code entities to documentation nodes.
    *   **Flow**: `graph_store.link_code_and_docs()` → Checks if links were created.
    *   **Scoring Logic**:
        *   Score = 1.0 if `links_created > 0`.
        *   Score = 0.5 if `links_created == 0` (partial success).
    *   **State Mutation**: Logs result to `pg_store`.

### Return Contract
*   **Type**: `dict`
*   **Structure**: Keys correspond to benchmark names (`ast_syntax_gate`, etc.), values are the raw result dictionaries containing `passed` (bool), `score` (float), and metadata.

## 3. Failure Modes & Invariants

| Component | Potential Failure Mode | Critical Invariant / Watchout |
| :--- | :--- | :--- |
| **Syntax Gate** | Parser crashes on valid Python or misidentifies syntax errors. | Must return `passed=True` for the provided trivial snippet. |
| **Vector Query** | DB returns empty set, throws exception, or ignores `$vec` binding. | The specific OpenCypher syntax must be supported natively; no fallback emulation allowed. |
| **Math Gate** | Random seed drift causing non-convergence in the 60-iter loop. | **Determinism is mandatory.** If `rng(42)` does not yield a passing result, the verifier kernel itself is broken. |
| **Graph Linking** | `link_code_and_docs` hangs or silently fails without raising an error. | Score logic must handle zero links gracefully (returning 0.5) rather than crashing. |
| **Logging** | `pg_store.log_benchmark` throws due to schema mismatch. | The logging contract assumes the result dict structure is stable; do not change keys here without updating the store schema. |

### Architectural Warning
This function is **not** a training loop. It is a static sanity check. If these benchmarks fail, the system should halt initialization rather than attempting to "train" its way out of a broken verifier kernel.
