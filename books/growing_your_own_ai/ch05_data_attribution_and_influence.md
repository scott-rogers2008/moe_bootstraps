<!-- books/growing_your_own_ai/ch05_data_attribution_and_influence.md -->
# Chapter 5: Data Attribution & Influence Functions

## 1. Why Blind Fine-Tuning Breaks Small Models
When you collect hundreds of raw conversation logs and fine-tune a 3B or 9B model on all of them indiscriminately, noisy, contradictory, or overly pedantic examples quickly degrade accuracy.

Instead of treating all training data as equal, your kernel asks a causal question after every turn: **which specific training samples made this prediction better, and which ones made it worse?**

## 2. How `GrowthAttributionExpert` Measures Causal Influence
`GrowthAttributionExpert` (`src/kernel/experts/growth_expert.py`) combines two complementary influence estimators over `1024`-dimensional `bge-m3` embeddings stored in PostgreSQL 18 (`expert_training_samples`):

1. **Damped LiSSA Inverse-Hessian-Vector Product (`compute_attribution()`):**
   Approximates the local curvature matrix $H \approx \frac{1}{n} \Phi^\top \Phi + \lambda I$ (with damping $\lambda = 0.05$) and iteratively solves $(H + \lambda I) v = g_{\text{test}}$ via Neumann-series recursion:
   $$v_t = \alpha g_{\text{test}} + (I - \alpha H) v_{t-1}$$
   Before trusting $v_t$, `DeterministicVerifier.verify_influence_math()` checks that $\|(H + \lambda I)v_t - g_{\text{test}}\|_2 / \|g_{\text{test}}\|_2 \le 0.05$. Each sample's influence score is then:
   $$\mathcal{I}(z_i, z_{\text{test}}) = - \text{reward} \cdot (g_i^\top v_t)$$
2. **TracIn First-Order Gradient Dot-Product:**
   Computes the direct inner product $g_{\text{test}}^\top g_i$ across checkpoints to cross-check directional alignment without curvature scaling.
3. **Automatic Poison Pruning:**
   Every trace is logged to `attribution_traces` in PostgreSQL 18, and each sample's `cumulative_influence` is updated. If a sample's cumulative influence drops below `-0.5` after at least `3` evaluations, `is_active` is automatically set to `FALSE` so toxic or noisy examples are excluded from future LoRA training runs.

## 3. Replacing Hardcoded Routing Rules with Learned Geometry (`update_routing_centroid`)
In Chapter 0, we noted that the Level 0 orchestrator starts with minimal keyword heuristics as temporary training wheels. When you correct a route with `route_feedback <correct_expert_id>`:
1. The query and target expert ID are logged into `expert_training_samples` under `orchestrator`.
2. `update_routing_centroid()` shifts `correct_expert_id`'s `routing_centroid` (`vector(1024)`) toward the query embedding via L2-normalized Exponential Moving Average (EMA):
   $$c_{\text{new}} = \frac{(1 - \eta) c_{\text{old}} + \eta q}{\|(1 - \eta) c_{\text{old}} + \eta q\|_2}$$
3. `compute_attribution()` runs on `orchestrator` so you can see which past routing examples drove the gate's decision.

## 4. Chapter 5 Lab: Your First Co-Evolution & Attribution Run
1. **Sync `references/plutarch_de_auditu.md` & Check Cold Baseline:**
   Launch `KERNEL >`, run `sync`, and run `inspect` to confirm `orchestrator` and `teacher_expert` start with `training_samples: 0`.
2. **Test & Teach the Routing Gate (`route_feedback`):**
   * Ask: `Compare PostgresKernelStore and GraphKernelStore`
   * Note which expert the gate selects initially, then run:
     `route_feedback explainer_expert`
   * Re-ask `Compare PostgresKernelStore and GraphKernelStore` and observe the higher gate score from the updated `pgvector` routing centroid.
3. **Curate a Domain Grading Exemplar (`sample`):**
   Record a nuanced grading rubric example under `teacher_expert`:
   `sample teacher_expert | Grade valid CI validation context on _clean_text | Award full credit (0.95) when core SNR principles and failure modes are accurate and extra domain context is consistent.`
4. **Inspect Internal Growth:**
   Run `inspect` and verify `training_samples`, `version`, and `net_influence` have incremented directly inside PostgreSQL 18 and FalkorDB.
