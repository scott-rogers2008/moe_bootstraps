# `export_docs_snapshot` (`src/kernel/experts/orchestrator.py`)

# Design Note: `export_docs_snapshot`

## 1. Purpose & First Principles
**Core Mission:** Decouple documentation consumption from the filesystem hierarchy to enable portable, version-controlled knowledge transfer.

In a distributed AI system where experts (agents) consume context via RAG or direct file access, maintaining a monolithic, dynamically generated view of all documentation is inefficient for:
*   **Human Review:** Diffing changes across versions requires a stable baseline.
*   **Backup/Portability:** Moving the entire `books/` and `docs/guides/` tree to a new repo or container breaks relative path assumptions if not flattened.
*   **Context Injection:** Providing a single, ordered artifact to an orchestrator ensures deterministic context loading without recursive directory traversal logic inside the agent loop.

**Architectural Principle:** *Flatten for Portability.* Transform a hierarchical file system into a linear, timestamped sequence of strings. This creates a "source of truth" snapshot that is immune to local folder restructuring while preserving logical ordering.

## 2. Data & State Flow

### Inputs
*   `folders` (`tuple[str, ...]`): Default tuple `("books", "docs/guides")`. Defines the source directories relative to `REPO_ROOT`.

### Processing Pipeline
1.  **Discovery**: Iterates through specified folders using `os.walk`. Filters strictly for `.md` extensions.
2.  **Normalization**:
    *   Converts absolute paths to relative paths (`rel_path`) anchored at `REPO_ROOT`.
    *   Sorts files alphabetically within directories to ensure deterministic ordering.
3.  **Aggregation**: Reads file contents into a list of tuples: `(relative_path, raw_content)`.
4.  **Structuring**: Constructs the output document with three distinct sections:
    *   **Header**: Metadata (timestamp, file count).
    *   **TOC**: A markdown list of relative paths for navigation.
    *   **Body**: Concatenated content blocks separated by `<!-- === FILE: ... === -->` delimiters to maintain source attribution within the snapshot.

### State Mutations
*   **File System Write**: Creates `exports/docs_guides_snapshot.md` inside `REPO_ROOT/exports`.
    *   *Side Effect:* Ensures `exports/` directory exists (`os.makedirs(..., exist_ok=True)`).

### Return Contract
*   **Type:** `str`
*   **Content:** A formatted summary string containing the output file path and a list of included relative paths.
*   **Failure State:** Returns a warning string if no Markdown files are discovered (no exception raised).

## 3. Failure Modes & Invariants

| Category | Scenario | Behavior / Constraint |
| :--- | :--- | :--- |
| **Missing Sources** | Specified folder does not exist or is empty. | Gracefully skips missing folders; returns warning if *all* sources yield no `.md` files. No crash. |
| **Encoding Issues** | Source file contains non-UTF8 characters. | Fails silently on read (Python default `utf-8`). *Risk:* Data loss/corruption in snapshot. |
| **Path Ambiguity** | File exists in multiple source folders with same relative name. | Overwrites previous entry in `collected` list due to dict-like behavior of later appends if keys were unique, but here it's a list. **Invariant:** Assumes unique relative paths within the union of source folders. If duplicate paths exist, the last read wins. |
| **Performance** | Massive number of small files (e.g., thousands of snippets). | `os.walk` + full content read into memory. *Constraint:* Suitable for doc sites/books; may require streaming if file count exceeds RAM limits. |
| **Ordering Stability** | Non-deterministic sort order. | Enforced via `sorted(files)` before reading. Guarantees reproducible snapshots across runs. |

### Critical Invariant
> **Determinism:** The output snapshot must be byte-for-byte identical given the same filesystem state and input folder tuple, regardless of execution time or machine. This is achieved by sorting files alphabetically before aggregation.
