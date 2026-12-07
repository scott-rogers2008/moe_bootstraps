<!-- books/growing_your_own_ai/ch00_philosophy_and_seed.md -->
# Chapter 0: Deep Understanding Over Shortcuts — Growing Your Own AI From Level 0

## 1. Why Build Instead of Rent?
Most modern AI workflows optimize for immediate convenience. As Plutarch warns in [*On Listening to Lectures* (*De auditu*, §18)](https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Plutarch/Moralia/De_auditu*.html):

> *"For the mind does not require filling like a bottle, but rather, like wood, it only requires kindling to create in it an impulse to think independently and an ardent desire for the truth."*

Treating an AI as a passive dispenser of ready-made answers leaves both you and the system unchanged. This handbook takes the opposite path: **symbiotic growth through disciplined engineering**, starting with a minimal, local **Level 0 Kernel**. Instead of asking a monolithic model or guru to do everything for you, you start with a minimal, local, completely inspectable **Level 0 Kernel** and grow it alongside your own understanding. Every piece of knowledge is grounded in explicit files, verifiable ASTs, relational/vector tables, and graph edges that both you and your system can audit.

## 2. Core Design Principles of the Level 0 Seed
Before adding custom domain experts or fine-tuning weights, the Level 0 seed enforces four non-negotiable invariants:

1. **Experts Live as Data, Not Just Code (`KernelManifest` & `moe_experts`):**
   Think of `moe_experts` in PostgreSQL 18 (`src/kernel/memory/postgres_store.py`) as the system's live roster: it stores each expert's name, role, routing profile, and model path as data rather than hardwiring every decision into Python. You will still see a few simple `if/else` checks in the Level 0 orchestrator (`src/kernel/experts/orchestrator.py`)—these act as safety brakes for system commands (`sync`, `inspect`) and temporary training wheels while the router is brand new. In **Chapters 5 and 6**, you will replace those training wheels with learned routing profiles and plug in entirely different kinds of specialists—from LoRA-tuned language models to deterministic math engines like Tree Tensor Networks—simply by registering new entries in the roster.
2. **Tiered Local Compute (`EXPERT_MODEL_MAP`):**
   Not every task requires a heavy reasoning model. Fast routing, AST lookups, and influence-math curation run on compact **3B** models (`qwen2.5-coder:3b`), while deep synthesis, architectural explanation, and pedagogical grading run on **9B** models (`qwen3.5:9b`).
3. **Deterministic Verification Before Trust (`DeterministicVerifier`):**
   Probabilistic models will hallucinate whenever evidence is missing. Every code block, openCypher query, and Hessian-vector approximation must pass deterministic gates (`src/kernel/verifier.py`)—and when citations are empty, experts refuse to guess.
4. **Mutual Growth & Data Attribution (`GrowthAttributionExpert` & `TeacherExpert`):**
   Growth works in both directions. You write notes, books, and examples; the system indexes them via `KernelDocLoader`, tests your recall via `TeacherExpert`, and traces which specific training samples caused a prediction to improve or degrade via **LiSSA** and **TracIn** influence functions.

## 3. Anatomy of the Level 0 Kernel
Your starting seed consists of **5 Level 0 Experts** backed by **1 Deterministic Verifier** and **2 Persistent Stores**:

| Component | Source Module | Responsibility |
| :--- | :--- | :--- |
| **Gating Orchestrator** | `src/kernel/experts/orchestrator.py` | Routes queries via `pgvector` centroids, exposes `inspect_self()`, and triggers post-turn attribution. |
| **Code Cartographer** | `src/kernel/experts/code_expert.py` | Parses Python ASTs, tracks SHA-256 file deltas, and retrieves exact code symbols. |
| **Code-to-Docs Explainer** | `src/kernel/experts/explainer_expert.py` | Bridges `codebase_guru` and `document_rag_graph` to explain first principles and author design notes. |
| **Pedagogical Teacher** | `src/kernel/experts/teacher_expert.py` | Manages learning roadmaps (`KernelGoalMatrix`), runs grounded quizzes, and logs `AuditCertificate` nodes. |
| **Growth & Attribution** | `src/kernel/experts/growth_expert.py` | Computes damped LiSSA and TracIn influence scores and spawns new Level 1+ micro-experts. |
| **Deterministic Verifier** | `src/kernel/verifier.py` | Enforces Python syntax (`ast.parse`), openCypher safety (`vecf32`), and numerical Hessian residuals. |

## 4. Before You Boot: Touring the Seed Repository
Before installing any databases in **Chapter 1**, open the repository and inspect how clean and compact the Level 0 seed actually is:

1. **`pyproject.toml` & `README.md`:** See the entire dependency list (just seven core Python packages) and the local services that back your memory.
2. **`src/kernel/config.py` (`KernelManifest`):** Inspect how model assignments (`qwen2.5-coder:3b` vs. `qwen3.5:9b`), embedding dimensions (`768` and `1024`), and database endpoints are declared in one central place.
3. **`src/kernel/experts/` & `src/kernel/verifier.py`:** Browse the five Level 0 experts and the deterministic verification gates—notice how short and readable each module is.

In **Chapter 1**, you will stand up your local databases (or launch the 5-second Docker sandbox), pass the pre-flight check, and run your first live `inspect`, `sync`, and `quiz` session against this chapter.

## 5. Roadmap of This Handbook
Each chapter builds directly on the running system you inspect in the lab above:

* **Chapter 1 — Setting Up & Auditing the Level 0 Seed:** Standing up PostgreSQL 18 (`pgvector`), FalkorDB, and Ollama (natively or in a clean-slate Docker sandbox) and running the deterministic pre-flight check.
* **Chapter 2 — Dual-Store Memory & The Code ↔ Doc Bridge:** How tabular/vector memory and property graphs work together, semantic chunking with `bge-m3`, and ingesting external reference texts.
* **Chapter 3 — Epistemic Humility & Deterministic Guardrails:** Enforcing Python syntax checks, safe openCypher queries, and strict zero-citation refusal rules so small models never bluff.
* **Chapter 4 — Mutual Pedagogy & Spaced Repetition:** Co-designing learning roadmaps, taking grounded recall quizzes, and logging cryptographic `AuditCertificate` records.
* **Chapter 5 — Data Attribution & Influence Functions:** Teaching the router from live feedback and tracing which specific training examples help or hurt performance using damped LiSSA and TracIn.
* **Chapter 6 — Growing to Level 1+: Spawning Experts & Custom Weights:** Compiling high-influence samples into local LoRA adapters and registering specialized architectures (such as Tree Tensor Networks) into your live roster.
