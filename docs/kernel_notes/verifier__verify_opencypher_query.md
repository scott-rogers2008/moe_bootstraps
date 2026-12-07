# `verify_opencypher_query` (`src/kernel/verifier.py`)

# Design Note: `verify_opencypher_query`

## 1. Purpose & First Principles
**Core Mission:** Enforce safety invariants for FalkorDB's vector search capabilities before query execution.

This function acts as a lightweight, pre-execution gatekeeper within the kernel verification layer. Its existence is driven by two architectural constraints:
*   **Type Safety**: FalkorDB requires explicit `vecf32(...)` casting when querying vector indexes to ensure correct floating-point handling. Without this cast, queries may fail or produce undefined behavior.
*   **Operational Safety**: The verifier must block destructive commands (`DROP GRAPH`, `FLUSHALL`, etc.) that could corrupt the persistent graph state, ensuring the system remains in a consistent, read-only (or safe-write) mode during verification phases.

**Architectural Role:** It decouples validation logic from execution logic, allowing the kernel to reject unsafe queries early without invoking the expensive FalkorDB engine.

## 2. Data & State Flow
*   **Input Contract**: Accepts a raw Cypher string (`cypher: str`). No external dependencies or database connections are required.
*   **Processing Logic**:
    1.  **Normalization**: Strips whitespace to handle trivial empty cases.
    2.  **Pattern Matching (Vector)**: Checks for the presence of `db.idx.vector.queryNodes` and validates that `vecf32(` is present in the same scope.
    3.  **Pattern Matching (Destructive)**: Scans for keywords indicating state mutations (`DROP`, `FLUSHALL`, `FLUSHDB`).
*   **State Mutation**: None. The function is purely functional and side-effect free regarding the database or global state.
*   **Return Contract**: Returns a standardized dictionary:
    ```python
    {
        'passed': bool,      # True if no issues found
        'score': float,      # 1.0 (pass) or 0.0 (fail)
        'issues': list[str]  # Human-readable list of violations
    }
    ```

## 3. Failure Modes & Invariants
*   **Empty Input**: Returns immediate failure with a specific error message if the input string is empty after stripping.
*   **False Negatives (Vector)**: The check relies on substring matching (`in clean`). If a query uses `db.idx.vector.queryNodes` but omits the cast *or* places the cast in a different clause scope not captured by simple string presence, it will be flagged as an error. This is intentional; FalkorDB vector queries are strict about this syntax.
*   **False Positives (Destructive)**: The check uses `upper()` normalization. Any query containing these keywords (even as comments or variable names in some loose contexts) will trigger a block. This prioritizes safety over false positives, assuming the verifier operates on executable query bodies.
*   **Partial Success**: If multiple issues exist, the function aggregates them but returns a binary `passed: False`. It does not attempt to "fix" the query; it only reports the violations for upstream handlers to reject or rewrite.
