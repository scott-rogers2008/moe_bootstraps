# MoE Bootstraps — Local-First Mutual-Growth AI Kernel

A local-first, self-inspecting Mixture-of-Experts (MoE) kernel designed for mutual human–AI growth, multi-source grounding, symmetric Bayesian Knowledge Tracing (BKT), and mathematical data attribution.

Start with one of the newcomer handbooks in [`books/`](books/).

## Prerequisites
1. **Python 3.12+** with [`uv`](https://docs.astral.sh/uv/guides/install-python/)
2. **PostgreSQL 18+** with the `pgvector` extension enabled (`createdb moe_memory`)
3. **FalkorDB** running on `localhost:6379`
4. **Ollama** running locally with:
   ```bash
   ollama pull qwen2.5-coder:3b
   ollama pull qwen3.5:9b
   ollama pull nomic-embed-text
   ollama pull bge-m3
   ```

## Quickstart
```bash
uv venv && source .venv/bin/activate
uv pip install -e .
PYTHONPATH=src python scripts/bootstrap_check.py
PYTHONPATH=src python -m kernel.experts.orchestrator
```

## Core Kernel Commands (`KERNEL >`)
- `inspect` — View live manifest, registered experts, graph telemetry, BKT skill scores, and benchmark runs
- `sync` — Index Python ASTs (`src/kernel/`) and Markdown trees (`docs/`, `books/`, `references/`, `goals/`) into FalkorDB
- `study [topic]` — Open a conversational learning thread grounded in your docs and BKT mastery graph
- `simplify <topic>` / `eli5 <topic>` — Get a jargon-free everyday analogy via `FeynmanSimplifierExpert`
- `research <topic>` — Fetch external references into `references/` and index them into FalkorDB
- `quiz <topic>` — Take a grounded active-recall check logged with an `AuditCertificate`
- `progress` — Review human concept mastery, roadmaps, and expert skill mastery (Symmetric BKT)
- `doc <symbol>` — Generate and link a Markdown design note in `docs/kernel_notes/`
- `plan <pillar> | <goal> | <title> | <steps>` — Register a structured roadmap in `KernelGoalMatrix`
- `route_feedback <expert_id>` — Correct the last routing decision and update `orchestrator` centroids/exemplars
- `sample <expert_id> | <prompt> | <target>` — Curate a verified training example in PostgreSQL 18
- `spawn <expert_id> | <name> | <description>` — Register a new Level 1 specialist in `moe_experts`
- `train <expert_id>` — Compile high-influence samples into a local Apple Silicon LoRA adapter
- `export` / `export docs` — Bundle kernel code or `books/` + `docs/guides/` into chunked Markdown snapshots in `exports/`
