<!-- books/growing_your_own_ai/ch01_setting_up_the_seed.md -->
# Chapter 1: Setting Up & Auditing the Level 0 Seed

## 1. Why Local Infrastructure Matters
Before an AI system can grow with you, it needs durable memory that you own and can inspect directly. Relying solely on transient chat context means every session starts from zero.

Your Level 0 kernel separates memory into two complementary stores:
* **PostgreSQL 18 + `pgvector` (`src/kernel/memory/postgres_store.py`):** Holds structured expert definitions (`moe_experts`), routing centroids (`vector(1024)`), curated training samples (`expert_training_samples`), attribution logs (`attribution_traces`), and benchmark history (`benchmark_runs`).
* **FalkorDB (`src/kernel/memory/graph_store.py`):** Holds three property graphs—`codebase_guru` (Python AST symbols and `768`-dim embeddings), `document_rag_graph` (Markdown chunks and `1024`-dim embeddings), and `universal_life_matrix` (learning roadmaps, active experts, and `AuditCertificate` records).

## 2. Two Ways to Run the Seed: Native or Clean-Slate Docker Sandbox
You can run the Level 0 kernel directly on your host machine or inside a disposable `docker-compose.yml` sandbox that lets you wipe and restart from zero in five seconds while keeping full local GPU acceleration.

### Option A: Native Host Setup (macOS Apple Silicon or Linux)
1. **Python Environment (`uv` + Python 3.12+):**
   ```bash
   uv venv && source .venv/bin/activate
   uv pip install -e .
   ```
2. **PostgreSQL 18 with `pgvector`:**
   ```bash
   createdb moe_memory
   psql -d moe_memory -c "CREATE EXTENSION IF NOT EXISTS vector;"
   ```
3. **FalkorDB (`localhost:6379`):** Start your local FalkorDB server on port `6379`.
4. **Ollama Local Models (`EXPERT_MODEL_MAP` in `src/kernel/config.py`):**
   ```bash
   ollama pull qwen2.5-coder:3b
   ollama pull qwen3.5:9b
   ollama pull nomic-embed-text
   ollama pull bge-m3
   ```

### Option B: Clean-Slate Docker Sandbox (Repeatable Zero-State Resets)
If you want to experience the reader setup from scratch repeatedly without touching your host databases:
1. Start Ollama on your host listening on all local interfaces so containers can reach your GPU via `host.docker.internal:11434`:
   ```bash
   OLLAMA_HOST=0.0.0.0 ollama serve
   ```
2. Boot isolated PostgreSQL 18 (`pgvector/pgvector:pg18`, mounted at `/var/lib/postgresql`), FalkorDB, and Python 3.12 containers:
   ```bash
   docker compose up -d && docker compose logs -f kernel-sandbox
   ```
3. Enter the interactive sandbox CLI once pre-flight passes:
   ```bash
   docker compose exec -it kernel-sandbox bash -c "PYTHONPATH=src python -m kernel.experts.orchestrator"
   ```
4. Reset back to a completely blank database anytime:
   ```bash
   docker compose down -v
   ```

## 3. Running the Deterministic Pre-Flight Check
Before launching the interactive kernel, verify every service and mathematical invariant with `scripts/bootstrap_check.py`:

```bash
PYTHONPATH=src python scripts/bootstrap_check.py
```

This script validates PostgreSQL 18 + `pgvector`, FalkorDB connectivity, all four Ollama models, and `DeterministicVerifier.run_seed_benchmarks()` (`src/kernel/verifier.py`):
* **`ast_syntax_gate`:** Confirms Python code blocks parse cleanly via `ast.parse`.
* **`opencypher_vecf32_gate`:** Enforces mandatory `vecf32(...)` parameter casting and blocks destructive graph commands.
* **`lissa_hvp_convergence`:** Verifies that damped LiSSA inverse-Hessian-vector iteration converges within `< 5%` relative residual error.
* **`code_doc_bridge_coverage`:** Confirms cross-graph linking between indexed methods and Markdown documentation.

## 4. Chapter 1 Lab: Why Explicit Graph Grounding Matters
1. On a freshly initialized database, ask the kernel a technical question **before** running `sync`—both `CodeExpert` and `ExplainerExpert` will refuse to guess from ungrounded weights and prompt you to run `sync`.
2. Run `sync` to index `src/kernel/`, root manifests (`README.md`, `pyproject.toml`, `.gitignore`), `docs/kernel_notes/`, and `books/`.
3. Re-ask your question (e.g., *"Explain how LiSSA approximates the inverse Hessian without inverting a matrix"*) and verify the `Citations` footer now points to your grounded notes and AST code.
4. Run `quiz Setting Up & Auditing the Level 0 Seed` and answer the question to commit your next `AuditCertificate`.

## 4. Chapter 1 Lab: Your First Inspection, Sync, and Grounded Quiz
Once `scripts/bootstrap_check.py` passes, launch the interactive Level 0 Orchestrator (either natively or inside your Docker sandbox):

```bash
PYTHONPATH=src python -m kernel.experts.orchestrator
```

Run these five steps in order inside `KERNEL >` to observe the seed come alive:

1. **`inspect` (Before Indexing):**
   Inspect your cold baseline. You will see the live `KernelManifest`, the 5 registered Level 0 experts (each starting with `0` training samples), the 4 passing seed benchmarks, and `graph_telemetry` showing `0` indexed files, methods, and bridges.
2. **Test Ungrounded Refusal:**
   Ask `Explain how LiSSA approximates the inverse Hessian without inverting a matrix` *before* indexing. Both `CodeExpert` and `ExplainerExpert` will refuse to guess from ungrounded weights and prompt you to run `sync`.
3. **`sync` (Build the Knowledge Graph):**
   Run `sync` to parse your Python ASTs (`src/kernel/`), chunk your root manifests (`README.md`, `pyproject.toml`, `.gitignore`) and chapters (`books/growing_your_own_ai/`), and wire `DOCUMENTED_BY` bridges across FalkorDB.
4. **`inspect` (After Indexing) & Re-Ask:**
   Run `inspect` again to verify `graph_telemetry` now reflects your indexed files, methods, and cross-graph bridges. Re-ask your LiSSA question and confirm the `Citations` footer points to your verified codebase and notes.
5. **`quiz Deep Understanding Over Shortcuts`:**
   Test your recall against **Chapter 0** and answer the question when prompted to record your first cryptographic `AuditCertificate` in FalkorDB. (Note: at this stage (level 0) of the codebase the teacher_expert may ask ask about things that haven't yet been covered.)
