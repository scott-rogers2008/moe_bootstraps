<!-- books/growing_your_own_ai/ch07_background_bkt_and_cognitive_tutor.md -->
# Chapter 7: Symmetric Bayesian Knowledge Tracing & The Gradual Incline

## 1. From Cliff-Face Interrogation to a Gradual Incline
In Chapters 1–6, you built a self-inspecting kernel capable of parsing its own AST, tracing sample influence with damped LiSSA, and compiling local LoRA adapters. Yet when a general-purpose LLM tries to act as a tutor without structured learner state or specialized pedagogical gears, it falls into two opposite traps:
* **The "Helpful Lecturer" Trap:** Giving away the answer on Turn 1 without checking whether you actually internalized the mechanism.
* **The "Cliff-Face Interrogator" Trap:** Throwing rigid riddles at you before you have an intuitive mental model or verified reference material to read.

True mutual growth requires building a **gradual incline**—separating intuitive analogies, external research discovery, architectural walkthroughs, and mastery checks across specialized experts while tracking both **your** learning and **the experts'** reliability with **Bayesian Knowledge Tracing (BKT)**.

## 2. The Pedagogical Roster & Confidence-Margin Clarification
Instead of overloading `TeacherExpert` with every educational role or hardcoding brittle `if/else` routing keywords in Python, your kernel combines specialized Level 1 experts with data-driven routing (`src/kernel/experts/orchestrator.py`):

| Specialist | Role on the Incline | Grounding & Execution |
| :--- | :--- | :--- |
| **`research_librarian`**<br>(`research_librarian.py`) | **Base Camp (External Discovery)** | Fetches external summaries and papers (Wikipedia, arXiv, Crossref), writes corroborated Markdown briefs to `references/<slug>.md`, and syncs FalkorDB. |
| **`feynman_simplifier`**<br>(`feynman_simplifier.py`) | **First Intuition (ELI5 / Analogy)** | Builds jargon-free everyday mental models (`think=False` for fast, non-circular responses) before introducing equations or code. |
| **`explainer_expert`**<br>(`explainer_expert.py`) | **Architecture & Mechanics** | Traverses `Code <-> Doc` bridges and module-namespaced notes (`docs/kernel_notes/<module>__<symbol>.md`) to explain implementation details. |
| **`teacher_expert`**<br>(`teacher_expert.py`) | **Calibration & Mastery Audit** | Runs active-recall `quiz` checks, logs cryptographic `AuditCertificate` nodes, and guides collaborative `study` sessions on weak frontier concepts. |

### Learning From Ambiguity Instead of Guessing
When `KernelOrchestrator.gate_select_expert()` evaluates a query, it blends `pgvector` centroid similarity with stored `orchestrator` routing exemplars in PostgreSQL 18. If the margin between the top two candidates is narrow (`top1 - top2 < 0.06`), the orchestrator pauses and asks a **quick clarification question** rather than making a wrong assumption. Your reply (`1`, `2`, or `3`) is automatically saved as a new `orchestrator` training sample—so similar questions route immediately on future turns with zero clarification latency.

## 3. Symmetric Bayesian Knowledge Tracing (Human + Machine)
Inside `KernelGoalMatrix` (`src/kernel/memory/goal_matrix.py`), the exact same four-parameter Bayesian update governs both sides of the partnership in FalkorDB (`universal_life_matrix`):

1. **Human Learner Model (`:Concept` Nodes):**
   * **Background Observation (`observe_concept_evidence()`):** Every `quiz` evaluation (`score >= 0.75` -> `p_transit = 0.25`) and every grounded conversational turn (`p_transit = 0.08`) silently updates posterior mastery `P(L)` across matching `:Concept` nodes.
   * **Global Frontier (`get_global_frontier()`):** Running `study` queries the graph for your lowest-mastery unlocked concept (`P(L) < 0.85` with all `[:PREREQUISITE_FOR]` parents mastered).
2. **Machine Skill Model (`:MicroExpert` -> `:ExpertSkill` Nodes):**
   * **Symmetric Telemetry (`update_expert_skill_bkt()`):** On every routed turn, `KernelOrchestrator` updates `orchestrator`'s `intent_routing` skill and the active specialist's `grounded_execution` skill based on `DeterministicVerifier` gates, citation grounding, and `route_feedback` corrections.
   * **Actionable Training Priorities (`format_expert_training_priorities()`):** Any expert skill whose posterior drops below `0.65` after `>= 3` attempts is flagged as `NEEDS_TRAINING` in `progress` and `inspect`, pointing you directly to the next `sample` + `train` cycle.

Given a binary observation (`demonstrated: true | false`), prior mastery \(P(L_t)\), slip \(P(S)\), guess \(P(G)\), and learning rate \(P(T)\):

\[P(L_t \mid \text{obs}_t) = \begin{cases} \dfrac{P(L_t)(1 - P(S))}{P(L_t)(1 - P(S)) + (1 - P(L_t))P(G)} & \text{if demonstrated} \\ \dfrac{P(L_t)P(S)}{P(L_t)P(S) + (1 - P(L_t))(1 - P(G))} & \text{if not demonstrated} \end{cases}\]

\[P(L_{t+1}) = P(L_t \mid \text{obs}_t) + \bigl(1 - P(L_t \mid \text{obs}_t)\bigr) P(T)\]

## 4. Epistemic Provenance & Anti-Self-Poisoning Guardrails
Treating "not in my local folder yet" as "untrue" wastes pretrained intuition—but promoting unverified LLM outputs straight into local memory causes self-reinforcing hallucination. Your kernel enforces a strict boundary between **ephemeral intuition** and **persistent truth**:

* **Ephemeral Parametric Tagging:** When `FeynmanSimplifierExpert` explains an established concept without a local file match, it tags the turn `parametric:<model>` so you know it came from pretrained weights—and **never** auto-saves its own output into `docs/` or `expert_training_samples`.
* **Multi-Source Corroboration (`ResearchLibrarianExpert`):** Permanent external knowledge enters `references/` only through `research <topic>`, which queries independent sources (Wikipedia, arXiv, Crossref), records source URLs, and indexes verified briefs into `document_rag_graph`.
* **Selective Thinking & Budget Guards (`BaseMicroExpert.generate()`):** Streams `qwen3.5:9b`'s reasoning trace live to `sys.stderr` with a token/time ceiling and `think=False` fallback for concise phrasing tasks, preventing circular thinking loops from stalling the CLI.

## 5. Chapter 7 Lab: Self-Documentation, Clarification Routing, and Symmetric BKT
1. **Batch-Document & Sync Your Kernel (`update_kernel_docs` & `sync`):**
   Save this chapter to `books/growing_your_own_ai/ch07_background_bkt_and_cognitive_tutor.md`, run the self-documentation updater, and sync your graph:
   ```bash
   PYTHONPATH=src python -m scripts.update_kernel_docs
   ```
   Confirm module-namespaced notes (`docs/kernel_notes/<module>__<symbol>.md`) are generated and bridged in FalkorDB.
2. **Test the Clarification Gate & Auto-Learned Routing:**
   Launch `KERNEL >` (`PYTHONPATH=src python -m kernel.experts.orchestrator`) and ask an open-ended question:
   ```text
   I'm not sure I understand how Bayesian Knowledge Tracing updates mastery.
   ```
   Select `Feynman Intuition & ELI5 Simplifier` when prompted, then ask the same question again to verify that `orchestrator` learned your preference and routes directly without clarifying.
3. **Corroborate External Knowledge (`research`):**
   ```text
   research Bayesian Knowledge Tracing
   ```
   Inspect the newly generated brief in `references/bayesian_knowledge_tracing.md` and verify it is indexed in `document_rag_graph`.
4. **Audit Both Halves of Symmetric BKT (`progress` & `inspect`):**
   Run `progress` and `inspect` to view your `:Concept` mastery probabilities alongside each expert's `:ExpertSkill` mastery (`grounded_execution` and `intent_routing`).
