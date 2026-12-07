# `export_training_jsonl` (`src/kernel/training/lora_trainer.py`)

# Design Note: `export_training_jsonl`

## 1. Purpose & First Principles
**Goal**: Bridge the gap between raw expert training data in PostgreSQL and MLX-compatible instruction tuning datasets.

**First Principles**:
*   **Data Hygiene**: Only export high-quality, verified samples (`is_active=True`, `cumulative_influence >= threshold`) to prevent model degradation from noisy or poisoned data.
*   **Curriculum Learning**: Order samples by `cumulative_influence DESC` to prioritize the most impactful examples during training.
*   **Standardization**: Convert relational DB rows into a unified, framework-agnostic JSONL chat format (`system/user/assistant`) required by the downstream LoRA trainer.

## 2. Data & State Flow

### Inputs
*   `expert_id`: Unique identifier for the MoE expert being trained.
*   `min_influence`: Float threshold to filter out low-confidence samples (default: `0.0`).
*   `min_samples`: Minimum count required to proceed (default: `4`).

### Execution Flow
1.  **Expert Validation**: Queries `moe_experts` table. Returns early if expert does not exist.
2.  **Sample Filtering & Ordering**: Queries `expert_training_samples`.
    *   Filters: Active status + Influence threshold.
    *   Sorts: High influence first, then creation time (curriculum order).
3.  **Volume Check**: Validates row count against `min_samples`. Returns detailed diagnostic if insufficient.
4.  **Directory Setup**: Creates `adapters/datasets/{expert_id}` if missing.
5.  **Transformation**: Maps DB rows to the standard chat format:
    ```python
    {
      "messages": [
        {"role": "system", "content": <system_prompt>},
        {"role": "user", "content": <prompt_text>},
        {"role": "assistant", "content": <target_text>}
      ]
    }
    ```
6.  **Splitting**: Applies an 85/15 split (train/valid) based on total record count.
7.  **Serialization**: Writes `train.jsonl` and `valid.jsonl`.

### Return Contract
*   **Success**: Implicitly returns `None` (files written to disk).
*   **Failure**: Returns a `dict` with:
    *   `status`: `"EXPERT_NOT_FOUND"` or `"INSUFFICIENT_SAMPLES"`.
    *   `expert_id`: The requested ID.
    *   `found`/`required`: Diagnostic counts (only on insufficient samples).
    *   `hint`: Actionable CLI guidance for remediation.

## 3. Failure Modes & Invariants

| Scenario | Behavior | Mitigation Strategy |
| :--- | :--- | :--- |
| **Expert Missing** | Returns `EXPERT_NOT_FOUND`. | Caller must handle this as a hard stop; no partial data export occurs. |
| **Low Data Volume** | Returns `INSUFFICIENT_SAMPLES` with specific deficit count. | Prevents training on sparse/noisy data. Suggests running `sample {id} | ...` to inject more verified examples. |
| **Influence Threshold** | Filters out samples below `min_influence`. | Ensures only statistically significant updates are used for LoRA adaptation. |
| **Split Imbalance** | If total records < 2, split logic caps at `split_idx = len(records) - 1`. | Guarantees at least one sample exists in the validation set if possible; prevents empty validation splits. |
| **Encoding Safety** | Uses `ensure_ascii=False` (implied by context). | Preserves Unicode characters in prompts/targets, critical for multilingual models. |

### Critical Invariants
*   **Atomicity**: The function is read-only regarding the DB but writes to the filesystem. No transaction rollback on write failure; if file writing fails, the caller must catch `IOError`.
*   **Determinism**: Given the same DB state and thresholds, the output order is deterministic due to explicit `ORDER BY`.
