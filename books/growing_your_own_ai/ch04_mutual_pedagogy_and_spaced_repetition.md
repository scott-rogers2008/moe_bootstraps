<!-- books/growing_your_own_ai/ch04_mutual_pedagogy_and_spaced_repetition.md -->
# Chapter 4: Mutual Pedagogy & Spaced Repetition

## 1. Why the Human Must Grow Alongside the Model
If an AI assistant answers every question for you while you passively copy-paste the output, the system's retrieval index might grow—but your own mental model stays flat. Returning to Plutarch's warning in *De auditu* (Chapter 0), real learning happens only when discourse kindles independent thought.

In your Level 0 kernel, **growth is symmetrical**:
* **You teach the system** by authoring design notes, curating training samples, and correcting routing decisions.
* **The system teaches you** by organizing your learning goals (`KernelGoalMatrix`), quizzing your recall strictly against your verified files (`TeacherExpert`), and recording tamper-evident proof of your mastery (`AuditCertificate`).

## 2. Structuring Goals in `KernelGoalMatrix` (`src/kernel/memory/goal_matrix.py`)
Rather than treating study sessions as disconnected prompts, `KernelGoalMatrix` models your curriculum as a directed hierarchy inside FalkorDB's `universal_life_matrix` graph:
* **Pillars (`:Pillar`):** High-level, long-horizon mastery domains (such as *Level 0 Kernel Mastery* or *Data Attribution & Influence Functions*).
* **Milestones (`:Goal`):** Concrete, measurable objectives linked to a pillar (`[:HAS_GOAL]`), each carrying a target metric and active status.
* **Actionable Steps (`:Task`):** Ordered sub-tasks (`[:NEXT_STEP]`) generated via `register_plan()` so every study session has a clear next step.

## 3. The Grounded Socratic Loop (`TeacherExpert`)
`TeacherExpert` (`src/kernel/experts/teacher_expert.py`, backed by `qwen3.5:9b`) turns your own codebase, books, and ingested references into an active-recall tutor:
1. **Grounded Retrieval (`run()`):** When you run `quiz <topic>`, `TeacherExpert` queries `document_rag_graph` via `bge-m3` cosine similarity first (falling back to curated `expert_training_samples` and `codebase_guru` ASTs) and refuses to quiz if the graph is empty.
2. **Low-Variance Question Generation (`start_quiz()`):** Generates one focused conceptual or code-tracing question at `temperature=0.2` without revealing the answer, locking `self.active_quiz` until you reply.
3. **Calibrated Grading (`grade_active_quiz()`):** Evaluates your response against `[VERIFIED CONTEXT]`. A key engineering lesson from building this kernel is distinguishing **factual contradictions** (which lose points) from **valid domain extrapolations** consistent with the text (which earn full credit).
4. **Cryptographic Audit Trail (`AuditCertificate`):** Every graded turn writes a `:PerformanceRecord` node linked to the `:Goal` plus an `:AuditCertificate` containing a SHA-256 `verification_hash` over the source context and grading rationale.

## 4. Chapter 4 Lab: Registering a Study Plan, Quizzing, and Auditing Mastery
Launch `KERNEL >` (`PYTHONPATH=src python -m kernel.experts.orchestrator`) and run through the symmetrical learning loop:

1. **Register a Milestone & Action Steps (`KernelGoalMatrix`):**
   Use the `plan` command to add a structured study goal and ordered tasks into FalkorDB's `universal_life_matrix`:
   `plan kernel_mastery | ch04_pedagogy | Master Mutual Pedagogy & AuditCertificates | Review KernelGoalMatrix, Run Chapter 4 quiz, Inspect progress`
2. **Test Cross-Document Synthesis (from Chapter 2's Reference):**
   Ask:
   `Explain Plutarch's metaphor of kindling wood versus filling a bottle and how it applies to our kernel`
   Confirm that `ExplainerExpert` grounds its synthesis in `references/plutarch_de_auditu.md` alongside your kernel architecture.
3. **Take the Chapter 4 Quiz & Audit Your Mastery Matrix:**
   * Run `quiz Mutual Pedagogy & Spaced Repetition` and reply with your answer to commit a new `:PerformanceRecord` and `:AuditCertificate`.
   * Run `progress` to inspect both your hierarchical `:Pillar → :Goal → :Task` roadmap (`fetch_roadmap_tree()`) and your cumulative quiz mastery percentages across chapters.
