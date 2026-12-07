# `verify_influence_math` (`src/kernel/verifier.py`)

# Design Note: `verify_influence_math`

## 1. Purpose & First Principles
**Core Mission:** Validate the numerical fidelity of the LiSSA (Linearized Influence) approximation within the influence estimation pipeline.

In high-dimensional optimization, computing the exact Hessian-vector product ($Hv$) is computationally prohibitive. The system relies on an approximate inverse-Hessian (`inv_hvp`) to estimate gradients via $g \approx -Hv$. This function acts as the **numerical ground truth validator** for that approximation.

*   **First Principle:** If the reconstructed gradient $(H + \lambda I)v$ deviates significantly from the observed test gradient ($g_{test}$), the influence scores derived from `inv_hvp` are unreliable.
*   **Architecture Role:** Serves as a safety gate before propagating influence metrics to downstream decision layers (e.g., model pruning, backdoor detection). It ensures the linearization assumption holds locally for the current batch of samples.

## 2. Data & State Flow

### Inputs
| Parameter | Type | Semantic Meaning |
| :--- | :--- | :--- |
| `Phi` | `np.ndarray` | Feature matrix (samples $\times$ features). Represents the linearized model space. |
| `g_test` | `np.ndarray` | Ground-truth gradient vector for a specific test sample. |
| `inv_hvp` | `np.ndarray` | Approximate inverse Hessian-vector product ($H^{-1}v$) computed by LiSSA. |
| `damping` | `float` | Regularization term ($\lambda$) added to the diagonal of $H$ for stability. Default: $0.01$. |

### Computation Logic (The "Why" behind the math)
The function reconstructs the expected gradient using the Sherman-Morrison/Woodbury logic implicit in LiSSA:
$$ \hat{g} = \frac{\Phi^T (\Phi \cdot \text{inv\_hvp})}{N} + \lambda \cdot \text{inv\_hvp} $$
*   **Term 1:** $\frac{\Phi^T (\Phi \cdot \text{inv\_hvp})}{N}$ approximates $H \cdot \text{inv\_hvp}$.
*   **Term 2:** $\lambda \cdot \text{inv\_hvp}$ applies the damping regularization.

### Return Contract
Returns a `dict` containing:
*   `passed` (`bool`): Boolean flag indicating if relative error < 0.05 (5%).
*   `score` (`float`): Confidence score $[0, 1]$, where $1$ is perfect reconstruction. Calculated as $1 - \text{rel\_error}$.
*   `relative_residual_error` (`float`): The raw normalized residual $\frac{\|\hat{g} - g_{test}\|}{\|g_{test}\| + \epsilon}$.

### State Mutations
*   **None.** This is a pure function with no side effects. It does not mutate `Phi`, `inv_hvp`, or any external database/graph state.

## 3. Failure Modes & Invariants

### Critical Edge Cases
1.  **Vanishing Gradient (`g_test` $\approx$ 0):**
    *   *Risk:* Division by zero in `rel_error`.
    *   *Mitigation:* The code explicitly adds `1e-12` to the denominator: `np.linalg.norm(g_test) + 1e-12`. This prevents NaNs but may inflate error scores if the true gradient is legitimately near-zero.
2.  **Numerical Instability in `Phi`:**
    *   *Risk:* If `Phi` columns are nearly collinear, $\Phi^T \Phi$ becomes ill-conditioned, causing `inv_hvp` to produce noisy results that fail the residual check even if the algorithm is correct.
    *   *Observation:* A consistent `passed=False` here suggests a fundamental breakdown in the LiSSA approximation quality for this specific data distribution, not necessarily a bug in `verify_influence_math`.

### Invariants & Constraints
*   **Dimensionality Match:** `Phi.shape[0]` must equal `len(g_test)` and `len(inv_hvp)`. Mismatched dimensions will raise a broadcasting error or produce nonsensical residuals.
*   **Threshold Rigidity:** The pass/fail threshold is hardcoded at **0.05 (5%)**.
    *   *Constraint:* This assumes the LiSSA approximation must be highly precise. In low-data regimes where gradients are noisy, this strict bound might trigger false negatives (rejecting valid approximations).
*   **Score Saturation:** The `score` is clamped to $[0.0, 1.0]$ via `max(0.0, ...)`. Errors exceeding 100% relative residual result in a score of 0.0.
