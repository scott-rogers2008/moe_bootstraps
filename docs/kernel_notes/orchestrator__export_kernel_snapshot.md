# `export_kernel_snapshot` (`src/kernel/experts/orchestrator.py`)

# Design Note: `export_kernel_snapshot`

## 1. Purpose & First Principles
**Core Objective:** Generate a deterministic, self-contained Markdown artifact representing the current state of the Kernel's internal logic and telemetry for external analysis (e.g., LLM context windows, human auditing).

**First Principles:**
*   **Self-Reflection as Data:** The system must be able to inspect its own execution state (`inspect_self()`) and source code deterministically without relying on volatile memory or external logs.
*   **Context Window Optimization:** Large codebases exceed standard LLM context limits. This function enforces a hard character budget (`max_chars`) to ensure the output is ingestible by downstream agents, prioritizing telemetry and file structure over verbose content.
*   **Deterministic Reproducibility:** By sorting files and excluding hidden directories, the snapshot provides a stable baseline for diffing changes across iterations.

## 2. Data & State Flow

### Inputs
*   `self`: The Orchestrator instance (holds state from `inspect_self()`).
*   `filename` (str): Default `"kernel_snapshot.md"`. Used as the base name for the output string (though the function returns a string, not a file write operation in this snippet).
*   `max_chars` (int): Hard limit on total output size (default 8000).

### Processing Pipeline
1.  **Configuration Resolution**:
    *   Loads `REPO_ROOT` and `IGNORE_DIRS` from `kernel.config`.
    *   Filters out hidden directories (e.g., `.git`, `__pycache__`) during traversal.
2.  **Telemetry Extraction**:
    *   Calls `self.inspect_self()` to serialize internal state into JSON.
    *   Constructs the "Level 0" header with a reserved space (`banner_reserve = 110`) to guarantee the remaining body fits within `max_chars`.
3.  **Source Traversal & Aggregation**:
    *   Walks `src/kernel/` recursively.
    *   Reads only `.py` files with non-empty content.
    *   Appends each file as a fenced code block (`### `{rel_path}` ... ```python`).
4.  **Chunking Strategy (The "Split" Logic)**:
    *   Iterates through accumulated sections.
    *   If a single section exceeds `body_budget`:
        *   Detects if it's a code block (`is_code_sec`).
        *   Splits lines or chunks of text strictly by character count (`body_budget`).
        *   Handles edge cases where a split occurs mid-code-block (preserving fence integrity).

### Return Contract
*   **Type:** `str`
*   **Content:** A multi-line Markdown string containing:
    1.  Telemetry JSON block.
    2.  List of source file contents.
*   **Guarantee:** The total length of the returned string is $\le$ `max_chars`.

## 3. Failure Modes & Invariants

### Critical Constraints
*   **Hard Character Limit**: The function *must* truncate or split content to fit `max_chars`. It does not raise an error if the codebase is too large; it sacrifices completeness for feasibility.
    *   *Risk*: Important logic in a single massive file might be truncated mid-stream if `body_budget` is tight.
*   **Encoding Assumption**: Relies on UTF-8 encoding. Binary files or files with BOM markers will cause read errors or corruption.

### Edge Cases
1.  **Empty Kernel Directory**: If no `.py` files exist, the output contains only telemetry and headers. The logic handles this gracefully (empty list of sections).
2.  **Single Oversized File**: If one file exceeds `body_budget`, it is split into multiple chunks.
    *   *Invariant Check*: The splitting logic attempts to preserve code block fences (` ```python` / ```` ``` ```). If a split occurs exactly at the start/end of a fence, care must be taken not to orphan syntax highlighting markers.
3.  **Path Normalization**: Uses `os.path.relpath` and replaces `\` with `/`. This ensures cross-platform compatibility for the snapshot regardless of the host OS (Windows vs. Linux).

### Invariants to Watch
*   **No External Mutations**: The function reads files but does not write to disk or mutate the database/graph state. It is purely observational.
*   **Deterministic Ordering**: `sorted(files)` ensures that running the function twice on the same codebase yields byte-identical output (assuming `inspect_self()` is deterministic).
*   **Memory Safety**: Reads files sequentially rather than loading the entire repo into memory, preventing OOM errors on large repositories.
