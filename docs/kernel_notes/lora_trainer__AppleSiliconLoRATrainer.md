# `AppleSiliconLoRATrainer` (`src/kernel/training/lora_trainer.py`)

# `AppleSiliconLoRATrainer` Design Note

## 1. Purpose & First Principles
**Core Mission**: Bridge the gap between raw Mixture-of-Experts (MoE) attribution data and MLX-compatible training pipelines for Apple Silicon hardware.

**First Principles**:
*   **Attribution-Guided Growth**: Unlike random sampling, this trainer strictly filters samples based on `cumulative_influence`. It assumes that high-influence samples represent the true "expert growth" signal (Level 0 → Level 1+), while low-influence or noisy data is discarded.
*   **Hardware Optimization**: By exporting to a specific format (`train.jsonl`/`valid.jsonl`) compatible with MLX, it enables efficient on-device training without intermediate serialization overheads.
*   **Safety via Filtering**: The `is_active = TRUE` and `min_influence` constraints act as a poison-pill filter, ensuring only verified, high-signal interactions are used to update expert weights.

## 2. Data & State Flow

### Inputs
*   **`expert_id`**: Unique identifier for the target MoE expert.
*   **`pg_store` / `gs_store`**: Dependency injection of Postgres (stateful) and Graph stores.
*   **Thresholds**: `min_influence` (float) and `min_samples` (int).

### Execution Pipeline
1.  **Expert Validation**: Queries `moe_experts` to fetch metadata (`model_name`, `system_prompt`). Returns early if expert does not exist.
2.  **Signal Filtering**: Executes a SQL query on `expert_training_samples`:
    *   Filters by `expert_id`.
    *   Enforces `is_active = TRUE` (logical deletion/safety).
    *   Enforces `cumulative_influence >= min_influence` (signal-to-noise ratio).
    *   Orders by influence (descending) then creation time.
3.  **Volume Check**: Validates row count against `min_samples`. If insufficient, returns a structured error with actionable hints.
4.  **Dataset Construction**:
    *   Iterates over filtered rows to construct MLX-compatible chat records: `[system, user, assistant]`.
5.  **Splitting Strategy**:
    *   Calculates `split_idx` at the 85th percentile (`0.85`).
    *   Ensures a minimum validation set exists (clamps index to `len - 1`).
    *   Splits into `train_records` and `valid_records`.

### Return Contract
*   **Success**: Returns a dictionary containing the split datasets (implicitly or explicitly in full implementation).
*   **Failure Modes**:
    *   `EXPERT_NOT_FOUND`: Expert ID invalid.
    *   `INSUFFICIENT_SAMPLES`: Data volume below threshold, including specific count of missing samples and CLI hints.

## 3. Failure Modes & Invariants

| Category | Condition | Consequence | Mitigation |
| :--- | :--- | :--- | : |
| **Data Integrity** | `cumulative_influence` is negative or near-zero. | Model learns noise rather than signal. | Hard filter `>= min_influence`. |
| **Safety** | `is_active = FALSE`. | Training on deprecated or poisoned samples. | Hard filter `= TRUE`. |
| **Convergence** | `len(rows) < min_samples` (default 4). | Pipeline halts; no training data generated. | Returns explicit error with remediation hint (`sample {id}`). |
| **Edge Case** | Total samples = 1 or 2. | Validation set becomes empty or invalid. | `split_idx` clamping logic ensures `valid_records` is never empty if possible, but may result in tiny validation sets. |
| **State Consistency** | Concurrent updates to `expert_training_samples`. | Race condition on influence calculation. | Relies on DB transaction isolation; assumes atomic writes to `cumulative_influence`. |

### Architectural Constraints
*   **Database Dependency**: Strictly coupled to the schema of `moe_experts` and `expert_training_samples`. Any schema drift breaks this module.
*   **Format Rigidity**: Output is hardcoded to MLX chat format (`messages` list with specific roles). Changing the downstream trainer requires modifying this structuring logic.
