# `generate` (`src/kernel/experts/base_expert.py`)

# Design Note: `generate` in `src/kernel/experts/base_expert.py`

## 1. Purpose & First Principles
**Core Mission:** Execute deterministic, low-latency inference for expert agents by dynamically routing between **local MLX (Apple Silicon)** and **remote Ollama** backends based on hardware availability and model configuration.

**Architectural Rationale:**
*   **Hardware Agnosticism:** Decouples the agent logic from specific inference engines. It automatically detects if a local `mlx_lm` adapter exists (leveraging Apple's optimized stack) or falls back to Ollama.
*   **Adapter Resolution Strategy:** Implements a "fail-open" hierarchy for model identification:
    1.  Explicit `adapter_path` in profile + `Modelfile` parsing.
    2.  Heuristic inference from `model_name` (e.g., extracting base model from versioned names like `query_architect-v3`).
    3.  Fallback to standard baselines (`qwen3.5:9b` or `qwen2.5-coder:3b`) based on profile tags.
*   **Output Normalization:** Strips MLX-specific delimiters (`=========`) to ensure a clean string contract for the agent loop, regardless of the underlying engine.

## 2. Data & State Flow

### Inputs
*   `prompt` (str): The user or system input requiring generation.
*   `temperature` (float): Sampling parameter (default: `0.15` for high determinism).
*   `think` (bool): Flag to trigger Chain-of-Thought reasoning in Ollama.

### Execution Logic & Mutations
1.  **Profile Retrieval:** Fetches `self.get_profile()` to determine the active model strategy and adapter location.
2.  **Local Path Detection:**
    *   Checks if `adapter_path` exists and `mlx_lm` library is installed.
    *   **Graph Mutation (Implicit):** Reads `Modelfile` from the adapter directory to resolve the underlying HuggingFace base model ID if not explicitly mapped.
3.  **Backend Selection & Invocation:**
    *   **Branch A (Local MLX):** Spawns a subprocess via `subprocess.run`.
        *   Constructs `full_prompt` by prepending `system_prompt` if missing.
        *   Executes `python -m mlx_lm.generate` with fixed constraints (`max-tokens=512`).
    *   **Branch B (Remote Ollama):** *[Code truncated in source]* Initializes `OLLAMA_CLIENT.generate` with streaming enabled and timeout safeguards (`max_seconds=60.0`).

### Return Contract
*   **Type:** `str`
*   **Content:** The raw generated text, normalized to remove engine-specific artifacts (e.g., MLX delimiters).
*   **Failure State:** Returns empty string or raises exception if both backends fail (implied by lack of explicit error handling in the snippet, though `returncode != 0` is checked locally).

## 3. Failure Modes & Invariants

### Critical Edge Cases
1.  **Adapter Resolution Failure:** If `adapter_path` exists but lacks a valid `Modelfile` and the name heuristic fails, `base_hf` remains empty. The code currently skips the local execution block without raising an error, potentially leading to silent fallback or undefined behavior if the subsequent Ollama logic isn't triggered correctly.
2.  **Delimiter Parsing Fragility:** The MLX extraction relies on splitting by `==========`. If the model output contains this string naturally (rare but possible in code generation), the parsing logic (`parts[1]`) may truncate valid output or return incorrect segments if the delimiter count is odd.
3.  **Subprocess Isolation:** Running via `subprocess` captures stdout but does not explicitly handle non-zero exit codes beyond a basic check. If `mlx_lm.generate` crashes due to OOM or CUDA/MLX mismatch, the error message is lost unless `proc.stderr` is inspected (currently unused).
4.  **Prompt Injection via System Prompt:** The logic assumes `system_prompt` is static in the profile. If an attacker modifies the profile or if the prompt itself contains the system prefix, the concatenation logic (`f"{profile['system_prompt']}\n\n{prompt}"`) could result in duplicate instructions or malformed tokens.

### Invariants to Maintain
*   **Determinism:** `temperature=0.15` must be strictly enforced for expert consistency; any deviation breaks reproducibility.
*   **Token Budget:** Local execution is capped at 512 tokens. Long-context reasoning must rely on the Ollama path or external chunking strategies not visible in this snippet.
*   **Silent Failure Safety:** The function should never return a partial, truncated response without signaling an error state to the caller.
