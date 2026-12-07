# scripts/bootstrap_check.py
import sys
import ollama
from sqlalchemy import text as sa_text
from kernel.config import (
    OLLAMA_CLIENT,
    EXPERT_MODEL_MAP,
    CODE_EMBED_MODEL,
    DOC_EMBED_MODEL,
    FALKOR_HOST,
    FALKOR_PORT,
)
from kernel.memory.postgres_store import PostgresKernelStore
from kernel.memory.graph_store import GraphKernelStore
from kernel.verifier import DeterministicVerifier


def run_preflight() -> int:
    failures = []
    print("🔍 Running Level 0 Kernel Pre-Flight Check...\n")

    # 1. PostgreSQL 18 + pgvector
    try:
        pg = PostgresKernelStore()
        pg.initialize_schema()
        pg.seed_level0_experts()
        with pg.engine.connect() as conn:
            ver = conn.execute(sa_text("SELECT version();")).scalar()
        print(f"✅ PostgreSQL & pgvector: OK ({ver.split(',')[0]})")
    except Exception as e:
        print(f"❌ PostgreSQL & pgvector: FAILED ({e})")
        failures.append("postgres")

    # 2. FalkorDB
    try:
        gs = GraphKernelStore()
        gs.db.connection.ping()
        print(f"✅ FalkorDB ({FALKOR_HOST}:{FALKOR_PORT}): OK")
    except Exception as e:
        print(f"❌ FalkorDB ({FALKOR_HOST}:{FALKOR_PORT}): FAILED ({e})")
        failures.append("falkordb")

    # 3. Ollama & Required Models
    required_models = set(EXPERT_MODEL_MAP.values()) | {CODE_EMBED_MODEL, DOC_EMBED_MODEL}
    try:
        installed = {m.model for m in OLLAMA_CLIENT.list().models}
        missing = sorted(required_models - installed)
        if missing:
            print(f"❌ Ollama Models: Missing {missing}")
            failures.append("ollama_models")
        else:
            print(f"✅ Ollama Models: All {len(required_models)} required models present")
    except Exception as e:
        print(f"❌ Ollama Service: FAILED ({e})")
        failures.append("ollama")

    # 4. Deterministic Verifier Benchmarks
    if not failures:
        verifier = DeterministicVerifier()
        results = verifier.run_seed_benchmarks(pg, gs)
        failed_benches = [k for k, v in results.items() if not v.get("passed")]
        if failed_benches:
            print(f"⚠️  Seed Benchmarks: Failed {failed_benches}")
            failures.append("benchmarks")
        else:
            print(f"✅ Seed Benchmarks: All {len(results)} passed")

    print("\n" + ("🚀 Pre-flight passed! Run: PYTHONPATH=src python -m kernel.experts.orchestrator" if not failures else f"🛑 Pre-flight failed on: {', '.join(failures)}"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run_preflight())
