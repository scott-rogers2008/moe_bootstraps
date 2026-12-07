# `train_expert_lora` (`src/kernel/training/lora_trainer.py`)

# `train_expert_lora` Design Note

## 1. Purpose & First Principles
**Goal:** Automate the creation of specialized, low-latency expert models for a Retrieval-Augmented Generation (RAG) system using **LoRA (Low-Rank Adaptation)**.

**Architectural Rationale:**
*   **Efficiency over Full Fine-Tuning:** Instead of retraining the entire base model (prohibitively expensive), we freeze the backbone and train only low-rank projection layers (`lora_layers`). This allows rapid iteration on specific "high-influence" samples.
*   **Hardware Abstraction:** Leverages Apple Silicon's `mlx_lm` stack to compile optimized `.safetensors` weights natively, avoiding CUDA dependencies for Mac-based inference nodes.
*   **Self-Contained Artifacts:** The function produces a versioned Ollama model (`ADAPTER`) and a `Modelfile`, ensuring the trained artifact is immediately deployable without manual weight merging or configuration updates.

## 2. Data & State Flow

### Inputs
*   `expert_id`: Unique identifier for the specific domain/expertise being trained.
*   `iters`, `batch_size`, `lora_layers`: Hyperparameters controlling training depth and capacity.
*   `min_samples`: Threshold to ensure sufficient data density before training.
*   `hf_model_override`: Optional override for the underlying HuggingFace model architecture.

### Execution Pipeline
1.  **Data Preparation**: Calls `export_training_jsonl` to filter and serialize high-influence samples into a local directory (`data_dir`).
2.  **Environment Check**: Verifies `mlx_lm` availability (Apple Silicon specific). If missing, returns an actionable install command.
3.  **Model Resolution**: Maps the internal Ollama base model name to its corresponding HuggingFace repository ID required by `mlx_lm`.
4.  **Training Execution**: Spawns a subprocess invoking `python -m mlx_lm.lora` with:
    *   Source: `hf_model`
    *   Data: Local JSONL export
    *   Output: Versioned adapter directory (`adapters/{expert_id}_v{next_ver}`)
5.  **Registry Update**: Upon success, generates a `Modelfile` containing `FROM <base>` and `ADAPTER <path>`, enabling immediate `ollama create` execution.

### Return Contract
Returns a `dict` representing the final state:
*   **Success**: Implicitly returns `None` (or empty dict in full context) if training succeeds; the side effect is the creation of the adapter and Modelfile.
*   **Failure States**:
    *   `"EXPORT_FAILED"` / `"UNKNOWN_BASE_MODEL"`: Data or mapping issues.
    *   `"MLX_LM_NOT_INSTALLED"`: Missing dependency with remediation command.
    *   `"TRAINING_FAILED"`: Subprocess error with truncated stderr (last 15 lines).

## 3. Failure Modes & Invariants

| Failure Mode | Trigger Condition | Consequence | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **Hardware Mismatch** | Running on non-Apple Silicon without `mlx_lm`. | Training cannot compile weights. | Explicit check via `importlib.util.find_spec`; returns clear install command. |
| **Model Mapping Gap** | Ollama base model has no corresponding HuggingFace repo in `MLX_BASE_MODEL_MAP`. | `mlx_lm` fails to locate source weights. | Returns `"UNKNOWN_BASE_MODEL"` with a hint to provide `hf_model_override`. |
| **Data Insufficiency** | Export yields fewer samples than `min_samples`. | Model may overfit or fail to converge. | Early exit after export; prevents wasted compute on noisy/tiny datasets. |
| **Training Divergence** | `mlx_lm.lora` returns non-zero exit code. | Weights are corrupted or training crashed. | Captures stderr tail for debugging; halts pipeline to prevent bad model deployment. |

### Critical Invariants
1.  **Versioning Consistency**: The adapter directory name (`{expert_id}_v{next_ver}`) must strictly match the version incremented in `export["current_version"] + 1`. This ensures Ollama tags are predictable and non-overwriting.
2.  **Artifact Isolation**: Trained adapters live in `adapters/`, distinct from the base model repo, ensuring the main codebase remains immutable while allowing multiple versions of experts to coexist.
3.  **Dependency Decoupling**: The function assumes the training environment matches the target inference environment (Apple Silicon). It does not attempt cross-architecture compilation.
