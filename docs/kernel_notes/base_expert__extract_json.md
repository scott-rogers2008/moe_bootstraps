# `extract_json` (`src/kernel/experts/base_expert.py`)

# Design Note: `extract_json` (`src/kernel/experts/base_expert.py`)

## 1. Purpose & First Principles
**Core Mission:** Robustly deserialize unstructured LLM output into structured Python dictionaries for downstream kernel execution.

In an agentic architecture, experts generate responses that may be wrapped in Markdown code blocks (preferred by models) or raw text. The system requires a deterministic, fault-tolerant extraction layer to normalize this variance before passing data to the execution engine. This function embodies the principle of **"Graceful Degradation over Failure"**: it attempts strict parsing first, then progressively relaxes constraints (removing newlines) if initial attempts fail, ultimately returning an empty dict rather than crashing the agent loop.

## 2. Data & State Flow
*   **Input Contract:** `raw_text` (str). Expected to contain JSON-like structures, potentially nested within Markdown fences or containing arbitrary whitespace.
*   **Processing Logic:**
    1.  **Empty Guard:** Returns `{}` immediately if input is falsy.
    2.  **Primary Extraction:** Attempts Regex match for standard Markdown JSON blocks (` ```json ... ``` `). Captures the inner content.
    3.  **Fallback Extraction:** If no Markdown block exists, attempts a loose regex match for any balanced braces (`{...}`).
    4.  **Normalization & Parsing:**
        *   Strips whitespace from candidate.
        *   Attempts strict `json.loads`.
        *   On failure, normalizes line breaks to spaces (handling multi-line formatting issues) and retries `json.loads`.
*   **Return Contract:** `dict` (Python dictionary).
    *   **Success:** Parsed JSON object.
    *   **Failure:** Empty dict `{}`.

## 3. Failure Modes & Invariants
| Scenario | Behavior | Risk Assessment |
| :--- | :--- | :--- |
| **Empty Input** | Returns `{}` | Safe; prevents downstream null pointer errors. |
| **No JSON Found** | Returns `{}` | **Critical:** Indicates model hallucination or format drift. Downstream logic must handle empty state as "no action." |
| **Malformed Braces** | Returns `{}` | Regex `(\{.*\})` is greedy and non-balanced. If input has `{...}...}`, it captures the whole string, causing `JSONDecodeError`. The newline replacement often fails here too. |
| **Nested Code Blocks** | Captures innermost match | If multiple blocks exist, the regex captures the last one (due to `re.search` behavior on the full string). May result in partial data loss if the model outputs multiple snippets. |
| **Non-JSON Objects** | Returns `{}` | If the extracted text is not valid JSON (e.g., plain prose), it returns empty dict. |

### Architectural Warning
The regex approach `(\{.*\})` is **not robust against deeply nested or malformed JSON**. It assumes a single top-level object. If the LLM outputs invalid JSON with unbalanced braces, this function silently fails to the empty dict state. This is acceptable for "best-effort" extraction but requires explicit handling in the caller if valid data is expected with high probability.
