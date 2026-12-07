# `verify_python_syntax` (`src/kernel/verifier.py`)

# Design Note: `verify_python_syntax` (`src/kernel/verifier.py`)

## 1. Purpose & First Principles
**Core Mission**: Enforce syntactic validity as a hard gate before any semantic analysis or execution occurs.

**First Principles**:
*   **Syntax is Binary**: Code is either parseable into an Abstract Syntax Tree (AST) or it is not. There is no "partial" syntax in Python; if `ast.parse` fails, the code is fundamentally broken and cannot be reasoned about by downstream agents.
*   **Fail-Fast Architecture**: By validating syntax immediately upon generation/refactoring, we prevent the propagation of invalid states into expensive semantic verification steps or execution environments. This acts as a lightweight, deterministic filter to reduce noise in the LLM feedback loop.

## 2. Data & State Flow
This function operates entirely in-memory with **zero side effects** (no DB writes, no file I/O). It is a pure transformation of input string to structured validation metadata.

| Component | Description |
| :--- | :--- |
| **Input** | `code_str` (`str`): Raw Python code generated or refactored by the kernel. |
| **Processing** | 1. Invokes `ast.parse()` to construct the AST.<br>2. Traverses the tree via `ast.walk()` to extract top-level definitions (`FunctionDef`, `ClassDef`).<br>3. Extracts names into a flat list `symbols`. |
| **Output Contract** | Returns a standardized `dict` with four keys:<br>• `passed` (`bool`): Hard gate status.<br>• `score` (`float`): Deterministic (1.0 or 0.0).<br>• `symbols` (`List[str]`): Extracted public symbols for downstream context.<br>• `error` (`str | None`): Human-readable diagnostic if failed. |

## 3. Failure Modes & Invariants
*   **Invariant**: If `passed` is `False`, the code must be rejected immediately; no semantic checks should follow.
*   **Edge Case: Import Dependencies**: This function validates *syntax*, not *imports*. Code referencing undefined modules (e.g., `import nonexistent_lib`) will pass syntax verification but fail at runtime.
    *   *Mitigation*: Rely on downstream semantic verifiers to catch import resolution failures.
*   **Edge Case: Nested Definitions**: The current implementation only captures top-level definitions (`FunctionDef`, `ClassDef` directly in the root). It ignores nested functions/classes inside other classes or functions.
    *   *Implication*: If the goal is to audit a specific module's public API, this is sufficient. If the goal is to detect internal refactoring logic, the scope is limited to the top level.
*   **Edge Case: Syntax Ambiguity**: Python's tokenizer handles many ambiguities (e.g., `x = 1; y = 2` vs `x = 1\ny = 2`). `ast.parse` will reject code that violates tokenization rules, ensuring only valid Python constructs proceed.
