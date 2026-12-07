<!-- books/growing_an_ai_to_grow_with_your_classroom/ch06_advancing_to_the_next_level.md -->
# Chapter 6: Advancing to the Next Level — Custom Teaching Specialists & Local Weights

## 1. Knowing When to Advance (New Units vs. New Specialists)
By now, you have seen how much your local classroom workspace can accomplish at **Level 0** using your existing crew and verified Markdown files. As your curriculum expands, it is tempting to create a brand-new AI specialist for every new subject—one for Biology, one for Earth Science, one for Chemistry, one for History.

Resist that urge. Adding new unit plans, lab sheets, and reading guides belongs in `docs/` (`sync`), where `ExplainerExpert` and `FeynmanSimplifierExpert` can already search across your entire library. You only advance a workflow to **Level 1+** when a job requires **different rules, a strict output format, or specialized pedagogical habits** that general retrieval alone cannot enforce—for example:
* A **Rubric Calibration Assessor** trained on how you award partial credit for valid student reasoning.
* A **Companion Module Builder** that structures optional enrichment tracks (`docs/companions/`) consistently across units.
* A **Query & Curriculum Analyst** that translates plain-English questions about mastery trends or lesson coverage into verified database queries.

## 2. Expanding Your Roster (`spawn`)
Because your kernel stores specialists as data in PostgreSQL 18 (`moe_experts`) and FalkorDB (`:MicroExpert`) rather than hardcoding a rigid routing tree, adding a new role to your classroom crew takes a single command in `KERNEL >`:

```text
spawn <expert_id> | <display_name> | <description>
```

When you run `spawn`:
1. The front desk embeds the new specialist's description (`bge-m3`) so incoming questions matching that role route there automatically.
2. Any curated examples you save under `<expert_id>` (`sample <expert_id> | ...`) are retrieved automatically whenever that specialist runs.
3. Because routing is decoupled from internal execution, Level 1+ specialists are not limited to standard language models—deterministic equation checkers, symbolic math verifiers, or structured assessment engines can plug into the exact same roster.

## 3. Baking Proven Habits Into Local Weights (`train`)
Retrieved examples (`sample`) work right away, but when you have accumulated high-quality examples of how a specialist should scaffold explanations or calibrate feedback, you can compile those habits directly into **local adapter weights** (`train <expert_id>`):

1. **Influence-Filtered Selection:** Before training begins, `AppleSiliconLoRATrainer` checks `expert_training_samples` in PostgreSQL 18 and keeps **only** active examples with non-negative causal influence (`is_active = TRUE AND cumulative_influence >= 0.0`). Any noisy or unhelpful example flagged by LiSSA/TracIn is automatically left out.
2. **Local Hardware Compilation:** On Apple Silicon (`mlx-lm`), the trainer compiles lightweight LoRA adapter weights (`adapters/<expert_id>_v<N>/`) privately on your own machine—zero student or classroom data ever leaves your computer.
3. **Live Roster Upgrade:** The kernel generates a local `Modelfile`, registers `<expert_id>-v<N>` in Ollama, and updates `moe_experts` so the next question routes straight to your upgraded specialist.

## 4. Chapter 6 Hands-On Walkthrough: Spawning & Training a Level 1 Specialist
Launch `KERNEL >` (`PYTHONPATH=src python -m kernel.experts.orchestrator`) and advance a specialized curriculum-querying role from Level 0 to Level 1:

1. **Ensure the optional Apple Silicon LoRA backend is installed:**
   ```bash
   uv pip install mlx-lm
   ```
2. **Spawn a dedicated Curriculum & Query Analyst:**
   ```text
   KERNEL > spawn query_architect | Curriculum & Query Analyst | Writes verified PostgreSQL 18 pgvector SQL and FalkorDB openCypher queries with mandatory vecf32 casting.
   ```
3. **Curate at least 4 verified training examples (`sample`):**
   ```text
   KERNEL > sample query_architect | Find top 3 similar lesson chunks in FalkorDB | CALL db.idx.vector.queryNodes('Chunk', 'embedding', 3, vecf32($vec)) YIELD node, score RETURN node.text, score
   KERNEL > sample query_architect | Query nearest routing centroid in PostgreSQL 18 | SELECT expert_id, 1 - (routing_centroid <=> CAST(:vec AS vector)) AS score FROM moe_experts ORDER BY routing_centroid <=> CAST(:vec AS vector) ASC LIMIT 1;
   KERNEL > sample query_architect | Count active training samples per expert | SELECT expert_id, COUNT(*) FROM expert_training_samples WHERE is_active = TRUE GROUP BY expert_id;
   KERNEL > sample query_architect | List methods bridged to docs in codebase_guru | MATCH (m:Method)-[:DOCUMENTED_BY]->(b:DocReference) RETURN m.name, b.doc_path;
   ```
4. **Compile & register your Level 1 adapter (`train`):**
   ```text
   KERNEL > train query_architect
   ```
5. **Audit your upgraded crew (`inspect` & `progress`):**
   Run `inspect` to confirm `query_architect` now shows `level: 1`, `version: 2`, and its new `query_architect-v2` model tag—then run `sync` and `progress` to review your complete classroom workspace.
