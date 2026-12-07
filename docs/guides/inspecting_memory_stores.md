# Inspecting Memory Stores Directly (`FalkorDB` & `PostgreSQL 18`)

## 1. Native Host Endpoints (`src/kernel/config.py`)
Outside Docker (`docker compose down`), the kernel connects directly to your local host services with zero container overhead:
* **FalkorDB:** `localhost:6379` (`codebase_guru`, `document_rag_graph`, `universal_life_matrix`)
* **PostgreSQL 18 + `pgvector`:** `localhost:5432` (database `moe_memory`)

## 2. Querying FalkorDB (`openCypher`)

### Via `redis-cli` (`GRAPH.QUERY`)
```bash
# Check indexed documents in document_rag_graph
redis-cli -p 6379 GRAPH.QUERY document_rag_graph "MATCH (d:Document) RETURN d.path, d.last_update ORDER BY d.path"

# Inspect code-to-doc bridges in codebase_guru
redis-cli -p 6379 GRAPH.QUERY codebase_guru "MATCH (m:Method)-[:DOCUMENTED_BY]->(b:DocReference) RETURN m.name, b.doc_path LIMIT 20"

# Inspect goals, performance records, and audit certificates in universal_life_matrix
redis-cli -p 6379 GRAPH.QUERY universal_life_matrix "MATCH (g:Goal) OPTIONAL MATCH (g)-[:RECORDED_PERFORMANCE]->(p:PerformanceRecord) RETURN g.id, count(p), avg(p.score)"
```

### Via Python (`GraphKernelStore`)
```bash
PYTHONPATH=src python -c '
from kernel.memory.graph_store import GraphKernelStore
gs = GraphKernelStore()
res = gs.doc_graph.query("MATCH (d:Document) OPTIONAL MATCH (c:Chunk)-[:FROM_DOCUMENT]->(d) RETURN d.path, count(c) ORDER BY d.path")
for path, chunks in res.result_set:
    print(f"{str(path).strip(chr(34)):55} -> {chunks} chunks")
'
```

## 3. Querying PostgreSQL 18 (`psql`)
```bash
# View registered experts, versions, and adapter paths
psql -d moe_memory -c "SELECT expert_id, level, model_name, version, adapter_path FROM moe_experts ORDER BY level, expert_id;"

# View curated training samples and cumulative LiSSA/TracIn influence scores
psql -d moe_memory -c "SELECT sample_id, expert_id, is_active, round(cumulative_influence::numeric, 4) AS influence, left(prompt_text, 60) FROM expert_training_samples ORDER BY cumulative_influence DESC;"

# View recent deterministic benchmark runs
psql -d moe_memory -c "SELECT benchmark_name, expert_id, passed, score, created_at FROM benchmark_runs ORDER BY created_at DESC LIMIT 10;"
```
