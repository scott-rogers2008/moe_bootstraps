# `DeterministicVerifier` (`src/kernel/verifier.py`)

# Design Note: `DeterministicVerifier` (`src/kernel/verifier.py`)

## 1. Purpose & First Principles
**Core Mission:** Act as the **Level 0 Deterministic Critic** and growth benchmark spine for the AI kernel. Its sole responsibility is to enforce **zero-hallucination verification gates** before any code or query reaches execution environments.

**First Principles:**
*   **Syntax vs. Semantics:** We verify structural integrity (AST parsing) first, as semantic correctness requires expensive runtime execution. If it doesn't parse, it cannot run.
*   **Safety by Construction:** For graph operations (openCypher), we enforce strict invariants (e.g., mandatory vector casting `vecf32`) to prevent type mismatches and block destructive commands (`DROP`, `FLUSH`) at the source.
*   **Numerical Grounding:** We validate mathematical approximations (LiSSA) against ground-truth gradients using relative residual error, ensuring the optimizer's Hessian-vector products remain within a trusted tolerance band ($<5\%$).

**Architectural Role:** This class serves as the immutable "truth layer" for the system. It decouples generation logic from validation logic, ensuring that every output is structurally sound and numerically stable before being committed to state or executed against production data.

---

## 2. Data & State Flow

### Input Contract
The verifier accepts three distinct input modalities:
1.  **Python Code (`str`):** Raw source code strings intended for execution or refactoring.
2.  **openCypher Query (`str`):** Graph query strings targeting FalkorDB, specifically those involving vector indices.
3.  **Numerical Tensors (`np.ndarray`):** Arrays representing the Influence Function matrix ($\Phi$), test gradient ($g_{test}$), and inverse Hessian-vector product ($inv\_hvp$).

### Execution Flow & Mutations
*   **Read-Only Operation:** `DeterministicVerifier` is strictly stateless regarding external systems. It performs no database mutations, file writes, or side effects.
*   **Static Analysis:**
    *   Python: Uses `ast.parse()` to construct an Abstract Syntax Tree (AST). No code execution occurs.
    *   Cypher: Uses regex-based string matching and keyword scanning. No graph connection is established.
*   **Mathematical Computation:** Performs matrix operations (`@`, `norm`) locally in memory using NumPy.

### Return Contract
All methods return a standardized dictionary payload to ensure consistent downstream handling by the kernel orchestrator:

| Key | Type | Description |
| :--- | :--- | :--- |
| `passed` | `bool` | Binary pass/fail gate (True/False). |
| `score` | `float` | Continuous confidence score ($0.0 \to 1.0$). |
| `symbols` / `issues` | `list` | Diagnostic payload: extracted function/class names or specific error strings. |
| `error` / `relative_residual_error` | `str` / `float` | Detailed failure message or quantitative residual metric. |

---

## 3. Failure Modes & Invariants

### Critical Edge Cases
*   **Empty Inputs:** The Cypher verifier explicitly handles empty strings, returning a hard fail with an "Empty query string" issue to prevent silent failures in downstream parsers.
*   **Numerical Instability:** In `verify_influence_math`, the denominator for relative error includes a small epsilon (`1e-12`) added to the gradient norm. This prevents division-by-zero explosions when $||g_{test}|| \approx 0$, which would otherwise yield infinite errors and crash the verification logic.
*   **Ambiguous Vector Casting:** The Cypher check relies on substring matching (`vecf32(`). If a query uses an alternative valid casting syntax not covered by this specific string check, it may be flagged as an issue (False Positive), though this is preferable to silent type errors.

### System Invariants
1.  **Determinism:** Given identical inputs, the output must be bitwise identical across all runs. No randomness or time-based logic exists.
2.  **Safety First:** Any query containing destructive keywords (`DROP GRAPH`, `FLUSHALL`) is immediately rejected regardless of syntactic correctness.
3.  **Tolerance Threshold:** The mathematical verifier enforces a strict relative residual error threshold of **0.05 (5%)**. Exceeding this indicates the LiSSA approximation has diverged significantly from the true gradient, invalidating the optimization step.
