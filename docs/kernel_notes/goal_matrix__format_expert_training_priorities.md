# `format_expert_training_priorities` (`src/kernel/memory/goal_matrix.py`)

# `format_expert_training_priorities` Design Note

## 1. Purpose & First Principles
This function serves as the **orchestration interface** between the Bayesian Knowledge Tracing (BKT) inference engine and the human-in-the-loop training loop. 

*   **Core Principle**: In an iterative RLHF/SFT pipeline, not all experts require equal attention. Resources must be allocated to skills where the probability of mastery ($P_{mastery}$) is insufficient despite observed attempts.
*   **Architectural Role**: It translates raw probabilistic state (BKT outputs) into a deterministic, actionable command list for the operator. It bridges the gap between *diagnosis* (what is broken?) and *prescription* (how to fix it?).

## 2. Data & State Flow
### Inputs
*   **Internal State**: Relies on `self.fetch_expert_bkt_report()`, which aggregates latent state from the underlying BKT model or graph database representing expert-skill interactions.

### Processing Logic
1.  **Guard Clause**: Checks for empty skill sets (cold start scenario). Returns a static "No data" message if no turns have been observed.
2.  **Status Classification**: Iterates through the `skills` list and classifies each entry into three states:
    *   `MASTERED`: ✅ (High confidence, no action needed).
    *   `NEEDS_TRAINING`: ⚠️ (Low mastery probability; triggers specific remediation hints).
    *   Default/Other: 📈 (Monitoring state).
3.  **Action Injection**: For items flagged as `NEEDS_TRAINING`, it dynamically injects a command hint containing the specific `expert_id` to be curated and trained.

### Return Contract
*   **Type**: `str`
*   **Format**: Markdown list (`-`) suitable for immediate rendering in LLM chat interfaces or documentation dashboards.
*   **Payload**: Each line contains:
    *   Visual status indicator (Badge).
    *   Expert ID and Skill Name.
    *   Quantitative metrics ($P_{mastery}$ %, Attempts count, Status string).
    *   Conditional imperative command (only if training is required).

## 3. Failure Modes & Invariants
| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Cold Start** | `fetch_expert_bkt_report()` returns `None` or empty list. | Returns early with a clear "No expert turns observed" message to prevent hallucinated training commands. |
| **Ambiguity** | Status is neither `MASTERED` nor `NEEDS_TRAINING`. | Defaults to the 📈 badge, ensuring the system remains stable even if BKT returns unexpected states (e.g., `LEARNING`). |
| **Precision Loss** | Floating point formatting of $P_{mastery}$. | Uses `.1f` format specifier to ensure consistent readability without over-specifying precision. |
| **Command Safety** | Injection of `expert_id` into command strings. | The ID is treated as a literal string within f-strings; assumes upstream validation that IDs are safe alphanumeric tokens. |

### Architectural Note
This function is **read-only** regarding the system state. It does not mutate the database or trigger training jobs directly; it solely prepares the *intent* for the next human or automated agent step.
