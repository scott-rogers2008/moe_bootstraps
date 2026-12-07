# `update_concept_bkt` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `update_concept_bkt`

## 1. Purpose & First Principles
This function implements the core inference engine for the **Bayesian Knowledge Tracing (BKT)** model within the system's memory graph. Its primary purpose is to deterministically update a learner's estimated mastery probability for a specific concept based on binary observation data (demonstrated vs. not demonstrated).

**Architectural Rationale:**
*   **Probabilistic State Estimation**: Unlike simple threshold counters, BKT models the latent state of knowledge ($p_{mastery}$) as a continuous probability distribution that evolves over time. This allows the system to handle uncertainty gracefully (e.g., distinguishing between "never tried" and "tried but failed").
*   **Graph-First Data Model**: The function leverages the property graph schema (`Concept` nodes) to store state directly in the database, ensuring ACID compliance for learner progress while avoiding redundant application-layer caching.
*   **Deterministic Convergence**: By applying fixed transition probabilities ($p_{transit}, p_{slip}, p_{guess}$), the system guarantees that repeated observations will monotonically converge toward a stable mastery estimate, enabling reliable long-term skill tracking.

## 2. Data & State Flow

### Inputs
*   `concept_id`: Unique identifier for the target concept node.
*   `demonstrated`: Boolean flag indicating the outcome of the current interaction (True = success, False = failure).
*   Hyperparameters: Fixed priors for transition ($p_{transit}$), slip ($p_{slip}$), and guess ($p_{guess}$).

### Execution Logic
1.  **Retrieval**: Queries the graph for the `Concept` node to fetch current prior mastery ($p_l$) and attempt count. Returns early if the concept does not exist.
2.  **Inference (The BKT Equation)**:
    *   Calculates the posterior probability given the observation ($p_{given\_obs}$) using Bayes' theorem logic specific to the BKT model.
        *   If `demonstrated`: $P(M|D) = \frac{P(D|M)P(M)}{P(D|M)P(M) + P(D|\neg M)P(\neg M)}$
    *   Applies the **transition probability** ($p_{transit}$): The new estimate assumes a chance of moving closer to mastery regardless of the immediate observation, modeling learning as a stochastic process.
        *   $p_{next} = p_{given\_obs} + (1 - p_{given\_obs}) \times p_{transit}$
3.  **Status Classification**: Maps the continuous probability to a discrete state:
    *   $\geq 0.85$: `MASTERED`
    *   $< 0.85$: `LEARNING`
4.  **Persistence**: Executes a Cypher update to mutate the graph node, updating $p_{mastery}$, attempt count, status, and timestamp. Includes a safety cap (`min(0.999)`) to prevent floating-point saturation.

### Return Contract
Returns a dictionary containing:
*   `concept_id`: The identifier processed.
*   `prior_mastery`: The $p_l$ value before update (4 decimal precision).
*   `posterior_mastery`: The calculated $p_{next}$ value (4 decimal precision).
*   `status`: The resulting discrete state (`MASTERED` or `LEARNING`).
*   `attempts`: The incremented attempt count.

## 3. Failure Modes & Invariants

| Category | Condition | Impact / Mitigation |
| :--- | :--- | :--- |
| **Existence** | Concept ID not found in graph. | Returns `{"status": "NOT_FOUND", ...}` immediately. No mutation occurs. Caller must handle this as a "new concept" initialization trigger. |
| **Numerical Stability** | Denominator ($den$) approaches zero during posterior calculation. | Explicit guard: `if den > 0 else p_l`. Prevents division by zero; defaults to prior if observation likelihood is negligible. |
| **Probability Saturation** | Calculated $p_{next}$ exceeds valid probability bounds due to accumulation of $p_{transit}$. | Hard cap applied: `min(0.999, ...)`. Ensures the value never reaches exactly 1.0, preserving the system's ability to detect future slips or regressions. |
| **Precision Drift** | Repeated updates causing floating-point accumulation errors over thousands of calls. | Rounding to 4 decimal places (`round(..., 4)`) before both calculation (implicitly via return) and persistence. Keeps state clean and reproducible. |
| **Concurrency** | Multiple threads updating the same concept simultaneously. | Relies on Neo4j's transactional isolation. If race conditions occur in a high-throughput environment, the final state reflects the last committed write; no explicit locking logic is present here. |

### Architectural Constraints
*   **Immutability of Priors**: The hyperparameters ($p_{transit}, p_{slip}, p_{guess}$) are hardcoded. Changing these requires code modification, not configuration injection. This ensures deterministic behavior but reduces flexibility for domain-specific tuning without refactoring.
*   **Graph Dependency**: The function is strictly coupled to the property graph schema (`:Concept`, `p_mastery`, `attempts`). Schema changes (e.g., renaming attributes) will break this logic immediately.
