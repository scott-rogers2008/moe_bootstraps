# `get_git_root` (`src/kernel/config.py`)

# Design Note: `get_git_root` (`src/kernel/config.py`)

## 1. Purpose & First Principles
**Core Mission**: Dynamically resolve the absolute path of the repository root to normalize configuration paths relative to the project structure.

**Architectural Rationale**:
*   **Environment Agnosticism**: Decouples application logic from hardcoded directory structures. The system assumes it operates within a Git-managed codebase; if not, it gracefully degrades to the current working directory.
*   **Path Normalization**: Ensures all subsequent path manipulations (e.g., locating assets, logs, or config files) start from a canonical anchor point (`/project-root`), preventing relative path drift across different execution contexts (local dev vs. CI).
*   **Fail-Safe Initialization**: Prioritizes stability over strict correctness. If Git metadata is unavailable, the system defaults to `start_path`, allowing non-repo environments to function without crashing.

## 2. Data & State Flow
*   **Input Contract**:
    *   `start_path` (str): Optional seed path (default: `.`, i.e., current working directory).
*   **Execution Logic**:
    1.  Invokes `git rev-parse --show-toplevel` via `subprocess` scoped to `start_path`.
    2.  Captures stdout as bytes, decodes UTF-8, and strips whitespace.
    3.  Converts the result to an absolute OS path using `os.path.abspath()`.
*   **Return Contract**:
    *   Returns a normalized absolute string representing the repository root.
    *   If Git detection fails, returns the absolute version of `start_path`.
*   **State Mutations**: None. This is a pure read-only operation with no side effects or database/graph interactions.

## 3. Failure Modes & Invariants
| Scenario | Behavior | Architectural Implication |
| :--- | :--- | :--- |
| **Not in Git Repo** | Returns `os.path.abspath(start_path)` | System assumes current dir is root; config paths resolve locally. |
| **Nested Execution** | Called from a subdirectory | Correctly traverses up to find the actual top-level root. |
| **Git Binary Missing** | Caught by `FileNotFoundError` | Returns `start_path`; system operates in "bare" mode. |
| **Permission Denied** | Caught by `OSError` | Returns `start_path`; assumes local ownership of current dir. |
| **Invalid Path** | Caught by `CalledProcessError` | Returns `start_path`; prevents propagation of invalid path errors. |

**Critical Invariants**:
*   **Idempotency**: Calling this function multiple times with the same input yields identical results.
*   **Safety**: Never raises uncaught exceptions; always returns a valid string path.
*   **Scope Limitation**: The resolution is strictly bounded by the `start_path` provided; it does not traverse parent directories beyond the scope of the initial search context unless `start_path` itself is relative to a higher root.
