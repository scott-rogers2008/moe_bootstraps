# `update_expert_skill_bkt` (`src/kernel/memory/goal_matrix.py`)

# Design Note: `update_expert_skill_bkt`

## 1. Purpose & First Principles
This function implements a **Symmetric Bayesian Knowledge Tracing (BKT)** model to estimate the probability of mastery ($P(L)$) for individual "Micro-Experts" on specific operational skills.

*   **Core Problem**: We need to dynamically infer an agent's competence level based on binary observation data (demonstrated vs. failed) without explicit labels.
*   **Architectural Role**: It serves as the inference engine within the `GoalMatrix` kernel, converting raw interaction logs into a probabilistic state representation stored in the property graph. This enables downstream systems to make decisions based on confidence thresholds rather than binary success/failure.

## 2. Data & State Flow

### Inputs
*   `expert_id`: Unique identifier for the agent.
*   `skill_id`: The specific operational skill being evaluated.
*   `demonstrated`: Boolean observation ($O$).
    *   `True`: Agent succeeded (positive evidence).
    *   `False`: Agent failed (negative evidence).
*   **Hyperparameters**:
    *   $P_{transit}$ (0.15): Probability of transitioning from Unlearned to Learned given success.
    *   $P_{slip}$ (0.08): Probability of slipping from Learned to Unlearned.
    *   $P_{guess}$ (0.15): Probability of guessing correctly while Unlearned.

### Computation Logic
1.  **Normalization**: Sanitizes IDs (`strip`, `lower`) and constructs a composite unique key (`expert_id__skill_id`) for graph indexing.
2.  **Prior Retrieval**: Queries the property graph for existing mastery probability ($p_l$) and attempt count. Defaults to $0.35$ (neutral prior) if no record exists.
3.  **Bayesian Update**:
    *   Calculates posterior probability $P(L|O)$ using standard BKT equations:
        $$ P(L|O) = \frac{P(O|L)P(L)}{P(O|L)P(L) + P(O|\neg L)P(\neg L)} $$
    *   Applies a **ceiling clamp** (`min(0.999, ...)`) to prevent saturation at 1.0, ensuring the model remains sensitive to future negative evidence.
4.  **Status Classification**: Maps the posterior probability to a discrete state:
    *   `MASTERED`: $P \geq 0.85$
    *   `NEEDS_TRAINING`: $P < 0.65$ AND attempts $\geq 3$ (prevents premature labeling of struggling agents).
    *   `LEARNING`: Default state for intermediate probabilities.

### State Mutations (Graph)
Performs an atomic `MERGE` operation on the Neo4j-style graph:
*   Creates/Updates `MicroExpert` node.
*   Creates/Updates `ExpertSkill` node with composite ID.
*   Updates properties: `p_mastery`, `attempts`, `status`, `updated_at`.
*   Ensures relationship `[:HAS_SKILL]` exists between Expert and Skill.

### Return Contract
Returns a dictionary containing the audit trail:
```python
{
    "expert_id": str,
    "skill": str,
    "prior_mastery": float (4dp),
    "posterior_mastery": float (4dp),
    "status": str ("MASTERED" | "NEEDS_TRAINING" | "LEARNING"),
    "attempts": int
}
```

## 3. Failure Modes & Invariants

| Category | Constraint / Edge Case | Mitigation Strategy |
| :--- | :--- | :--- |
| **Numerical Stability** | Division by zero if denominator approaches 0. | Explicit check `if den > 0 else p_l` prevents runtime errors; clamping ensures non-zero denominators in practice. |
| **Probability Saturation** | Model converging to 1.0, making it impossible to unlearn a skill. | Hard cap at `0.999`. This preserves the ability for $P_{slip}$ to reduce mastery even after high confidence. |
| **Cold Start** | No prior data exists for an expert/skill pair. | Defaults to neutral prior ($0.35$) and zero attempts, ensuring the first observation drives the initial state. |
| **Premature Labeling** | Agent fails repeatedly but is labeled "LEARNING" indefinitely or incorrectly labeled "MASTERED". | `NEEDS_TRAINING` requires both low probability (<0.65) **and** sufficient attempts ($\geq 3$). This prevents labeling a struggling agent as needing training after only one failure, and ensures mastery requires sustained high performance. |
| **Data Integrity** | Inconsistent ID casing or whitespace causing graph misses. | Aggressive normalization (`strip().lower()`) on inputs and composite key generation ensures deterministic graph lookups regardless of input formatting. |
