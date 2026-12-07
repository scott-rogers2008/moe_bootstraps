<!-- books/growing_your_own_ai/ch06_growing_to_level1_and_lora.md -->
# Chapter 6: Growing to Level 1+: Spawning Experts & Custom Weights

## 1. When Database Memory Isn't Enough
In Chapters 1–5, all growth happened outside the neural network's weights—through property graphs, `pgvector` routing centroids, and retrieved exemplars. Non-parametric memory is fast, transparent, and reversible, making it ideal for facts, codebase symbols, and routing boundaries.

However, retrieval alone cannot teach a compact 3B or 9B model a new reasoning habit, fix subtle grading biases (like the `"CI phase"` rubric calibration from Chapter 4), or turn a general model into a domain specialist. To cross into **Level 1**, your kernel compiles its highest-influence curated examples directly into **local LoRA adapter weights**.

## 2. Spawning New Specialists (`spawn`) & Heterogeneous Architectures
Because `moe_experts` in PostgreSQL 18 stores experts as data rather than hardcoded routing trees (Principle #1), expanding your mixture-of-experts roster takes a single command:

```text
spawn <expert_id> | <display_name> | <description>
```

Calling `GrowthAttributionExpert.spawn_level1_expert()` (`src/kernel/experts/growth_expert.py`) embeds the new expert's description with `bge-m3`, inserts a `level = 1` row into `moe_experts`, and registers a `:MicroExpert` node in FalkorDB's `universal_life_matrix`.

Even better, because every expert sits behind a uniform execution contract, **Level 1+ experts do not have to be standard autoregressive LLMs**. Once the orchestrator routes a query to a registered `expert_id`, that specialist's internal engine can be:
* A **LoRA-adapted local LLM** compiled from your curated samples,
* A **deterministic symbolic solver** or theorem checker, or
* A structured tensor architecture—such as a **Tree Tensor Network (TTN)**—trained specifically for hierarchical mathematical reasoning.

## 3. Attribution-Filtered LoRA Compilation (`AppleSiliconLoRATrainer`)
`AppleSiliconLoRATrainer` (`src/kernel/training/lora_trainer.py`) closes the loop between **Data Attribution (Chapter 5)** and **weight-level training**:

1. **Influence Gate (`export_training_jsonl()`):**
   Queries `expert_training_samples` in PostgreSQL 18 strictly for rows where `is_active = TRUE AND cumulative_influence >= 0.0`. Any sample flagged as toxic or unhelpful by damped LiSSA and TracIn is excluded before training begins, then the clean pairs are written to `adapters/datasets/<expert_id>/train.jsonl` and `valid.jsonl`.
2. **Unified-Memory LoRA Training (`train_expert_lora()`):**
   Invokes Apple's native `mlx_lm.lora` trainer on Apple Silicon unified GPU memory to produce `.safetensors` adapter weights inside `adapters/<expert_id>_v<N>/`.
3. **Automatic Ollama & Database Registration:**
   Generates a `Modelfile` (`FROM <base_model>` + `ADAPTER <adapter_dir>`), registers `<expert_id>-v<N>` in Ollama via `ollama create`, and updates `moe_experts.model_name`, `adapter_path`, and `version` in PostgreSQL 18 and FalkorDB.

## 4. Chapter 6 Lab: Spawning, Curating, and Running Your First `train` Pass
1. **Install the Optional Apple Silicon LoRA Backend (`mlx-lm`):**
   ```bash
   uv pip install mlx-lm
   ```
2. **Spawn a Level 1 Specialist (or Target an Existing Expert):**
   Launch `KERNEL >` (`PYTHONPATH=src python -m kernel.experts.orchestrator`) and spawn a dedicated specialist—for example, a SQL & Graph Query Architect:
   ```text
   spawn query_architect | Query & Graph Architect | Writes optimized PostgreSQL 18 pgvector SQL and FalkorDB openCypher queries with mandatory vecf32 casting.
   ```
3. **Curate at Least 4 Verified Training Samples (`sample`):**
   Add 4 focused `(prompt, target)` examples under `query_architect` (or under `teacher_expert` / `orchestrator`):
   ```text
   sample query_architect | Find top 3 similar chunks in FalkorDB | CALL db.idx.vector.queryNodes('Chunk', 'embedding', 3, vecf32($vec)) YIELD node, score RETURN node.text, score
   sample query_architect | Query nearest routing centroid in PostgreSQL 18 | SELECT expert_id, 1 - (routing_centroid <=> CAST(:vec AS vector)) AS score FROM moe_experts ORDER BY routing_centroid <=> CAST(:vec AS vector) ASC LIMIT 1;
   sample query_architect | Count active training samples per expert | SELECT expert_id, COUNT(*) FROM expert_training_samples WHERE is_active = TRUE GROUP BY expert_id;
   sample query_architect | List methods bridged to docs in codebase_guru | MATCH (m:Method)-[:DOCUMENTED_BY]->(b:DocReference) RETURN m.name, b.doc_path;
   ```
4. **Compile & Register Your Level 1 LoRA Adapter (`train`):**
   ```text
   train query_architect
   ```
   Watch `AppleSiliconLoRATrainer` export `train.jsonl` / `valid.jsonl`, compile `.safetensors` weights on Apple Silicon, register `query_architect-v2` in Ollama, and update `moe_experts`.
5. **Audit Your Grown Kernel (`inspect`, `sync`, `quiz`, `progress`):**
   * Run `inspect` to confirm `query_architect` now shows `level: 1`, `version: 2`, and its new `model` tag.
   * Run `sync`, then `quiz Growing to Level 1+`, and finish with `progress` to record your Chapter 6 `AuditCertificate`.
