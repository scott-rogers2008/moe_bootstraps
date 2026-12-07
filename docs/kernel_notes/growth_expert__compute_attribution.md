# `compute_attribution` (`src/kernel/experts/growth_expert.py`)

# Design Note: `compute_attribution` (`src/kernel/experts/growth_expert.py`)

## 1. Purpose & First Principles
This function implements the core causal inference engine for the **Growth Expert** system, quantifying how much a specific training sample ($z_{train}$) influenced a test outcome ($z_{test}$).

*   **The Problem**: In reinforcement learning from human feedback (RLHF), we need to attribute credit/debt to specific training interactions to prune ineffective data or boost high-impact samples.
*   **The Solution**: We compute two complementary metrics based on the **Koh & Liang Influence Function** framework:
    1.  **LiSSA Score**: A second-order approximation ($I_{2nd}$) using a damped Hessian inverse via fixed-point iteration. This captures curvature and provides robustness against outliers compared to first-order methods.
    2.  **TracIn Score**: A first-order approximation ($I_{1st}$), equivalent to the dot product of gradients.
*   **Architectural Role**: It bridges the gap between raw vector embeddings (state) and actionable metadata (attribution traces), enabling downstream pruning or weighting strategies in the expert training loop.

## 2. Data & State Flow

### Inputs
*   `turn_id`, `expert_id`: Contextual identifiers for the specific agent iteration.
*   `test_prompt`, `test_output`: The query and response to be evaluated.
*   `reward_signal`: Scalar reward associated with the test output (default 1.0).
*   `damping`, `alpha`, `lissa_steps`: Hyperparameters controlling LiSSA convergence stability and step count.

### Processing Pipeline
1.  **Retrieval**: Fetches active training samples (`expert_training_samples`) for the given expert from PostgreSQL.
2.  **Vectorization**:
    *   Constructs a test embedding ($g_{test}$) by concatenating prompt/target text, normalizing it, and scaling by negative reward.
    *   Loads pre-computed embeddings ($\phi$) for all retrieved training samples from the DB JSON column, normalizing them to unit length.
3.  **LiSSA Iteration**:
    *   Constructs matrix $\Phi$ (stack of training vectors).
    *   Executes fixed-point iteration: $v \leftarrow \alpha g_{test} + (v - \alpha (\Phi^T(\Phi v) / n + \lambda v))$.
    *   This approximates the solution to $(H + \lambda I)^{-1} g_{train}$ without explicit matrix inversion.
4.  **Verification**: Calls `self.verifier.verify_influence_math` to ensure numerical stability and mathematical consistency of the computed influence vector $v$.
5.  **Attribution Calculation**:
    *   Computes LiSSA influence: $-\langle v, g_{train} \rangle$.
    *   Computes TracIn influence: $-\langle g_{test}, g_{train} \rangle$.
6.  **Persistence**: Inserts results into `attribution_traces` table via a transactional block.

### Return Contract
Returns a dictionary containing:
*   `status`: `"NO_SAMPLES"` if retrieval fails, otherwise implied success.
*   `expert_id`: Echo of input ID.
*   `attributions`: List of computed influence scores (LiSSA and TracIn) per sample.

## 3. Failure Modes & Invariants

| Category | Condition | Impact / Mitigation |
| :--- | :--- | :--- |
| **Data Sparsity** | No active samples found for `expert_id`. | Returns early with `"NO_SAMPLES"`. Prevents downstream crashes on empty experts. |
| **Numerical Instability** | Embedding norms approach zero or Hessian eigenvalues are near-zero. | Normalization (`/ norm + 1e-12`) and `damping` parameter prevent division by zero and ensure LiSSA convergence. |
| **Convergence Failure** | LiSSA iterations fail to stabilize within `lissa_steps`. | The verifier (`verify_influence_math`) acts as a gatekeeper; if math checks fail, the attribution is likely invalid. |
| **Dimension Mismatch** | Test vector dimension $\neq$ Training sample dimensions. | Will raise a `ValueError` during `np.dot` or `vstack`; requires strict schema enforcement on embedding generation. |
| **Transaction Integrity** | DB write fails mid-calculation. | Wrapped in `with self.pg.engine.begin()`, ensuring atomicity: either all attributions are recorded or none are. |

### Key Invariants
1.  **Normalization**: All vectors ($g_{test}$, $\phi$) must be unit-normalized before dot products to ensure scores represent cosine-like similarity scaled by magnitude.
2.  **Sign Consistency**: Influence is defined as negative dot products (`-np.dot`), aligning with the standard definition where positive influence implies the training sample pushes the model *toward* the test reward.
3.  **Sample Count Safety**: Matrix operations use `max(n_samples, 1)` to avoid division by zero if a single sample is retrieved.
